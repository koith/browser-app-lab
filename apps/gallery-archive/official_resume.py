#!/usr/bin/env python3
"""S22: resume official reverse queue from durable attempted IDs with access stop."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import tempfile
import requests
from official_reverse_queue import ROOT,SHA,official_queue,read,scan
from official_lead_ledger import store

BOUNDARY={"http_401","http_403","http_429","captcha_not_bypassed"}


def initial():
    return {"schema_version":1,"attempted":{"mimmi":[],"yui":[]},"engine_blocked":False}


def load_checkpoint(path):
    x=read(Path(path),initial())
    if x.get("schema_version")!=1 or type(x.get("engine_blocked")) is not bool or set(x.get("attempted",{}))!={"mimmi","yui"}:
        raise ValueError("INVALID_CHECKPOINT")
    for ids in x["attempted"].values():
        if not isinstance(ids,list) or len(ids)!=len(set(ids)) or any(not SHA.fullmatch(str(s)) for s in ids):
            raise ValueError("INVALID_ATTEMPTED_SHA")
    return x


def resume(model,queue,state,session,budget):
    if any(r["model"]!=model for r in queue):
        raise ValueError("WRONG_QUEUE_MODEL")
    existing=set(state["attempted"][model])
    if state["engine_blocked"]:
        return {"eligible_sha":len(queue),"search_queries":0,"visited_pages":0,
                "candidate_pages":0,"new_sha":0,"gallery_displayed":0,
                "remaining":len({r["sha256"] for r in queue}-existing),
                "statuses":{"prior_access_boundary":1},"attempted":sorted(existing)}
    result=scan(queue,session,attempted=existing,budget=budget)
    state["attempted"][model]=result["attempted"]
    if BOUNDARY.intersection(result["statuses"]):
        state["engine_blocked"]=True
    return result


def test_s22_resume_and_stop_on_block():
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from threading import Thread
    from urllib.parse import urlsplit,parse_qs
    origin="https://djawaphoto.com/portfolio/fixture/"
    queue=[{"model":"mimmi","sha256":f"{i:064x}","source":origin,
            "public_image_url":f"https://djawaphoto.com/wp-content/uploads/2026/11/fixture-{i}.jpg"}
            for i in range(4)]
    received=[]
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            url=parse_qs(urlsplit(self.path).query)["url"][0]
            received.append(url)
            if url.endswith("fixture-2.jpg"):
                self.send_response(403);self.end_headers();return
            body=f'<a href="{origin}">Official work</a>'.encode()
            self.send_response(200);self.send_header("Content-Type","text/html")
            self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def log_message(self,*_): pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    class LocalSession(requests.Session):
        def get(self,url,**kw):
            assert url=="https://yandex.com/images/search"
            return super().get(f"http://127.0.0.1:{server.server_port}/search",**kw)
    try:
        with tempfile.TemporaryDirectory() as d,LocalSession() as session:
            path=Path(d)/"progress.json"
            state=load_checkpoint(path)
            first=resume("mimmi",queue,state,session,2);store(path,state)
            state=load_checkpoint(path)
            second=resume("mimmi",queue,state,session,2);store(path,state)
            state=load_checkpoint(path)
            third=resume("mimmi",queue,state,session,2)
            assert (first["search_queries"],second["search_queries"],third["search_queries"])==(2,1,0)
            assert second["statuses"]=={"http_403":1} and state["engine_blocked"]
            assert len(received)==len(set(received))==3 and third["remaining"]==1
            print("S22_FIXTURE",json.dumps({"test":"test_s22_resume_and_stop_on_block",
                  "initial_queries":2,"resumed_queries":1,"after_block_queries":0,
                  "duplicate_queries":0,"remaining_unattempted":1}),flush=True)
    finally:
        server.shutdown();thread.join();server.server_close()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--live",action="store_true")
    p.add_argument("--state",default="docs/gallery-archive/official-reverse-checkpoint.json")
    p.add_argument("--out",default="/tmp/gallery-official-checkpoint.json")
    args=p.parse_args()
    test_s22_resume_and_stop_on_block()
    if args.live:
        state=load_checkpoint(args.state)
        with requests.Session() as session:
            for model in ("mimmi","yui"):
                base=ROOT/(model+"-gallery")
                queue=official_queue(model,read(base/"owner-index.json"),read(base/"official-previews.json",{}),
                     read(base/"stored-albums.json"),read(base/"identity-exclusions.json"))
                result=resume(model,queue,state,session,1)
                store(args.out,state)
                print("S22_LIVE",json.dumps({"model":model,**{k:v for k,v in result.items()
                      if k not in {"candidates","attempted"}}}),flush=True)
        print("S22_CHECKPOINT",json.dumps(state),flush=True)
