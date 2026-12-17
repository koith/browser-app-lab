#!/usr/bin/env python3
"""S27: exercise existing verified pair upload and metadata-only gallery link.
The HTTP storage fixture is loopback only. No production archive write.
"""
from __future__ import annotations
import argparse,hashlib,json
from pathlib import Path
import requests
from test_upload_verified_individual import SinglePhotoUploadTests
from upload_verified_individual import persist_new_photos
from publish_owner_index import clean_catalog
from official_quality_probe import live


def test_s27_http_storage_and_gallery_index():
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from threading import Thread
    from urllib.parse import quote,unquote
    fixture=SinglePhotoUploadTests("test_partial_remote_failure_does_not_destroy_other_verified_pair")
    fixture.setUp()
    remote_bytes={}
    denied=fixture.photos[0]["preview"]
    class Handler(BaseHTTPRequestHandler):
        def do_PUT(self):
            key=unquote(self.path.lstrip("/"))
            if key==denied:self.send_response(403);self.end_headers();return
            raw=self.rfile.read(int(self.headers["Content-Length"]))
            if key in remote_bytes and raw!=remote_bytes[key]:self.send_error(409);return
            remote_bytes[key]=raw;self.send_response(201);self.end_headers()
        def do_GET(self):
            key=unquote(self.path.lstrip("/"))
            if key not in remote_bytes:self.send_error(404);return
            raw=remote_bytes[key];self.send_response(200)
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
        def log_message(self,*_):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler);thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        root=f"http://127.0.0.1:{server.server_port}/"
        def upload(args):
            key=args[2].removeprefix(fixture.remote+"/")
            return 0 if requests.put(root+quote(key,safe="/"),data=Path(args[1]).read_bytes(),timeout=5).status_code==201 else 4
        def reader(row,remote):
            key,n,sha=row
            r=requests.get(root+quote(key,safe="/"),timeout=5)
            if r.status_code!=200 or len(r.content)!=n or hashlib.sha256(r.content).hexdigest()!=sha:
                raise ValueError("Not exact remote bytes")
            return key
        report=persist_new_photos(fixture.stage,fixture.before,fixture.remote,fixture.model,
                                  uploader=upload,readback=reader,sleep=lambda n:None)
        catalog=json.loads((fixture.stage/"metadata/catalog.json").read_text())
        public=clean_catalog(catalog,fixture.model)
        added=fixture.photos[1]["sha256"]
        assert report["new_photos"]==1 and report["failed_photo_pairs"]==1,report
        assert [p["sha256"] for p in public["albums"][0]["images"]]==[fixture.old["sha256"],added]
        assert all("key" not in p and "preview_bytes" not in p for p in public["albums"][0]["images"])
        print("S27_FIXTURE",json.dumps({"test":"test_s27_http_storage_and_gallery_index",
              "verified_new_pairs":1,"failed_pairs":1,"new_gallery_index_rows":1,
              "unverified_rows_published":0}),flush=True)
    finally:
        server.shutdown();thread.join();server.server_close();fixture.doCleanups()


def actual():
    r=live();sha=r.pop("sample_sha256",None)
    result={**r,"production_uploads":0,"remote_readback_new":0,"existing_gallery_index_matches":0}
    if not sha:return result
    try:
        url="https://koith.github.io/browser-app-lab/apps/mimmi-gallery/owner-index.json"
        with requests.get(url,allow_redirects=False,stream=True,timeout=(8,15)) as response:
            result["visited_pages"]=1;result["gallery_index_http"]=response.status_code
            if response.status_code!=200:return result
            raw=bytearray()
            for chunk in response.iter_content(64*1024):
                raw.extend(chunk)
                if len(raw)>8_000_000:return result
            index=json.loads(raw)
            if index.get("storage")!="sha-verified-owner-metadata-only" or index.get("model")!="mimmi":return result
            result["existing_gallery_index_matches"]=sum(p.get("sha256")==sha for a in index["albums"] for p in a["images"])
    except (requests.RequestException,ValueError,KeyError):result["gallery_index_status"]="unverified"
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--live",action="store_true");args=p.parse_args()
    test_s27_http_storage_and_gallery_index()
    if args.live:print("S27_LIVE",json.dumps(actual()),flush=True)
