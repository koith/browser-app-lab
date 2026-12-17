#!/usr/bin/env python3
"""S19: visit only permitted reverse-result work pages; metadata, not acquisition."""
from __future__ import annotations
from collections import Counter
import json
import argparse
import requests
from official_reverse_queue import ROOT, read, official_queue, scan
from official_sample_recovery import _publisher_page
from official_dynamic_discovery import scoped_html

MAX_HTML = 2_000_000


def visit_results(model, urls, session, budget=30):
    if model not in ("yui","mimmi") or type(budget) is not int or not 1 <= budget <= 30:
        raise ValueError("INVALID_VISIT_BUDGET_OR_MODEL")
    seen, photos, statuses = set(), set(), Counter()
    confirmed_urls = []
    visited = verified = rejected = 0
    for url in urls:
        if not _publisher_page(url):
            rejected += 1
            continue
        if url in seen:
            continue
        if visited >= budget:
            break
        seen.add(url)
        visited += 1
        try:
            with session.get(url, timeout=(8,15), allow_redirects=False, stream=True,
                             headers={"Accept":"text/html"}) as response:
                status = response.status_code
                if status != 200:
                    statuses["http_"+str(status)] += 1
                    if status in (401,403,429):
                        break
                    continue
                if response.url != url or "text/html" not in response.headers.get("Content-Type","").lower():
                    statuses["not_exact_html"] += 1
                    continue
                body = bytearray()
                for chunk in response.iter_content(64*1024):
                    body.extend(chunk)
                    if len(body) > MAX_HTML:
                        break
                if len(body) > MAX_HTML:
                    statuses["html_limit"] += 1
                    continue
                _, found, status = scoped_html(body.decode(response.encoding or "utf-8",errors="replace"),url,model)
                statuses[status] += 1
                if status == "ok":
                    verified += 1
                    confirmed_urls.append(url)
                    photos.update(found)
                elif status == "access_boundary":
                    break
        except requests.RequestException:
            statuses["network_error"] += 1
    return {"visited_pages":visited,"work_pages_confirmed":verified,
            "photo_url_candidates":len(photos),"rejected_nonofficial":rejected,
            "statuses":dict(statuses),"confirmed_urls":confirmed_urls,"new_sha":0,"gallery_displayed":0}


def test_s19_visit_permitted_results():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    from urllib.parse import urlsplit
    origin = "https://djawaphoto.com"
    good, wrong, redirect, blocked = [origin+"/portfolio/"+x+"/" for x in ("good","wrong","redirect","blocked")]
    requests_seen = []
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests_seen.append(self.path)
            if self.path.endswith("/redirect/"):
                self.send_response(302)
                self.send_header("Location","https://mirror.example.com/pay")
                self.end_headers()
                return
            if self.path.endswith("/blocked/"):
                self.send_response(403)
                self.end_headers()
                return
            name = "Yui" if self.path.endswith("/good/") else "Mimmi"
            html = (f"<title>{name}</title><article><h1>{name}</h1>"
                    '<img src="/wp-content/uploads/2026/11/approved.jpg">'
                    '<aside><img src="/wp-content/uploads/2026/11/other.jpg"></aside>'
                    '<img src="https://mirror.example.com/unapproved.jpg"></article>').encode()
            self.send_response(200)
            self.send_header("Content-Type","text/html")
            self.send_header("Content-Length",str(len(html)))
            self.end_headers()
            self.wfile.write(html)
        def log_message(self,*_):
            pass
    server = ThreadingHTTPServer(("127.0.0.1",0),Handler)
    thread = Thread(target=server.serve_forever,daemon=True)
    thread.start()
    class LoopbackSession(requests.Session):
        def get(self,url,**kw):
            assert _publisher_page(url)
            response = super().get(f"http://127.0.0.1:{server.server_port}"+urlsplit(url).path,**kw)
            response.url = url
            return response
    try:
        with LoopbackSession() as session:
            result = visit_results("yui",["https://mirror.example.com/pay",good,good,wrong,redirect,blocked,good],session)
        assert result["visited_pages"] == 4 and result["work_pages_confirmed"] == 1, result
        assert result["photo_url_candidates"] == 1 and result["rejected_nonofficial"] == 1, result
        assert result["statuses"] == {"ok":1,"identity_unverified":1,"http_302":1,"http_403":1}, result
        assert len(requests_seen) == 4 and all("/portfolio/" in p for p in requests_seen), requests_seen
        print("S19_FIXTURE",json.dumps({"test":"test_s19_visit_permitted_results",**result}),flush=True)
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true")
    args=parser.parse_args()
    test_s19_visit_permitted_results()
    if args.live:
        with requests.Session() as session:
            for model in ("mimmi","yui"):
                base = ROOT/(model+"-gallery")
                queue=official_queue(model,read(base/"owner-index.json"),
                       read(base/"official-previews.json",{}), read(base/"stored-albums.json"),
                       read(base/"identity-exclusions.json"))
                search=scan(queue,session,budget=1)
                result=visit_results(model,search["candidates"],session)
                print("S19_LIVE",json.dumps({"model":model,"search_queries":search["search_queries"],
                    "candidate_pages":search["candidate_pages"],"search_statuses":search["statuses"],**result}),flush=True)
                if any(k in search["statuses"] or k in result["statuses"] for k in
                       ("http_401","http_403","http_429","captcha_not_bypassed","access_boundary")):
                    break


if __name__ == "__main__":
    main()
