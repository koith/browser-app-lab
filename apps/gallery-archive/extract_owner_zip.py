#!/usr/bin/env python3
"""Extract owner-uploaded photo archives (zip) into flat image files.

Owner-only material that the owner uploaded to their own private archive.
Writes JPG/PNG/WEBP files named <prefix>-<NNNN>.<ext>; HEIC/HEIF are converted
to high-quality JPG. Skips non-images, macOS metadata, files < 5 KB.
Prints counts only (no file names) so public logs stay clean.
"""
import argparse, collections, io, json, sys, zipfile
from pathlib import Path
from PIL import Image
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except Exception:  # HEIC support optional
    pillow_heif = None

KEEP = {"jpg": "jpg", "jpeg": "jpg", "png": "png", "webp": "webp"}
CONVERT = {"heic", "heif"}


def extract(zip_path: Path, out: Path, prefix: str) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    counts = collections.Counter()
    with zipfile.ZipFile(zip_path) as z:
        entries = sorted((i for i in z.infolist() if not i.is_dir()), key=lambda i: i.filename)
        n = 0
        for info in entries:
            name = info.filename
            base = name.rsplit("/", 1)[-1]
            if name.startswith("__MACOSX/") or base.startswith("._") or base.startswith("."):
                counts["skipped_metadata"] += 1
                continue
            ext = base.rsplit(".", 1)[-1].lower() if "." in base else ""
            if ext not in KEEP and ext not in CONVERT:
                counts["skipped_not_image:" + (ext or "none")] += 1
                continue
            if info.file_size < 5000:
                counts["skipped_tiny"] += 1
                continue
            data = z.read(info)
            try:
                im = Image.open(io.BytesIO(data))
                im.verify()
            except Exception:
                counts["skipped_unreadable"] += 1
                continue
            n += 1
            if ext in CONVERT:
                im = Image.open(io.BytesIO(data))
                im = im.convert("RGB")
                buf = io.BytesIO()
                exif = im.info.get("exif")
                im.save(buf, "JPEG", quality=95, **({"exif": exif} if exif else {}))
                (out / f"{prefix}-{n:04d}.jpg").write_bytes(buf.getvalue())
                counts["converted_heic"] += 1
            else:
                (out / f"{prefix}-{n:04d}.{KEEP[ext]}").write_bytes(data)
                counts["kept_" + KEEP[ext]] += 1
        counts["images_written"] = n
        counts["entries_total"] = len(entries)
    return dict(counts)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("zip", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--prefix", required=True)
    a = p.parse_args()
    print("EXTRACT_RESULT", json.dumps(extract(a.zip, a.out, a.prefix), ensure_ascii=False))
