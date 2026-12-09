#!/usr/bin/env python3
"""ACT-05: original CHR card -> CardData/chm_N face map, derived from the 2002 client.

Evidence chain (read-only; no original code is executed):
  * 4Leaf.dll formats the card-shop face path with
      sprintf(buf, "CardData/chm_%d.gif", item[0x23])           (call site 0x40094A0F)
    where item is the 96-byte record that 0x40006F40 reads from
      DBInfo/CSItemInfo.dat at offset (itemId*96 - 0x5A) = 6 + (itemId-1)*96.
  * CSItemInfo.dat has a 6-byte header (u32 count at +2) and 96-byte records:
      +0 u16 item id, +2 type (3 = chessman card), +5 cp949 name,
      +0x23 face number (chm_N), +0x24 element, +0x5C u16 score.
  * A CHR card is linked to its CSItemInfo record when name, element and score
    all agree. Eight records differ from CHR only by spelling, so for those the
    element and score must still agree exactly and the pair must be the only
    remaining candidate.

Usage:
  derive <extracted-resources-dir>   rebuild docs/evidence/act05/card-face-map.json
                                     and original/card-face-map.js from the client
  --check                            verify the committed map against repo assets
"""
import hashlib, json, struct, sys
from pathlib import Path

ROG = Path(__file__).resolve().parent.parent
EVIDENCE = ROG / "docs/evidence/act05/card-face-map.json"
RUNTIME = ROG / "original/card-face-map.js"
INSTALLER_SHA1 = "86526d89679ae39b85fe9808da97ad871b7888d9"
CODE = {
    "dll": "4Leaf_Files/4Leaf.dll",
    "formatString": {"va": "0x400CEAC8", "text": "CardData/chm_%d.gif"},
    "formatCall": "0x40094A0F",
    "faceField": "item record byte +0x23",
    "recordLoader": {"va": "0x40006F40", "file": "DBInfo/CSItemInfo.dat",
                     "offset": "itemId*96-0x5A", "bytes": 96},
}
# CHR spelling variants: identical element+score, the only unmatched records left.
SPELLING_VARIANTS = {"0058": 40, "0065": 58, "0126": 102, "0132": 108,
                     "0139": 115, "0167": 132, "0168": 133, "0169": 63}


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def find(res, name):
    hits = [p for p in res.rglob("*") if p.is_file() and p.name.lower() == name.lower()]
    if len(hits) != 1:
        raise SystemExit(f"expected exactly one {name}, found {len(hits)}")
    return hits[0]


def pak_member(res, pak, member):
    import importlib.util
    spec = importlib.util.spec_from_file_location("codec", ROG / "tools/decode-original-obs-bulk.py")
    codec = importlib.util.module_from_spec(spec); spec.loader.exec_module(codec)
    data = find(res, pak).read_bytes()
    for name, blob in codec.source_members(data):
        if name.lower() == member.lower():
            return blob
    raise SystemExit(f"{member} not in {pak}")


def records(db):
    count = struct.unpack_from("<I", db, 2)[0]
    assert len(db) == 6 + count * 96, (len(db), count)
    out = {}
    for i in range(count):
        r = db[6 + i * 96:6 + (i + 1) * 96]
        if r[2] != 3:
            continue
        item = struct.unpack_from("<H", r, 0)[0]
        assert item == i + 1, (item, i)
        out[item] = {"item": item, "name": r[5:r.index(b"\0", 5)].decode("cp949"),
                     "face": r[0x23], "element": r[0x24],
                     "score": struct.unpack_from("<H", r, 0x5C)[0]}
    return out


def verify_dll(dll):
    import pefile
    pe = pefile.PE(data=dll); base = pe.OPTIONAL_HEADER.ImageBase
    img = pe.get_memory_mapped_image()
    fmt = 0x400CEAC8 - base
    assert img[fmt:fmt + 20] == b"CardData/chm_%d.gif\0"
    call = 0x40094A0E - base
    # and edx,0xff ; push edx ; push fmt ; push eax ; call [sprintf]
    assert img[call - 6:call] == bytes.fromhex("81e2ff000000")
    assert img[call:call + 7] == bytes.fromhex("5268c8ea0c4050")
    # mov edx,[esp+0xab]: buffer filled at esp+0x88 -> record byte 0x23
    assert img[call - 17:call - 10] == bytes.fromhex("8b9424ab000000")
    # lea ecx,[esp+0x88]; push eax; push ecx; call 0x40006F40  (copies the record to esp+0x88)
    assert img[call - 0x2d:call - 0x22] == bytes.fromhex("8d8c24880000005051e851")
    loader = 0x40006F40 - base
    # lea edx,[eax+eax*2]; shl edx,5; sub edx,0x5a  => itemId*96-0x5A
    assert bytes.fromhex("8d14 40c1e2 0583 ea5a".replace(" ", "")) in img[loader:loader + 0xC0]
    for s in (b"CSItemInfo\0", b"DBInfo/\0", b"%s%s.dat\0"):
        assert s in img
    return True


def derive(res):
    dll = find(res, "4Leaf.dll").read_bytes()
    verify_dll(dll)
    loose = [p for p in res.rglob("CSItemInfo.Dat") if p.is_file()]
    db = loose[0].read_bytes() if loose else pak_member(res, "DBInfo.pak", "CSItemInfo.Dat")
    recs = records(db)
    roster = json.loads((ROG / "original/chessmen.json").read_text())
    by_name = {r["name"]: r for r in recs.values()}
    used, cards = set(), []
    for c in roster:
        r, how = by_name.get(c["name"]), "exact-name+element+score"
        if r is None and c["id"] in SPELLING_VARIANTS:
            r, how = recs[SPELLING_VARIANTS[c["id"]]], "spelling-variant+element+score"
        if r is None or r["element"] != c["element"] or r["score"] != c["score"]:
            cards.append({"chr": c["id"], "name": c["name"], "face": None,
                          "status": "UNVERIFIED-no-matching-CSItemInfo-record"})
            continue
        assert r["item"] not in used, r
        used.add(r["item"])
        cards.append({"chr": c["id"], "name": c["name"], "item": r["item"], "itemName": r["name"],
                      "face": r["face"], "element": r["element"], "score": r["score"],
                      "match": how, "status": "VERIFIED"})
    unused = [r for k, r in sorted(recs.items()) if k not in used]
    out = {
        "id": "ACT-05",
        "installerSHA1": INSTALLER_SHA1,
        "sources": {"4Leaf.dll": sha256(dll), "DBInfo.pak:CSItemInfo.Dat": sha256(db)},
        "code": CODE,
        "csItemInfoCards": len(recs),
        "unusedCsItemInfoCards": unused,
        "cards": cards,
    }
    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    write_runtime(out)
    print("ACT05_DERIVED", sum(c["status"] == "VERIFIED" for c in cards), "verified of", len(cards))


def write_runtime(out):
    faces = {c["chr"]: c["face"] for c in out["cards"] if c["status"] == "VERIFIED"}
    RUNTIME.write_text(
        "/* ACT-05 generated by tools/act05-card-face-map.py from the 2002 client:\n"
        " * 4Leaf.dll formats CardData/chm_%d.gif with byte +0x23 of the card's\n"
        " * DBInfo/CSItemInfo.dat record. CHR id -> chm_N. Do not edit by hand. */\n"
        "window.ORIGINAL_LEAF_CARD_FACES=Object.freeze(" + json.dumps(faces, sort_keys=True) + ");\n")


def check():
    out = json.loads(EVIDENCE.read_text())
    roster = {c["id"]: c for c in json.loads((ROG / "original/chessmen.json").read_text())}
    assert out["installerSHA1"] == INSTALLER_SHA1
    assert len(out["cards"]) == len(roster) == 98
    faces = {}
    for c in out["cards"]:
        r = roster[c["chr"]]
        assert c["name"] == r["name"]
        if c["status"] != "VERIFIED":
            assert c["face"] is None
            continue
        assert (c["element"], c["score"]) == (r["element"], r["score"]), c
        assert c["face"] == c["item"], c
        png = ROG / f"original/CardData/chm_{c['face']}.png"
        assert png.exists(), png
        faces[c["chr"]] = c["face"]
    assert len(set(faces.values())) == len(faces), "one face per CHR card"
    unverified = [c["chr"] for c in out["cards"] if c["status"] != "VERIFIED"]
    text = RUNTIME.read_text()
    assert json.dumps(faces, sort_keys=True) in text, "runtime map out of date"
    print("ACT05_CARD_FACE_MAP_OK", json.dumps({"verified": len(faces), "unverified": unverified}))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--check"]:
        check()
    elif sys.argv[1:2] == ["derive"] and len(sys.argv) == 3:
        derive(Path(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
