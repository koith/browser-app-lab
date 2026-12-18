#!/usr/bin/env python3
"""One bounded, joined public-source campaign; no mixed-path activation.

Live execution records input/output units, not success by subprocess exit.
Production persistence is intentionally not invoked from an untrusted PR.
"""
import argparse
from collections import Counter
import hashlib, io, json, tempfile
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, urlencode
import requests
from PIL import Image
from playwright.sync_api import sync_playwright
from official_reverse_queue import ROOT, read, official_queue
from official_sample_recovery import _publisher_page, _publisher_photo
from official_dynamic_discovery import MIMMI_CATALOGUE, inspect, scoped_html
from source_name_ledger import queries, observe
from source_alias_search import hydrate_all_registered_works, load_html, ENGINES, hits_from_html
from source_frontier import run_frontier, read_state
from official_resume import load_checkpoint, resume
from official_result_visit import visit_results
from official_lead_ledger import load as load_leads, merge_leads, store
from official_work_compare import exact_work
from photo_visual_dedupe import WorkVisualIndex, frame_vector, same_frame
from official_dynamic_discovery import publisher_origin

BASE = ROOT.parent
DOC = BASE / "docs/gallery-archive"
SCOPE = {"mimmi":"djawa-janus-scary-lantern-night", "yui":"djawa-privaty-public-samples"}
SEARCH_HOSTS = {urlsplit(x[0]).hostname for x in ENGINES.values()}
BOUNDARY = {"http_401","http_403","http_429","access_boundary"}

def emit(model, stage, incoming, outgoing, unit, **extra):
    print("INTEGRATED",json.dumps(dict(model=model,stage=stage,input=incoming,output=outgoing,unit=unit,**extra)),flush=True)

def permitted_page_request(url,state):
    if _publisher_page(url) or url==MIMMI_CATALOGUE:return True
    if not publisher_origin(url):return False
    p=urlsplit(url)
    row=state["pages"].get(url,{})
    if row.get("origin","").startswith("native:"):
        for form in state["native_forms"].values():
            action=urlsplit(form["action"])
            args=parse_qs(p.query)
            if (p.netloc==action.netloc and p.path==action.path and
                set(args)=={form["field"]} and len(args[form["field"]])==1):
                return True
    return bool(row.get("catalogue") and p.path.startswith("/portfolio-cat/") and not p.query)

def test_integrated_native_request():
    state={"pages":{},"native_forms":{"x":{"action":"https://djawaphoto.com/","field":"s"}}}
    url="https://djawaphoto.com/?s=Mimmi"
    assert not permitted_page_request(url,state)
    state["pages"][url]={"origin":"native:https://djawaphoto.com/portfolio-cat/mimmi/","catalogue":True}
    assert permitted_page_request(url,state)
    assert not permitted_page_request(url+"&password=x",state)
    assert not permitted_page_request("https://evil.example/?s=Mimmi",state)
    print("INTEGRATED_FIXTURE native_observed_GET 1 arbitrary_GET 0",flush=True)

def campaign(model, session, browser, tmp, checkpoint, leads):
    base = ROOT / (model+"-gallery")
    owner=read(base/'owner-index.json')
    official=read(base/'official-previews.json',{})
    public=read(base/'stored-albums.json')
    excluded=read(base/'identity-exclusions.json')
    db = read(ROOT/"gallery-archive/source-names.json")
    hydrate_all_registered_works(db,model,BASE)
    aid = SCOPE[model]
    key = model+":"+aid
    registry = read(base/"public-work-pages.json")
    row = next(a for a in registry["albums"] if a["id"]==aid)
    # The campaign is limited to a documented edition per model; independent
    # search terms are not conditioned on an existing stored photo SHA.
    original = db["works"].get(key,[])
    db["works"] = {key:original or [{"name":row["title"],"source":row["source"],"proof":"registered_existing_work_title"}]}
    query_rows = queries(db,model,aid,cap=None)
    emit(model,"S01-S07",len(db["model_names"][model])+len(db["works"][key]),len(query_rows),"names -> unique terms")
    # Retain names, but remove non-permitted URLs from the page seed lane only.
    for name in db["works"][key]:
        if not _publisher_page(name.get("source")): name["source"]=row["source"] if _publisher_page(row["source"]) else None
    direct = list(dict.fromkeys(u for u in [row["source"],*(row.get("source_pages") or []),
        *(row.get("verified_public_priority_pages") or [])] if _publisher_page(u)))
    if not direct: raise ValueError("NO_PERMITTED_REGISTERED_WORK")
    reg = {"sources":[{"model":model,"id":aid,"url":u,"mode":"single"} for u in direct]}
    if model=="mimmi":reg["sources"].append({"model":model,"id":"official-catalogue","url":MIMMI_CATALOGUE,"mode":"catalogue"})
    state = read_state(None,model)
    cache, blocked, attempts = {},set(),Counter()
    def fetch(sess,url,timeout=8):
        host=urlsplit(url).hostname
        is_search=host in SEARCH_HOSTS
        if not (is_search or permitted_page_request(url,state)):
            attempts["outside_source_scope"]+=1
            return None,"unsafe"
        if host in blocked:
            attempts["prior_access_boundary"]+=1
            return None,"access_boundary"
        if is_search:
            p=urlsplit(url);params=parse_qs(p.query);param=next(iter(params))
            url=p._replace(query=urlencode({param:"site:djawaphoto.com "+params[param][0]})).geturl()
        html,status=load_html(sess,url,timeout)
        attempts[("search:" if is_search else "page:")+status]+=1
        if not is_search and state["pages"].get(url,{}).get("origin","").startswith("native:"):
            attempts["native_http"]+=1
        if status in BOUNDARY:blocked.add(host)
        if html is not None and not is_search:cache[url]=html
        return html,status
    def hits(html, engine):
        raw=list(hits_from_html(html,engine))
        attempts["raw_search_hits"]+=len(raw)
        allowed=[h for h in raw if _publisher_page(h.get("url"))]
        attempts["permitted_search_hits"]+=len(allowed)
        return allowed
    report=run_frontier(db,model,state,registry=reg,reverse={},session=session,
        checkpoint=tmp/(model+"-frontier.json"),report_path=tmp/(model+"-report.json"),
        max_ops=9,seconds=90,fetch=fetch,hits=hits,pause=.2)
    stats=report["frontier"]["operations_this_run"]
    verified=state["verified"].get(key,{})
    emit(model,"S08",len(original),len(db["works"][key]),"name records")
    emit(model,"S09",len(query_rows),sum(v for k,v in attempts.items() if k.startswith("search:")),"terms -> search HTTP requests",
         statuses={k:v for k,v in attempts.items() if k.startswith("search:")})
    emit(model,"S10",stats.get("search_requests",0),sum(r["origin"].startswith("search:") for r in state["pages"].values()),"search jobs -> permitted page leads",raw_hits=attempts["raw_search_hits"],permitted_hits=attempts["permitted_search_hits"])
    emit(model,"S11",len(reg["sources"]),sum(v for k,v in attempts.items() if k.startswith("page:")),"registered seeds -> all actual page requests",
         statuses={k:v for k,v in attempts.items() if k.startswith("page:")})
    emit(model,"S12",len(state["native_forms"]),stats.get("native_search_jobs",0),"observed forms -> queued searches",actual_native_http=attempts["native_http"])
    emit(model,"S13-S14",len(cache),len(verified),"HTML pages -> exact-work frontier matches")
    emit(model,"S15-S16",len(cache),sum(not r["origin"].startswith(("registered:","name-ledger:","search:","native:")) for r in state["pages"].values()),"HTML pages -> observed link jobs")
    # Independent registered origin is an intentional parallel lane, not a
    # fake search hit: a blocked engine cannot strand an accessible publisher.
    candidates={}
    dynamic_pages=0
    for url in dict.fromkeys([*verified,*direct]):
        if url not in cache or urlsplit(url).hostname in blocked:continue
        ok,reason=exact_work(cache[url],{"id":aid,"title":row["title"]},model)
        if not ok:continue
        _,static,status=scoped_html(cache[url],url,model)
        if status!="ok":continue
        context=browser.new_context(accept_downloads=False,service_workers="block")
        try: result,works,photos=inspect(context,url,model,rounds=2)
        finally:context.close()
        dynamic_pages+=1
        if result["status"]=="ok":static.update(photos)
        for photo in static:candidates[photo]=url
    emit(model,"S17",dynamic_pages,len(candidates),"exact work pages -> unique photo URLs")
    queue=official_queue(model,owner,official,public,excluded)
    reverse=resume(model,queue,checkpoint,session,budget=1)
    emit(model,"S18",len(queue),reverse.get("search_queries",0),"eligible SHA -> actual reverse requests",statuses=reverse["statuses"])
    results=visit_results(model,reverse.get("candidates",[]),session,budget=4)
    emit(model,"S19",reverse.get("candidate_pages",0),results["work_pages_confirmed"],"reverse leads -> confirmed work pages",visits=results["visited_pages"])
    # No new third-party host is admitted by the current DJAWA-only adapter.
    emit(model,"S20",0,0,"new approved hosts -> revisits",status="no newly approved host in scope")
    confirmed=sorted(set(candidates.values())|set(results["confirmed_urls"]))
    leads,added=merge_leads(leads,model,{"confirmed_urls":confirmed,"work_pages_confirmed":len(confirmed)})
    emit(model,"S21",len(confirmed),added,"confirmed pages -> new lead records")
    emit(model,"S22",len(queue),reverse["remaining"],"eligible SHA -> remaining checkpoint",attempted=len(checkpoint["attempted"][model]))
    # Reverse results are not automatically the selected edition: reuse exact
    # identity from the same fetched HTML, not a separate unrelated live probe.
    emit(model,"S23",len(confirmed),len(set(candidates.values())),"confirmed pages -> selected exact edition with photo candidates")
    known={p["sha256"] for a in owner["albums"]+public["albums"] for p in a.get("images",[]) if p.get("sha256")}
    hidden=set(excluded.get("excluded_image_sha256",[]))
    recorded={}
    for a in official.get("albums",[]):
        for p in a.get("samples",[]):
            if p.get("sha256") in known|hidden:recorded[p.get("url")]=p["sha256"]
    for a in owner["albums"]+public["albums"]:
        for p in a.get("images",[]):
            if p.get("sha256") in known|hidden and _publisher_photo(p.get("source_url")):recorded[p["source_url"]]=p["sha256"]
    pending=sorted(set(candidates)-set(recorded))
    emit(model,"S24",len(candidates),len(pending),"observed URLs -> not previously recorded",known_urls=len(candidates)-len(pending))
    # Bounded actual read, no inferred URL, redirects, or protected endpoint.
    # Existing URL is NOT counted as SHA-verified solely because it is recorded.
    decoded,new,download_status=0,{},Counter()
    local=next((a for a in public["albums"] if a["id"]==aid),{"id":aid,"images":[]})
    index=WorkVisualIndex(base,local)
    same,upgrades,unverified,novel=0,0,0,0
    vectors=[]
    required={p["sha256"] for a in owner["albums"]+public["albums"] if a["id"]==aid
              for p in a.get("images",[]) if p.get("sha256") and p["sha256"] not in hidden}
    reference_sha={r["sha256"] for r,_,_ in index.entries}
    complete_reference=bool(required) and required.issubset(reference_sha)
    for url in pending[:4]:
        if not _publisher_photo(url) or urlsplit(url).hostname in blocked:continue
        try:
            with session.get(url,allow_redirects=False,stream=True,timeout=(8,15)) as r:
                download_status[str(r.status_code)]+=1
                if r.status_code in (401,403,429):break
                if r.status_code!=200 or not r.headers.get("Content-Type","").startswith("image/"):continue
                raw=bytearray()
                for chunk in r.iter_content(65536):
                    raw.extend(chunk)
                    if len(raw)>20_000_000:break
                if len(raw)>20_000_000:continue
                with Image.open(io.BytesIO(raw)) as im:
                    im.load()
                    if im.format not in {"JPEG","PNG","WEBP"}:continue
                    decoded+=1
                sha=hashlib.sha256(raw).hexdigest()
                if sha not in known|hidden and sha not in new:
                    new[sha]=len(raw)
                    match=index.classify(raw)
                    if match:
                        same+=1
                        upgrades+=int(match.get("needs_replacement_transaction",False))
                    else:
                        v=frame_vector(raw)
                        if any(same_frame(v,old) is not None for old in vectors):same+=1
                        elif not complete_reference:unverified+=1;vectors.append(v)
                        else:novel+=1;vectors.append(v)
        except (requests.RequestException,OSError,ValueError):download_status["decode_or_network_error"]+=1
    emit(model,"S25",min(4,len(pending)),decoded,"bounded image attempts -> decoded",statuses=dict(download_status),new_sha_candidates=len(new),remaining_url_budget=max(0,len(pending)-4))
    emit(model,"S26",len(new),novel,"new SHA candidates -> distinct cuts with complete reference",
         same_frame=same,quality_upgrade_candidates=upgrades,unverified_reference=unverified,
         reference_required=len(required),reference_sha_verified=len(required&reference_sha),
         status="watermark evidence gates replacement, not distinct additions")
    emit(model,"S27",novel+upgrades,0,"eligible new rows or upgrades -> production saved/readback",status="no production write from diagnostic")
    emit(model,"S28",0,0,"new saved rows -> complete editions",status="not reached")
    emit(model,"S29",0,0,"new saved rows -> newly displayed",status="not reached")
    return leads

def main():
    with tempfile.TemporaryDirectory() as path, requests.Session() as session, sync_playwright() as pw:
        tmp=Path(path)
        checkpoint=load_checkpoint(DOC/"official-reverse-checkpoint.json")
        leads=load_leads(DOC/"official-source-leads.json")
        browser=pw.chromium.launch(headless=True)
        try:
            for model in ("mimmi","yui"):
                leads=campaign(model,session,browser,tmp,checkpoint,leads)
            store(tmp/"leads.json",leads);store(tmp/"reverse.json",checkpoint)
            print("INTEGRATED_CHECKPOINT_READBACK",json.dumps({"leads":len(load_leads(tmp/"leads.json")["leads"]),"attempted":sum(map(len,load_checkpoint(tmp/"reverse.json")["attempted"].values()))}),flush=True)
        finally:browser.close()
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--live",action="store_true");a=parser.parse_args()
    test_integrated_native_request()
    if a.live:main()
