"""Fail-closed Cloudflare delta manifest tests: no old photo read or reupload."""
import base64
import hashlib
import io
from PIL import Image
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cloudflare_assets_snapshot import KIND, Snapshot
import cloudflare_incremental_upload as _ciu
from cloudflare_incremental_upload import (
    asset_hash, build_manifest, deployed_version, multipart, rollback_to, upload_incremental
)

VERSION = '11111111-2222-3333-4444-555555555555'
def jpeg(color):
    buf = io.BytesIO()
    Image.new('RGB', (12, 10), color).save(buf, format='JPEG')
    return buf.getvalue()

SRC = jpeg('blue')
OLD = jpeg('red')


def photo(n, raw, model):
    suffix = 'jpg'
    sha = hashlib.sha256(raw).hexdigest()
    return {'number': n, 'sha256': sha, 'bytes': len(raw),
            'width': 12, 'height': 10,
            'key': f'originals/known-album/{n:04d}_{sha}.{suffix}',
            'asset_hash': asset_hash(raw, suffix)}


def catalog(m, include_new=False):
    rows = [photo(1, OLD, m)]
    if include_new and m == 'yui':
        rows.append(photo(2, SRC, m))
    return {'archive_kind': KIND, 'schema_version': 1,
            'model': m, 'albums': [{'id': 'known-album', 'images': rows}]}


class FakeCF:
    def __init__(self, requested=None):
        self.account = 'a'*32
        self.calls = []
        self.requested = requested
    def call(self, tail, method='GET', body=None, multipart=None):
        self.calls.append((tail, method))
        if tail.endswith('/deployments') and method == 'GET':
            return {'result': {'deployments': [{'versions': [
                {'version_id': VERSION, 'percentage': 100}]}]}}
        if tail.endswith('/assets-upload-session'):
            manifest = body['manifest']
            assert len(manifest) == 3  # old mimmi, old yui, new yui
            hashes = self.requested if self.requested is not None else [asset_hash(SRC, 'jpg')]
            return {'result': {'jwt': 'fake-session-jwt', 'buckets': [hashes]}}
        if tail == 'workers/scripts/gallery-archive-free' and method == 'PUT':
            mime, raw = multipart
            assert 'multipart/form-data' in mime
            assert b'\\r\\n' not in raw
            assert b'\r\n' in raw
            assert b'keep_bindings' in raw
            assert b'ARCHIVE_ASSETS' in raw
            assert b'fake-completion-jwt' in raw
            return {'result': {}}
        if tail.endswith('/deployments') and method == 'POST':
            assert body['versions'][0]['version_id'] == VERSION
            return {'result': {'id': 'ok'}}
        raise AssertionError('unexpected Cloudflare operation ' + tail)


class IncrementalAssetUploadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.assets = self.root / 'assets'
        self.src = self.root / 'source'
        self.src.mkdir()
        self.catalogs = {m: catalog(m, True) for m in ('mimmi', 'yui')}
        new = self.catalogs['yui']['albums'][0]['images'][1]
        f = self.assets / 'yui' / new['key']
        f.parent.mkdir(parents=True)
        f.write_bytes(SRC)
        (self.src / 'wrangler.json').write_text(
            json.dumps({'vars': {'ARCHIVE_RELEASE': 'f'*40}}))
        for name in ('entry.mjs','worker.mjs','private-s3.mjs','bound-assets.mjs',
                     'private-mimmi-catalog.txt','private-yui-catalog.txt'):
            (self.src / name).write_text('export default {};')

    def tearDown(self):
        self.temp.cleanup()

    def test_provider_hash_matches_documented_base64_plus_extension(self):
        expected = hashlib.sha256(base64.b64encode(SRC) + b'jpg').hexdigest()[:32]
        self.assertEqual(asset_hash(SRC, 'jpg'), expected)

    def test_manifest_retains_old_paths_without_local_old_files(self):
        manifest, new_only = build_manifest(self.catalogs, self.assets)
        self.assertEqual(len(manifest), 3)
        self.assertEqual(set(new_only), {asset_hash(SRC,'jpg')})
        self.assertIn('/mimmi/' + photo(1, OLD, 'mimmi')['key'], manifest)
        self.assertFalse((self.assets / 'mimmi').exists())

    def test_only_new_file_is_uploaded_and_all_old_paths_remain(self):
        cf = FakeCF()
        with patch('cloudflare_incremental_upload._upload_bucket', return_value='fake-completion-jwt') as upload:
            previous = upload_incremental(cf, self.src, self.assets, self.catalogs)
        self.assertEqual(previous, VERSION)
        upload.assert_called_once()
        self.assertEqual(upload.call_args.args[2], [asset_hash(SRC,'jpg')])
        self.assertIn(('workers/scripts/gallery-archive-free', 'PUT'), cf.calls)

    def test_remote_requests_old_bytes_fails_before_any_script_deployment(self):
        cf = FakeCF([asset_hash(OLD, 'jpg')])
        with self.assertRaisesRegex(ValueError, 'REFUSE_MISSING_EXISTING'):
            upload_incremental(cf, self.src, self.assets, self.catalogs)
        self.assertNotIn(('workers/scripts/gallery-archive-free', 'PUT'), cf.calls)

    def test_provider_requested_retained_original_is_readback_verified_and_reuploaded(self):
        old_hash, new_hash = asset_hash(OLD, 'jpg'), asset_hash(SRC, 'jpg')
        cf = FakeCF([old_hash, new_hash])
        with patch('cloudflare_incremental_upload._upload_bucket', return_value='fake-completion-jwt') as upload:
            reads = []
            def reader(model, album, p):
                reads.append((model, album, p['sha256']))
                return OLD
            previous = upload_incremental(cf, self.src, self.assets, self.catalogs, reader)
        self.assertEqual(previous, VERSION)
        self.assertEqual(len(reads), 1)
        self.assertEqual(reads[0][:2], ('mimmi', 'known-album'))
        self.assertEqual(upload.call_args.args[3][old_hash][1], OLD)
        self.assertIn(('workers/scripts/gallery-archive-free', 'PUT'), cf.calls)

    def test_corrupted_retained_bytes_prevent_upload_and_deployment(self):
        cf = FakeCF([asset_hash(OLD, 'jpg'), asset_hash(SRC, 'jpg')])
        with patch('cloudflare_incremental_upload._upload_bucket') as upload:
            with self.assertRaisesRegex(ValueError, 'PHOTO_EXACT_INTEGRITY_FAILED'):
                upload_incremental(cf, self.src, self.assets, self.catalogs, lambda *args: SRC)
        upload.assert_not_called()
        self.assertNotIn(('workers/scripts/gallery-archive-free', 'PUT'), cf.calls)

    def test_unknown_provider_hash_cannot_trigger_any_original_read(self):
        cf = FakeCF(['c'*32])
        with patch('cloudflare_incremental_upload._upload_bucket') as upload:
            reader = unittest.mock.Mock()
            with self.assertRaisesRegex(ValueError, 'UNRECOGNIZED_REQUESTED_ASSET_HASH'):
                upload_incremental(cf, self.src, self.assets, self.catalogs, reader)
        reader.assert_not_called()
        upload.assert_not_called()
        self.assertNotIn(('workers/scripts/gallery-archive-free', 'PUT'), cf.calls)

    def test_missing_or_corrupted_existing_hash_fails_closed(self):
        self.catalogs['mimmi']['albums'][0]['images'][0]['asset_hash'] = None
        with self.assertRaisesRegex(ValueError, 'MANIFEST_ENTRY_INVALID'):
            build_manifest(self.catalogs, self.assets)

    def test_asset_upload_mime_has_real_crlf(self):
        content_type, encoded = multipart([('a'*32, 'image/jpeg', base64.b64encode(SRC))])
        self.assertIn('multipart/form-data', content_type)
        self.assertIn(b'\r\n', encoded)
        self.assertNotIn(b'\\r\\n', encoded)

    def test_pin_rollback_to_original_active_version(self):
        cf = FakeCF()
        rollback_to(cf, VERSION)
        self.assertEqual(cf.calls, [('workers/scripts/gallery-archive-free/deployments', 'POST')])




class StaleNewHashTests(unittest.TestCase):
    setUp = IncrementalAssetUploadTests.setUp
    tearDown = IncrementalAssetUploadTests.tearDown
    """Provider claims a NEW file is stored but would 404: re-key and upload it."""
    def test_unrequested_new_file_gets_fresh_key_and_is_uploaded(self):
        first = asset_hash(SRC, 'jpg')
        fresh = asset_hash(SRC, 'jpg', 1)
        self.assertNotEqual(first, fresh)
        sessions = []
        cf = FakeCF()
        def call(tail, method='GET', body=None, multipart=None, orig=cf.call):
            if tail.endswith('/assets-upload-session'):
                hashes = {v['hash'] for v in body['manifest'].values()}
                sessions.append(hashes)
                return {'result': {'jwt': 'j', 'buckets': [[fresh]] if fresh in hashes else []}}
            return orig(tail, method, body, multipart)
        cf.call = call
        with patch('cloudflare_incremental_upload._upload_bucket', return_value='fake-completion-jwt') as upload:
            upload_incremental(cf, self.src, self.assets, self.catalogs)
        self.assertEqual(len(sessions), 2)
        self.assertIn(first, sessions[0]); self.assertIn(fresh, sessions[1])
        self.assertEqual(upload.call_args.args[2], [fresh])
        self.assertEqual(upload.call_args.args[3][fresh][1], SRC)
        row = self.catalogs['yui']['albums'][0]['images'][1]
        self.assertEqual((row['asset_hash'], row['asset_hash_generation']), (fresh, 1))
        saved = json.loads((self.src / 'private-yui-catalog.txt').read_text())
        self.assertEqual(saved['albums'][0]['images'][1]['asset_hash'], fresh)
        old = self.catalogs['mimmi']['albums'][0]['images'][0]
        self.assertNotIn('asset_hash_generation', old)

    def test_already_stored_fresh_key_is_bumped_again(self):
        gen1, gen2 = asset_hash(SRC, 'jpg', 1), asset_hash(SRC, 'jpg', 2)
        cf = FakeCF()
        orig = cf.call
        def call(tail, method='GET', body=None, multipart=None):
            if tail.endswith('/assets-upload-session'):
                hashes = {v['hash'] for v in body['manifest'].values()}
                return {'result': {'jwt': 'j', 'buckets': [[gen2]] if gen2 in hashes else []}}
            return orig(tail, method, body, multipart)
        cf.call = call
        with patch('cloudflare_incremental_upload._upload_bucket', return_value='fake-completion-jwt') as upload:
            upload_incremental(cf, self.src, self.assets, self.catalogs)
        self.assertEqual(upload.call_args.args[2], [gen2])
        self.assertEqual(self.catalogs['yui']['albums'][0]['images'][1]['asset_hash_generation'], 2)

    def test_still_unrequested_after_rekey_fails_before_deploy(self):
        cf = FakeCF([])
        with self.assertRaisesRegex(ValueError, 'NEW_ASSET_NOT_REQUESTED_AFTER_REGENERATION'):
            upload_incremental(cf, self.src, self.assets, self.catalogs)
        self.assertNotIn(('workers/scripts/gallery-archive-free', 'PUT'), cf.calls)

    def test_retained_reupload_verifies_generation_key(self):
        row = self.catalogs['mimmi']['albums'][0]['images'][0]
        row['asset_hash_generation'] = 2
        row['asset_hash'] = asset_hash(OLD, 'jpg', 2)
        cf = FakeCF([row['asset_hash'], asset_hash(SRC, 'jpg')])
        with patch('cloudflare_incremental_upload._upload_bucket', return_value='fake-completion-jwt') as upload:
            upload_incremental(cf, self.src, self.assets, self.catalogs, lambda m, a, p: OLD)
        self.assertEqual(upload.call_args.args[3][row['asset_hash']][1], OLD)

class MultiBucketUploadStatusTests(unittest.TestCase):
    """Cloudflare answers non-final buckets with a 2xx other than 200/201."""
    def response(self, status, body):
        class R:
            def __init__(self):self.status=status
            def read(self, n):return json.dumps(body).encode()
            def __enter__(self):return self
            def __exit__(self, *a):return False
        class O:
            def open(self, request, timeout=0):return R()
        return O()

    def files(self):
        raw=b'x'*200;h='a'*32
        return h,{h:('.jpg',raw)}

    def test_non_final_bucket_202_is_accepted_without_completion_jwt(self):
        h,files=self.files()
        with patch.object(_ciu,'build_opener',return_value=self.response(202,{'success':True,'result':{}})):
            self.assertIsNone(_ciu._upload_bucket('acc','upload-jwt',[h],files))

    def test_final_bucket_returns_completion_jwt(self):
        h,files=self.files()
        with patch.object(_ciu,'build_opener',return_value=self.response(201,{'success':True,'result':{'jwt':'done'}})):
            self.assertEqual(_ciu._upload_bucket('acc','upload-jwt',[h],files),'done')

    def test_2xx_without_success_is_still_rejected(self):
        h,files=self.files()
        with patch.object(_ciu,'build_opener',return_value=self.response(202,{'success':False})):
            with self.assertRaisesRegex(ValueError,'ASSET_UPLOAD_NOT_CONFIRMED'):
                _ciu._upload_bucket('acc','upload-jwt',[h],files)

if __name__ == '__main__':
    unittest.main()
