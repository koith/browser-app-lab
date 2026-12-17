#!/usr/bin/env python3
"""S21: idempotent accumulation of confirmed official work-page leads."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import tempfile
import requests
from official_sample_recovery import _publisher_page
from official_result_visit import visit_results
from official_dynamic_discovery import YUI_WORK


def empty():
    return {"schema_version":1,"leads":[]}


def merge_leads(state,model,result):
    if model not in ("mimmi","yui") or state.get("schema_version")!=1:
        raise ValueError("INVALID_LEAD_SCHEMA")
    indexed={}
    for row in state["leads"]:
        key=(row["model"],row["url"])
        if key in indexed or key[0] not in ("mimmi","yui") or not _publisher_page(key[1]):
            raise ValueError("INVALID_STORED_LEAD")
        indexed[key]=row
    urls=result["confirmed_urls"]
    if len(set(urls))!=result["work_pages_confirmed"] or len(urls)!=len(set(urls)):
        raise ValueError("INCONSISTENT_VISIT_EVIDENCE")
    added=0
    for url in urls:
        if not _publisher_page(url):
            raise ValueError("NON_OFFICIAL_LEAD")
        key=(model,url)
        if key not in indexed:
            indexed[key]={"model":model,"url":url,"evidence":"official_work_page_model_confirmed"}
            added+=1
    return {"schema_version":1,"leads":[indexed[k] for k in sorted(indexed)]},added


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).exists() else empty()


def store(path,state):
    p=Path(path)
    p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=p.parent,delete=False) as f:
        json.dump(state,f,ensure_ascii=False,indent=2)
        f.write("\n")
        tmp=Path(f.name)
    tmp.replace(p)


def test_s21_accumulate_idempotent_leads():
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from threading import Thread
    from urllib.parse import urlsplit
    base="https://djawaphoto.com/portfolio/"
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            name="Mimmi" if self.path.endswith("/wrong/") else "Yui"
            body=f"<title>{name}</title><article>{name}</article>".encode()
            self.send_response(200)
            self.send_header("Content-Type","text/html")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def log_message(self,*_): pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    thread=Thread(target=server.serve_forever,daemon=True)
    thread.start()
    class LocalSession(requests.Session):
        def get(self,url,**kw):
            assert _publisher_page(url)
            r=super().get(f"http://127.0.0.1:{server.server_port}"+urlsplit(url).path,**kw)
            r.url=url
            return r
    try:
        with tempfile.TemporaryDirectory() as d,LocalSession() as session:
            p=Path(d)/"leads.json"
            first=visit_results("yui",[base+"first/",base+"wrong/"],session)
            state,added=merge_leads(load(p),"yui",first)
            store(p,state)
            second=visit_results("yui",[base+"first/",base+"second/","https://mirror.example.com/x"],session)
            state,added2=merge_leads(load(p),"yui",second)
            store(p,state)
            state,added3=merge_leads(load(p),"yui",second)
            assert (added,added2,added3,len(state["leads"]))==(1,1,0,2),state
            assert all(_publisher_page(r["url"]) for r in state["leads"])
            print("S21_FIXTURE",json.dumps({"test":"test_s21_accumulate_idempotent_leads",
                  "first_added":added,"second_added":added2,"repeat_added":added3,
                  "persisted_leads":len(state["leads"])}),flush=True)
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--live",action="store_true")
    p.add_argument("--state",default="docs/gallery-archive/official-source-leads.json")
    p.add_argument("--out",default="/tmp/gallery-official-leads.json")
    args=p.parse_args()
    test_s21_accumulate_idempotent_leads()
    if args.live:
        with requests.Session() as session:
            result=visit_results("yui",[YUI_WORK],session,budget=1)
        state,added=merge_leads(load(args.state),"yui",result)
        store(args.out,state)
        print("S21_LIVE",json.dumps({"search_queries":0,**result,
              "added_leads":added,"persisted_leads":len(state["leads"])}),flush=True)
