#!/usr/bin/env python3
"""S28: fail-closed exact physical edition completion, never sample-count completion."""
from __future__ import annotations
import argparse,hashlib,io,json
from pathlib import Path
import requests
from PIL import Image
from official_reverse_queue import ROOT,SHA,read
from official_sample_recovery import _publisher_page
from official_work_compare import compare_registered
from official_quality_probe import fixture_png
from photo_quality_policy import watermark_status


def complete_edition(base,spec,photos,excluded,qa):
    if not _publisher_page(spec["publisher_page"]):
        raise ValueError("UNAPPROVED_PUBLISHER")
    hidden=set(excluded.get("excluded_image_sha256",[]))
    if spec["album_id"] in set(excluded.get("excluded_album_ids",[])):
        return {"complete":False,"registered_visible":0,"decoded_verified":0,"checks":{"excluded_album":False}}
    visible={p["sha256"]:p for p in photos if SHA.fullmatch(str(p.get("sha256",""))) and p["sha256"] not in hidden}
    decoded={}
    for sha,p in visible.items():
        url=p.get("url","")
        if not isinstance(url,str) or not url.startswith("stored-albums/"+spec["album_id"]+"/"):continue
        path=(base/url).resolve()
        if not path.is_relative_to(base.resolve()) or not path.is_file():continue
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=sha or (p.get("bytes") is not None and len(raw)!=p["bytes"]):continue
        try:
            with Image.open(io.BytesIO(raw)) as im:
                if im.format not in {"JPEG","PNG","WEBP"}:continue
                im.load()
                if im.size!=(p.get("width"),p.get("height")):continue
                decoded[sha]=p
        except (OSError,ValueError):continue
    count=spec.get("declared_photo_count");size=spec.get("declared_package_bytes")
    dims={spec.get("declared_width"),spec.get("declared_height")}
    checks={
        "quantity_exact":type(count) is int and count>0 and len(decoded)==len(visible)==count,
        "resolution_exact":bool(decoded) and None not in dims and all({p["width"],p["height"]}==dims for p in decoded.values()),
        "watermark_absent_verified":bool(decoded) and all(watermark_status(p)=="absent" for p in decoded.values()),
        "distinct_cuts_sha_bound":bool(decoded) and set(qa.get("distinct_cuts_sha",[]))==set(decoded),
        "browser_sha_bound":bool(decoded) and set(qa.get("browser_open_sha",[]))==set(decoded),
        "package_bytes_if_declared":size is None or (type(size) is int and size>0 and qa.get("verified_official_package_bytes")==size
                                                   and qa.get("full_package_sha_readback_verified") is True),
    }
    return {"complete":all(checks.values()),"registered_visible":len(visible),
            "decoded_verified":len(decoded),"checks":checks}


def test_s28_completion_requires_every_evidence():
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from threading import Thread
    import tempfile
    raw=fixture_png((600,900));sha=hashlib.sha256(raw).hexdigest()
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200);self.send_header("Content-Type","image/png")
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
        def log_message(self,*_):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler);thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);path=base/"stored-albums/work/photo.png";path.parent.mkdir(parents=True)
            r=requests.get(f"http://127.0.0.1:{server.server_port}/photo.png",timeout=5);r.raise_for_status();path.write_bytes(r.content)
            photo={"sha256":sha,"bytes":len(raw),"width":600,"height":900,"url":"stored-albums/work/photo.png",
                   "site_watermark_review":{"status":"absent","sha256":sha,"evidence":"Known unmarked synthetic fixture"}}
            spec={"album_id":"work","publisher_page":"https://djawaphoto.com/portfolio/fixture/",
                  "declared_photo_count":1,"declared_width":600,"declared_height":900,"declared_package_bytes":None}
            qa={"distinct_cuts_sha":[sha],"browser_open_sha":[sha]}
            assert complete_edition(base,spec,[photo],{},qa)["complete"]
            cases=[
                complete_edition(base,{**spec,"declared_photo_count":2},[photo],{},qa),
                complete_edition(base,{**spec,"declared_width":1200},[photo],{},qa),
                complete_edition(base,spec,[{**photo,"site_watermark_review":{}}],{},qa),
                complete_edition(base,spec,[photo],{},{"distinct_cuts_sha":[sha]}),
                complete_edition(base,spec,[photo],{},{"browser_open_sha":[sha]}),
                complete_edition(base,{**spec,"declared_package_bytes":1234},[photo],{},qa),
                complete_edition(base,spec,[photo],{"excluded_image_sha256":[sha]},qa)]
            assert all(not c["complete"] for c in cases),cases
            path.write_bytes(b"tampered")
            assert not complete_edition(base,spec,[photo],{},qa)["complete"]
            print("S28_FIXTURE",json.dumps({"test":"test_s28_completion_requires_every_evidence",
                 "fully_evidenced_pass":1,"missing_or_invalid_evidence_rejected":8}),flush=True)
    finally:
        server.shutdown();thread.join();server.server_close()


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--live",action="store_true");args=p.parse_args()
    test_s28_completion_requires_every_evidence()
    if args.live:
        base=ROOT/"mimmi-gallery"
        specs=read(ROOT/"gallery-archive"/"publisher-targets.json")["works"]
        public=read(base/"stored-albums.json");owner=read(base/"owner-index.json");excluded=read(base/"identity-exclusions.json")
        entries=[]
        for spec in specs:
            if spec["model"]!="mimmi":continue
            photos=[p for doc in (owner,public) for a in doc["albums"] if a["id"]==spec["album_id"] for p in a["images"]]
            entries.append(complete_edition(base,spec,photos,excluded,{}))
        # One actual registered official page visit; no attempt to fetch any full edition.
        targets=read(base/"official-previews.json")["albums"]
        work=[{"id":a["id"],"title":a["title"],"url":a["source"],"official_source":True}
              for a in targets if a.get("publisher")=="DJAWA" and a.get("model")=="mimmi"]
        with requests.Session() as session:fresh=compare_registered("mimmi",work,session,budget=1)
        print("S28_LIVE",json.dumps({"search_queries":0,"visited_pages":fresh["visited_pages"],
              "work_pages_confirmed":fresh["work_pages_confirmed"],"editions_checked":len(entries),
              "complete_editions":sum(r["complete"] for r in entries),
              "registered_visible":sum(r["registered_visible"] for r in entries),
              "decoded_verified_in_checkout":sum(r["decoded_verified"] for r in entries),
              "new_sha":0,"gallery_displayed":0}),flush=True)
