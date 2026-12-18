import hashlib, json, random, tempfile, unittest
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

import adopt_unindexed_owner_originals as adopt


def photo(seed, size=(600, 900), quality=92):
    rnd = random.Random(seed)
    im = Image.new("RGB", size, (rnd.randint(0, 255), rnd.randint(0, 255), rnd.randint(0, 255)))
    d = ImageDraw.Draw(im)
    for _ in range(40):
        x, y = rnd.randint(0, size[0]), rnd.randint(0, size[1])
        d.ellipse((x, y, x + rnd.randint(20, 200), y + rnd.randint(20, 200)),
                  fill=(rnd.randint(0, 255), rnd.randint(0, 255), rnd.randint(0, 255)))
    b = BytesIO(); im.save(b, "JPEG", quality=quality); return b.getvalue()


def preview_of(raw):
    im = Image.open(BytesIO(raw)).convert("RGB"); im.thumbnail((520, 520))
    b = BytesIO(); im.save(b, "WEBP"); return b.getvalue()


class AdoptTests(unittest.TestCase):
    def setUp(self):
        self.stage = Path(tempfile.mkdtemp())
        self.existing = photo(1)
        sha = hashlib.sha256(self.existing).hexdigest()
        self.catalog = {"schema_version": 1, "model": "mimmi", "albums": [{"id": "work", "title": "Work", "images": [
            {"number": 3, "sha256": sha, "bytes": len(self.existing), "width": 600, "height": 900,
             "key": "originals/work/00003-a.jpg", "preview": "previews/work/00003-a.webp",
             "preview_sha256": "0" * 64, "preview_bytes": 100}]}]}
        self.files = {
            "originals/work/00003-a.jpg": self.existing,                  # indexed
            "originals/work/z-new.jpg": photo(2),                         # new distinct photo
            "originals/work/z-same-sha.jpg": self.existing,               # exact duplicate bytes
            "originals/work/z-reencoded.jpg": photo(1, quality=70),       # same frame, other encoding
            "originals/ghost-album/x.jpg": photo(3),                      # album not in catalog
            "previews/work/whatever.webp": b"x" * 500,                    # not an original
        }
        self.listing = [{"Path": k, "Size": len(v), "IsDir": False} for k, v in self.files.items()]

    def run_prepare(self, **kw):
        return adopt.prepare("mimmi", self.catalog, self.listing, self.stage,
                             lambda path, size: self.files[path],
                             lambda aid: [preview_of(self.existing)] if aid == "work" else [], **kw)

    def test_only_new_distinct_photo_is_staged_after_last_number(self):
        c = self.run_prepare()
        self.assertEqual(c["unindexed_originals"], 4)
        self.assertEqual(c["staged_new_unique_photos"], 1)
        self.assertEqual(c["skipped_exact_sha_already_in_catalog"], 1)
        self.assertEqual(c["skipped_reencoding_of_displayed_photo"], 1)
        self.assertEqual(c["held_album_not_in_catalog"], 1)
        stage = json.loads((self.stage / "metadata/catalog.json").read_text())
        rows = stage["albums"][0]["images"]
        self.assertEqual([r["number"] for r in rows], [4])
        self.assertEqual(rows[0]["sha256"], hashlib.sha256(self.files["originals/work/z-new.jpg"]).hexdigest())
        self.assertTrue((self.stage / rows[0]["key"]).is_file() and (self.stage / rows[0]["preview"]).is_file())

    def test_wrong_model_catalog_rejected(self):
        with self.assertRaises(ValueError):
            adopt.prepare("yui", self.catalog, self.listing, self.stage, lambda p, s: b"", None)

    def test_read_failure_is_held_not_fatal(self):
        def reader(path, size):
            raise adopt.Held("copyto_read_failed")
        c = adopt.prepare("mimmi", self.catalog, self.listing, self.stage, reader, None)
        self.assertEqual(c.get("staged_new_unique_photos", 0), 0)
        self.assertEqual(c["held_copyto_read_failed"], 3)

    def test_limit_defers_rest_to_next_run(self):
        self.files["originals/work/z-new2.jpg"] = photo(9)
        self.listing.append({"Path": "originals/work/z-new2.jpg", "Size": len(self.files["originals/work/z-new2.jpg"])})
        c = self.run_prepare(limit=1)
        self.assertEqual((c["staged_new_unique_photos"], c["deferred_to_next_run"]), (1, 3))

    def test_distinct_photos_never_collapse(self):
        imgs = [photo(s) for s in range(10, 16)]
        grays = [adopt._gray(preview_of(r)) for r in imgs]
        for i, g in enumerate(grays):
            others = [(adopt.dhash(o), o) for j, o in enumerate(grays) if j != i]
            self.assertFalse(adopt.same_frame(g, others))


    def test_renamed_folder_maps_through_alias_and_unknown_folder_is_named(self):
        c = adopt.prepare("mimmi", self.catalog, self.listing, self.stage,
                          lambda path, size: self.files[path], None,
                          aliases={"ghost-album": "work"}, only_uncataloged_folders=True)
        self.assertEqual((c["unindexed_originals"], c["mapped_via_album_alias"], c["staged_new_unique_photos"]), (1, 1, 1))
        rows = json.loads((self.stage / "metadata/catalog.json").read_text())["albums"][0]["images"]
        self.assertTrue(rows[0]["key"].startswith("originals/work/"))
        c2 = adopt.prepare("mimmi", self.catalog, self.listing, Path(tempfile.mkdtemp()),
                           lambda path, size: self.files[path], None, only_uncataloged_folders=True)
        self.assertEqual(c2["held_folders"], {"ghost-album": 1})

    def test_uncatalogued_whole_work_becomes_new_album_from_folder_map(self):
        c = adopt.prepare("mimmi", self.catalog, self.listing, self.stage,
                          lambda path, size: self.files[path], None, only_uncataloged_folders=True,
                          new_albums={"ghost-album": "Ghost Work"})
        self.assertEqual((c["new_albums_created"], c["staged_new_unique_photos"]), (1, 1))
        album = json.loads((self.stage / "metadata/catalog.json").read_text())["albums"][0]
        self.assertEqual((album["id"], album["title"], album["images"][0]["number"]), ("ghost-album", "Ghost Work", 1))

    def test_owner_upload_folder_adopted_in_place_and_resumes_with_ledger(self):
        files = {"originals/upload-cheer/z1-00001.jpg": photo(11), "originals/upload-cheer/z1-00002.jpg": photo(12),
                 "originals/upload-cheer/z1-00003.jpg": self.existing, "originals/upload-cheer/z1-00004.jpg": photo(13)}
        listing = [{"Path": k, "Size": len(v), "IsDir": False} for k, v in files.items()]
        reads = []
        def reader(path, size):
            reads.append(path); return files[path]
        ledger = {}
        c = adopt.prepare("mimmi", self.catalog, listing, self.stage, reader, None, limit=1,
                          only_uncataloged_folders=True, new_albums={"upload-cheer": "Cheer"},
                          in_place_folders=r"upload-[a-z0-9-]+", skip_ledger=ledger)
        rows = json.loads((self.stage / "metadata/catalog.json").read_text())["albums"][0]["images"]
        self.assertEqual(rows[0]["key"], "originals/upload-cheer/z1-00001.jpg")   # no second copy
        self.assertTrue(rows[0]["preview"].startswith("previews/upload-cheer/00001-"))
        self.assertEqual(c["deferred_to_next_run"], 3)
        # next run: album now catalogued, first file indexed; duplicate goes to ledger and is never re-read
        cat2 = json.loads(json.dumps(self.catalog))
        cat2["albums"].append({"id": "upload-cheer", "title": "Cheer", "images": rows})
        reads.clear()
        c2 = adopt.prepare("mimmi", cat2, listing, Path(tempfile.mkdtemp()), reader, None, limit=10,
                           only_uncataloged_folders=True, in_place_folders=r"upload-[a-z0-9-]+", skip_ledger=ledger)
        self.assertEqual(c2["staged_new_unique_photos"], 2)
        self.assertEqual(ledger, {"originals/upload-cheer/z1-00003.jpg": "exact_sha_already_in_catalog"})
        reads.clear()
        cat3 = json.loads(json.dumps(cat2)); cat3["albums"][-1]["images"] += json.loads(
            (sorted(Path(tempfile.gettempdir()).glob("*/metadata/catalog.json"), key=lambda p: p.stat().st_mtime)[-1]).read_text())["albums"][0]["images"]
        adopt.prepare("mimmi", cat3, listing, Path(tempfile.mkdtemp()), reader, None, limit=10,
                      only_uncataloged_folders=True, in_place_folders=r"upload-[a-z0-9-]+", skip_ledger=ledger)
        self.assertEqual(reads, [])   # nothing left to read

if __name__ == "__main__":
    unittest.main(verbosity=2)
