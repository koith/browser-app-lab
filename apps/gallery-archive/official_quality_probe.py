#!/usr/bin/env python3
"""S25: exercise existing optical-quality merger on actual decoded bytes."""
from __future__ import annotations
import argparse,hashlib,io,json,sys,tempfile
from pathlib import Path
import requests
from PIL import Image,ImageDraw
from official_reverse_queue import ROOT,read
from official_sample_recovery import _publisher_page,_publisher_photo,matching_recorded_variant
sys.path.insert(0,str(ROOT/"yui-gallery"))
from merge_higher_resolution import merge,paired_optical_relation


def fixture_png(size,detail=False):
    im=Image.new("RGB",size,(38,80,120));d=ImageDraw.Draw(im);w,h=size
    d.rectangle((w//4,h//4,w*3//4,h*3//4),fill=(200,160,70))
    d.rectangle((0,0,w//5,h//3),fill=(5,210,30))
    if detail:
        for y in range(0,h,13):d.line((0,y,w,y+5),fill=(108,110,115),width=1)
    f=io.BytesIO();im.save(f,format="PNG");return f.getvalue()


def test_s25_decoded_quality():
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from threading import Thread
    content={"/old":fixture_png((600,900)),"/larger":fixture_png((1200,1800)),
             "/detail":fixture_png((1200,1800),True)}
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
            def edition(name):
                f=root/name;f.mkdir()
                r=requests.get(f"http://127.0.0.1:{server.server_port}/"+name,timeout=5);r.raise_for_status();raw=r.content
                image=Image.open(io.BytesIO(raw));image.load();w,h=image.size
                (f/"photo.png").write_bytes(raw)
                photo={"number":1,"file":"photo.png","width":w,"height":h,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
                (f/"manifest.json").write_text(json.dumps({"id":"fixture","title":"Fixture","images":[photo]}))
                return f
            old,larger,detail=[edition(n) for n in ("old","larger","detail")]
            assert paired_optical_relation(old/"photo.png",larger/"photo.png") is None
            assert paired_optical_relation(old/"photo.png",detail/"photo.png")=="higher"
            a=merge(old,larger,root/"out1");b=merge(old,detail,root/"out2")
            assert len(a["higher_resolution_web_replacements"])==0
            assert len(b["higher_resolution_web_replacements"])==1
            assert (root/"out2"/b["images"][0]["file"]).read_bytes()==content["/detail"]
            print("S25_FIXTURE",json.dumps({"test":"test_s25_decoded_quality",
                  "decoded_images":3,"larger_without_detail_accepted":0,"measured_detail_accepted":1}),flush=True)
    finally:
        server.shutdown();thread.join();server.server_close()


def live():
    doc=read(ROOT/"mimmi-gallery"/"official-previews.json")
    selected=None
    for a in doc["albums"]:
        if a.get("publisher")!="DJAWA" or a.get("model")!="mimmi" or not _publisher_page(a.get("source")):continue
        for p in a.get("samples",[]):
            if p.get("hosting")=="official_publisher" and _publisher_photo(p.get("url")):
                selected=(p["url"],[q for q in a["samples"] if q.get("url")==p["url"]]);break
        if selected:break
    result={"search_queries":0,"visited_pages":0,"official_sample_requests":0,"decoded_images":0,
            "exact_recorded_variant":0,"same_photo_pairs":0,"new_sha":0,"gallery_displayed":0}
    if not selected:return result
    url,variants=selected
    try:
        with requests.get(url,allow_redirects=False,stream=True,timeout=(8,15),headers={"Accept":"image/*"}) as r:
            result["official_sample_requests"]=1;result["http"]=r.status_code
            if r.status_code!=200 or not r.headers.get("Content-Type","").lower().startswith("image/"):return result
            buf=bytearray()
            for chunk in r.iter_content(64*1024):
                buf.extend(chunk)
                if len(buf)>35_000_000:return result
            raw=bytes(buf)
            with Image.open(io.BytesIO(raw)) as im:
                if im.format not in {"JPEG","PNG","WEBP"}:return result
                im.load();result["decoded_images"]=1
                result["exact_recorded_variant"]=int(matching_recorded_variant(raw,{"width":im.width,"height":im.height},variants))
                if result["exact_recorded_variant"]:
                    result["sample_sha256"]=hashlib.sha256(raw).hexdigest()
    except (requests.RequestException,OSError,ValueError):
        result["status"]="unverified"
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--live",action="store_true");args=p.parse_args()
    test_s25_decoded_quality()
    if args.live:print("S25_LIVE",json.dumps(live()),flush=True)
