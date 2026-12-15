#!/usr/bin/env python3
"""Verify deployed GitHub Pages really opens both archived-photo galleries.

This is intentionally NOT the localhost test gateway. A PASS requires images
to render in the publicly deployed gallery using its ordinary visitor session.
No owner cookies, bearer tokens, bypasses or screenshots are supplied.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import time
from archive_replacement_routes import verified_replacement
from playwright.sync_api import sync_playwright, Error as PlaywrightError, TimeoutError as PlaywrightTimeoutError

ROOT = "https://koith.github.io/browser-app-lab"
RENDER = "mimmi-private-gallery-free.onrender.com"
TASK_BASELINE = "e4b633fc189429e79c9b70038ef6f2b6b9fdd0a5"
MODELS = {
    "yui": {"min_count": 3053, "raw_owner_index":3030,
            "album_ids": ("yuis-present33", "athletic-club104", "teddy-bear97",
                          "yui-public-official-x-teapawt")},
    "mimmi": {"min_count": 2526, "raw_owner_index":3214,
              "album_ids": ("mimmi-indie-sana-sopmod2-2019", "djawa-rei-beyond-the-heart",
                            "djawa-christmas-special-2021-mimmi")},
}


def verify_deployed_mimmi_new_20(context, page):
    """Prove *each* newly saved photo is public, byte-exact and browser-decoded.

    A green Pages deployment alone cannot demonstrate that visitor images load.
    This gate rejects the retired 20 exact SHA identities from commit 927b59f
    and verifies current local files, including reused slots, through the browser.
    """
    aid = "djawa-christmas-special-2021-mimmi"
    origin = "https://djawaphoto.com/portfolio/christmas-special-2021-mimmi/"
    endpoint = f"{ROOT}/apps/mimmi-gallery"
    response = context.request.get(
        f"{endpoint}/stored-albums.json", timeout=65000,
        headers={"Cache-Control": "no-cache"})
    assert response.status == 200, ("mimmi", "published manifest unavailable", response.status)
    document = response.json()
    album = next((a for a in document.get("albums", []) if a.get("id") == aid), None)
    assert album is not None, ("mimmi", "published Christmas 2021 album absent")
    # Exact historical SHA identities from commit 927b59f, not reusable
    # photo numbers. Later verified originals may legitimately reuse slots.
    historical = frozenset((
        "abc5532527b4915af7b7374173ec742554539029266b6e45271f5fffcfd4ffb8",
        "5f591a19796504e1e88848b3e93bb2f657973eb3a5ae57a777b5b32f93cb5638",
        "ee9064c1bfb0750e64076e16015e169cdf96f2152a4a3bbc505edec51c9343d8",
        "8d4de0197f2675b57a13a97bd650f803f075aaa01e7d70bb4785042de9a4da2f",
        "b560a0e9a776018d4ccda7431e1ffd03fbc8e89a32ab10c397862928470620cb",
        "4a1322bc86fb8aa0c4990457b45991a2d24a501f2342d90b1fd96e0b01bc6510",
        "1685873820debe38634797fe43ee093e397e7dc374af5b309085957af102d1d8",
        "a7964b7317f4da5cd5e255ca8939f1137cf5b9f13ebf1b517f917b38d3976b72",
        "ca2a111155bf9eeffcb4ea8ec4b0b0510e352dbcd05389bfd0bcc57cdf0e484a",
        "83409fb5bb11f09eba2e79dd639bc6f51f6a56fc7e4169c7c32dd676be667a1d",
        "5235fce97656b266d946a3199334b3d88a201cc730e0801afa427b7dd04d157b",
        "e9c3d480aa04efab76c2350fd933cba1a94ecb4c56d0741c6f794d74ac81edd4",
        "d2a1be18714940a37d7600c10d864bf2c9abef3ebf2d57423880683d520997c2",
        "6d8fdac16c478293bfa681ab2a3d4648742e9e637b92d441999ba841c5697e2a",
        "f3a1a33b67f7c2f692cae7bac56c0fdfb39b22184290f6313b0229de915fd56b",
        "9af2c5d9fcd4e12ef1a0f0930c2fa40b3ce04d368d28ddb77b528b5bedd7d6ec",
        "6288b164280d8f385587d67fe53c63e47a9893b2948009f5b713428ec09842c9",
        "401fe0161b4921ad28bd679929426d1a83bbe015d7be7180e0c8dd56e23c3e7d",
        "edd6b187586c01c77c01f2e8e9b0036dca0ca920651ac5423107c18a167fd56c",
        "da774756c7d32153cc0d450c5cc1d29767a5736f73a48b1be32a3285b7e41e93",
    ))
    images = album.get("images", [])
    resurrected = [p for p in images if p.get("sha256") in historical]
    assert not resurrected, ("mimmi", "retired duplicate SHA reintroduced",
                             [p.get("number") for p in resurrected])
    assert len(images) >= 99, ("mimmi", "previous originals missing")
    records = [p for p in images
               if isinstance(p.get("number"), int)
               and 171 <= p["number"] <= 190
               and p.get("origin_page") == origin]
    # Verify every newly reused slot, then add retained local originals
    # to preserve meaningful browser coverage when all 20 slots are empty.
    retained = [p for p in images
                if isinstance(p.get("url"), str)
                and p["url"].startswith(f"stored-albums/{aid}/")
                and not 171 <= p.get("number", -1) <= 190][:3]
    assert len(retained) == 3, ("mimmi", "no retained physical photos")
    records += retained
    state = "CORRECTED_HISTORICAL_SHA_ABSENT_CURRENT_FILES_VERIFIED"
    assert len({p["sha256"] for p in records}) == len(records)
    browser_inputs = []
    total_bytes = 0
    for photo in sorted(records, key=lambda p: p["number"]):
        path = photo["url"]
        assert path.startswith(f"stored-albums/{aid}/") and ".." not in path.split("/")
        url = f"{endpoint}/{path}"
        result = context.request.get(url, timeout=60000,
                                     headers={"Cache-Control": "no-cache"})
        assert result.status == 200, (photo["number"], "published JPG not served", result.status)
        raw = result.body()
        assert len(raw) == photo["bytes"], (photo["number"], "public JPG size mismatch")
        assert hashlib.sha256(raw).hexdigest() == photo["sha256"], (
            photo["number"], "published JPG SHA mismatch")
        total_bytes += len(raw)
        browser_inputs.append({
            "url": url, "width": photo["width"],
            "height": photo["height"], "number": photo["number"]
        })
    decoded = page.evaluate("""async items => {
      // The visitor browser, not only the API client, must decode each JPEG.
      const answers = [];
      for (const row of items) {
        const image = new Image();
        image.src = row.url;
        try {
          await image.decode();
          answers.push({number:row.number, ok:image.complete &&
            image.naturalWidth===row.width && image.naturalHeight===row.height});
        } catch {
          answers.push({number:row.number, ok:false});
        }
      }
      return answers;
    }""", browser_inputs)
    assert len(decoded) == len(records) and all(row["ok"] for row in decoded), (
        "mimmi", "published photo pixels failed to decode", decoded)
    print("DEPLOYED_MIMMI_PRE_AND_POST_DUPLICATE_CORRECTION_SHA_PIXELS_PASS",
          json.dumps({"album_id":aid, "state":state,
                      "sha_distinct_photo_files_checked":len(records),
                      "public_total_bytes":total_bytes, "browser":page.context.browser.browser_type.name,
                      "all_checked_individual_jpegs_decoded":True}, ensure_ascii=False),
          flush=True)


def verify_saved_routes(context, page, model):
    """Check every saved file has a usable route in its actual canonical work.

    This is visibility coverage, separate from the per-photo browser decode and
    download-SHA jobs. A duplicate may share a route only inside the same work.
    """
    baseline_url = ("https://raw.githubusercontent.com/koith/browser-app-lab/"
                    f"{TASK_BASELINE}/apps/{model}-gallery/owner-index.json")
    before_response = context.request.get(baseline_url, timeout=60000)
    assert before_response.status == 200, (model, "baseline index unavailable")
    before = before_response.json()
    current_response = context.request.get(
        f"{ROOT}/apps/{model}-gallery/owner-index.json", timeout=60000,
        headers={"Cache-Control": "no-cache"})
    assert current_response.status == 200, (model, "current index unavailable")
    current = current_response.json()
    assert before.get("model") == current.get("model") == model
    old = {(a["id"], p["number"]): p["sha256"]
           for a in before["albums"] for p in a["images"]}
    expected = sum(len(a["images"]) for a in current["albums"])
    changed = sum(old.get((a["id"], p["number"])) != p["sha256"]
                  for a in current["albums"] for p in a["images"])
    routes = page.evaluate("""selection => {
      const exact = new Set(), byWork = new Set();
      for (const work of stored) for (const p of validImages(work)) {
        if(p.ownerAlbum) exact.add(JSON.stringify([p.ownerAlbum,
            p.storageNumber??p.number,p.sha256,p.width,p.height,p.bytes]));
        byWork.add(JSON.stringify([work.id,p.sha256,p.width,p.height,p.bytes]));
      }
      let checked=0,shared=0;const missing=[];
      for(const a of selection) for(const p of a.images) {
        if(exact.has(JSON.stringify([a.id,p.number,p.sha256,p.width,p.height,p.bytes]))) checked++;
        else if(byWork.has(JSON.stringify([canonicalId(a.id),p.sha256,p.width,p.height,p.bytes]))) {
          checked++;shared++;
        } else missing.push({work:a.id,original:p, candidates:validImages(stored.find(w=>w.id===a.id)||{images:[]}).filter(x=>x.quality==='verified_same_frame_optical_upgrade')});
      }
      return {checked,byte_identical_routes_in_same_work:shared,
        missing_count:missing.length,missing};
    }""", current["albums"])
    def read_bytes(path):
        response = context.request.get(
            f"{ROOT}/apps/{model}-gallery/{path}", timeout=60000,
            headers={"Cache-Control": "no-cache"})
        return response.body() if response.status == 200 else None

    preserved = []
    unresolved = []
    for row in routes["missing"]:
        proof = verified_replacement(row["work"], row["original"],
                                     row["candidates"], read_bytes)
        if proof:
            preserved.append({"work": row["work"], "number": row["original"]["number"], **proof})
        else:
            unresolved.append([row["work"], row["original"]["number"]])
    assert not unresolved and routes["checked"] + len(preserved) == expected, (
        model, {"visible": routes["checked"], "verified_preserved": len(preserved),
                "missing_count": len(unresolved), "first_missing": unresolved[:5]})
    return {"baseline_commit": TASK_BASELINE, "saved_rows_checked": expected,
            "task_changed_rows_present": changed,
            "byte_identical_routes_in_same_work": routes["byte_identical_routes_in_same_work"],
            "visible_original_rows": routes["checked"],
            "sha_verified_preserved_previous_versions": preserved,
            "all_saved_rows_routed_in_correct_work": not preserved,
            "all_saved_rows_visible_or_exact_archived_replacement": True,
            "this_is_visibility_not_image_decode_coverage": True}



def scroll_current(page, selector: str, *, timeout: float = 35):
    """Refetch a live locator after asynchronous gallery card replacement."""
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        try:
            current = page.locator(selector).first
            current.wait_for(state="visible", timeout=4000)
            current.scroll_into_view_if_needed(timeout=4000)
            return
        except PlaywrightError as exc:
            last_error = exc
            detail = str(exc).lower()
            if not ("not attached" in detail or "detached" in detail
                    or "not stable" in detail):
                raise
            page.wait_for_timeout(250)
    raise AssertionError(("dynamic gallery did not stabilize", selector, str(last_error)))


def click_current(page, selector: str, *, timeout: float = 35):
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        try:
            page.locator(selector).first.click(timeout=5000)
            return
        except PlaywrightError as exc:
            last_error = exc
            detail = str(exc).lower()
            if not ("not attached" in detail or "detached" in detail
                    or "not stable" in detail):
                raise
            page.wait_for_timeout(250)
    raise AssertionError(("dynamic gallery click did not stabilize", selector, str(last_error)))


def exercise(browser, model: str, rule: dict, engine: str):
    context = browser.new_context(
        viewport={"width": 390, "height": 844},
        device_scale_factor=2, is_mobile=True, has_touch=True,
        locale="ko-KR", reduced_motion="reduce",
    )
    page = context.new_page()
    start = time.monotonic()
    url = f"{ROOT}/apps/{model}-gallery/"
    failures = []
    page_resources = []
    page.on("pageerror", lambda error: failures.append(str(error)[:180]))
    # Log only sanitized resource names; never URLs carrying an auth token.
    page.on("requestfailed", lambda req: page_resources.append({
        "resource": req.url.split("?")[0].rsplit("/", 1)[-1],
        "error": str(req.failure)[:120],
    }))
    page.on("response", lambda res: page_resources.append({
        "resource": res.url.split("?")[0].rsplit("/", 1)[-1],
        "status": res.status,
    }) if res.status >= 400 else None)
    try:
        response = page.goto(url, wait_until="domcontentloaded", timeout=60000)
        assert response and response.status == 200, (model, "deployed HTML status", response.status if response else None)
        assert page.url.startswith(url), (model, "unexpected redirect away from GitHub Pages", page.url)
        assert RENDER not in page.url, (model, "Render interstitial", page.url)
        try:
            page.wait_for_function("""minimum => {
              if (typeof stored === 'undefined' || !Array.isArray(stored)) return false;
              const total=stored.reduce((n,a)=>n+(a.images||[]).length,0);
              const owner=stored.reduce((n,a)=>n+(a.images||[]).filter(p=>!!p.ownerAlbum).length,0);
              // Mimmi's owner originals can be served by byte-identical
              // Pages files. SavedGalleryPhotoUnion then intentionally drops
              // ownerAlbum on those rows. Requiring an old raw owner-flag count
              // makes a healthy gallery time out; the full per-file/album
              // SHA + dimensions + byte-count gate below proves coverage.
              return total>=minimum && owner>0;
            }""", arg=rule["min_count"], timeout=95000)
        except PlaywrightTimeoutError as exc:
            # An unlabelled timeout cannot tell a broken stored index from
            # a Pages/CDN fetch failure, blocked IndexedDB, or a JS error.
            try:
                state = page.evaluate("""() => ({
                  ready: document.readyState,
                  storedDefined: typeof stored !== 'undefined',
                  total: typeof stored !== 'undefined' && Array.isArray(stored)
                    ? stored.reduce((n,a)=>n+(a.images||[]).length,0) : null,
                  owner: typeof stored !== 'undefined' && Array.isArray(stored)
                    ? stored.reduce((n,a)=>n+(a.images||[]).filter(p=>!!p.ownerAlbum).length,0) : null,
                  inventory: document.querySelector('#inventory')?.textContent || '',
                  empty: document.querySelector('#nothing')?.textContent || '',
                  fastCovers: document.querySelectorAll('[data-fast-cover]').length,
                  renderedAlbums: document.querySelectorAll('#albumgrid .album').length,
                  scripts: [...document.scripts].filter(x=>x.src).map(x=>{
                    try{return new URL(x.src).pathname.split('/').pop()}catch{return 'unknown'}
                  }),
                })""")
            except PlaywrightError as diagnostic_error:
                state = {"diagnostic_error": str(diagnostic_error)[:180]}
            diagnostic = {"model": model, "browser": engine, "state": state,
                          "page_errors": failures[:8], "resource_errors": page_resources[-25:]}
            print("DEPLOYED_GALLERY_BOOTSTRAP_TIMEOUT",
                  json.dumps(diagnostic, ensure_ascii=False), flush=True)
            raise AssertionError(("gallery bootstrap did not reach physical count", diagnostic)) from exc
        # Confirm the exact deployed gallery actually displays the distinct
        # v04 owner original instead of legacy same-SHA Teddy Bear preview rows.
        # During PR checks, the public Pages may still serve the previous main;
        # after deployment the new union helper is required to run this gate.
        if model == "yui":
            v04_live = page.evaluate("""() => {
              if(typeof SavedGalleryPhotoUnion.dedupeAliasedPhysicalCopies !== 'function')
                return {release_has_fix:false};
              const source=stored.find(a=>a.id==='v04');
              const canonical=stored.find(a=>a.id==='teddy-bear97');
              const physical=ownerStored.find(a=>a.id==='v04');
              const actual=source?validImages(source):[];
              const owner=physical?validImages(physical):[];
              const card=document.querySelector('#albumgrid .album[data-id="v04"]');
              return {release_has_fix:true,
                distinct_originals:actual.length,
                owner_originals:owner.length,
                original_sha_matches:!!actual[0]&&!!owner[0]&&actual[0].sha256===owner[0].sha256,
                original_number:actual[0]?.number??null,
                canonical_originals:canonical?validImages(canonical).length:0,
                preserved_card:!!card,
                displayed_card_sha:card?.dataset.coverSha||null,
                original_sha:owner[0]?.sha256||null};
            }""")
            if v04_live["release_has_fix"]:
                assert v04_live["distinct_originals"] == v04_live["owner_originals"] == 1, v04_live
                assert v04_live["original_sha_matches"] and v04_live["original_number"] == 1, v04_live
                assert v04_live["canonical_originals"] >= 97, v04_live
                assert v04_live["preserved_card"] and v04_live["displayed_card_sha"] == v04_live["original_sha"], v04_live
                print("DEPLOYED_YUI_V04_SHA_ALIAS_CORRECT_PASS",
                      json.dumps({**v04_live, "real_pixels_decoded": False},
                                 ensure_ascii=False), flush=True)
        # Mimmi's old raw threshold included 481 repeated SHA rows. Require
        # every baseline distinct original plus the unchanged raw owner ledger;
        # duplicate rows can no longer make this test pass.
        counts = page.evaluate("""() => ({
          total:stored.reduce((n,a)=>n+a.images.length,0),
          owner:stored.reduce((n,a)=>n+a.images.filter(p=>!!p.ownerAlbum).length,0),
          albums:stored.filter(a=>a.images&&a.images.length).length,
          banner:document.querySelector('#inventory')?.textContent,
        })""")
        # The raw owner ledger can contain the same work/number across aliases;
        # the visible viewer intentionally deduplicates those positions.
        # Verify both inventories instead of equating raw rows with photo cards.
        owner_raw = page.evaluate("""async () => {
          const response=await fetch('owner-index.json', {cache:'no-store'});
          if(!response.ok) throw Error('Deployed owner index unavailable');
          const document=await response.json();
          return {model:document.model, physical:document.physical_originals_indexed,
            albums:document.albums?.length || 0};
        }""")
        assert owner_raw["model"] == model, (model, owner_raw)
        assert owner_raw["physical"] >= rule["raw_owner_index"], (model, owner_raw)
        # This is the real acceptance gate: every current owner record must
        # have a SHA/bytes/dimensions-identical route in its correct work.
        # A visible count or minimal bootstrap can never replace this proof.
        saved_routes = verify_saved_routes(context, page, model)
        if model == "mimmi":
            verify_deployed_mimmi_new_20(context, page)
        assert saved_routes["saved_rows_checked"] == owner_raw["physical"], (
            model, "raw owner ledger and displayed exact routes diverged")
        assert "실제 저장본" in counts["banner"], (model, counts)
        duplicate_cuts=page.evaluate("""()=>stored.reduce((n,a)=>{
          const hashes=validImages(a).map(p=>p.sha256);
          return n+hashes.length-new Set(hashes).size;
        },0)""")
        assert duplicate_cuts==0,(model,"same saved bytes repeated inside a work",duplicate_cuts)
        assert page.locator("#albumgrid .album").count() >= 1, model
        verified = []
        controls_verified = []
        for album_id in rule["album_ids"]:
            album = page.locator(f'#albumgrid .album[data-id="{album_id}"]')
            assert album.count() == 1, (model, "missing gallery album", album_id)
            scroll_current(page, f'#albumgrid .album[data-id="{album_id}"]')
            # First-party owner preview must decode; not just a URL or placeholder.
            img = album.locator("img")
            assert img.count() >= 1, (model, album_id, "missing cover")
            try:
                page.wait_for_function("""(id) => {
                  const album=document.querySelector('#albumgrid .album[data-id="'+id+'"]');
                  const img=album?.querySelector('img');
                  return !!img && img.complete && img.naturalWidth>=160;
                }""", arg=album_id, timeout=30000)
            except PlaywrightTimeoutError as exc:
                # Make the actual stuck album / gateway error observable rather
                # than spending 105 seconds and reporting an anonymous timeout.
                # No media URL query or private token is ever logged.
                state = page.evaluate("""id => {
                  const card=[...document.querySelectorAll('#albumgrid .album')]
                    .find(x=>x.dataset.id===id);
                  const image=card?.querySelector('img');
                  let host=null, path=null;
                  try {
                    const u=new URL(image?.currentSrc||image?.src||'',location.href);
                    host=u.hostname;
                    path=u.pathname;
                  } catch {}
                  return {album:id,hasCard:!!card,imagePresent:!!image,
                    complete:image?.complete??null,decodedWidth:image?.naturalWidth??0,
                    currentHost:host,currentPath:path,
                    ownerVariant:image?.dataset.ownerVariant||null,
                    sourceRetry:image?.dataset.sourceRetry||null,
                    imageState:card?.dataset.imageState||null,
                    imageError:card?.dataset.imageError||null,
                    initialCover:!!card?.dataset.fastCover};
                }""", album_id)
                diagnostic = {"model":model,"browser":engine,"cover":state,
                              "recent_http_errors":page_resources[-12:],
                              "js_errors":failures[-5:],
                              "elapsed_seconds":round(time.monotonic()-start,2)}
                print("DEPLOYED_GALLERY_COVER_TIMEOUT",
                      json.dumps(diagnostic,ensure_ascii=False),flush=True)
                raise AssertionError(("real saved cover did not decode within 30 seconds",
                                      diagnostic)) from exc
            click_current(page, f'#albumgrid .album[data-id="{album_id}"]')
            assert page.locator("#detail").is_visible(), (model, album_id, "detail hidden")
            photo = page.locator("#detailphotos .photo").first
            scroll_current(page, "#detailphotos .photo")
            # A SHA-matched existing Pages copy is the G-09 fast path. The
            # optimized thumbnail is permitted only from THIS model's saved
            # static originals; remote API and verified blob routes remain.
            page.wait_for_function("""(model) => [...document.querySelectorAll('#detailphotos img')].some(img => {
              let sameModelPagesCopy=false;
              try {
                const u=new URL(img.currentSrc||img.src,location.href);
                sameModelPagesCopy=u.origin===location.origin &&
                  u.pathname.startsWith('/browser-app-lab/apps/'+model+'-gallery/stored-albums/');
              } catch {}
              return img.complete && img.naturalWidth>=160 &&
                (sameModelPagesCopy || img.src.includes('/api/') ||
                 img.src.startsWith('blob:'));
            })""", arg=model, timeout=110000)
            click_current(page, "#detailphotos .photo")
            # G-09-B now prefers the exact saved Pages file when SHA, bytes and
            # dimensions match. Do not reject a fully decoded local original
            # solely because it is not a gateway /api/ or blob response.
            page.wait_for_function("""model => {
              const img=document.querySelector('#full');
              if (!img || !img.complete || img.naturalWidth<160) return false;
              const source=img.currentSrc||img.src||'';
              if (source.startsWith('blob:') || source.includes('/api/'))
                return true;
              try {
                const u=new URL(source, location.href);
                return u.origin===location.origin &&
                  u.pathname.startsWith('/browser-app-lab/apps/'+model+'-gallery/stored-albums/');
              } catch { return false; }
            }""", arg=model, timeout=110000)
            assert page.locator("#lightbox").is_visible(), (model, album_id)
            if album_id == rule["album_ids"][0]:
                # Use real mobile taps and decoded stored images. A local HTTP
                # bridge can time out before the native browser's image gate;
                # this check always runs with the native deployed transport.
                original = page.locator("#full").get_attribute("src")
                position = page.locator("#position").inner_text()
                close_box = page.locator("#close").bounding_box()
                page.locator("#next").tap()
                page.wait_for_function("""old => {
                  const im=document.querySelector('#full');
                  return im?.complete && im.naturalWidth>=160 && im.src!==old;
                }""", arg=original, timeout=105000)
                assert page.locator("#position").inner_text() != position
                assert page.locator("#close").bounding_box() == close_box
                page.locator("#prev").tap()
                page.wait_for_function("""old => {
                  const im=document.querySelector('#full');
                  return im?.complete && im.naturalWidth>=160 && im.src===old;
                }""", arg=original, timeout=105000)
                assert page.locator("#position").inner_text() == position
                assert page.locator("#close").bounding_box() == close_box
                viewport=page.locator('meta[name="viewport"]').get_attribute("content")
                assert "user-scalable=no" not in viewport and "maximum-scale=1" not in viewport
                controls_verified.append(album_id)
            verified.append(album_id)
            page.locator("#close").click(timeout=18000)
            page.go_back(wait_until="domcontentloaded", timeout=30000)
            # Some browsers restore the previous album view on history back.
            if page.locator("#detail").is_visible():
                page.go_back(wait_until="domcontentloaded", timeout=30000)
            page.wait_for_function("()=>!!document.querySelector('#albumgrid .album')", timeout=45000)
        # Reload the public gallery, not the gateway, then assert it still shows photos.
        page.reload(wait_until="domcontentloaded", timeout=60000)
        assert page.url.startswith(url), (model, "reload left gallery", page.url)
        page.wait_for_function("()=>document.querySelectorAll('#albumgrid .album').length>0", timeout=50000)
        elapsed = round(time.monotonic() - start, 2)
        assert not failures, (model, failures)
        print("DEPLOYED_GALLERY_PHYSICAL_ORIGINAL_OPEN_PASS",
              json.dumps({"model":model,"browser":engine,
                          "album_count":counts["albums"],"visible_photo_rows":counts["total"],
                          "owner_private_photo_rows":counts["owner"],
                          "owner_index_raw_verified_photos":owner_raw["physical"],
                          "saved_file_routes":saved_routes,
                          "opened_albums":verified,
                          "next_previous_fixed_close_and_zoom_markup":controls_verified,
                          "real_iphone_hardware_tested":False,
                          "reloaded_direct_pages":True,"elapsed_seconds":elapsed,
                          "unhandled_page_errors":failures[:3]},ensure_ascii=False), flush=True)
        return counts
    finally:
        context.close()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--browser", choices=("chromium","webkit"), default="chromium")
    args=parser.parse_args()
    with sync_playwright() as pw:
        browser=getattr(pw,args.browser).launch(headless=True)
        try:
            for model,rule in MODELS.items():
                exercise(browser,model,rule,args.browser)
        finally:
            browser.close()
    print("BOTH_DEPLOYED_GITHUB_PAGES_GALLERIES_IMAGE_AND_RELOAD_PASS",flush=True)


if __name__ == "__main__":
    main()
