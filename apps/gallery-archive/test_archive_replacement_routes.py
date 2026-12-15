import hashlib
from copy import deepcopy
from archive_replacement_routes import verified_replacement


def record(raw, name):
    return {"url": "stored-albums/sample-work/"+name+".jpg",
            "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
            "width": 100, "height": 150}


def main():
    before, after = b"old fixture", b"new fixture"
    original, candidate = record(before, "old"), record(after, "new")
    candidate.update(quality="verified_same_frame_optical_upgrade",
                     previous_versions=[deepcopy(original)],
                     quality_upgrade_evidence={
                         "method": "paired-decoded-pixel-v1",
                         "confidence": "measured", "same_photo_verified": True,
                         "relation": "higher", "candidate_sha256": candidate["sha256"],
                         "compared_to_sha256": original["sha256"]})
    files = {original["url"]: before, candidate["url"]: after}
    def verify(c):
        return verified_replacement("sample-work", original, [c], files.get)
    assert verify(candidate) == {"original_sha256": original["sha256"],
                                "replacement_sha256": candidate["sha256"]}
    for field, value in [("same_photo_verified", False), ("confidence", "guess"),
                         ("relation", "equal"), ("compared_to_sha256", "0"*64),
                         ("candidate_sha256", "0"*64)]:
        broken = deepcopy(candidate)
        broken["quality_upgrade_evidence"][field] = value
        assert verify(broken) is None, field
    broken = deepcopy(candidate)
    broken["previous_versions"][0]["url"] = "stored-albums/other-work/old.jpg"
    assert verify(broken) is None
    broken["previous_versions"][0]["url"] = "stored-albums/sample-work/../old.jpg"
    assert verify(broken) is None
    broken = deepcopy(candidate)
    broken["previous_versions"][0]["bytes"] += 1
    assert verify(broken) is None
    files[original["url"]] = b"bad fixture"
    assert verify(candidate) is None
    files[original["url"]] = before
    del files[candidate["url"]]
    assert verify(candidate) is None
    assert verified_replacement("sample-work", original, [], files.get) is None
    print("ARCHIVED_REPLACEMENT_EXACT_BYTE_AND_NEGATIVE_CASES_PASS")


if __name__ == "__main__":
    main()
