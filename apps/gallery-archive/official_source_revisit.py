#!/usr/bin/env python3
"""S20: re-explore only explicitly registered first-party catalogue origins."""
from __future__ import annotations
import argparse
from collections import Counter
import json
import re
import unicodedata
from urllib.parse import urlsplit
import requests
from bs4 import BeautifulSoup
from official_reverse_queue import ROOT, read
from official_dynamic_discovery import BOUNDARY

PUBLIC_STATUS = {"public_samples_only_purchase_required_for_full_edition",
                 "public_title_only_no_full_file_access",
                 "official_public_samples_not_complete_magazine",
                 "public_profile_product_metadata_only_no_full_file_access"}
HOSTS = {"DJAWA":{"djawaphoto.com","www.djawaphoto.com"},
         "CTEE":{"ctee.kr"},
         "CRAZY GIANT":{"crazygiant.imweb.me"}}


def canonical(url, publisher):
    try:
        u=urlsplit(url)
        if (u.scheme=="https" and u.hostname in HOSTS.get(publisher,set())
                and not u.username and not u.password and u.port in (None,443)
                and not u.fragment):
            return url
    except (TypeError,ValueError):
        pass
    return None


def new_sources(records, known_hosts, blocked_hosts=()):
    known, blocked=set(known_hosts),set(blocked_hosts)
    out={}
    for row in records:
        if row.get("official_source") is not True or row.get("access_status") not in PUBLIC_STATUS:
            continue
        url=canonical(row.get("url"),row.get("publisher"))
        title=row.get("title")
        if not url or not isinstance(title,str) or not title.strip():
            continue
        host=urlsplit(url).hostname
        if host in known or host in blocked:
            continue
        out.setdefault(host,{})[url]=row
    # Prioritize publicly offered sample catalogues over title-only SKUs.
    return [row for group in out.values() for row in sorted(group.values(),
          key=lambda r:(r["access_status"]!="official_public_samples_not_complete_magazine",r["url"]))]


def norm(s):
    return re.sub(r"[^\w]+","",unicodedata.normalize("NFKC",s).casefold())


def revisit(records, known_hosts, session, blocked_hosts=(), budget=4):
    if type(budget) is not int or not 1<=budget<=10:
        raise ValueError("INVALID_BUDGET")
    queue=new_sources(records,known_hosts,blocked_hosts)
    results=Counter()
    visited_hosts=set()
    visited=confirmed=0
    for row in queue:
        if visited>=budget:
            break
        url=row["url"]
        host=urlsplit(url).hostname
        if host in visited_hosts:
            continue
        visited_hosts.add(host)
        visited+=1
        try:
            with session.get(url,allow_redirects=False,stream=True,timeout=(8,15),
                             headers={"Accept":"text/html"}) as response:
                status=response.status_code
                if status!=200:
                    results["http_"+str(status)]+=1
                    continue
                if response.url!=url or "text/html" not in response.headers.get("Content-Type","").lower():
                    results["not_exact_html"]+=1
                    continue
                buf=bytearray()
                for chunk in response.iter_content(64*1024):
                    buf.extend(chunk)
                    if len(buf)>2_000_000:
                        break
                if len(buf)>2_000_000:
                    results["html_limit"]+=1
                    continue
                soup=BeautifulSoup(bytes(buf),"html.parser")
                if BOUNDARY.search(soup.get_text(" ",strip=True)):
                    results["access_boundary"]+=1
                    continue
                title=norm(row["title"])
                headings=norm(" ".join(x.get_text(" ",strip=True) for x in soup.select("title,h1,h2")))
                if title and title in headings:
                    confirmed+=1
                    results["official_work_header_confirmed"]+=1
                else:
                    results["title_unverified"]+=1
        except requests.RequestException:
            results["network_error"]+=1
    return {"registered_new_hosts":len({urlsplit(r["url"]).hostname for r in queue}),
            "visited_pages":visited,"work_pages_confirmed":confirmed,
            "photo_url_candidates":0,"new_sha":0,"gallery_displayed":0,
            "statuses":dict(results)}


def test_s20_revisit_registered_new_sources():
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from threading import Thread
    status="official_public_samples_not_complete_magazine"
    def row(p,url,official=True):
        return {"publisher":p,"url":url,"official_source":official,
                "access_status":status,"title":"Fixture work"}
    records=[row("DJAWA","https://djawaphoto.com/portfolio/known/"),
      row("CTEE","https://ctee.kr/item/store/1"),row("CTEE","https://ctee.kr/item/store/2"),
      row("CRAZY GIANT","https://crazygiant.imweb.me/fixture"),
      row("CTEE","https://mirror.example.com/reposted"),
      row("CTEE","https://ctee.kr/item/store/3",False)]
    requests_seen=[]
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests_seen.append(self.path)
            if self.path.startswith("/crazygiant"):
                self.send_response(403)
                self.end_headers()
                return
            body=b"<title>Fixture work</title>"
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
            p=urlsplit(url)
            assert p.hostname in {"ctee.kr","crazygiant.imweb.me"}
            r=super().get(f"http://127.0.0.1:{server.server_port}/"+p.hostname+p.path,**kw)
            r.url=url
            return r
    try:
        with LocalSession() as session:
            result=revisit(records,{"djawaphoto.com"},session)
            result2=revisit(records,{"djawaphoto.com"},session,{"crazygiant.imweb.me"})
        assert (result["registered_new_hosts"],result["visited_pages"],result["work_pages_confirmed"])==(2,2,1),result
        assert result["statuses"]=={"official_work_header_confirmed":1,"http_403":1},result
        assert result2["visited_pages"]==1 and len(requests_seen)==3,requests_seen
        print("S20_FIXTURE",json.dumps({"test":"test_s20_revisit_registered_new_sources",
              **result,"blocked_host_revisit":0}),flush=True)
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--live",action="store_true")
    args=p.parse_args()
    test_s20_revisit_registered_new_sources()
    if args.live:
        records=read(ROOT/"yui-gallery"/"publisher-catalogue.json")["works"]
        with requests.Session() as session:
            result=revisit(records,{"djawaphoto.com","www.djawaphoto.com"},session,budget=2)
        print("S20_LIVE",json.dumps({"search_queries":0,**result}),flush=True)
