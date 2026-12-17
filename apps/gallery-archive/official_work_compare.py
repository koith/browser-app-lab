#!/usr/bin/env python3
"""S23: independently recorded publisher title + model + edition comparison."""
from __future__ import annotations
import argparse
import json
import re
from collections import Counter
import requests
from bs4 import BeautifulSoup
from official_sample_recovery import _publisher_page
from official_reverse_queue import ROOT,read
from official_dynamic_discovery import BOUNDARY
from collector_v2_strategy import verify_identity,normalize

MARKER=re.compile(r"\b(part|vol(?:ume)?|series|chapter)\s*[.\-:]?\s*(\d+)\b",re.I)


def exact_work(html,work,model):
    soup=BeautifulSoup(html,"html.parser")
    if BOUNDARY.search(soup.get_text(" ",strip=True)):
        return False,"access_boundary"
    ok,reason=verify_identity(html,work,model)
    if not ok:
        return ok,reason
    def marks(text):
        return {(re.sub(r"^volume$","vol",k.casefold()),int(n)) for k,n in MARKER.findall(text)}
    required=marks(work["title"])
    heading=" ".join(n.get_text(" ",strip=True) for n in soup.select("title,h1,h2"))
    if required and not required.issubset(marks(heading)):
        return False,"different_numbered_edition"
    # If an explicit marker occurs for the same type with a different number,
    # do not accept a mixed heading/recommendation as an edition match.
    if any(k==a and n!=b for k,n in required for a,b in marks(heading)):
        return False,"ambiguous_numbered_edition"
    return True,"exact_model_and_edition"


def compare_registered(model,works,session,budget=2):
    if type(budget) is not int or not 1<=budget<=10:
        raise ValueError("INVALID_WORK_BUDGET")
    results=Counter();visited=confirmed=0;seen=set()
    for work in works:
        url=work.get("url")
        if work.get("official_source") is not True or not _publisher_page(url) or url in seen:
            continue
        if visited>=budget:
            break
        seen.add(url);visited+=1
        try:
            with session.get(url,allow_redirects=False,stream=True,timeout=(8,15),headers={"Accept":"text/html"}) as r:
                if r.status_code!=200:
                    results["http_"+str(r.status_code)]+=1
                    if r.status_code in (401,403,429): break
                    continue
                if r.url!=url or "text/html" not in r.headers.get("Content-Type","").lower():
                    results["not_exact_html"]+=1;continue
                buf=bytearray()
                for chunk in r.iter_content(64*1024):
                    buf.extend(chunk)
                    if len(buf)>2_000_000:break
                if len(buf)>2_000_000:
                    results["html_limit"]+=1;continue
                ok,reason=exact_work(buf.decode(r.encoding or "utf-8",errors="replace"),work,model)
                results[reason]+=1;confirmed+=int(ok)
                if reason=="access_boundary":break
        except requests.RequestException:
            results["network_error"]+=1
    return {"search_queries":0,"visited_pages":visited,"work_pages_confirmed":confirmed,
            "statuses":dict(results),"photo_url_candidates":0,"new_sha":0,"gallery_displayed":0}


def test_s23_exact_work_edition():
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from threading import Thread
    from urllib.parse import urlsplit
    base="https://djawaphoto.com/portfolio/"
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.endswith("/wrong-edition/"):
                html="<title>Fixture Work Part 1</title><article>Yui</article>"
            elif self.path.endswith("/wrong-model/"):
                html="<title>Fixture Work Part 2</title><nav>Yui</nav><article>Mimmi</article>"
            elif self.path.endswith("/blocked/"):
                html="<title>Fixture Work Part 2</title><article>Yui Login to view more</article>"
            else:
                html="<title>Fixture Work Part 2</title><article>Yui</article>"
            body=html.encode();self.send_response(200);self.send_header("Content-Type","text/html")
            self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def log_message(self,*_):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    class LocalSession(requests.Session):
        def get(self,url,**kw):
            assert _publisher_page(url)
            r=super().get(f"http://127.0.0.1:{server.server_port}"+urlsplit(url).path,**kw)
            r.url=url;return r
    try:
        works=[{"id":"fixture","title":"Fixture Work Part 2","official_source":True,"url":base+p+"/"}
               for p in ("good","wrong-edition","wrong-model","blocked")]
        with LocalSession() as session:
            result=compare_registered("yui",works,session,budget=4)
        assert (result["visited_pages"],result["work_pages_confirmed"])==(4,1),result
        assert result["statuses"]=={"exact_model_and_edition":1,"different_numbered_edition":1,
                    "model_not_proven_in_article":1,"access_boundary":1},result
        print("S23_FIXTURE",json.dumps({"test":"test_s23_exact_work_edition",**result}),flush=True)
    finally:
        server.shutdown();thread.join();server.server_close()


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--live",action="store_true");args=p.parse_args()
    test_s23_exact_work_edition()
    if args.live:
        records=read(ROOT/"yui-gallery"/"publisher-catalogue.json")["works"]
        works=[{**r,"id":url_id} for r in records if r.get("official_source") is True
               and _publisher_page(r.get("url")) for url_id in [r["url"].rstrip("/").split("/")[-1]]]
        with requests.Session() as session:
            print("S23_LIVE",json.dumps(compare_registered("yui",works,session,budget=1)),flush=True)
