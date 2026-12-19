#!/usr/bin/env python3
"""Scheduled, bounded continuation of the durable S18/S22 queue."""
from collections import Counter
from pathlib import Path
import argparse,json,time,tempfile
import requests
from official_reverse_queue import ROOT,official_queue,read
from official_resume import load_checkpoint,resume,initial,BOUNDARY
from official_lead_ledger import store

def drain(state, queues, session, path, pause=time.sleep, budget=3):
    if budget not in (3,10,30):raise ValueError('INVALID_STAGE_BUDGET')
    results={}
    attempted_urls=state.setdefault("attempted_urls",{})
    covered=state.setdefault("covered_duplicate_url_sha",{})
    all_urls={u for urls in attempted_urls.values() for u in urls}
    total=0
    for model,queue in queues.items():
        known=set(state["attempted"][model])
        urls=attempted_urls.setdefault(model,[])
        for row in queue:
            if row["sha256"] in known and row["public_image_url"] not in urls:
                urls.append(row["public_image_url"]);all_urls.add(row["public_image_url"])
        duplicates=covered.setdefault(model,[])
        before=len({r["sha256"] for r in queue}-known-set(duplicates))
        n=0;statuses=Counter()
        while total<budget and not state["engine_blocked"]:
            known=set(state["attempted"][model])
            pending=[r for r in queue if r["sha256"] not in known|set(duplicates)]
            if not pending:break
            r=pending[0]
            if r["public_image_url"] in all_urls:
                duplicates.append(r["sha256"]);continue
            if total:pause(4)
            result=resume(model,[r],state,session,1)
            if not result["search_queries"]:break
            n+=1;total+=1;statuses.update(result["statuses"])
            urls.append(r["public_image_url"]);all_urls.add(r["public_image_url"])
            state.setdefault("reverse_official_leads",[])
            state["reverse_official_leads"]=sorted(set(state["reverse_official_leads"])|set(result["candidates"]))
            store(path,state)
            if load_checkpoint(path).get("reverse_official_leads") != state["reverse_official_leads"]:
                raise ValueError("REVERSE_LEAD_READBACK_MISMATCH")
        pending=[r for r in queue if r["sha256"] not in set(state["attempted"][model])|set(duplicates)]
        state.setdefault("pending",{})[model]=pending
        results[model]={"before":before,"processed":n,"remaining":len(pending),"statuses":dict(statuses),
                        "duplicate_url_covered":before-n-len(pending),"engine_blocked":state["engine_blocked"]}
    store(path,state)
    return results

def staged_drain(state, queues, session, path, pause=time.sleep, runner=drain):
    reports=[]
    for budget in (3,10,30):
        if state["engine_blocked"]:break
        if reports:pause(4)
        result=runner(state,queues,session,path,pause,budget=budget)
        statuses=Counter()
        for row in result.values():statuses.update(row["statuses"])
        processed=sum(row["processed"] for row in result.values())
        blocked=sum(statuses[k] for k in BOUNDARY)
        report={"budget":budget,"processed":processed,"results_found":statuses["leads_found"],
                "blocked":blocked,"remaining":sum(row["remaining"] for row in result.values()),
                "statuses":dict(statuses)}
        reports.append(report)
        if blocked or state["engine_blocked"]:
            state["reverse_budget"]=reports[-2]["budget"] if len(reports)>1 else 3
        elif processed==budget and set(statuses)<= {"leads_found","no_readable_public_matches"}:
            state["reverse_budget"]=budget
        state["reverse_stage_reports"]=reports
        store(path,state)
        print("REVERSE_STAGE",json.dumps(report),flush=True)
        if blocked or state["engine_blocked"] or processed!=budget or set(statuses)-{"leads_found","no_readable_public_matches"}:break
    return reports

def test_staged_drain():
    with tempfile.TemporaryDirectory() as d:
        for block_at,expected in [(None,[3,10,30]),(10,[3,10]),(30,[3,10,30])]:
            state=initial()
            def fake(s,q,session,path,pause,budget):
                blocked=budget==block_at
                s["engine_blocked"]=blocked
                return {"mimmi":{"processed":1 if blocked else budget,"remaining":100,
                         "statuses":{"http_429":1} if blocked else {"leads_found":budget}}}
            reports=staged_drain(state,{},None,Path(d)/"stage.json",lambda _:None,fake)
            assert [r["budget"] for r in reports]==expected
            assert state["reverse_budget"]==(3 if block_at==10 else 10 if block_at==30 else 30)

def test_reverse_drain():
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from threading import Thread
    from urllib.parse import urlsplit,parse_qs
    base="https://djawaphoto.com"
    queue=[{"model":"mimmi","sha256":f"{i:064x}","source":base+"/portfolio/fixture/",
            "public_image_url":base+f"/wp-content/uploads/2026/11/fixture-{i}.jpg"} for i in range(5)]
    received=[];pauses=[]
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            u=parse_qs(urlsplit(self.path).query)["url"][0];received.append(u)
            self.send_response(403 if u.endswith("fixture-3.jpg") else 200)
            self.send_header("Content-Type","text/html");self.end_headers()
            if u.endswith("fixture-0.jpg"):
                self.wfile.write(b'<a href="https://djawaphoto.com/portfolio/fixture/">Official fixture</a>')
            elif u.endswith("fixture-1.jpg"):
                self.wfile.write(b'<a href="https://example.com/unrelated">Unrelated</a>')
            elif not u.endswith("fixture-3.jpg"):self.wfile.write(b'<html><body>No matches</body></html>')
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler);thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    class Local(requests.Session):
        def get(self,url,**kw):
            assert url=="https://yandex.com/images/search"
            return super().get(f"http://127.0.0.1:{server.server_port}/search",**kw)
    try:
        with tempfile.TemporaryDirectory() as d, Local() as session:
            path=Path(d)/"state.json";queues={"mimmi":queue,"yui":[]}
            a=drain(initial(),queues,session,path,pauses.append)
            assert a["mimmi"]["statuses"]=={"leads_found":1,"no_readable_public_matches":2}
            assert load_checkpoint(path)["reverse_official_leads"]==[base+"/portfolio/fixture/"]
            b=drain(load_checkpoint(path),queues,session,path,pauses.append)
            c=drain(load_checkpoint(path),queues,session,path,pauses.append)
            assert [x["mimmi"]["processed"] for x in (a,b,c)]==[3,1,0]
            assert c["mimmi"]["remaining"]==1 and c["mimmi"]["engine_blocked"]
            assert pauses==[4,4] and len(set(received))==4
            print("REVERSE_DRAIN_FIXTURE",json.dumps({"requests_per_run":[3,1,0],"duplicate_requests":0,"intervals":pauses,"remaining_after_boundary":1}),flush=True)
    finally:server.shutdown();thread.join();server.server_close()

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--live",action="store_true");a=p.parse_args()
    test_reverse_drain()
    test_staged_drain()
    if a.live:
        path=ROOT.parent/"docs/gallery-archive/official-reverse-checkpoint.json"
        state=load_checkpoint(path);queues={}
        for model in ("mimmi","yui"):
            base=ROOT/(model+"-gallery")
            queues[model]=official_queue(model,read(base/"owner-index.json"),read(base/"official-previews.json",{}),
                read(base/"stored-albums.json"),read(base/"identity-exclusions.json"))
        with requests.Session() as session:
            print("REVERSE_DRAIN_LIVE",json.dumps(drain(state,queues,session,path)),flush=True)
