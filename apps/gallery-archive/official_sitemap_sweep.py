#!/usr/bin/env python3
"""Read-only official sitemap inventory; durable work and photo dispositions."""
from __future__ import annotations
import argparse, hashlib, json, os, re, time, subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from official_inventory_sweep import (ROOT, DOC, PHOTO_STATE, STOP, emit, sitemap_audit,
    video_evidence, read_image, reverse_batch, classify_search, search_audit)
from official_dynamic_discovery import BOUNDARY, MODELS, scoped_html, inspect, MORE
from official_sample_recovery import _publisher_page, _publisher_photo
from official_work_compare import exact_work
from official_reverse_queue import read, official_queue
from official_resume import load_checkpoint
from official_reverse_drain import staged_drain
from official_external_sources import SITES, Client, audit
from official_lead_ledger import store
from source_alias_search import load_html
from photo_visual_dedupe import WorkVisualIndex, frame_vector, same_frame

STATE="official-sitemap-checkpoint.json"
MODELS_LIST=("mimmi","yui")
FINAL={"known_sha","hidden_sha","same_frame","video_thumbnail","known_recorded_url","upgrade_review",
       "novel_candidate"}
REVIEW={"candidate_same_frame","reference_incomplete"}

def needs_review(record):
    """Only terminal evidence may remove a candidate from the review queue."""
    return record.get("status") not in FINAL
def review_order(record):
    return (record.get("review_attempts",0), record.get("status")!="pending")

def work_review_order(row):
    return min((review_order(p) for p in row.get("photos",{}).values() if needs_review(p)), default=(float("inf"),True))

def page_identity(html,url,registries):
    soup=BeautifulSoup(html,"html.parser")
    if BOUNDARY.search(soup.get_text(" ",strip=True)):return [],"access_boundary"
    article=soup.select_one("article.ux-portfolio, article.type-ux-portfolio, article, main")
    if not article:return [],"no_article"
    # WordPress taxonomy on the actual work article, not global menu or related links.
    cats={m for m in MODELS_LIST if "ux-portfolio-cat-"+m in article.get("class",[])}
    title_node=soup.select_one("h1") or soup.title
    if not title_node:return [],"no_title"
    title=re.sub(r"\s+[–—-]\s+Djawa Photo\s*$","",title_node.get_text(" ",strip=True),flags=re.I)
    found=[]
    for m in MODELS_LIST:
        direct=[r for r in registries[m] if url.rstrip("/") in {u.rstrip("/") for u in
            [r.get("source") or "",r.get("official_publisher_page") or "",
             *(r.get("source_pages") or []),*(r.get("verified_public_priority_pages") or [])] if isinstance(u,str)}]
        if not direct and m not in cats:continue
        if len(direct)>1:return [],"ambiguous_registry"
        row=direct[0] if direct else {"id":"djawa-"+url.rstrip("/").split("/")[-1],"title":title}
        ok,why=exact_work(html,row,m)
        if ok:found.append((m,row["id"]))
        elif m in cats:
            # taxonomy gives identity but never bypass edition comparison.
            return [],why
    if len(found)>1 or len(cats)>1:return [],"mixed_models_review"
    return found,"target" if found else "not_target_or_unconfirmed"

def model_data(m):
    base=ROOT/(m+"-gallery")
    owner=read(base/"owner-index.json"); pub=read(base/"stored-albums.json")
    off=read(base/"official-previews.json",{}); exc=read(base/"identity-exclusions.json")
    known={p["sha256"] for a in owner["albums"]+pub["albums"] for p in a.get("images",[]) if p.get("sha256")}
    hidden=set(exc.get("excluded_image_sha256",[]))
    recorded={}
    for a in off.get("albums",[]):
        for p in a.get("samples",[]):
            if p.get("sha256") in known|hidden and _publisher_photo(p.get("url")):recorded[p["url"]]=p["sha256"]
    for a in owner["albums"]+pub["albums"]:
        for p in a.get("images",[]):
            if p.get("sha256") in known|hidden and _publisher_photo(p.get("source_url")):recorded[p["source_url"]]=p["sha256"]
    return base,owner,pub,off,exc,known,hidden,recorded

def totals(row):
    counts=Counter(x["status"] for x in row.get("photos",{}).values())
    return {"target_model_work":int(row.get("status")=="target"),"extracted":len(row.get("photos",{})),
        "existing":sum(counts[k] for k in ("known_sha","known_recorded_url","same_frame","upgrade_review")),
        "new_candidate":counts["novel_candidate"],"new_saved":0,
        "video":counts["video_thumbnail"],"hidden":counts["hidden_sha"],
        "unresolved":sum(v for k,v in counts.items() if k not in FINAL),
        "statuses":dict(counts)}

def checkpoint(out,state):
    store(out/STATE,state)

def run(out,seconds):
    out.mkdir(parents=True,exist_ok=True)
    state=read(DOC/STATE,{"schema_version":1,"works":{},"links":[]})
    assert state["schema_version"]==1
    data={m:model_data(m) for m in MODELS_LIST}
    registries={m:read(data[m][0]/"public-work-pages.json")["albums"] for m in MODELS_LIST}
    previous=read(DOC/PHOTO_STATE)["models"]
    reverse=load_checkpoint(DOC/"official-reverse-checkpoint.json")
    deadline=time.monotonic()+seconds
    with requests.Session() as session,sync_playwright() as pw:
        queues={m:official_queue(m,data[m][1],data[m][3],data[m][2],data[m][4]) for m in MODELS_LIST}
        staged_drain(reverse,queues,session,out/"official-reverse-checkpoint.json")
        # First-party connection diagnostics only, no media fetches.
        source_reports=[]
        for site in SITES:
            if site[0] not in {"ArtGravia","CreamSoda"}:continue
            with requests.Session() as source_session:
                report=audit(site,Client(source_session))
                if site[0]=="ArtGravia":
                    # Registry sources are not assumed to be publisher URLs.
                    rows=[row for m in MODELS_LIST for row in registries[m]
                          if "artgravia" in (row.get("id","")+" "+str(row.get("publisher",""))).lower()]
                    report["registry_works"]=len(rows)
                    report["registry_source_hosts"]=sorted({urlsplit(row.get("source") or "").hostname
                        for row in rows if urlsplit(row.get("source") or "").hostname})
                    if report["statuses"].get(site[4])=="http_404":
                        root=urlsplit(site[4])
                        origin=f"{root.scheme}://{root.netloc}/"
                        client=Client(source_session)
                        status,_=client.setup(origin)
                        report["origin_robots"]=status
                        if status=="ok":
                            status,_=client.get(origin)
                            report["origin_status"]=status
                        # Homepage reachability is not a verified work connection.
                source_reports.append(report)
                emit("OFFICIAL_SOURCE_RECHECK",report)
        store(out/"official-source-recheck.json",{"run_id":os.getenv("GITHUB_RUN_ID"),"sites":source_reports})
        unavailable=set(reverse.get("external_search_unavailable",[]))
        # One diagnostic batch only; stop on confirmed challenge/consent.
        if "bing" not in unavailable:
            search_audit(session,["Mimmi DJAWA","Yui DJAWA"],"sitemap_diagnostic",unavailable,fixture_out=out)
        reverse["external_search_unavailable"]=sorted(unavailable)
        info,links=sitemap_audit(session)
        state["links"]=sorted(set(state["links"])|links)
        state["sitemap"]=info
        emit("SITEMAP_INVENTORY",{"discovered_now":len(links),"durable_links":len(state["links"]),**info})
        checkpoint(out,state)
        browser=pw.chromium.launch(headless=True)
        try:
            for url in state["links"]:
                if url in state["works"] and state["works"][url]["status"] in {"target","not_target_or_unconfirmed","mixed_models_review","ambiguous_registry"}:continue
                if time.monotonic()>deadline or state.get("page_access_blocked"):break
                assert _publisher_page(url)
                time.sleep(1)
                html,status=load_html(session,url)
                row={"status":status,"photos":{}}
                if html is not None:
                    matches,status=page_identity(html,url,registries);row["status"]=status
                    if matches:
                        m,aid=matches[0];row.update(model=m,album=aid)
                        _,urls,why=scoped_html(html,url,m)
                        if why!="ok":row["status"]=why
                        else:
                            soup=BeautifulSoup(html,"html.parser")
                            # Use normal dynamic discovery only if an explicit public load control is present.
                            if any(MORE.fullmatch(n.get_text(" ",strip=True)) for n in soup.select("button,[role=button]")):
                                c=browser.new_context(accept_downloads=False,service_workers="block")
                                try:r,_,extra=inspect(c,url,m,rounds=2)
                                finally:c.close()
                                if r["status"]=="ok":urls.update(extra)
                                elif r["status"] in {"http_401","http_403","http_429","access_boundary"}:state["page_access_blocked"]=True
                            proof=video_evidence(html,url,urls)
                            _,_,_,_,_,known,hidden,recorded=data[m]
                            for u in sorted(urls):
                                if not _publisher_photo(u):continue
                                if u in proof:result={"status":"video_thumbnail","evidence":proof[u]}
                                elif u in previous[m] and previous[m][u]["status"] in FINAL:result=previous[m][u].copy()
                                elif u in recorded:result={"status":"hidden_sha" if recorded[u] in hidden else "known_recorded_url","sha256":recorded[u]}
                                else:result={"status":"pending"}
                                row["photos"][u]=result
                state["works"][url]=row
                checkpoint(out,state)
                emit("WORK_LINK",{"url":url,"model":row.get("model"),"status":row["status"],**totals(row)})
                if row["status"] in {"http_401","http_403","http_429","access_boundary"}:
                    state["page_access_blocked"]=True;checkpoint(out,state);break
        finally:browser.close()
        # Allow all work links to be recorded before spending the remaining budget on photo bytes.
        blocked=set(state.get("blocked_media_hosts",[]))
        for url,row in sorted(state["works"].items(),key=lambda item:work_review_order(item[1])):
            if row["status"]!="target" or time.monotonic()>deadline:continue
            m,aid=row["model"],row["album"]
            base,owner,pub,off,exc,known,hidden,recorded=data[m]
            local=next((a for a in pub["albums"] if a["id"]==aid),{"id":aid,"images":[]})
            # Only exact registered public photo directory; never owner storage.
            if local.get("images") and re.fullmatch(r"[a-zA-Z0-9_-]+",aid):
                folder=base/"stored-albums"/aid
                if not folder.is_dir():
                    try:
                        subprocess.run(["git","sparse-checkout","add",str(folder.relative_to(ROOT.parent))],
                                       cwd=ROOT.parent,check=False,timeout=120,
                                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    except (OSError,subprocess.TimeoutExpired):pass
            index=WorkVisualIndex(base,local)
            required={p["sha256"] for a in owner["albums"]+pub["albums"] if a["id"]==aid for p in a.get("images",[]) if p.get("sha256") and p["sha256"] not in hidden}
            refs={r["sha256"] for r,_,_ in index.entries}
            complete=bool(required) and required.issubset(refs)
            vectors=[]
            for u,rec in sorted(row["photos"].items(),key=lambda item:review_order(item[1])):
                if not needs_review(rec) or time.monotonic()>deadline or urlsplit(u).hostname in blocked:continue
                raw,status,code=read_image(session,u)
                rec={"status":status,"http":code,"complete_reference":complete,"review_attempts":rec.get("review_attempts",0)+1}
                if raw is not None:
                    sha=hashlib.sha256(raw).hexdigest();rec["sha256"]=sha
                    # Watermark absence is never inferred from a URL or image size.
                    rec["watermark"]="unknown"
                    if sha in hidden:rec["status"]="hidden_sha"
                    elif sha in known:rec["status"]="known_sha"
                    else:
                        match=index.classify(raw)
                        if match:
                            rec.update(status="upgrade_review" if match.get("needs_replacement_transaction") or match.get("replacement_review_candidate") else "same_frame",reference_sha=match["existing_sha256"],quality_relation=match.get("quality_relation"))
                        else:
                            v=frame_vector(raw)
                            same=next((s for s,old in vectors if same_frame(v,old) is not None),None)
                            rec["status"]="candidate_same_frame" if same else ("novel_candidate" if complete else "reference_incomplete")
                            if same:rec["candidate_reference_sha"]=same
                            else:vectors.append((sha,v))
                row["photos"][u]=rec
                if code in STOP:blocked.add(urlsplit(u).hostname);state["blocked_media_hosts"]=sorted(blocked)
                checkpoint(out,state)
            emit("WORK_RESULT",{"url":url,"model":m,"reference_required":len(required),"reference_verified":len(required&refs),**totals(row)})
    for row in state["works"].values():row["counts"]=totals(row)
    state["last_run"]=os.getenv("GITHUB_RUN_ID")
    checkpoint(out,state)
    result=Counter()
    for row in state["works"].values():
        for k,v in totals(row).items():
            if isinstance(v,int):result[k]+=v
    emit("SITEMAP_TOTAL",{"links":len(state["links"]),"visited":len(state["works"]),
        "never_visited":len(set(state["links"])-set(state["works"])),**result,
        "page_statuses":dict(Counter(r["status"] for r in state["works"].values()))})
    # Compact link-by-link rows are persisted in JSON, not image content.
    # The artifact is authoritative; print small chunks so large JSON lines
    # cannot be truncated by the CI log service.
    for url,row in state["works"].items():
        emit("SITEMAP_WORK_CHECKPOINT",{"url":url,"record":row})
    emit("SITEMAP_STATE_HEADER",{k:v for k,v in state.items() if k!="works"})
    emit("REVERSE_CHECKPOINT",reverse)

def test_sitemap():
    base="https://djawaphoto.com/portfolio/fixture/"
    html='<title>Fixture Work – Djawa Photo</title><article class="ux-portfolio-cat-mimmi"><h1>Fixture Work</h1><p>Mimmi</p></article>'
    assert page_identity(html,base,{m:[] for m in MODELS_LIST})==([("mimmi","djawa-fixture")],"target")
    assert page_identity('<title>Fixture Work</title><nav>Mimmi</nav><article>Other</article>',base,{m:[] for m in MODELS_LIST})[0]==[]
    assert totals({"status":"target","photos":{"a":{"status":"known_sha"},"b":{"status":"reference_incomplete"}}})["unresolved"]==1
    for status in REVIEW | {"pending"}:
        assert needs_review({"status":status}), status
        assert totals({"status":"target","photos":{"a":{"status":status}}})["unresolved"]==1
    for status in FINAL:
        assert not needs_review({"status":status}), status
    assert review_order({"status":"pending"}) < review_order({"status":"candidate_same_frame"})
    assert review_order({"status":"reference_incomplete"}) < review_order({"status":"candidate_same_frame","review_attempts":1})
    assert totals({"status":"target","photos":{str(i):{"status":s} for i,s in enumerate(["candidate_same_frame","reference_incomplete","pending","same_frame"])}})["unresolved"]==3
    emit("SITEMAP_FIXTURE",{"taxonomy_target":1,"menu_false_positive":0,"unresolved_not_new":1})

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--live",action="store_true");p.add_argument("--out",type=Path,default=Path("/tmp/gallery-sweep"));p.add_argument("--seconds",type=int,default=1800)
    a=p.parse_args();test_sitemap()
    if a.live:run(a.out,a.seconds)
