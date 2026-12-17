#!/usr/bin/env python3
"""S26: exact-SHA watermark evidence; unknown does not mean watermark-free."""
from __future__ import annotations
import argparse,hashlib,io,json,tempfile
from pathlib import Path
import requests
from PIL import Image,ImageDraw
from official_quality_probe import live,merge
from official_reverse_queue import ROOT,read
from photo_quality_policy import watermark_status


def png(mark):
    im=Image.new("RGB",(600,900),(30,80,140));d=ImageDraw.Draw(im)
    d.rectangle((150,225,450,675),fill=(180,150,90))
    if mark:d.text((500,880),"FIXTURE SITE",fill="white")
    f=io.BytesIO();im.save(f,format="PNG");return f.getvalue()


def test_s26_verified_watermark_tie():
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from threading import Thread
    content={"/marked":png(True),"/clean":png(False)}
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in content:self.send_error(404);return
            raw=content[self.path];self.send_response(200);self.send_header("Content-Type","image/png")
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
        def log_message(self,*_):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler);thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def edition(name,status,stale=False):
                folder=root/(name+("-stale" if stale else ""));folder.mkdir()
                r=requests.get(f"http://127.0.0.1:{server.server_port}/"+name,timeout=5);r.raise_for_status()
                raw=r.content;sha=hashlib.sha256(raw).hexdigest()
                with Image.open(io.BytesIO(raw)) as im:im.load();w,h=im.size
                (folder/"photo.png").write_bytes(raw)
                photo={"number":1,"file":"photo.png","sha256":sha,"width":w,"height":h,"bytes":len(raw),
                       "site_watermark_review":{"status":status,"sha256":"f"*64 if stale else sha,
                            "evidence":"Independent synthetic fixture with known site text presence."}}
                (folder/"manifest.json").write_text(json.dumps({"id":"fixture","title":"Fixture","images":[photo]}))
                return folder,photo
            marked,mp=edition("marked","present")
            clean,cp=edition("clean","absent")
            stale,sp=edition("clean","absent",True)
            assert (watermark_status(mp),watermark_status(cp),watermark_status(sp))==("present","absent","unknown")
            a=merge(marked,stale,root/"out-stale");b=merge(marked,clean,root/"out-valid")
            assert len(a["watermark_free_web_replacements"])==0
            assert len(b["watermark_free_web_replacements"])==1
            assert (root/"out-valid"/b["images"][0]["file"]).read_bytes()==content["/clean"]
            print("S26_FIXTURE",json.dumps({"test":"test_s26_verified_watermark_tie",
                  "verified_present":1,"verified_absent":1,"stale_unknown":1,
                  "stale_review_replaced":0,"verified_tie_replaced":1}),flush=True)
    finally:
        server.shutdown();thread.join();server.server_close()


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--live",action="store_true");args=p.parse_args()
    test_s26_verified_watermark_tie()
    if args.live:
        sample=live();sha=sample.pop("sample_sha256",None);reviews=set()
        if sha:
            base=ROOT/"mimmi-gallery"
            for filename in ("owner-index.json","stored-albums.json"):
                for a in read(base/filename).get("albums",[]):
                    for photo in a.get("images",[]):
                        if photo.get("sha256")==sha:
                            status=watermark_status(photo)
                            if status!="unknown":reviews.add(status)
        status=next(iter(reviews)) if len(reviews)==1 else "unknown"
        print("S26_LIVE",json.dumps({**sample,"verified_watermark_present":int(status=="present"),
             "verified_watermark_absent":int(status=="absent"),"unverified_watermark":int(status=="unknown" and bool(sha))}),flush=True)
