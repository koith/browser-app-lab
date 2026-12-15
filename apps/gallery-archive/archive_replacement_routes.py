"""Strict evidence for a saved original intentionally hidden by a verified upgrade."""
from __future__ import annotations

import hashlib
import re

HEX = re.compile(r"^[0-9a-f]{64}$")


def verified_local_path(work, row):
    """Return only a same-work, explicit local image path."""
    if not isinstance(work, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,100}", work):
        return None
    prefix = f"stored-albums/{work}/"
    url = row.get("url")
    if not isinstance(url, str) or not url.startswith(prefix):
        return None
    if not re.fullmatch(r"[A-Za-z0-9_-]+\.(?:jpg|jpeg|png|webp)", url[len(prefix):], re.I):
        return None
    if not HEX.fullmatch(str(row.get("sha256", ""))):
        return None
    if any(type(row.get(k)) is not int or row[k] <= 0 for k in ("bytes", "width", "height")):
        return None
    return url


def signature(row):
    return tuple(row.get(k) for k in ("sha256", "width", "height", "bytes"))


def verified_replacement(work, original, candidates, read_bytes):
    """Require measured same-frame proof, visible replacement, and both exact files.

    Callers supply candidates from the live browser's actual displayed album.
    Do not count this case as a visible route to the old version.
    """
    for candidate in candidates:
        if candidate.get("quality") != "verified_same_frame_optical_upgrade":
            continue
        old_sha, new_sha = original.get("sha256"), candidate.get("sha256")
        evidence = candidate.get("quality_upgrade_evidence")
        if not isinstance(evidence, dict):
            continue
        if (old_sha == new_sha or evidence.get("same_photo_verified") is not True
                or evidence.get("confidence") != "measured"
                or evidence.get("method") != "paired-decoded-pixel-v1"
                or evidence.get("relation") != "higher"
                or evidence.get("candidate_sha256") != new_sha
                or evidence.get("compared_to_sha256") != old_sha):
            continue
        previous = candidate.get("previous_versions")
        if not isinstance(previous, list):
            continue
        for old in previous:
            if not isinstance(old, dict) or signature(old) != signature(original):
                continue
            paths = (verified_local_path(work, old), verified_local_path(work, candidate))
            if not all(paths):
                continue
            verified = True
            for path, row in zip(paths, (old, candidate)):
                raw = read_bytes(path)
                if (not isinstance(raw, bytes) or len(raw) != row["bytes"]
                        or hashlib.sha256(raw).hexdigest() != row["sha256"]):
                    verified = False
                    break
            if verified:
                return {"original_sha256": old_sha, "replacement_sha256": new_sha}
    return None
