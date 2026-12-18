#!/usr/bin/env python3
"""Stage originals that already exist in the owner's private archive but are
missing from its catalog, so the gallery shows everything the archive holds.

Generalises recover_held_private_files.py (one-off, Asuna 49) to every
unindexed original found by inventory_unindexed_owner_files.py:

  listing (names/sizes) + catalog -> unindexed originals/<album>/<file>
  -> read exact bytes from the SAME private remote (cat; 400141 -> copyto)
  -> byte length = listed size, decode, SHA-256 (direct_photo_pipeline.inspect)
  -> skip exact SHA already in the catalog
  -> skip a re-encoding of a photo already displayed in the same album
     (preview dHash distance <= 6 AND grayscale correlation >= 0.98)
  -> append after the album's last number; write a stage catalog that the
     existing merge -> upload -> verify_terabox -> commit path consumes.

No web access, no public Pages copy, nothing deleted or overwritten. Only
counts are printed; object names never reach the log.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
from collections import Counter
from io import BytesIO
from pathlib import Path

from PIL import Image

from direct_photo_pipeline import atomic_bytes, inspect
from merge_incremental import VALID, checked_row

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".avif", ".heic", ".tif", ".tiff")
SIZE_LIMIT = 64_000_000


class Held(Exception):
    pass


def unindexed(listing: list, catalog: dict) -> list[dict]:
    known = {p.get("key") for a in catalog["albums"] for p in a["images"]}
    out = []
    for row in listing:
        path = str(row.get("Path", "")).strip("/")
        parts = path.split("/")
        if (len(parts) != 3 or parts[0] != "originals" or path in known
                or not path.casefold().endswith(IMAGE_EXT) or row.get("IsDir")):
            continue
        size = row.get("Size")
        out.append({"path": path, "album": parts[1], "size": size if isinstance(size, int) else -1})
    return sorted(out, key=lambda r: r["path"])


def rclone_bytes(remote: str, path: str, size: int) -> bytes:
    """Exact bytes from the same private remote; 400141 JSON -> copyto."""
    src = remote.rstrip("/") + "/" + path
    # The owner account is throttled (~78 KB/s); allow time proportional to size.
    budget = 90 + max(size, 0) // 40_000
    proc = subprocess.run(["rclone", "cat", src, "--timeout=65s", "--retries=1"],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=budget, check=False)
    raw = proc.stdout
    if proc.returncode == 0 and (size < 0 or len(raw) == size):
        return raw
    if len(raw) <= 512:
        try:
            code = json.loads(raw).get("errno")
        except (ValueError, AttributeError):
            code = None
        if code == 400141:
            with tempfile.TemporaryDirectory(prefix="adopt-copyto-") as tmp:
                dest = Path(tmp) / "x"
                for _ in range(3):
                    p = subprocess.run(["rclone", "copyto", src, str(dest), "--timeout=65s", "--retries=1"],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=budget, check=False)
                    if p.returncode == 0 and dest.is_file() and (size < 0 or dest.stat().st_size == size):
                        return dest.read_bytes()
            raise Held("copyto_read_failed")
        if type(code) is int:
            raise Held(f"provider_errno_{code}")
    raise Held("byte_length_mismatch_or_read_failed")


def _gray(data: bytes) -> Image.Image:
    with Image.open(BytesIO(data)) as im:
        im.draft("L", (512, 512))
        return im.convert("L")


def dhash(im: Image.Image) -> int:
    small = im.resize((9, 8), Image.Resampling.LANCZOS)
    px = list(small.getdata())
    bits = 0
    for y in range(8):
        for x in range(8):
            bits = (bits << 1) | (px[y * 9 + x] > px[y * 9 + x + 1])
    return bits


def correlation(a: Image.Image, b: Image.Image) -> float:
    ra, rb = a.width / a.height, b.width / b.height
    if abs(ra - rb) / ra > 0.02:
        return 0.0
    size = (96, max(1, round(96 / ra)))
    xa = list(a.resize(size).getdata()); xb = list(b.resize(size).getdata())
    ma = sum(xa) / len(xa); mb = sum(xb) / len(xb)
    num = sum((p - ma) * (q - mb) for p, q in zip(xa, xb))
    da = sum((p - ma) ** 2 for p in xa) ** 0.5; db = sum((q - mb) ** 2 for q in xb) ** 0.5
    return num / (da * db) if da and db else 0.0


def same_frame(candidate: Image.Image, existing: list[tuple[int, Image.Image]]) -> bool:
    h = dhash(candidate)
    return any(bin(h ^ eh).count("1") <= 6 and correlation(candidate, im) >= 0.98 for eh, im in existing)


def resolve_alias(folder: str, aliases: dict, albums: dict) -> str | None:
    """Folder of an album that was later renamed/merged -> its catalog album."""
    seen = set()
    while folder not in albums and folder in aliases and folder not in seen:
        seen.add(folder)
        folder = aliases[folder]
    return folder if folder in albums else None


def prepare(model, catalog, listing, stage: Path, reader, existing_previews=None, limit=400,
            aliases=None, only_uncataloged_folders=False, new_albums=None,
            in_place_folders=None, skip_ledger=None):
    """in_place_folders: regex of owner-upload folders (e.g. ^upload-) whose files are
    catalogued where they already are (no second copy) and keep being processed
    after the album exists. skip_ledger: {path: reason} of files in those folders
    already judged duplicate/undecodable, so a throttled account never re-reads them."""
    import re as _re
    in_place = _re.compile(in_place_folders) if in_place_folders else None
    ledger = skip_ledger if skip_ledger is not None else {}
    if catalog.get("model") != model or catalog.get("schema_version") != 1:
        raise ValueError("Not the current owner catalog for this model")
    albums = {a["id"]: a for a in catalog["albums"]}
    new_albums = new_albums or {}
    seen = {p["sha256"] for a in catalog["albums"] for p in a["images"]}
    counts = Counter()
    staged: dict[str, list] = {}
    next_number = {aid: max((p["number"] for p in a["images"]), default=0) + 1 for aid, a in albums.items()}
    frames: dict[str, list] = {}
    candidates = unindexed(listing, catalog)
    aliases = aliases or {}
    if in_place:
        candidates = [r for r in candidates if r["path"] not in ledger]
    if only_uncataloged_folders:
        candidates = [r for r in candidates
                      if r["album"] not in albums or (in_place and in_place.fullmatch(r["album"]))]
    counts["unindexed_originals"] = len(candidates)
    held_folders = Counter()
    for row in candidates:
        if sum(len(v) for v in staged.values()) >= limit:
            counts["deferred_to_next_run"] += 1
            continue
        aid = row["album"]
        if VALID.fullmatch(aid) and aid not in albums:
            target = resolve_alias(aid, aliases, albums)
            if target:
                counts["mapped_via_album_alias"] += 1
                aid = target
            elif isinstance(new_albums.get(aid), str) and new_albums[aid].strip():
                # A whole work stored privately whose album was never catalogued.
                albums[aid] = {"id": aid, "title": new_albums[aid].strip(), "images": []}
                next_number[aid] = 1
                counts["new_albums_created"] += 1
        if not VALID.fullmatch(aid) or aid not in albums:
            counts["held_album_not_in_catalog"] += 1
            held_folders[row["album"] if VALID.fullmatch(row["album"]) else "(invalid-folder-name)"] += 1
            continue
        if not 0 <= row["size"] <= SIZE_LIMIT:
            counts["held_size_unknown_or_too_large"] += 1
            continue
        try:
            raw = reader(row["path"], row["size"])
            actual, preview, _ = inspect(raw)
        except Held as error:
            counts["held_" + str(error)] += 1
            continue
        except Exception:
            counts["held_not_a_decodable_full_photo"] += 1
            if in_place and in_place.fullmatch(row["album"]):
                ledger[row["path"]] = "not_a_decodable_full_photo"
            continue
        if actual["sha256"] in seen:
            counts["skipped_exact_sha_already_in_catalog"] += 1
            if in_place and in_place.fullmatch(row["album"]):
                ledger[row["path"]] = "exact_sha_already_in_catalog"
            continue
        if aid not in frames:
            frames[aid] = [(dhash(g), g) for g in (_gray(b) for b in (existing_previews(aid) if existing_previews else []))]
        gray = _gray(preview)
        if same_frame(gray, frames[aid]):
            counts["skipped_reencoding_of_displayed_photo"] += 1
            if in_place and in_place.fullmatch(row["album"]):
                ledger[row["path"]] = "reencoding_of_displayed_photo"
            continue
        number = next_number[aid]
        ext = actual.pop("extension")
        name = f"{number:05d}-{actual['sha256'][:16]}"
        key = row["path"] if (in_place and in_place.fullmatch(row["album"]) and row["album"] == aid) \
            else f"originals/{aid}/{name}.{ext}"
        out = {**actual, "number": number, "key": key,
               "preview": f"previews/{aid}/{name}.webp",
               "preview_sha256": hashlib.sha256(preview).hexdigest(), "preview_bytes": len(preview),
               "numbering_provenance": "archive_append_order_not_publisher_number"}
        checked_row(model, aid, out)
        atomic_bytes(stage / out["key"], raw)
        atomic_bytes(stage / out["preview"], preview)
        staged.setdefault(aid, []).append(out)
        frames[aid].append((dhash(gray), gray))
        seen.add(out["sha256"])
        next_number[aid] = number + 1
        counts["staged_new_unique_photos"] += 1
    meta = stage / "metadata"
    meta.mkdir(parents=True, exist_ok=True)
    (meta / "catalog.json").write_text(json.dumps({
        "schema_version": 1, "model": model, "storage": "owner-private-terabox-sha-verified-bytes",
        "albums": [{"id": aid, "title": albums[aid].get("title", aid), "images": rows}
                   for aid, rows in staged.items()]}, ensure_ascii=False) + "\n")
    counts["albums_receiving_photos"] = len(staged)
    result = dict(counts)
    # Album IDs are already public in owner-index.json; file names are not printed.
    if held_folders:
        result["held_folders"] = dict(held_folders.most_common())
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", choices=("mimmi", "yui"), required=True)
    p.add_argument("--catalog", type=Path, required=True)
    p.add_argument("--listing", type=Path, required=True)
    p.add_argument("--remote", required=True)
    p.add_argument("--stage", type=Path, required=True)
    p.add_argument("--existing-previews", type=Path, help="local copy of previews/<album>/ for affected albums")
    p.add_argument("--limit", type=int, default=400)
    p.add_argument("--aliases", type=Path, help="apps/<model>-gallery/album-aliases.json")
    p.add_argument("--only-uncataloged-folders", action="store_true")
    p.add_argument("--folder-map", type=Path, help="adoption-folder-map.json: {aliases:{}, new_albums:{id:title}}")
    p.add_argument("--in-place-folders", help="regex of owner-upload folders catalogued in place")
    p.add_argument("--skip-ledger", type=Path, help="JSON {path: reason}; read and updated in place")
    a = p.parse_args()
    catalog = json.loads(a.catalog.read_text(encoding="utf-8"))
    keys = {p_["preview"] for al in catalog["albums"] for p_ in al["images"] if p_.get("preview")}

    def previews(aid):
        base = a.existing_previews
        if not base:
            return []
        return [f.read_bytes() for f in sorted((base / aid).glob("*")) if f"previews/{aid}/{f.name}" in keys]

    folder_map = json.loads(a.folder_map.read_text(encoding="utf-8")) if a.folder_map and a.folder_map.is_file() else {}
    ledger = json.loads(a.skip_ledger.read_text(encoding="utf-8")).get("paths", {}) \
        if a.skip_ledger and a.skip_ledger.is_file() else {}
    result = prepare(a.model, catalog, json.loads(a.listing.read_text(encoding="utf-8")), a.stage,
                     lambda path, size: rclone_bytes(a.remote, path, size), previews, a.limit,
                     {**(json.loads(a.aliases.read_text(encoding="utf-8")).get("aliases", {})
                         if a.aliases and a.aliases.is_file() else {}),
                      **folder_map.get("aliases", {})},
                     a.only_uncataloged_folders,
                     folder_map.get("new_albums", {}), a.in_place_folders, ledger)
    if a.skip_ledger:
        a.skip_ledger.write_text(json.dumps({"schema_version": 1, "paths": ledger}, ensure_ascii=False, sort_keys=True) + "\n",
                                 encoding="utf-8")
        result["skip_ledger_size"] = len(ledger)
    print("OWNER_UNINDEXED_ADOPTION_STAGE", a.model, json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
