import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from cloudflare_assets_snapshot import checked_preview, needs_preview
from cloudflare_incremental_upload import asset_hash, build_manifest, upload_incremental
import test_cloudflare_incremental_upload as base


def webp(size=(200, 300)):
    buf = io.BytesIO()
    Image.new('RGB', size, 'green').save(buf, format='WEBP')
    return buf.getvalue()


PREVIEW = webp()


def with_preview(row, raw=PREVIEW):
    row = dict(row)
    row.update(preview='previews/known-album/0001_p.webp', preview_bytes=len(raw),
               preview_sha256=hashlib.sha256(raw).hexdigest(), preview_asset_hash=asset_hash(raw, 'webp'))
    return row


class LargePreviewTests(unittest.TestCase):
    setUp = base.IncrementalAssetUploadTests.setUp
    tearDown = base.IncrementalAssetUploadTests.tearDown

    def test_needs_preview_matches_old_cap(self):
        self.assertTrue(needs_preview({'bytes': 9_910_454, 'width': 5760, 'height': 8640}))
        self.assertFalse(needs_preview({'bytes': 400_000, 'width': 3000, 'height': 4000}))

    def test_checked_preview_pins_sha_bytes_and_format(self):
        photo = with_preview({})
        self.assertEqual(checked_preview(photo, PREVIEW), 'webp')
        with self.assertRaisesRegex(ValueError, 'PREVIEW_EXACT_INTEGRITY_FAILED'):
            checked_preview(photo, PREVIEW + b'x')
        bad = dict(photo, preview='previews/known-album/0001_p.jpg')
        with self.assertRaisesRegex(ValueError, 'PREVIEW_FORMAT_OR_SIZE_FAILED'):
            checked_preview(bad, PREVIEW)

    def test_manifest_carries_retained_preview_path(self):
        rows = self.catalogs['mimmi']['albums'][0]['images']
        rows[0] = with_preview(rows[0])
        manifest, local = build_manifest(self.catalogs, self.assets)
        self.assertIn('/mimmi/previews/known-album/0001_p.webp', manifest)
        self.assertEqual(manifest['/mimmi/previews/known-album/0001_p.webp']['hash'], rows[0]['preview_asset_hash'])
        self.assertNotIn(rows[0]['preview_asset_hash'], local)

    def test_new_local_preview_is_uploaded(self):
        rows = self.catalogs['mimmi']['albums'][0]['images']
        rows[0] = with_preview(rows[0])
        f = self.assets / 'mimmi' / rows[0]['preview']
        f.parent.mkdir(parents=True)
        f.write_bytes(PREVIEW)
        new = [asset_hash(base.SRC, 'jpg'), rows[0]['preview_asset_hash']]
        cf = base.FakeCF()
        orig = cf.call
        def call(tail, method='GET', body=None, multipart=None):
            if tail.endswith('/assets-upload-session'):
                self.assertEqual(len(body['manifest']), 4)
                return {'result': {'jwt': 'j', 'buckets': [new]}}
            return orig(tail, method, body, multipart)
        cf.call = call
        with patch('cloudflare_incremental_upload._upload_bucket', return_value='fake-completion-jwt') as upload:
            upload_incremental(cf, self.src, self.assets, self.catalogs)
        self.assertEqual(upload.call_args.args[3][rows[0]['preview_asset_hash']][1], PREVIEW)

    def test_requested_retained_preview_is_read_as_preview_variant(self):
        rows = self.catalogs['mimmi']['albums'][0]['images']
        rows[0] = with_preview(rows[0])
        cf = base.FakeCF([rows[0]['preview_asset_hash'], asset_hash(base.SRC, 'jpg')])
        orig = cf.call
        def call(tail, method='GET', body=None, multipart=None):
            if tail.endswith('/assets-upload-session'):
                return {'result': {'jwt': 'j', 'buckets': [cf.requested]}}
            return orig(tail, method, body, multipart)
        cf.call = call
        reads = []
        def reader(model, album, photo, variant='original'):
            reads.append(variant)
            return PREVIEW if variant == 'preview' else base.OLD
        with patch('cloudflare_incremental_upload._upload_bucket', return_value='fake-completion-jwt'):
            upload_incremental(cf, self.src, self.assets, self.catalogs, reader)
        self.assertEqual(reads, ['preview'])


if __name__ == '__main__':
    unittest.main()
