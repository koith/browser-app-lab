#!/usr/bin/env python3
"""One synthetic photo through real local rclone, published index and browser."""
import functools,hashlib,json,subprocess
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright
from test_upload_verified_individual import SinglePhotoUploadTests
from upload_verified_individual import persist_new_photos
from verify_terabox import read_remote
from publish_owner_index import clean_catalog
from official_completion_probe import complete_edition
from qa_cross_album_pages_live import open_photo,exact_bytes

def test_s27_s28_s29_local_rclone():
    fixture=SinglePhotoUploadTests();fixture.setUp()
    try:
        stage=fixture.stage;root=stage.parent;remote=root/"rclone-local";remote.mkdir()
        config=root/"empty-rclone.conf";config.write_text("")
        photo=fixture.photos[0]
        before=fixture.old_catalog.copy();before["albums"]=[]
        fixture.before.write_text(json.dumps(before))
        # Use one new row, with a valid number/key from the real fixture.
        catalog={**before,"albums":[{"id":"work","title":"Synthetic work","images":[photo]}]}
        (stage/"metadata/catalog.json").write_text(json.dumps(catalog))
        prefix=fixture.remote+"/"
        def key_path(target):
            assert target.startswith(prefix)
            path=(remote/target.removeprefix(prefix)).resolve()
            assert path.is_relative_to(remote.resolve())
            return path
        def upload(args):
            assert args[0]=="copyto"
            dest=key_path(args[2])
            return subprocess.run(["rclone","--config",str(config),"copyto",args[1],str(dest),*args[3:]],check=False).returncode
        def reader(row,remote_name):
            dest=key_path(remote_name+"/"+row[0])
            return read_remote(row,remote_name,command=["rclone","--config",str(config),"cat",str(dest)])
        report=persist_new_photos(stage,fixture.before,fixture.remote,fixture.model,uploader=upload,readback=reader,sleep=lambda _:None)
        assert report["new_photos"]==1 and report["failed_photo_pairs"]==0,report
        public=clean_catalog(json.loads((stage/"metadata/catalog.json").read_text()),fixture.model)
        rows=public["albums"][0]["images"]
        assert len(rows)==1 and rows[0]["sha256"]==photo["sha256"]
        sha=rows[0]["sha256"];rel="stored-albums/work/fixture.jpg"
        gallery=root/"gallery";p=gallery/rel;p.parent.mkdir(parents=True)
        # Build exclusively from independently read local storage, not staging.
        p.write_bytes(subprocess.check_output(["rclone","--config",str(config),"cat",str(key_path(prefix+photo["key"]))]))
        preview=gallery/"preview.webp"
        preview.write_bytes(subprocess.check_output(["rclone","--config",str(config),"cat",str(key_path(prefix+photo["preview"]))]))
        assert hashlib.sha256(preview.read_bytes()).hexdigest()==photo["preview_sha256"]
        assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
        row={**rows[0],"url":rel,"site_watermark_review":{"status":"absent","sha256":sha,"evidence":"Synthetic unmarked test fixture"}}
        spec={"album_id":"work","publisher_page":"https://djawaphoto.com/portfolio/fixture/","declared_photo_count":1,
              "declared_width":row["width"],"declared_height":row["height"],"declared_package_bytes":None}
        (gallery/"owner-index.json").write_text(json.dumps(public))
        (gallery/"index.html").write_text("""<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">
        <style>button{width:220px;height:150px}img{width:120px;height:auto}#lightbox:not(.open){display:none}#lightbox.open{position:fixed;inset:0;background:white}</style>
        <span id="app-version">fixture</span><div id="albumgrid"></div><section id="detail" hidden><button id="back">Back</button><div id="detailphotos"></div></section>
        <div id="lightbox"><span class="version-chip">fixture</span><button id="close">Close</button><img id="full"></div>
        <script>let detailAlbum=null;
        fetch('owner-index.json').then(r=>r.json()).then(data=>{for(const album of data.albums){
        const b=document.createElement('button');b.className='album';b.dataset.id=album.id;b.textContent=album.title;
        document.querySelector('#albumgrid').append(b);
        b.onclick=()=>{detailAlbum=album;document.querySelector('#detail').hidden=false;
        document.querySelector('#detailphotos').replaceChildren();
        album.images.forEach((p,i)=>{const c=document.createElement('button');c.className='photo';c.dataset.i=i;
        const im=document.createElement('img');im.src='stored-albums/'+album.id+'/fixture.jpg';c.append(im);
        document.querySelector('#detailphotos').append(c);c.onclick=()=>{document.querySelector('#full').src=im.src;document.querySelector('#lightbox').classList.add('open')};});};}});
        document.querySelector('#close').onclick=()=>document.querySelector('#lightbox').classList.remove('open');
        document.querySelector('#back').onclick=()=>document.querySelector('#detail').hidden=true;</script>""")
        # Completion must stay false until the browser actually gives its evidence.
        qa={"distinct_cuts_sha":[sha]}
        assert not complete_edition(gallery,spec,[row],{},qa)["complete"]
        handler=functools.partial(SimpleHTTPRequestHandler,directory=str(gallery))
        server=ThreadingHTTPServer(("127.0.0.1",0),handler)
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            url=f"http://127.0.0.1:{server.server_port}/"
            with sync_playwright() as pw:
                for engine in (pw.chromium,pw.webkit):
                    browser=engine.launch(headless=True)
                    context=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True,service_workers="block")
                    try:
                        context.route("**/*",lambda route:route.continue_() if route.request.url.startswith(url) else route.abort())
                        page=context.new_page();page.goto(url)
                        target={**row,"album":"work","index":0}
                        open_photo(page,url,target);exact_bytes(context,url+rel,target)
                        qa["browser_open_sha"]=[sha]
                        assert complete_edition(gallery,spec,[row],{},qa)["complete"]
                        print("LOCAL_RCLONE_E2E",json.dumps({"browser":engine.name,"stored":1,"original_and_preview_readback":2,"index_rows":1,"completion":1,"displayed":1,"production_writes":0}),flush=True)
                    finally:context.close();browser.close()
        finally:server.shutdown();thread.join();server.server_close()
    finally:fixture.doCleanups()

if __name__=="__main__":test_s27_s28_s29_local_rclone()
