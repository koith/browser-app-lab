#!/usr/bin/env python3
"""Read-only whole-gallery audit: every stored photo is displayed and served.

page    : open the deployed gallery, check every owner-archive row and every
          Pages-stored photo is in the displayed data (exclusions counted
          separately), and count duplicates.
replica : sign and download every owner original (and the preview of every
          large original) from the Cloudflare Worker; compare length + SHA-256.

Prints one ::notice line per model/mode and writes a JSON report.
"""
import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPRedirectHandler

ROOT = Path(__file__).resolve().parents[2]
SITE = 'https://koith.github.io/browser-app-lab/apps'
WORKER = 'https://gallery-archive-free.gallery-9f7d03138f3f.workers.dev'
ORIGIN = 'https://koith.github.io'
UA = 'gallery-archive-replica-qa/1.0'


def load(model, name):
    return json.loads((ROOT / f'apps/{model}-gallery/{name}').read_text())


def exclusions(model):
    ex = load(model, 'identity-exclusions.json')
    ids = set(ex.get('excluded_album_ids', [])) | set(ex.get('excluded_source_ids', []))
    urls = set(ex.get('excluded_source_urls', []))
    shas = set(ex.get('excluded_image_sha256', []))

    def excluded(album, photo):
        sources = [album.get('source'), *(album.get('source_pages') or [])]
        return album.get('id') in ids or any(u in urls for u in sources) or photo.get('sha256') in shas
    return excluded


def superseded(model):
    """SHAs the gallery hides on purpose: replaced by a verified same-frame upgrade."""
    out = set()
    for album in load(model, 'stored-albums.json')['albums']:
        for p in album.get('images', []):
            if p.get('quality') == 'verified_same_frame_optical_upgrade':
                out |= {o.get('sha256') for o in p.get('previous_versions') or [] if o.get('sha256') != p.get('sha256')}
    return out


def large(photo):
    return photo.get('bytes', 0) > 8_000_000 or photo.get('width', 0) * photo.get('height', 0) > 40_000_000


# ---------------------------------------------------------------- page mode
PAGE_SCAN = '''()=>{const out={keys:[],shas:[],displayed:0,dup_in_album:0,albums:stored.length,owner_rows:0};
  for(const a of stored){const imgs=validImages(a);out.displayed+=imgs.length;
    const s=imgs.map(p=>p.sha256);out.dup_in_album+=s.length-new Set(s).size;
    for(const p of imgs){out.shas.push(p.sha256);
      if(p.ownerAlbum)out.keys.push(p.ownerAlbum+'|'+(p.storageNumber??p.number)+'|'+p.sha256);}}
  out.owner_rows=ownerStored.reduce((n,a)=>n+validImages(a).length,0);return out}'''


async def page_audit(model):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:200]))
        await page.goto(f'{SITE}/{model}-gallery/', wait_until='domcontentloaded', timeout=90000)
        await page.wait_for_function('typeof stored!=="undefined"&&stored.length>0&&ownerStored.length>0',
                                     timeout=120000)
        # The owner catalog and aliases merge after first paint: wait until stable.
        last, scan = None, None
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            scan = await page.evaluate(PAGE_SCAN)
            if last and scan['displayed'] == last['displayed'] and scan['owner_rows'] == last['owner_rows']:
                break
            last = scan
            await asyncio.sleep(5)
        version = await page.locator('#app-version').inner_text()
        await browser.close()
    excluded = exclusions(model)
    upgraded = superseded(model)
    keys, shas = set(scan['keys']), set(scan['shas'])
    owner = load(model, 'owner-index.json')
    pages = load(model, 'stored-albums.json')
    result = {'model': model, 'mode': 'page', 'gallery_version': version, 'page_errors': errors,
              'albums_displayed': scan['albums'], 'photos_displayed': scan['displayed'],
              'distinct_sha_displayed': len(shas), 'duplicates_within_an_album': scan['dup_in_album']}
    for label, albums, check in (
            ('owner_archive', owner['albums'],
             lambda a, p: f"{a['id']}|{p['number']}|{p['sha256']}" in keys or p['sha256'] in shas),
            ('pages_stored', pages['albums'], lambda a, p: p.get('sha256') in shas)):
        total = shown = skipped = replaced = 0
        missing = []
        for a in albums:
            for p in a.get('images', []):
                total += 1
                if check(a, p):
                    shown += 1
                elif excluded(a, p):
                    skipped += 1
                elif p.get('sha256') in upgraded:
                    replaced += 1
                else:
                    missing.append({'album': a['id'], 'number': p.get('number'), 'sha256': (p.get('sha256') or '')[:16]})
        result[label] = {'total': total, 'displayed': shown, 'excluded_by_rule': skipped,
                         'replaced_by_verified_upgrade': replaced,
                         'missing': len(missing), 'missing_first_40': missing[:40]}
    return result


# ------------------------------------------------------------- replica mode
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(model, album, photo, variant):
    sha = photo['sha256'] if variant == 'original' else photo['preview_sha256']
    size = photo['bytes'] if variant == 'original' else None
    opener = build_opener(NoRedirect())
    last = None
    for attempt in range(4):
        try:
            body = json.dumps({'model': model, 'album': album, 'number': photo['number'],
                               'variant': variant, 'sha256': sha}).encode()
            with opener.open(Request(WORKER + '/api/v1/sign', data=body, method='POST', headers={
                    'Origin': ORIGIN, 'Content-Type': 'application/json', 'User-Agent': UA}), timeout=40) as r:
                signed = json.loads(r.read(4097))
            with opener.open(Request(signed['url'], headers={'Origin': ORIGIN, 'User-Agent': UA}),
                             timeout=120) as r:
                raw = r.read(25_165_825)
            if size is not None and len(raw) != size:
                return 'length_mismatch'
            if hashlib.sha256(raw).hexdigest() != sha:
                return 'sha_mismatch'
            return None
        except HTTPError as error:
            last = f'http_{error.code}'
            if error.code not in (429, 500, 502, 503, 504):
                return last
        except (URLError, TimeoutError, OSError, ValueError, KeyError) as error:
            last = 'transport_' + type(error).__name__
        time.sleep(2 ** (attempt + 1))
    return last


def replica_audit(model):
    owner = load(model, 'owner-index.json')
    tasks = [(a['id'], p, 'original') for a in owner['albums'] for p in a['images']]
    tasks += [(a['id'], p, 'preview') for a in owner['albums'] for p in a['images']
              if large(p) and p.get('preview_sha256')]
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(lambda t: (t, fetch(model, *t)), tasks))
    failures = [{'album': a, 'number': p['number'], 'variant': v, 'error': e}
                for (a, p, v), e in outcomes if e]
    counts = {}
    for f in failures:
        counts[f['error']] = counts.get(f['error'], 0) + 1
    return {'model': model, 'mode': 'replica',
            'originals_checked': sum(v == 'original' for _, _, v in tasks),
            'previews_checked': sum(v == 'preview' for _, _, v in tasks),
            'exact_ok': len(tasks) - len(failures), 'failed': len(failures),
            'failure_counts': counts, 'failures_first_40': failures[:40],
            'seconds': round(time.monotonic() - started)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', choices=('mimmi', 'yui'), required=True)
    parser.add_argument('--mode', choices=('page', 'replica'), required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = asyncio.run(page_audit(args.model)) if args.mode == 'page' else replica_audit(args.model)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=1))
    if args.mode == 'page':
        o, s = result['owner_archive'], result['pages_stored']
        line = (f"displayed {result['photos_displayed']} (distinct {result['distinct_sha_displayed']}, "
                f"in-album duplicates {result['duplicates_within_an_album']}); owner archive {o['total']}: "
                f"shown {o['displayed']} excluded {o['excluded_by_rule']} "
                f"upgraded {o['replaced_by_verified_upgrade']} missing {o['missing']}; "
                f"pages-stored {s['total']}: shown {s['displayed']} excluded {s['excluded_by_rule']} "
                f"missing {s['missing']}")
        bad = o['missing'] or s['missing'] or result['duplicates_within_an_album']
    else:
        line = (f"originals {result['originals_checked']} + previews {result['previews_checked']}: "
                f"exact {result['exact_ok']} failed {result['failed']} {result['failure_counts']} "
                f"in {result['seconds']}s")
        bad = result['failed']
    print(f"::notice title=full-audit-{args.mode}-{args.model}::{line}")
    print('FULL_AUDIT_RESULT', json.dumps(result, ensure_ascii=False))
    raise SystemExit(1 if bad else 0)


if __name__ == '__main__':
    main()
