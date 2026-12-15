import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from deploy_cloudflare_assets import forget_unserved_rows
from cloudflare_incremental_upload import upload_incremental
import test_cloudflare_incremental_upload as base


def catalogs():
    rows = lambda m: [{'number': n, 'asset_hash': 'a' * 32} for n in (1, 2)]
    return {m: {'model': m, 'albums': [{'id': 'alb', 'images': rows(m)}]} for m in ('mimmi', 'yui')}


class ForgetUnservedRowsTests(unittest.TestCase):
    def write(self, rows):
        self.temp = tempfile.TemporaryDirectory()
        path = Path(self.temp.name) / 'rows.json'
        path.write_text(json.dumps({'rows': rows}))
        return path

    def test_listed_first_key_rows_are_dropped_without_touching_input(self):
        old = catalogs()
        path = self.write([{'model': 'mimmi', 'album': 'alb', 'number': 2}])
        filtered, dropped = forget_unserved_rows(old, path)
        self.assertEqual(dropped, 1)
        self.assertEqual([p['number'] for p in filtered['mimmi']['albums'][0]['images']], [1])
        self.assertEqual(len(old['mimmi']['albums'][0]['images']), 2)
        self.assertEqual(len(filtered['yui']['albums'][0]['images']), 2)

    def test_rekeyed_rows_are_kept_so_the_list_applies_once(self):
        old = catalogs()
        old['mimmi']['albums'][0]['images'][1]['asset_hash_generation'] = 1
        path = self.write([{'model': 'mimmi', 'album': 'alb', 'number': 2}])
        self.assertEqual(forget_unserved_rows(old, path)[1], 0)

    def test_missing_file_is_noop(self):
        old = catalogs()
        self.assertIs(forget_unserved_rows(old, Path('/nonexistent/x.json'))[0], old)

    def test_invalid_rows_fail_closed(self):
        with self.assertRaisesRegex(ValueError, 'UNSERVED_ROWS_INVALID'):
            forget_unserved_rows(catalogs(), self.write([{'model': 'x', 'album': 'alb', 'number': 1}]))

    def tearDown(self):
        if hasattr(self, 'temp'):
            self.temp.cleanup()


class RestoreWithoutNewBytesTests(unittest.TestCase):
    setUp = base.IncrementalAssetUploadTests.setUp
    tearDown = base.IncrementalAssetUploadTests.tearDown

    def test_restore_upload_allows_no_new_local_bytes(self):
        catalogs = {m: base.catalog(m) for m in ('mimmi', 'yui')}
        cf = base.FakeCF([])
        orig = cf.call
        def call(tail, method='GET', body=None, multipart=None):
            if tail.endswith('/assets-upload-session'):
                self.assertEqual(len(body['manifest']), 2)
                return {'result': {'jwt': 'fake-completion-jwt', 'buckets': []}}
            return orig(tail, method, body, multipart)
        cf.call = call
        empty = self.root / 'empty'
        empty.mkdir()
        with patch('cloudflare_incremental_upload._upload_bucket') as upload:
            upload_incremental(cf, self.src, empty, catalogs, allow_no_new=True)
        upload.assert_not_called()
        self.assertIn(('workers/scripts/gallery-archive-free', 'PUT'), cf.calls)
        with self.assertRaisesRegex(ValueError, 'INCREMENTAL_NO_NEW_LOCAL_BYTES'):
            upload_incremental(cf, self.src, empty, catalogs)


if __name__ == '__main__':
    unittest.main()
