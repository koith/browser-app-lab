"""Build an exact-byte personal replica; never create photo bundles or publish to Git."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import base64
import io
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from PIL import Image

MODELS = ('mimmi', 'yui')
KIND = 'gallery-archive-free:replica-catalog'
MAX_FILES = 19_500
MAX_BYTES = 4_000_000_000
ID = re.compile(r'[a-z0-9][a-z0-9-]{1,99}')


def signature(p):
    return tuple(p.get(k) for k in ('sha256', 'bytes', 'width', 'height'))


# Cloudflare Workers Free static assets allow 25 MiB per file. Keep a margin.
MAX_MEDIA_BYTES = 24 * 1024 * 1024
MAX_MEDIA_PIXELS = 60_000_000


LARGE_BYTES = 8_000_000
LARGE_PIXELS = 40_000_000
PREVIEW_KEY = re.compile(r'previews/([a-z0-9-]+)/[A-Za-z0-9._ -]+\.(jpg|jpeg|png|webp)')


def needs_preview(photo):
    """Originals this large get their owner preview replicated for thumbnails."""
    return (photo.get('bytes', 0) > LARGE_BYTES
            or photo.get('width', 0) * photo.get('height', 0) > LARGE_PIXELS)


def checked_preview(photo, raw):
    key = photo.get('preview')
    match = PREVIEW_KEY.fullmatch(key or '')
    if (not match or not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_MEDIA_BYTES
            or len(raw) != photo.get('preview_bytes')
            or hashlib.sha256(raw).hexdigest() != photo.get('preview_sha256')):
        raise ValueError('PREVIEW_EXACT_INTEGRITY_FAILED')
    with Image.open(io.BytesIO(raw)) as image:
        wanted = {'jpg': 'JPEG', 'jpeg': 'JPEG', 'png': 'PNG', 'webp': 'WEBP'}[match.group(2)]
        if image.format != wanted or min(image.size) < 160 or image.width * image.height > MAX_MEDIA_PIXELS:
            raise ValueError('PREVIEW_FORMAT_OR_SIZE_FAILED')
        image.load()
    return match.group(2)


def fits_replica(photo):
    """Per-file limits checked() enforces; larger originals stay in owner storage."""
    return (photo.get('bytes', 0) <= MAX_MEDIA_BYTES
            and photo.get('width', 0) * photo.get('height', 0) <= MAX_MEDIA_PIXELS)


def checked(photo, raw):
    if (not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_MEDIA_BYTES
            or len(raw) != photo.get('bytes')
            or hashlib.sha256(raw).hexdigest() != photo.get('sha256')):
        raise ValueError('PHOTO_EXACT_INTEGRITY_FAILED')
    with Image.open(io.BytesIO(raw)) as image:
        if image.size != (photo.get('width'), photo.get('height')) or image.width * image.height > MAX_MEDIA_PIXELS:
            raise ValueError('PHOTO_DIMENSIONS_FAILED')
        extension = {'JPEG': 'jpg', 'PNG': 'png', 'WEBP': 'webp'}.get(image.format)
        if extension is None:
            raise ValueError('PHOTO_FORMAT_NOT_SUPPORTED')
        image.verify()
    with Image.open(io.BytesIO(raw)) as image:
        image.load()
    return extension


class Snapshot:
    def __init__(self, root, directory):
        self.root, self.directory = Path(root), Path(directory)
        self.catalogs = {m: {'schema_version': 1, 'model': m, 'archive_kind': KIND, 'albums': []} for m in MODELS}
        self.rows = {m: {} for m in MODELS}
        self.expected = {}
        for m in MODELS:
            index = json.loads((self.root / f'apps/{m}-gallery/owner-index.json').read_text())
            if index.get('model') != m:
                raise ValueError('OWNER_INDEX_MODEL_FAILED')
            self.expected[m] = {(a['id'], p['number']): p for a in index['albums'] for p in a['images']}
        self.directory.mkdir(parents=True, exist_ok=True)

    def add(self, model, album, photo, raw, source):
        aid, number = album['id'], photo['number']
        if not ID.fullmatch(aid) or type(number) is not int or not 0 < number < 10000:
            raise ValueError('INVALID_OWNER_PHOTO')
        expected = self.expected[model].get((aid, number))
        if not expected or signature(expected) != signature(photo):
            raise ValueError('OWNER_INDEX_PHOTO_MISMATCH')
        extension = checked(photo, raw)
        old = self.rows[model].get((aid, number))
        if old and signature(old) != signature(photo):
            raise ValueError('EXISTING_ORIGINAL_REPLACEMENT_REFUSED')
        if old:
            return False
        key = f'originals/{aid}/{number:04d}_{photo["sha256"]}.{extension}'
        target = self.directory / model / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        self.rows[model][aid, number] = {k: photo[k] for k in ('number', 'sha256', 'bytes', 'width', 'height')}
        # Cloudflare's direct-upload hash is SHA256(base64(file) + extension)[:32].
        # Persist it only in the account-private Worker catalog so unchanged
        # static assets can be included in later manifests without downloading.
        asset_hash = hashlib.sha256(base64.b64encode(raw) + extension.encode('ascii')).hexdigest()[:32]
        self.rows[model][aid, number].update(key=key, replica_source=source,
                                             asset_hash=asset_hash)
        self.check_budget()
        return True

    def retain_remote_metadata(self, catalogs):
        """Reference exact already-deployed originals without network/media reads.

        Requires a catalog previously built with verified asset hashes.
        Never treats metadata alone as proof that an unknown file exists.
        """
        if set(catalogs) != set(MODELS):
            raise ValueError('INCREMENTAL_CATALOG_MODEL_SET')
        for model in MODELS:
            doc = catalogs[model]
            if doc.get('archive_kind') != KIND or doc.get('model') != model or doc.get('schema_version') != 1:
                raise ValueError('INCREMENTAL_CATALOG_INVALID')
            for album in doc['albums']:
                aid = album['id']
                if not ID.fullmatch(aid):
                    raise ValueError('INCREMENTAL_ALBUM_INVALID')
                for photo in album['images']:
                    key = (aid, photo['number'])
                    expected = self.expected[model].get(key)
                    path = photo.get('key', '')
                    asset_hash = photo.get('asset_hash')
                    if (expected is None or signature(expected) != signature(photo)
                            or not isinstance(asset_hash, str)
                            or not re.fullmatch('[a-f0-9]{32}', asset_hash)
                            or not isinstance(path, str)
                            or not re.fullmatch(r'originals/[a-z0-9-]+/[A-Za-z0-9._ -]+\.(jpg|jpeg|png|webp)', path)
                            or not path.startswith('originals/' + aid + '/')
                            or key in self.rows[model]):
                        raise ValueError('INCREMENTAL_RETAINED_ORIGINAL_INVALID')
                    self.rows[model][key] = dict(photo)
        self.check_budget()

    def check_budget(self):
        rows = [p for model in MODELS for p in self.rows[model].values()]
        previews = [p for p in rows if p.get('preview_asset_hash')]
        if (len(rows) + len(previews) + 4 > MAX_FILES or
                sum(p['bytes'] for p in rows) + sum(p['preview_bytes'] for p in previews) > MAX_BYTES):
            raise ValueError('FREE_ASSET_PROJECT_BUDGET_EXCEEDED')

    def public_originals(self):
        counts = {}
        for model in MODELS:
            base = self.root / f'apps/{model}-gallery'
            stored = json.loads((base / 'stored-albums.json').read_text())
            by_sha = {}
            for a in stored['albums']:
                for p in a['images']:
                    if not re.fullmatch(r'stored-albums/[a-z0-9-]+/[A-Za-z0-9._-]+\.(?:jpg|jpeg|png|webp)', p['url']):
                        raise ValueError('PUBLIC_ORIGINAL_PATH_FAILED')
                    by_sha[signature(p)] = p['url']
            count = 0
            for (aid, number), p in self.expected[model].items():
                # Already verified remote originals are retained by metadata
                # and must never be fetched or rewritten during a delta build.
                if (aid, number) in self.rows[model]:
                    continue
                path = by_sha.get(signature(p))
                if path:
                    count += self.add(model, {'id': aid}, p, (base / path).read_bytes(), 'existing-exact-public-copy')
            counts[model] = count
        return counts

    def existing_owner(self, model, maximum=32):
        # Read only the explicitly authenticated owner's original files.
        # Four bounded parallel independent reads keep the exhaustive Free
        # restoration within a single Actions job without parallel mutations
        # to the SHA-checked snapshot or any upstream account settings.
        from restore_known_owner_cache import COOKIE, REMOTE, verified_owner_catalog, cookie_header
        from qa_existing_owner_exact_file import read_existing
        env = os.environ.copy()
        cookie = env.get(COOKIE[model], '')
        if not cookie:
            return {'added': 0, 'state': 'OWNER_SESSION_MISSING'}
        env.update(RCLONE_CONFIG_ARCHIVE_TYPE='terabox', RCLONE_CONFIG_ARCHIVE_COOKIE=cookie_header(cookie))
        env.pop('RCLONE_CONFIG_ARCHIVE_DOMAIN', None)
        try:
            _, catalog = verified_owner_catalog(model, env, attempts=1)
        except Exception:
            return {'added': 0, 'state': 'EXISTING_OWNER_CATALOG_UNAVAILABLE'}
        source = {(a['id'], p['number']): (a, p) for a in catalog['albums'] for p in a['images']}
        if set(source) != set(self.expected[model]) or any(
                signature(pair[1]) != signature(self.expected[model][key])
                for key, pair in source.items()):
            return {'added': 0, 'state': 'EXISTING_OWNER_CATALOG_DIFFERS_FROM_SHA_INDEX'}
        priorities = {'mimmi': ['mimmi-indie-sana-sopmod2-2019', 'djawa-pop-kitty-party'],
                      'yui': ['yuis-present33', 'teddy-bear97', 'athletic-club104']}[model]
        pending = [(a, p) for key, (a, p) in source.items() if key not in self.rows[model]]
        # Same per-file limits as checked(): never download a photo the
        # replica cannot hold (e.g. 5760x8640 Pop Kitty originals, 9-17 MB).
        # They stay served by owner storage; they must not block the rest.
        oversize = [pair for pair in pending if not fits_replica(pair[1])]
        pending = [pair for pair in pending if pair not in oversize]
        pending.sort(key=lambda pair: (
            priorities.index(pair[0]['id']) if pair[0]['id'] in priorities else len(priorities),
            pair[0]['id'], pair[1]['number']))

        def read_one(pair):
            album, photo = pair
            key = photo.get('key')
            prefix = 'originals/' + album['id'] + '/'
            if (not isinstance(key, str) or not key.startswith(prefix)
                    or not re.fullmatch(r'[A-Za-z0-9/_ .-]+', key)
                    or any(s in ('', '.', '..') for s in key.split('/'))):
                return album, photo, None, 'invalid_owner_key'
            try:
                with tempfile.TemporaryDirectory(prefix='exact-owner-read-') as temporary:
                    target = Path(temporary) / 'photo'
                    ok, reason = read_existing(REMOTE[model], key, target, env)
                    if not ok:
                        # Never copy provider messages or private source paths
                        # into the public workflow log.
                        sanitized = str(reason)
                        if not re.fullmatch(r'[a-z_]{1,55}', sanitized):
                            sanitized = 'remote_read_failed'
                        return album, photo, None, sanitized
                    return album, photo, target.read_bytes(), None
            except (OSError, ValueError, RuntimeError):
                return album, photo, None, 'owner_read_exception'

        added, failures = 0, Counter()
        blocked = False
        with ThreadPoolExecutor(max_workers=4) as pool:
            # A bounded batch limits concurrently downloaded photos to eight.
            # Snapshot.add() is always serialized and independently verifies
            # the raw bytes, SHA-256, image dimensions and free-budget cap.
            for offset in range(0, len(pending), 8):
                if maximum and added >= maximum:
                    break
                for album, photo, raw, reason in pool.map(read_one, pending[offset:offset + 8]):
                    if maximum and added >= maximum:
                        break
                    if reason is not None:
                        failures[reason] += 1
                        if reason in ('provider_access_denied', 'provider_access_rejected',
                                      'remote_read_rejected') or sum(failures.values()) >= 5:
                            blocked = True
                            break
                        continue
                    try:
                        added += self.add(model, album, photo, raw, 'existing-authenticated-owner-original')
                    except (ValueError, OSError) as error:
                        failures['exact_image_verification_failed'] += 1
                        code = str(error) if re.fullmatch(r'[A-Z_]{3,60}', str(error)) else type(error).__name__
                        print('BOUND_ASSET_OWNER_READ_REJECTED', model, album['id'], photo['number'],
                              code, flush=True)
                        if sum(failures.values()) >= 5:
                            blocked = True
                            break
                        continue
                    if added == 1 or added % 20 == 0:
                        print('BOUND_ASSET_OWNER_READ_PROGRESS', model, added, flush=True)
                if blocked:
                    break
        print('BOUND_ASSET_OWNER_READ_TOTAL', model, 'added', added,
              'remaining', len(pending) - added, 'failure_count',
              sum(failures.values()), 'oversize_skipped', len(oversize), flush=True)
        return {'added': added, 'failures': dict(failures),
                'remaining_metadata_rows': len(pending) - added,
                'oversize_kept_in_owner_storage': len(oversize),
                'state': ('EXISTING_OWNER_READ_STOPPED_AFTER_FAILURES' if blocked else
                          'EXISTING_OWNER_READ_FINISHED_NOT_FULL_GALLERY_PROOF')}

    def large_previews(self, model):
        """Add the owner's SHA-pinned preview for every large original lacking one."""
        wanted = {key: row for key, row in self.rows[model].items()
                  if needs_preview(row) and not row.get('preview')}
        if not wanted:
            return {'added': 0, 'state': 'NONE_NEEDED'}
        from restore_known_owner_cache import COOKIE, REMOTE, verified_owner_catalog, cookie_header
        from qa_existing_owner_exact_file import read_existing
        env = os.environ.copy()
        cookie = env.get(COOKIE[model], '')
        if not cookie:
            return {'added': 0, 'state': 'OWNER_SESSION_MISSING', 'needed': len(wanted)}
        env.update(RCLONE_CONFIG_ARCHIVE_TYPE='terabox', RCLONE_CONFIG_ARCHIVE_COOKIE=cookie_header(cookie))
        env.pop('RCLONE_CONFIG_ARCHIVE_DOMAIN', None)
        try:
            _, catalog = verified_owner_catalog(model, env, attempts=1)
        except Exception:
            return {'added': 0, 'state': 'EXISTING_OWNER_CATALOG_UNAVAILABLE', 'needed': len(wanted)}
        source = {(a['id'], p['number']): p for a in catalog['albums'] for p in a['images']}
        added, failures = 0, Counter()
        for (aid, number), row in sorted(wanted.items()):
            owner = source.get((aid, number)) or {}
            expected = self.expected[model].get((aid, number)) or {}
            candidate = {'preview': owner.get('preview'), 'preview_sha256': owner.get('preview_sha256'),
                         'preview_bytes': owner.get('preview_bytes')}
            match = PREVIEW_KEY.fullmatch(candidate['preview'] or '')
            if (signature(owner) != signature(row) or not match or match.group(1) != aid
                    or candidate['preview_sha256'] != expected.get('preview_sha256')):
                failures['preview_metadata_mismatch'] += 1
                continue
            with tempfile.TemporaryDirectory(prefix='exact-owner-preview-') as temporary:
                target = Path(temporary) / 'preview'
                ok, reason = read_existing(REMOTE[model], candidate['preview'], target, env)
                if not ok:
                    failures[reason if re.fullmatch(r'[a-z_]{1,55}', str(reason)) else 'remote_read_failed'] += 1
                    continue
                raw = target.read_bytes()
            try:
                extension = checked_preview(candidate, raw)
            except (ValueError, OSError) as error:
                failures[str(error) if re.fullmatch(r'[A-Z_]{3,60}', str(error)) else 'preview_decode_failed'] += 1
                continue
            path = self.directory / model / candidate['preview']
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            row.update(candidate, preview_asset_hash=hashlib.sha256(
                base64.b64encode(raw) + extension.encode('ascii')).hexdigest()[:32])
            row.pop('preview_asset_hash_generation', None)
            added += 1
        self.check_budget()
        print('BOUND_ASSET_LARGE_PREVIEWS', model, 'added', added, 'needed', len(wanted),
              'failures', dict(failures), flush=True)
        return {'added': added, 'needed': len(wanted), 'failures': dict(failures)}

    def finish(self):
        self.check_budget()
        for model in MODELS:
            albums = {}
            for (aid, _), photo in sorted(self.rows[model].items()):
                albums.setdefault(aid, []).append(photo)
            self.catalogs[model]['albums'] = [{'id': aid, 'images': images} for aid, images in albums.items()]
        return self.catalogs
