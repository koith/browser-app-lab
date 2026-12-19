#!/usr/bin/env python3
"""Exhaust remaining observed official photo URLs, with durable metadata-only state.

No credentials or archive writes from a PR. Unknown reference coverage remains
unverified, never reported as a new cut or as source exhaustion.
"""
from __future__ import annotations
import argparse, hashlib, io, json, os, re, subprocess, tempfile, time
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit, urlencode, urljoin
from xml.etree import ElementTree
import requests
from bs4 import BeautifulSoup
from PIL import Image
from playwright.sync_api import sync_playwright
from official_integrated_run import ROOT, BASE, DOC, SCOPE
from official_sample_recovery import _publisher_page, _publisher_photo
from official_dynamic_discovery import inspect, scoped_html, publisher_origin, MIMMI_CATALOGUE
from official_work_compare import exact_work
from official_reverse_queue import read, official_queue
from official_resume import load_checkpoint, resume
from official_lead_ledger import store, load as load_leads, merge_leads
from source_alias_search import hydrate_all_registered_works, load_html, HEADERS, ENGINES, hits_from_html
from source_name_ledger import queries, key
from source_frontier import observed_search_forms
from collector_v2_strategy import edition_tokens
from photo_visual_dedupe import WorkVisualIndex, frame_vector, same_frame
from perceptual_duplicate_audit import scan_image

PREVIOUS="976bf6729d8c123bdf1630b73b166a71328b869a"
PHOTO_STATE="official-photo-checkpoint.json"
TERMINAL={"known_sha","hidden_sha","same_frame","video_thumbnail"}
STOP={401,403,429}
CHALLENGE=re.compile(r"verify (?:that )?you are human|verify you.re human|unusual traffic|complete the security check|one last step|confirm you.re not a robot|bots use duckduckgo|please complete the following challenge|security verification|human verification",re.I)
def emit(label,value):
    print(label,json.dumps(value,ensure_ascii=False,separators=(",",":")),flush=True)

def search_shape(html,engine):
    soup=BeautifulSoup(html[:2_000_000],"html.parser")
    visible=soup.get_text(" ",strip=True)
    title=soup.title.get_text(" ",strip=True) if soup.title else ""
    consent=bool(soup.select_one('form[action*="consent"],form[action*="privacy"],#consent-page') or
        re.search(r"^(?:before you continue|privacy consent|consent required)",title,re.I) or
        (re.search(r"before you continue|we need your consent",visible,re.I) and re.search(r"accept|agree|reject",visible,re.I)))
    return {"title":title[:90],"html_bytes":len(html.encode()),"result_container":bool(soup.select_one("#b_results")),
        "result_cards":len(soup.select("li.b_algo,.b_algo")),"result_anchors":len(soup.select("#b_results h2 a[href]")),
        "forms":len(soup.select("form")),"consent":consent,
        "script_only":not visible and bool(soup.select("script"))}

def classify_search(status, html, engine, content_type):
    soup=BeautifulSoup(html[:2_000_000],"html.parser")
    visible=soup.get_text(" ",strip=True)
    challenge=bool(CHALLENGE.search(visible) or soup.select_one(
        '#b_captcha, #captcha, form[action*="anomaly"], form[action*="captcha"], #challenge-form, iframe[src*="captcha"], [data-sitekey]'))
    if status in STOP:return "blocked",0
    if challenge:return "security_challenge",0
    if status!=200:return "http_non_200",0
    if "html" not in content_type.lower():return "not_html",0
    shape=search_shape(html,engine)
    if shape["consent"]:return "consent_screen",0
    hits=hits_from_html(html,engine)
    if hits:return "results",len(hits)
    if re.search(r"no results found|there are no results|no results for|did not match any",visible,re.I):
        return "explicit_no_results",0
    if engine=="bing" and (shape["result_cards"] or shape["result_anchors"]):return "result_page_unparsed",0
    if engine=="bing" and shape["result_container"]:return "empty_result_container",0
    if shape["script_only"]:return "script_only_html",0
    return "unrecognized_html",0

def test_sweep():
    assert classify_search(202,'<form action="/anomaly"></form>','duckduckgo','text/html')==("security_challenge",0)
    assert classify_search(200,'<p>One last step: verify you are human</p>','bing','text/html')==("security_challenge",0)
    assert classify_search(403,'','bing','text/html')==("blocked",0)
    assert classify_search(200,'<p>unrelated</p>','bing','text/html')==("unrecognized_html",0)
    assert classify_search(200,'<li class="b_algo"><h2><a href="https://djawaphoto.com/portfolio/fixture/">Work</a></h2></li>','bing','text/html')==("results",1)
    assert TERMINAL=={"known_sha","hidden_sha","same_frame","video_thumbnail"}
    assert classify_search(200,'<title>Before you continue</title><form action="/consent"></form>','bing','text/html')==("consent_screen",0)
    assert classify_search(200,'<div id="b_results"><div class="b_algo"><h2><a href="/opaque">Work</a></h2></div></div>','bing','text/html')==("result_page_unparsed",0)
    with tempfile.TemporaryDirectory() as d:
        html='<ol id="b_results">'+''.join(f'<li class="b_algo"><h2><a href="https://example.org/work/{i}">Work {i}</a></h2></li>' for i in range(10))+'</ol>'
        assert save_bing_fixture(Path(d),html,200,"text/html",1)
        assert json.loads((Path(d)/"bing-response-1.json").read_text())["response_sha256"]==hashlib.sha256(html.encode()).hexdigest()
    emit("FULL_SWEEP_FIXTURE",{"search_response_cases":5,"terminal_statuses":4})

def save_bing_fixture(out, html, code, content_type, query_number):
    # Preserve actual result markup, excluding unrelated scripts/forms and tracking state.
    soup=BeautifulSoup(html,"html.parser")
    container=soup.select_one("#b_results")
    if code!=200 or container is None:return
    for node in container.select("script,style,form,iframe"):node.decompose()
    fixture={"schema_version":1,"engine":"bing","http":code,"content_type":content_type,
             "run_id":os.getenv("GITHUB_RUN_ID"),"query_number":query_number,
             "response_sha256":hashlib.sha256(html.encode()).hexdigest(),
             "html":str(container)}
    path=out/f"bing-response-{query_number}.json"
    store(path,fixture)
    restored=json.loads(path.read_text())
    shape=search_shape(restored["html"],"bing")
    kind,n=classify_search(code,restored["html"],"bing",content_type)
    passed=shape["result_cards"]==10 and n==10
    emit("BING_CAPTURED_FIXTURE",{"file":path.name,"cards":shape["result_cards"],
         "parsed_results":n,"response":kind,"ten_result_regression_pass":passed})
    return passed

def search_audit(session, generated, model, unavailable, fixture_out=None):
    tally=Counter()
    for engine,(endpoint,param) in ENGINES.items():
        for i,q in enumerate(generated[:4]):
            if engine in unavailable:break
            time.sleep(2)
            code=None;shape={}
            try:
                with session.get(endpoint,params={param:"site:djawaphoto.com "+q},headers=HEADERS,
                                 timeout=(8,15),allow_redirects=False,stream=True) as r:
                    code=r.status_code
                    body=bytearray()
                    for chunk in r.iter_content(65536):
                        body.extend(chunk)
                        if len(body)>2_000_000:break
                    html=body.decode(r.encoding or "utf-8",errors="replace")
                    kind,n=classify_search(code,html,engine,r.headers.get("Content-Type",""))
                    shape=search_shape(html,engine)
                    if fixture_out is not None and engine=="bing" and kind in {"results","result_page_unparsed","empty_result_container"}:
                        save_bing_fixture(fixture_out,html,code,r.headers.get("Content-Type",""),i+1)
            except requests.RequestException:
                kind,n="network_error",0
            entry={"model":model,"engine":engine,"query_number":i+1,"http":code,"response":kind,"parsed_results":n,"shape":shape}
            emit("SEARCH_REQUEST",entry);tally[(engine,code,kind)]+=1
            if kind in ("blocked","security_challenge","consent_screen"):
                unavailable.add(engine);break
    emit("SEARCH_TOTAL",{"model":model,"generated":len(generated),"requests":sum(tally.values()),
        "breakdown":[{"engine":e,"http":h,"response":k,"count":v} for (e,h,k),v in tally.items()]})

def sitemap_audit(session):
    # Only sitemap URLs explicitly advertised by first party robots.txt.
    origin="https://djawaphoto.com"
    out={"robots_http":None,"advertised":0,"xml_read":0,"official_work_links":0};works=set()
    try:
        with session.get(origin+"/robots.txt",timeout=(8,15),allow_redirects=False) as r:
            out["robots_http"]=r.status_code
            if r.status_code!=200:return out,works
            links=list(dict.fromkeys(re.findall(r"^sitemap:\s*(https://\S+)\s*$",r.text,re.I|re.M)))
        links=[u for u in links if publisher_origin(u)]
        out["advertised"]=len(links);seen=set()
        while links and len(seen)<3:
            url=links.pop(0)
            if url in seen:continue
            seen.add(url);time.sleep(1)
            with session.get(url,timeout=(8,15),allow_redirects=False,stream=True) as r:
                if r.status_code in STOP:break
                if r.status_code!=200:continue
                body=bytearray()
                for chunk in r.iter_content(65536):
                    body.extend(chunk)
                    if len(body)>3_000_000:break
                if len(body)>3_000_000:continue
            xml=ElementTree.fromstring(body);out["xml_read"]+=1
            for loc in xml.findall(".//{*}loc"):
                u=(loc.text or "").strip()
                if _publisher_page(u):works.add(u)
                elif xml.tag.endswith("sitemapindex") and publisher_origin(u) and u.endswith(".xml"):
                    if "portfolio" in u or "post-" in u:links.insert(0,u)
                    else:links.append(u)
        out["official_work_links"]=len(works)
    except (requests.RequestException,ElementTree.ParseError,ValueError):out["error"]="network_or_xml"
    return out,works

def previous_json(path):
    return json.loads(subprocess.check_output(["git","show",PREVIOUS+":"+path],cwd=BASE))

def recover_previous(checkpoint):
    if checkpoint.get("prior_run_50205696098_recovered"):return
    base="apps/mimmi-gallery/"
    old=previous_json("docs/gallery-archive/official-reverse-checkpoint.json")
    q=official_queue("mimmi",previous_json(base+"owner-index.json"),previous_json(base+"official-previews.json"),
        previous_json(base+"stored-albums.json"),previous_json(base+"identity-exclusions.json"))
    assert len(q)==293 and len(old["attempted"]["mimmi"])==1
    prior=next(r for r in q if r["sha256"] not in old["attempted"]["mimmi"])
    checkpoint["attempted"]["mimmi"]=sorted(set(checkpoint["attempted"]["mimmi"])|set(old["attempted"]["mimmi"])|{prior["sha256"]})
    checkpoint["prior_run_50205696098_recovered"]=True
    emit("REVERSE_RECOVERY",{"prior_eligible":len(q),"prior_attempted":2,"prior_remaining":291})

def reverse_batch(model,queue,checkpoint,session,path):
    covered=checkpoint.setdefault("covered_duplicate_url_sha",{}).setdefault(model,[])
    start=len({x["sha256"] for x in queue}-set(checkpoint["attempted"][model])-set(covered))
    statuses=Counter();n=0;leads=set();urls=checkpoint.setdefault("attempted_urls",{}).setdefault(model,[])
    known=set(checkpoint["attempted"][model])
    for row in queue:
        if row["sha256"] in known and row["public_image_url"] not in urls:urls.append(row["public_image_url"])
    for i in range(3):
        if checkpoint["engine_blocked"] or not start-n:break
        before=set(checkpoint["attempted"][model])
        if i:time.sleep(4)
        # Reverse lookup is by URL; another SHA of the same URL does not
        # justify a second search. Keep coverage distinct from actual requests.
        before_urls=set(urls)
        covered.extend(x["sha256"] for x in queue if x["sha256"] not in before|set(covered)
                       and x["public_image_url"] in before_urls)
        eligible=[x for x in queue if x["sha256"] not in set(covered)]
        r=resume(model,eligible,checkpoint,session,1)
        n+=r["search_queries"];statuses.update(r["statuses"]);leads.update(r.get("candidates",[]))
        changed=set(checkpoint["attempted"][model])-before
        urls.extend(x["public_image_url"] for x in queue if x["sha256"] in changed and x["public_image_url"] not in urls)
        store(path,checkpoint)
        if not r["search_queries"]:break
    remaining=len({x["sha256"] for x in queue}-set(checkpoint["attempted"][model])-set(covered))
    checkpoint.setdefault("pending",{})[model]=[x for x in queue if x["sha256"] not in set(checkpoint["attempted"][model])|set(covered)]
    store(path,checkpoint)
    emit("REVERSE_BATCH",{"model":model,"before":start,"processed":n,"remaining":remaining,
                          "statuses":dict(statuses),"engine_blocked":checkpoint["engine_blocked"],"url_records":len(urls),"covered_duplicate_url_sha":len(covered)})
    return leads

def read_image(session,url):
    time.sleep(.65)
    try:
        with session.get(url,timeout=(8,15),allow_redirects=False,stream=True) as r:
            code=r.status_code
            if code!=200:return None,"http_"+str(code),code
            if not r.headers.get("Content-Type","").lower().startswith("image/"):return None,"not_image",code
            raw=bytearray()
            for chunk in r.iter_content(65536):
                raw.extend(chunk)
                if len(raw)>20_000_000:return None,"oversized",code
        raw=bytes(raw)
        with Image.open(io.BytesIO(raw)) as im:
            im.load()
            if im.format not in {"JPEG","PNG","WEBP"}:return None,"unsupported_format",code
        return raw,"decoded",code
    except (requests.RequestException,OSError,ValueError,Image.DecompressionBombError):
        return None,"network_or_decode_error",None

def native_candidates(session,model,row,direct):
    # Use only forms observed on the actual publisher, not guessed endpoints.
    found=set();forms=set();requests_made=0
    pages=list(direct)
    if model=="mimmi":pages.append(MIMMI_CATALOGUE)
    for page in pages:
        time.sleep(1)
        html,status=load_html(session,page)
        if status in {"http_401","http_403","http_429","access_boundary"}:break
        if html is not None:forms.update(observed_search_forms(html,page))
    for action,field in sorted(forms)[:1]:
        term=row["title"]
        if not publisher_origin(action):continue
        time.sleep(1)
        html,status=load_html(session,action+"?"+urlencode({field:term}))
        requests_made+=1
        if html is None:continue
        soup=BeautifulSoup(html,"html.parser")
        for anchor in soup.select("a[href]"):
            u=urljoin(action,anchor["href"])
            label=key(anchor.get_text(" ",strip=True))
            if _publisher_page(u) and key(term) in label:found.add(u)
    emit("NATIVE_PRIORITY",{"model":model,"observed_forms":len(forms),"requests":requests_made,"possible_exact_work_urls":len(found)})
    return sorted(found)

def sweep(model,session,browser,out,checkpoint,photo,unavailable,sitemap_urls,blocked_media_hosts):
    base=ROOT/(model+"-gallery");aid=SCOPE[model]
    owner=read(base/"owner-index.json");official=read(base/"official-previews.json",{})
    public=read(base/"stored-albums.json");excluded=read(base/"identity-exclusions.json")
    db=read(ROOT/"gallery-archive/source-names.json");hydrate_all_registered_works(db,model,BASE)
    queue=official_queue(model,owner,official,public,excluded)
    reverse_batch(model,queue,checkpoint,session,out/"official-reverse-checkpoint.json")
    registry=read(base/"public-work-pages.json");row=next(a for a in registry["albums"] if a["id"]==aid)
    direct=list(dict.fromkeys(u for u in [row["source"],*(row.get("source_pages") or []),
        *(row.get("verified_public_priority_pages") or [])] if _publisher_page(u)))
    # First-party catalogue and observed native forms precede external search.
    tokens=edition_tokens({"id":aid,"title":row["title"],"model":model})
    site_matches=[u for u in sorted(sitemap_urls) if tokens and all(t in key(urlsplit(u).path).split() for t in tokens)][:4]
    direct=list(dict.fromkeys(direct+site_matches+native_candidates(session,model,row,direct)))
    emit("SITEMAP_PRIORITY",{"model":model,"matching_work_links":len(site_matches)})
    candidates=set()
    for url in direct:
        html,status=load_html(session,url)
        if html is None:emit("SOURCE_PAGE",{"model":model,"status":status});continue
        ok,reason=exact_work(html,{"id":aid,"title":row["title"]},model)
        if not ok:emit("SOURCE_PAGE",{"model":model,"status":reason});continue
        _,static,status=scoped_html(html,url,model)
        if status!="ok":continue
        context=browser.new_context(accept_downloads=False,service_workers="block")
        try:r,_,dynamic=inspect(context,url,model,rounds=2)
        finally:context.close()
        if r["status"]=="ok":static.update(dynamic)
        candidates.update(static)
    search_audit(session,queries(db,model,aid,cap=None),model,unavailable)
    checkpoint["external_search_unavailable"]=sorted(unavailable)
    store(out/"official-reverse-checkpoint.json",checkpoint)
    known={p["sha256"] for a in owner["albums"]+public["albums"] for p in a.get("images",[]) if p.get("sha256")}
    hidden=set(excluded.get("excluded_image_sha256",[]))
    recorded=set()
    for a in official.get("albums",[]):
        for p in a.get("samples",[]):
            if p.get("sha256") in known|hidden:recorded.add(p.get("url"))
    for a in owner["albums"]+public["albums"]:
        for p in a.get("images",[]):
            if p.get("sha256") in known|hidden and _publisher_photo(p.get("source_url")):recorded.add(p["source_url"])
    pending=sorted(candidates-recorded)
    local=next((a for a in public["albums"] if a["id"]==aid),{"id":aid,"images":[]})
    index=WorkVisualIndex(base,local)
    required={p["sha256"] for a in owner["albums"]+public["albums"] if a["id"]==aid
              for p in a.get("images",[]) if p.get("sha256") and p["sha256"] not in hidden}
    references={r["sha256"] for r,_,_ in index.entries}
    complete_reference=bool(required) and required.issubset(references)
    rows=photo["models"].setdefault(model,{})
    new_counts=Counter();http=Counter();started=0;reused=0;decoded=0;vectors=[];sha_cache={};access_stopped=False
    for url in pending:
        if not _publisher_photo(url):raise ValueError("non_permitted_candidate")
        old=rows.get(url,{})
        if old.get("status") in TERMINAL:
            reused+=1;continue
        if access_stopped or urlsplit(url).hostname in blocked_media_hosts:break
        raw,status,code=read_image(session,url);started+=1
        http[str(code)]+=1
        record={"status":status,"http":code}
        if raw is not None:
            decoded+=1;sha=hashlib.sha256(raw).hexdigest();record["sha256"]=sha
            if sha in hidden:record["status"]="hidden_sha"
            elif sha in known:record["status"]="known_sha"
            elif sha in sha_cache:record.update(sha_cache[sha])
            else:
                match=index.classify(raw)
                if match:
                    record.update(status="same_frame",reference_sha=match["existing_sha256"],
                        upgrade_review=bool(match.get("needs_replacement_transaction") or match.get("replacement_review_candidate")),
                        quality_relation=match.get("quality_relation"))
                    if record["upgrade_review"]:record["status"]="upgrade_review"
                else:
                    v=frame_vector(raw)
                    match_new=next((s for s,old in vectors if same_frame(v,old) is not None),None)
                    record["status"]="candidate_same_frame" if match_new else ("novel_candidate" if complete_reference else "reference_incomplete")
                    if match_new:record["candidate_reference_sha"]=match_new
                    else:vectors.append((sha,v))
                sha_cache[sha]={k:v for k,v in record.items() if k!="http"}
        rows[url]=record;new_counts[record["status"]]+=1
        store(out/PHOTO_STATE,photo)
        if code in STOP:
            access_stopped=True;blocked_media_hosts.add(urlsplit(url).hostname)
        if started%20==0:emit("PHOTO_PROGRESS",{"model":model,"processed":started,"remaining":len(pending)-started-reused})
    totals=Counter(rows[u]["status"] for u in pending if u in rows)
    emit("FULL_SWEEP",{"model":model,"observed_urls":len(candidates),"previously_recorded_urls":len(candidates)-len(pending),
        "candidate_urls":len(pending),"reused_checkpoint":reused,"http_requests":started,"decoded_this_run":decoded,
        "remaining_unattempted":sum(u not in rows for u in pending),"statuses":dict(totals),"http":dict(http),
        "reference_required":len(required),"reference_verified":len(required&references),"new_sha_saved":0,
        "remote_readback":0,"gallery_displayed":0,"access_stopped":access_stopped})
    store(out/PHOTO_STATE,photo)

def video_evidence(html,page,targets):
    """Only observed video poster/thumbnail association, never filename alone."""
    soup=BeautifulSoup(html,"html.parser");proof={}
    for node in soup.select("img,source,video"):
        urls=set()
        for attr in ("src","data-src","data-original","data-full","srcset","data-srcset","poster"):
            for part in (node.get(attr) or "").split(","):
                if part.strip():urls.add(urljoin(page,part.strip().split()[0]))
        found=urls&targets
        if not found:continue
        reason=None
        alt=str(node.get("alt","")).strip().lower()
        if alt in {"sample_video_thumbnail","sample video thumbnail","preview video thumbnail","video thumbnail"}:
            reason="publisher_alt_video_thumbnail"
        if node.name=="video" or node.find_parent("video"):reason="video_element"
        for parent in [node,*list(node.parents)[:5]]:
            attrs=" ".join(str(parent.get(k,"")) for k in ("class","id","alt","title","href","data-src","data-video"))
            if re.search(r"(?:\bvideo[-_ ](?:poster|thumbnail|sample|player)\b|\b(?:sample|preview)[-_ ]video\b|\.mp4(?:$|[?#]))",attrs,re.I) and "sample_video_thumbnail" not in attrs.lower():
                reason=reason or "video_container_or_link"
            if parent.name=="a" and re.search(r"video|youtube|vimeo|\.mp4",parent.get("href",""),re.I) and "thumbnail" not in parent.get("href","").lower():
                reason=reason or "video_link"
            if parent.name in ("article","main","body"):break
            if parent.select_one("video,iframe[src*='youtube'],iframe[src*='vimeo']"):
                reason=reason or "video_element_same_container"
        # Nearest preceding section heading, not unrelated global heading.
        heading=node.find_previous(["h2","h3","h4","h5","h6"])
        if heading and re.search(r"\b(?:sample|preview)\s+video\b|\bvideo\s+(?:sample|preview)\b|영상\s*샘플",heading.get_text(" ",strip=True),re.I):
            reason=reason or "video_section_heading"
        if reason:
            for u in found:proof[u]=reason
    return proof

def test_video_evidence():
    p="https://djawaphoto.com/portfolio/fixture/"
    a="https://djawaphoto.com/wp-content/uploads/2026/11/sample_video_thumbnail.jpg"
    b="https://djawaphoto.com/wp-content/uploads/2026/11/ordinary.jpg"
    html=f'<article><h2>Sample video</h2><a href="/movie.mp4"><img src="{a}"></a><h2>Photos</h2><img src="{b}"></article>'
    assert set(video_evidence(html,p,{a,b}))=={a}
    assert not video_evidence(f'<article><img src="{a}"></article>',p,{a})
    assert video_evidence(f'<article><img alt="sample_video_thumbnail" src="{a}"></article>',p,{a})=={a:"publisher_alt_video_thumbnail"}
    emit("VIDEO_FIXTURE",{"confirmed_video":1,"ordinary_photo_excluded_from_video":1,"filename_only_rejected":1})

def audit_video(out):
    photo=read(DOC/PHOTO_STATE)
    with requests.Session() as session:
        for model,rows in photo["models"].items():
            targets={u for u,r in rows.items() if r["status"] in {"reference_incomplete","candidate_same_frame"}
                     and "sample_video_thumbnail" in urlsplit(u).path.lower()}
            if not targets:continue
            aid=SCOPE[model];base=ROOT/(model+"-gallery")
            row=next(a for a in read(base/"public-work-pages.json")["albums"] if a["id"]==aid)
            direct=[u for u in [row["source"],*(row.get("source_pages") or []),
                    *(row.get("verified_public_priority_pages") or [])] if _publisher_page(u)]
            proof={};statuses=[]
            for page in dict.fromkeys(direct):
                html,status=load_html(session,page);statuses.append(status)
                if html is None:continue
                ok,reason=exact_work(html,{"id":aid,"title":row["title"]},model)
                if ok:proof.update(video_evidence(html,page,targets))
            for u,why in proof.items():rows[u].update(status="video_thumbnail",video_evidence=why)
            emit("VIDEO_AUDIT",{"model":model,"input":len(targets),"video_confirmed":len(proof),
                "unresolved":len(targets)-len(proof),"evidence":dict(Counter(proof.values())),"page_statuses":statuses})
    out.mkdir(parents=True,exist_ok=True);store(out/PHOTO_STATE,photo)
    checkpoint=load_checkpoint(DOC/"official-reverse-checkpoint.json")
    checkpoint["pending"]={}
    for model in ("mimmi","yui"):
        base=ROOT/(model+"-gallery")
        queue=official_queue(model,read(base/"owner-index.json"),read(base/"official-previews.json",{}),
                             read(base/"stored-albums.json"),read(base/"identity-exclusions.json"))
        done=set(checkpoint["attempted"][model])|set(checkpoint.get("covered_duplicate_url_sha",{}).get(model,[]))
        checkpoint["pending"][model]=[x for x in queue if x["sha256"] not in done]
    store(out/"official-reverse-checkpoint.json",checkpoint)
    emit("REVERSE_PENDING_DURABLE",{"mimmi":len(checkpoint["pending"]["mimmi"]),"yui":len(checkpoint["pending"]["yui"])})
    emit("REVERSE_CHECKPOINT",checkpoint)
    emit("PHOTO_CHECKPOINT",photo)

def main(out):
    out.mkdir(parents=True,exist_ok=True)
    checkpoint=load_checkpoint(DOC/"official-reverse-checkpoint.json")
    recover_previous(checkpoint);store(out/"official-reverse-checkpoint.json",checkpoint)
    photo=read(DOC/PHOTO_STATE,{"schema_version":1,"models":{"mimmi":{},"yui":{}}})
    assert photo["schema_version"]==1
    unavailable=set(checkpoint.get("external_search_unavailable",[]))
    with requests.Session() as session,sync_playwright() as pw:
        sitemap_info,sitemap_urls=sitemap_audit(session)
        emit("SITEMAP",sitemap_info)
        blocked_media_hosts=set()
        browser=pw.chromium.launch(headless=True)
        try:
            for model in ("mimmi","yui"):
                sweep(model,session,browser,out,checkpoint,photo,unavailable,sitemap_urls,blocked_media_hosts)
        finally:browser.close()
    emit("REVERSE_CHECKPOINT",checkpoint)
    # Only metadata, public URL and SHA; actual photo bytes never in logs.
    emit("PHOTO_CHECKPOINT",photo)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--live",action="store_true");p.add_argument("--video-audit",action="store_true");p.add_argument("--out",type=Path,default=Path("/tmp/gallery-sweep"))
    a=p.parse_args();test_sweep();test_video_evidence()
    if a.live:main(a.out)
    elif a.video_audit:audit_video(a.out)
