"""Same-frame copies (srcset sizes, mirror watermarks) never become new photos."""
import io
import random
import unittest

from PIL import Image, ImageDraw

from photo_visual_dedupe import frame_vector, same_frame
from public_work_photo_extractor import largest_srcset


def photo(seed, size=(800, 1200), mark=None):
    rnd = random.Random(seed)
    im = Image.new('RGB', (80, 120))
    px = im.load()
    for x in range(80):
        for y in range(120):
            px[x, y] = (rnd.randrange(256), (x * 3 + seed) % 256, (y * 2) % 256)
    im = im.resize(size, Image.BICUBIC)
    if mark:
        ImageDraw.Draw(im).text((size[0] - 120, size[1] - 30), mark, fill='white')
    buf = io.BytesIO()
    im.save(buf, format='JPEG', quality=88)
    return buf.getvalue()


class SameFrameGuardTests(unittest.TestCase):
    def test_srcset_keeps_only_the_largest_candidate(self):
        self.assertEqual(largest_srcset('a-350.jpg 350w, a-1024.jpg 1024w, a-683.jpg 683w'), ['a-1024.jpg'])
        self.assertEqual(largest_srcset('a.jpg 1x, a@2x.jpg 2x'), ['a@2x.jpg'])
        self.assertEqual(largest_srcset(''), [])

    def test_smaller_and_watermarked_copies_match_the_same_frame(self):
        original = frame_vector(photo(1))
        self.assertIsNotNone(same_frame(original, frame_vector(photo(1, size=(350, 525)))))
        self.assertIsNotNone(same_frame(original, frame_vector(photo(1, mark='MrCong.com'))))

    def test_a_different_frame_or_ratio_never_matches(self):
        original = frame_vector(photo(1))
        self.assertIsNone(same_frame(original, frame_vector(photo(2))))
        self.assertIsNone(same_frame(original, frame_vector(photo(1, size=(800, 800)))))


if __name__ == '__main__':
    unittest.main()
