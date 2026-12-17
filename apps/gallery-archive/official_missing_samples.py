#!/usr/bin/env python3
"""S24: missing officially recorded sample URLs, excluding hidden identities.
A gap is evidence for further verification, never permission to fetch paid cuts.
"""
from __future__ import annotations
from collections import Counter,defaultdict
import argparse,json
import requests
from official_reverse_queue import ROOT,SHA,read
from official_sample_recovery import _publisher_page,_publisher_photo
from official_work_compare import compare_registered


def missing_samples(owner,official,excluded,model):
    if owner.get("model")!=model or official.get("model",{}).get("id")!=model:
        raise ValueError("WRONG_MODEL")
    hidden=set(excluded.get("excluded_image_sha256",[]))
    hidden_albums=set(excluded.get("excluded_album_ids",[]))
    hidden_urls=set(excluded.get("excluded_source_urls",[]))
    all_saved=defaultdict(set)
    for album in owner.get("albums",[]):
        if album["id"] in hidden_albums:continue
        for p in album.get("images",[]):
            sha=p.get("sha256")
            if SHA.fullmatch(str(sha)) and sha not in hidden and type(p.get("bytes")) is int and p["bytes"]>1024:
                all_saved[sha].add(album["id"])
    status=Counter();groups=defaultdict(set);missing=[]
    for album in official.get("albums",[]):
        aid=album["id"];source=album.get("source")
        if album.get("model")!=model or album.get("publisher")!="DJAWA" or not _publisher_page(source):
            continue
        for p in album.get("samples",[]):
            url=p.get("url");sha=p.get("sha256")
            if (p.get("hosting")=="official_publisher" and _publisher_photo(url)
                and SHA.fullmatch(str(sha)) and type(p.get("bytes")) is int and 4500<=p["bytes"]<=35_000_000
                and type(p.get("width")) is int and type(p.get("height")) is int
                and min(p["width"],p["height"])>=280):
                groups[(aid,source,url)].add(sha)
    for (aid,source,url),variants in groups.items():
        if aid in hidden_albums or url in hidden_urls or source in hidden_urls:
            status["excluded"]+=1;continue
        visible=variants-hidden
        if any(aid in all_saved.get(sha,()) for sha in visible):
            status["already_in_work"]+=1
        elif any(sha in all_saved for sha in visible):
            status["already_elsewhere"]+=1
        elif variants & hidden:
            status["excluded"]+=1
        else:
            status["missing_recorded_sample"]+=1
            missing.append({"album_id":aid,"source":source,"url":url,"variant_sha_count":len(variants)})
    return {"official_sample_groups":len(groups),"statuses":dict(status),"missing_candidates":len(missing),
            "new_sha":0,"gallery_displayed":0}


def test_s24_missing_sample_groups():
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from threading import Thread
    base="https://djawaphoto.com";source=base+"/portfolio/fixture/"
    def sample(n,name):
        return {"sha256":f"{n:064x}","url":base+"/wp-content/uploads/2026/11/"+name+".jpg",
                "hosting":"official_publisher","width":600,"height":800,"bytes":5000}
    rows=[sample(1,"stored"),sample(2,"stored"),sample(3,"missing"),sample(4,"hidden"),
          sample(5,"elsewhere"),{**sample(6,"not-official"),"url":"https://mirror.example.com/photo.jpg"}]
    payload={"model":{"id":"mimmi"},"albums":[{"model":"mimmi","id":"work","publisher":"DJAWA","source":source,"samples":rows}]}
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body=json.dumps(payload).encode();self.send_response(200);self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def log_message(self,*_):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler);thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        official=requests.get(f"http://127.0.0.1:{server.server_port}/catalogue",timeout=5).json()
        owner={"model":"mimmi","albums":[{"id":"work","images":[rows[0]]},{"id":"elsewhere","images":[rows[4]]}]}
        excluded={"excluded_image_sha256":[rows[3]["sha256"]]}
        result=missing_samples(owner,official,excluded,"mimmi")
        assert result["official_sample_groups"]==4 and result["missing_candidates"]==1,result
        assert result["statuses"]=={"already_in_work":1,"missing_recorded_sample":1,"excluded":1,"already_elsewhere":1},result
        print("S24_FIXTURE",json.dumps({"test":"test_s24_missing_sample_groups",**result}),flush=True)
    finally:
        server.shutdown();thread.join();server.server_close()


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--live",action="store_true");args=p.parse_args()
    test_s24_missing_sample_groups()
    if args.live:
        base=ROOT/"mimmi-gallery";official=read(base/"official-previews.json")
        result=missing_samples(read(base/"owner-index.json"),official,read(base/"identity-exclusions.json"),"mimmi")
        works=[{"id":a["id"],"url":a["source"],"title":a["title"],"official_source":True}
               for a in official["albums"] if a.get("publisher")=="DJAWA" and a.get("model")=="mimmi"]
        with requests.Session() as session:
            freshness=compare_registered("mimmi",works,session,budget=1)
        print("S24_LIVE",json.dumps({"model":"mimmi",**result,"search_queries":0,"visited_pages":freshness["visited_pages"],
               "work_pages_confirmed":freshness["work_pages_confirmed"],"freshness_statuses":freshness["statuses"]}),flush=True)
