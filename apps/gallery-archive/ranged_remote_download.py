#!/usr/bin/env python3
"""Download one large remote file with parallel byte ranges (rclone cat --offset/--count).

Free TeraBox accounts throttle each connection; parallel ranges multiply throughput.
Each part is retried independently; the result size must equal the expected size.
Prints progress counts only.
"""
import argparse, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def fetch(remote, offset, count, part: Path, tries=6):
    for attempt in range(tries):
        with open(part, "wb") as f:
            r = subprocess.run(["rclone", "cat", remote, "--offset", str(offset), "--count", str(count),
                                "--timeout", "600s", "--low-level-retries", "20"], stdout=f, stderr=subprocess.DEVNULL)
        if r.returncode == 0 and part.stat().st_size == count:
            return True
        time.sleep(10 * (attempt + 1))
    return False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("remote"); p.add_argument("out", type=Path)
    p.add_argument("--size", type=int, required=True)
    p.add_argument("--part-mb", type=int, default=64)
    p.add_argument("--workers", type=int, default=12)
    a = p.parse_args()
    step = a.part_mb * 1024 * 1024
    parts = [(i, o, min(step, a.size - o)) for i, o in enumerate(range(0, a.size, step))]
    tmp = a.out.parent / (a.out.name + ".parts"); tmp.mkdir(parents=True, exist_ok=True)
    start = time.time(); done = 0
    with ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(fetch, a.remote, o, c, tmp / f"{i:05d}"): i for i, o, c in parts}
        for fu in futs:
            if not fu.result():
                print("RANGED_FAILED part", futs[fu]); sys.exit(1)
            done += 1
            if done % 8 == 0 or done == len(parts):
                print(f"RANGED_PROGRESS {done}/{len(parts)} parts {int(time.time()-start)}s", flush=True)
    with open(a.out, "wb") as out:
        for i, _, _ in parts:
            out.write((tmp / f"{i:05d}").read_bytes()); (tmp / f"{i:05d}").unlink()
    if a.out.stat().st_size != a.size:
        print("RANGED_SIZE_MISMATCH"); sys.exit(1)
    print(f"RANGED_DONE bytes={a.size} seconds={int(time.time()-start)}")


if __name__ == "__main__":
    main()
