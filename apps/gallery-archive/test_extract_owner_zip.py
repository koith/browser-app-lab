import io, sys, tempfile, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from PIL import Image
from extract_owner_zip import extract


def img(fmt, size=(400, 600)):
    b = io.BytesIO(); Image.new("RGB", size, (120, 30, 60)).save(b, fmt, quality=95) if fmt == "JPEG" else Image.new("RGB", size, (1, 2, 3)).save(b, fmt)
    return b.getvalue() + (b"\0" * 6000 if fmt == "PNG" else b"")


def test_extract():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); zp = d / "a.zip"
        with zipfile.ZipFile(zp, "w") as z:
            z.writestr("set/사진1.JPG", img("JPEG") + b"\0" * 6000)
            z.writestr("set/b.png", img("PNG"))
            z.writestr("__MACOSX/set/._b.png", b"x" * 6000)
            z.writestr("set/notes.txt", b"hello" * 2000)
            z.writestr("set/tiny.jpg", b"x" * 10)
        r = extract(zp, d / "out", "c1")
        files = sorted(p.name for p in (d / "out").iterdir())
        assert files == ["c1-0001.png", "c1-0002.jpg"], files
        assert r["images_written"] == 2 and r["skipped_metadata"] == 1 and r["skipped_tiny"] == 1


if __name__ == "__main__":
    test_extract(); print("OK")
