#!/usr/bin/env python3
"""Single Yui incident: verify exact owner object, then real deployed browser QA."""
import argparse
import asyncio
import hashlib
import io
import json
from pathlib import Path
import tempfile
from urllib.parse import urlsplit

from PIL import Image
from qa_cloudflare_full_remote import BASE, read, check
from qa_new_physical_photos import parse_cli, run

ROOT = Path(__file__).resolve().parents[2]
ALBUM = "public-yui-sns"
NUMBER = 467
SHA = "911ad7826446d74205f5be884fa8dbc2b46513951493d18a70f7e3d89eb3c847"


def diagnose(photo):
    # Preserve the original 105-second UI deadline. Isolate transport,
    # immutable object, and preview before the full browser sequence.
    for variant, digest in (("original", photo["sha256"]),
                            ("preview", photo.get("preview_sha256"))):
        if not digest:
            continue
        payload = json.dumps({"model": "yui", "album": ALBUM, "number": NUMBER,
                              "variant": variant, "sha256": digest}).encode()
        try:
            status, _, raw, mime = read("POST", BASE+"/api/v1/sign", payload)
            info = {"variant": variant, "sign_status": status,
                    "preview_bytes_indexed": bool(photo.get("preview_bytes"))}
            if status != 200:
                try:
                    info["error_code"] = json.loads(raw).get("error")
                except (ValueError, TypeError, AttributeError):
                    pass
                print("YUI_467_TRANSPORT", json.dumps(info), flush=True)
                continue
            signed = json.loads(raw)
            url = signed["url"]
            u = urlsplit(url)
            assert u.scheme == "https" and u.netloc == urlsplit(BASE).netloc
            assert u.path == f"/api/v1/media/yui/{ALBUM}/{NUMBER}/{variant}"
            assert signed["sha256"] == digest
            status, _, body, mime = read("GET", url)
            info["media_status"] = status
            if status == 200:
                info["length_matches"] = len(body) == signed["bytes"]
                info["sha_matches"] = hashlib.sha256(body).hexdigest() == digest
                with Image.open(io.BytesIO(body)) as im:
                    im.load()
                    info["dimensions"] = list(im.size)
            print("YUI_467_TRANSPORT", json.dumps(info), flush=True)
        except Exception as error:
            # Never publish a signed URL or provider response body.
            print("YUI_467_TRANSPORT_ERROR", variant, type(error).__name__, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", choices=("webkit", "chromium"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    doc = json.loads((ROOT/"apps/yui-gallery/owner-index.json").read_text())
    album = next(a for a in doc["albums"] if a["id"] == ALBUM)
    photo = next(p for p in album["images"] if p["number"] == NUMBER)
    assert photo["sha256"] == SHA, "Incident identity changed"
    diagnose(photo)
    with tempfile.TemporaryDirectory() as tmp:
        selection = Path(tmp)/"selection.json"
        selection.write_text(json.dumps({"selection": {"yui": [
            {"id": ALBUM, "images": [photo]}]}}))
        qa = parse_cli(["--model", "yui", "--browser", args.browser,
                        "--selection", str(selection), "--out", str(args.out)])
        asyncio.run(run(qa))
    result = json.loads(args.out.read_text())
    rows = result["photos"]
    assert result.get("success") and len(rows) == 1
    row = rows[0]
    assert row["album"] == ALBUM and row["number"] == NUMBER
    assert all(row.get(k) is True for k in ("thumbnail_decoded",
        "lightbox_decoded", "original_tab_decoded", "download_sha256_verified"))
    check(("yui", ALBUM, photo))
    print("YUI_467_EXACT_FOUR_STAGE_PASS", args.browser, flush=True)


if __name__ == "__main__":
    main()
