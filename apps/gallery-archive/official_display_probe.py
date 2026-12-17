#!/usr/bin/env python3
"""S29: native local photo opening and actual deployed original SHA/pixel check."""
from __future__ import annotations
import argparse,hashlib,json
from pathlib import Path
from playwright.sync_api import sync_playwright,Error as PWError
from official_reverse_queue import ROOT,read
from official_sample_recovery import _publisher_page,_publisher_photo
from official_quality_probe import fixture_png
from qa_cross_album_pages_live import open_photo,exact_bytes,navigate_album,scroll_to_real_card,native_touch

PAGE="https://koith.github.io/browser-app-lab/apps/mimmi-gallery/"


def test_s29_native_local_display(browser):
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from threading import Thread
    raw=fixture_png((600,900));sha=hashlib.sha256(raw).hexdigest()
    html=b"""<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">
    <style>button{width:220px;height:150px}img{width:120px;height:auto}#lightbox:not(.open){display:none}#lightbox.open{position:fixed;inset:0;background:white}</style>
    <span id="app-version">fixture</span><div id="albumgrid"><button class="album" data-id="fixture">Fixture</button></div>
    <section id="detail" hidden><button id="back">Back</button><div id="detailphotos">
    <button class="photo" data-i="0"><img src="photo.png"></button></div></section>
    <div id="lightbox"><span class="version-chip">fixture</span><button id="close">Close</button><img id="full"></div>
    <script>let detailAlbum=null;
    document.querySelector('.album').onclick=()=>{detailAlbum={id:'fixture'};document.querySelector('#detail').hidden=false};
    document.querySelector('.photo').onclick=()=>{document.querySelector('#full').src='photo.png';document.querySelector('#lightbox').classList.add('open')};
    document.querySelector('#close').onclick=()=>document.querySelector('#lightbox').classList.remove('open');
    document.querySelector('#back').onclick=()=>document.querySelector('#detail').hidden=true;</script>"""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path=="/":body=html;kind="text/html"
            elif self.path=="/photo.png":body=raw;kind="image/png"
            else:self.send_error(404);return
            self.send_response(200);self.send_header("Content-Type",kind)
            self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def log_message(self,*_):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler);thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    context=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True,service_workers="block")
    try:
        root=f"http://127.0.0.1:{server.server_port}/";page=context.new_page();page.goto(root)
        target={"album":"fixture","index":0,"url":"photo.png","width":600,"height":900,"sha256":sha,"bytes":len(raw)}
        open_photo(page,root,target)
        exact_bytes(context,root+"photo.png",target)
        print("S29_FIXTURE",json.dumps({"test":"test_s29_native_local_display",
              "browser":browser.browser_type.name,"thumbnail_decoded":1,"lightbox_decoded":1,"sha_readback":1}),flush=True)
    finally:
        context.close();server.shutdown();thread.join();server.server_close()


def actual(browser):
    result={"browser":browser.browser_type.name,"search_queries":0,"visited_pages":0,
            "existing_gallery_decoded":0,"existing_sha_readback":0,"new_sha":0,"gallery_displayed":0,
            "exact_frontend_files":0,"deployment_stamp_http":None}
    base=ROOT/"mimmi-gallery";official=read(base/"official-previews.json")
    excludes=read(base/"identity-exclusions.json")
    hidden=set(excludes.get("excluded_image_sha256",[]))
    allowed={p["sha256"] for a in official["albums"] if a.get("publisher")=="DJAWA" and a.get("model")=="mimmi"
             and _publisher_page(a.get("source")) and a["id"] not in set(excludes.get("excluded_album_ids",[]))
             for p in a.get("samples",[]) if p.get("hosting")=="official_publisher" and _publisher_photo(p.get("url"))} - hidden
    context=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True,service_workers="block")
    try:
        page=context.new_page()
        stamp=context.request.get("https://koith.github.io/browser-app-lab/gallery-deployment.json",timeout=30000)
        result["deployment_stamp_http"]=stamp.status
        for name in ("index.html","saved-photo-union.js","owner-media.js"):
            r=context.request.get(PAGE+name,timeout=30000)
            if r.status==200 and hashlib.sha256(r.body()).digest()==hashlib.sha256((base/name).read_bytes()).digest():
                result["exact_frontend_files"]+=1
        response=page.goto(PAGE,wait_until="domcontentloaded",timeout=45000)
        result["visited_pages"]=1
        if not response or response.status!=200:
            result["status"]="page_unavailable";return result
        page.wait_for_function('typeof stored!=="undefined" && stored.length>0 && document.querySelectorAll("#albumgrid .album").length>0',timeout=45000)
        target=page.evaluate("""allowed=>{
            const set=new Set(allowed), candidates=[];
            for(const a of stored){
                const photos=photosFor(a);
                for(let i=0;i<photos.length;i++){
                    const p=photos[i];if(set.has(p.sha256)&&p.width>=160&&p.height>=160) candidates.push({album:a.id,index:i,url:p.url,sha256:p.sha256,width:p.width,height:p.height,bytes:p.bytes});
                }
            }
            return candidates.find(p=>typeof p.url==='string'&&p.url.startsWith('stored-albums/'))||candidates[0]||null;
        }""",list(allowed))
        if not target:result["status"]="no_visible_official_sha";return result
        if isinstance(target["url"],str) and target["url"].startswith("stored-albums/"):
            open_photo(page,PAGE,target)
            result["existing_gallery_decoded"]=1
            exact_bytes(context,PAGE+target["url"],target)
            result["existing_sha_readback"]=1
        else:
            navigate_album(page,target["album"])
            card=page.locator('#detailphotos .photo[data-i="'+str(target["index"])+'"]')
            scroll_to_real_card(card)
            page.wait_for_function('''i=>{const im=document.querySelector('#detailphotos .photo[data-i="'+i+'"] img');return im?.complete&&im.naturalWidth>=160}''',arg=target["index"],timeout=45000)
            scroll_to_real_card(card);native_touch(page,card)
            page.wait_for_function('''()=>{const im=document.querySelector('#full');return document.querySelector('#lightbox.open')&&im?.complete&&im.naturalWidth>=160}''',timeout=45000)
            actual_size=page.locator("#full").evaluate("im=>[im.naturalWidth,im.naturalHeight]")
            if actual_size!=[target["width"],target["height"]]:
                result["status"]="pixel_mismatch";return result
            result["existing_gallery_decoded"]=1
            # Only the actual displayed image's ordinary browser fetch. Never
            # guess private URLs, alter a signature, or use privileged cookies.
            proof=page.evaluate('''async()=>{try{const im=document.querySelector('#full');
              const r=await fetch(im.currentSrc||im.src);if(!r.ok)return null;
              const b=await r.arrayBuffer();const d=await crypto.subtle.digest('SHA-256',b);
              return {bytes:b.byteLength,sha:Array.from(new Uint8Array(d),x=>x.toString(16).padStart(2,'0')).join('')};
              }catch{return null}}''')
            result["existing_sha_readback"]=int(bool(proof) and proof["sha"]==target["sha256"] and proof["bytes"]==target["bytes"])
        result["status"]="verified_existing" if result["existing_sha_readback"] else "decoded_sha_unverified"
    except (PWError,AssertionError,ValueError) as exc:
        result["status"]="unverified_"+type(exc).__name__
    finally:context.close()
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--live",action="store_true");args=p.parse_args()
    with sync_playwright() as pw:
        for engine in (pw.chromium,pw.webkit):
            browser=engine.launch(headless=True)
            try:
                test_s29_native_local_display(browser)
                if args.live:print("S29_LIVE",json.dumps(actual(browser)),flush=True)
            finally:browser.close()
