#!/usr/bin/env python3
"""Unpack a large zip that lives on a slow, throttled remote, in resumable chunks.

The remote file is opened as a seekable, lazily-fetched file (rclone cat
--offset/--count, 16 MB blocks), so zipfile reads only the central directory
and the entries it is asked for. Entries are grouped into chunks by
compressed size; each chunk can run in its own job and leaves a marker.
Prints counts only.
"""
import argparse, io, json, subprocess, sys, time, zipfile
from pathlib import Path

BLOCK = 16 * 1024 * 1024


class RemoteFile(io.RawIOBase):
    def __init__(self, remote, size):
        self.remote, self.size, self.pos, self.cache = remote, size, 0, {}
        self.fetched = 0

    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def _block(self, b):
        if b not in self.cache:
            start = b * BLOCK; count = min(BLOCK, self.size - start)
            for attempt in range(8):
                r = subprocess.run(["rclone", "cat", self.remote, "--offset", str(start), "--count", str(count),
                                    "--timeout", "600s", "--low-level-retries", "20"],
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                if r.returncode == 0 and len(r.stdout) == count:
                    break
                time.sleep(20 * (attempt + 1))
            else:
                raise IOError("REMOTE_BLOCK_FAILED")
            if len(self.cache) > 6:
                self.cache.pop(min(self.cache))
            self.cache[b] = r.stdout; self.fetched += count
        return self.cache[b]

    def readinto(self, buf):
        if self.pos >= self.size: return 0
        b = self.pos // BLOCK; data = self._block(b); o = self.pos - b * BLOCK
        n = min(len(buf), len(data) - o); buf[:n] = data[o:o + n]; self.pos += n
        return n


def entries(z):
    out = []
    for i in z.infolist():
        base = i.filename.rsplit("/", 1)[-1]
        if i.is_dir() or i.filename.startswith("__MACOSX/") or base.startswith("."):
            continue
        out.append(i)
    return sorted(out, key=lambda i: i.header_offset)


def plan(z, chunk_bytes):
    chunks, cur, tot = [], [], 0
    for idx, i in enumerate(entries(z)):
        if cur and tot + i.compress_size > chunk_bytes:
            chunks.append(cur); cur, tot = [], 0
        cur.append(idx); tot += i.compress_size
    if cur: chunks.append(cur)
    return chunks


def main():
    p = argparse.ArgumentParser()
    p.add_argument("remote"); p.add_argument("--size", type=int, required=True)
    p.add_argument("--plan", action="store_true")
    p.add_argument("--chunk", type=int); p.add_argument("--out", type=Path); p.add_argument("--prefix")
    p.add_argument("--chunk-mb", type=int, default=700)
    a = p.parse_args()
    rf = RemoteFile(a.remote, a.size)
    z = zipfile.ZipFile(io.BufferedReader(rf, buffer_size=1024 * 1024))
    chunks = plan(z, a.chunk_mb * 1024 * 1024)
    if a.plan:
        print(json.dumps({"chunks": len(chunks), "entries": sum(map(len, chunks))}))
        return
    sys.path.insert(0, str(Path(__file__).parent))
    from extract_owner_zip import KEEP, CONVERT
    from PIL import Image
    try:
        import pillow_heif; pillow_heif.register_heif_opener()
    except Exception:
        pass
    a.out.mkdir(parents=True, exist_ok=True)
    ents = entries(z); counts = {"written": 0, "skipped": 0}; start = time.time()
    for idx in chunks[a.chunk]:
        info = ents[idx]; base = info.filename.rsplit("/", 1)[-1]
        ext = base.rsplit(".", 1)[-1].lower() if "." in base else ""
        if (ext not in KEEP and ext not in CONVERT) or info.file_size < 5000:
            counts["skipped"] += 1; continue
        data = z.read(info)
        try:
            im = Image.open(io.BytesIO(data)); im.verify()
        except Exception:
            counts["skipped"] += 1; continue
        name = f"{a.prefix}-{idx + 1:05d}"
        if ext in CONVERT:
            im = Image.open(io.BytesIO(data)).convert("RGB"); buf = io.BytesIO()
            im.save(buf, "JPEG", quality=95); (a.out / f"{name}.jpg").write_bytes(buf.getvalue())
        else:
            (a.out / f"{name}.{KEEP[ext]}").write_bytes(data)
        counts["written"] += 1
    counts.update(chunk=a.chunk, of=len(chunks), fetched_mb=rf.fetched // 1048576, seconds=int(time.time() - start))
    print("CHUNK_RESULT", json.dumps(counts))


if __name__ == "__main__":
    main()
