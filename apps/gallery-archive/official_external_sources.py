#!/usr/bin/env python3
"""Metadata-only discovery for independently identified first-party sources."""
from __future__ import annotations
import argparse, json, re, time
from urllib.parse import urlsplit, urljoin, urlencode, unquote
from urllib.robotparser import RobotFileParser
from xml.etree import ElementTree
import requests
from bs4 import BeautifulSoup

# Seed URLs are observed first-party links, not guessed search endpoints.
SITES = [
    ("CreamSoda", "publisher", "밈미", ("밈미", "mimmi"), "https://www.cream-soda.co.kr/mimmi", r"/mimmi/?(?:\?idx=\d+)?", ["https://www.cream-soda.co.kr/mimmi/?idx=225"]),
    ("ArtGravia", "publisher", "밈미", ("밈미", "mimmi"), "https://www.artgravia.com/ONLINE-SHOP/?idx=135", r"/ONLINE-SHOP/?\?idx=\d+", []),
    ("MAXIM BCUT", "publisher", "심유이", ("심유이", "심혜성"), "https://bcut.maximkorea.net/creator/354", r"/work/\d+", ["https://bcut.maximkorea.net/work/1568"]),
    ("CRAZY GIANT", "publisher", "심유이", ("심유이", "심혜성"), "https://crazygiant.imweb.me/giantgirl/?bmode=view&idx=13530259", r"/giantgirl/\?bmode=view&idx=\d+", []),
    ("피앤피뉴스", "news", "밈미", ("밈미", "mimmi"), "https://www.gosiweek.com/article/1065603550456241", r"/article/\d+", []),
]
BOUNDARY = re.compile(r"verify you are human|captcha|access denied|성인인증|성인 인증|본인인증|로그인이 필요|로그인 후 이용|age verification|sign in to continue", re.I)
PREVIEW = re.compile(r"preview|sample|미리보기|공개 샘플|샘플 이미지", re.I)
CREDIT = re.compile(r"(?:사진|촬영)\s*[:=：]\s*[^\n]{1,50}기자")
UA = "GalleryArchiveMetadata/1.0"
def same(origin, url):
    p,q=urlsplit(origin),urlsplit(url)
    return p.scheme==q.scheme=="https" and p.netloc==q.netloc and not q.username and not q.fragment

def observed_search_forms(html,page):
    # New origins cannot use the legacy DJAWA-only URL validator.
    # Restrict submission to exactly one public search control and same origin.
    for f in BeautifulSoup(html,"html.parser").select("form"):
        if f.get("method","get").lower()!="get" or f.has_attr("onsubmit") or f.select_one("[formaction],[formmethod],[formenctype]"):continue
        controls=[x for x in f.select("input,select,textarea") if x.get("name") and not x.has_attr("disabled")]
        if len(controls)!=1:continue
        x=controls[0];name=x["name"];kind=x.get("type","text").lower()
        if x.name!="input" or kind not in ("text","search") or not re.fullmatch(r"[\w-]{1,40}",name):continue
        if kind!="search" and name.lower() not in ("q","s","search","query","keyword","keywords"):continue
        action=urljoin(page,f.get("action") or page)
        if same(page,action) and not urlsplit(action).query:yield action,name

def path_query(url):
    p=urlsplit(url)
    return p.path+("?" + p.query if p.query else "")

def matching(text, aliases):
    return any(re.search(r"(?<![\w])"+re.escape(a)+r"(?![\w])",text,re.I) for a in aliases)

def body(html):
    soup=BeautifulSoup(html,"html.parser")
    for bad in soup.select("nav,header,footer,aside,.related,.recommend,.related-products,[class*=recommend],[class*=related]"):
        bad.decompose()
    return soup, soup.select_one("main,article,[role=main]") or soup.body or soup

def is_boundary(html):
    # A generic CAPTCHA library loaded by a normal article is not itself
    # an access challenge. Actual challenge UI or visible gate text is.
    soup=BeautifulSoup(html,"html.parser")
    if soup.select_one("iframe[src*='captcha'],form[id*='challenge'],#challenge-form,.g-recaptcha,hcaptcha-widget"):return True
    for node in soup.select("script,style,template,noscript,nav,footer"):node.decompose()
    return bool(BOUNDARY.search(soup.get_text(" ",strip=True)[:20000]))

def candidates(html, page, kind, aliases):
    soup,scope=body(html)
    if not matching(scope.get_text(" ",strip=True),aliases):
        return False,set()
    if kind=="news":
        sections=[f for f in scope.select("figure") if f.select_one("figcaption") and
                  matching(f.select_one("figcaption").get_text(" ",strip=True),aliases) and
                  CREDIT.search(f.select_one("figcaption").get_text(" ",strip=True))]
        # A story byline/mention alone is not proof of who or what a photo shows.
        images=[im for f in sections for im in f.select("img[src]")]
    else:
        images=[]
        for im in scope.select("img[src]"):
            label=" ".join([im.get("alt",""),im.get("title","")])
            section=im.find_parent(["figure","section","div"])
            if section:
                label+=" "+ " ".join(section.get("class",[]))+" "+section.get("id","")
            if PREVIEW.search(label):images.append(im)
    urls={urljoin(page,i["src"]) for i in images}
    return True,{u for u in urls if same(page,u)}

def links(html,page,pattern,aliases,allow_unlabelled=False):
    _,scope=body(html)
    return {u for a in scope.select("a[href]") if same(page,u:=urljoin(page,a["href"]))
            and re.fullmatch(pattern,path_query(u))
            and (allow_unlabelled or matching(a.get_text(" ",strip=True),aliases))}

class Client:
    def __init__(self,session):
        self.session=session;self.last=0;self.robots=None;self.requests=0
    def get(self,url,robots=False):
        if self.robots and not robots and not self.robots.can_fetch(UA,url):return "robots_disallow",""
        time.sleep(max(0,2-(time.monotonic()-self.last)))
        self.last=time.monotonic(); self.requests+=1
        try:
            with self.session.get(url,headers={"User-Agent":UA},allow_redirects=False,stream=True,timeout=(8,15)) as r:
                if r.status_code!=200:return "http_"+str(r.status_code),""
                data=bytearray()
                for chunk in r.iter_content(65536):
                    data.extend(chunk)
                    if len(data)>2_000_000:return "response_limit",""
                html=bytes(data).decode(r.encoding or "utf-8",errors="replace")
                if not robots and is_boundary(html):return "access_boundary",""
                return "ok",html
        except requests.RequestException as exc:return "network_error_"+type(exc).__name__,""
    def setup(self,page):
        root=urlsplit(page);url=f"{root.scheme}://{root.netloc}/robots.txt"
        status,raw=self.get(url,True)
        if status=="http_404":return "ok",[]
        if status!="ok":return status,[]
        self.robots=RobotFileParser();self.robots.parse(raw.splitlines())
        return "ok",[u for u in self.robots.site_maps() or [] if same(page,u)]

def audit(site,client):
    name,kind,model,aliases,root,pattern,extra=site
    out={"site":name,"model":model,"kind":kind,"connection":"not_connected","works":0,
         "photo_candidates":0,"pages":0,"sitemaps":0,"search_requests":0,"statuses":{}}
    status,maps=client.setup(root);out["robots"]=status
    if status!="ok":return out
    status,html=client.get(root);out["statuses"][root]=status;out["pages"]+=1
    if status!="ok":return out
    out["connection"]="connected"
    found=set(extra)|links(html,root,pattern,aliases,kind=="publisher")
    if re.fullmatch(pattern,path_query(root)):found.add(root)
    pending_maps=list(maps[:2]);seen_maps=set()
    while pending_maps and len(seen_maps)<5:
        sm=pending_maps.pop(0)
        if sm in seen_maps:continue
        seen_maps.add(sm)
        status,xml=client.get(sm);out["sitemaps"]+=1
        out["statuses"][sm]=status
        if status!="ok":continue
        try: tree=ElementTree.fromstring(xml)
        except ElementTree.ParseError:continue
        for el in tree.findall(".//{*}sitemap/{*}loc"):
            u=el.text or ""
            if same(root,u) and u not in seen_maps:pending_maps.append(u)
        for el in tree.findall(".//{*}url/{*}loc"):
            u=el.text or ""
            if same(root,u) and re.fullmatch(pattern,path_query(u)) and matching(unquote(u),aliases):found.add(u)
    for action,field in list(observed_search_forms(html,root))[:1]:
        url=action+"?"+urlencode({field:model})
        if not same(root,url):continue
        status,search=client.get(url);out["search_requests"]+=1;out["statuses"][url]=status
        if status=="ok":found|=links(search,url,pattern,aliases)
    images=set()
    out["work_links"]=len(found)
    for url in sorted(found)[:30]:
        if not same(root,url):continue
        if url==root:work=html;status="ok"
        else:status,work=client.get(url);out["pages"]+=1;out["statuses"][url]=status
        if status in {"http_401","http_403","http_429","access_boundary"}:break
        if status!="ok":continue
        ok,photos=candidates(work,url,kind,aliases)
        out["works"]+=int(ok);images|=photos
    out["photo_candidates"]=len(images)
    out["requests"]=client.requests
    return out

def test_source_adapter():
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from threading import Thread
    from urllib.parse import urlsplit
    root="https://fixture.example"
    pages={"/robots.txt":"User-agent: *\nAllow: /\nSitemap: "+root+"/sitemap.xml",
           "/sitemap.xml":'<sitemapindex><sitemap><loc>'+root+'/child.xml</loc></sitemap></sitemapindex>',
           "/child.xml":'<urlset><url><loc>'+root+'/work/밈미</loc></url></urlset>',
           "/model":'<main><a href="/work/1">밈미</a><form action="/search"><input type="search" name="q"></form><a href="https://mirror.example/work/2">밈미</a></main>',
           "/search":'<main><a href="/work/3">밈미</a></main>',
           "/work/1":'<main>밈미 <div class="preview"><img src="/one.jpg"></div><aside><img alt="sample" src="/wrong.jpg"></aside></main>',
           "/work/3":'<main>밈미 <img alt="preview" src="/two.jpg"></main>',
           "/work/밈미":'<main>밈미 <img alt="sample" src="/three.jpg"></main>'}
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            from urllib.parse import unquote
            content=pages.get(unquote(urlsplit(self.path).path))
            self.send_response(200 if content is not None else 404);self.end_headers()
            if content:self.wfile.write(content.encode())
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler);thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    class Local(requests.Session):
        def get(self,url,**kw):
            assert url.startswith(root+"/")
            return super().get(url.replace(root,f"http://127.0.0.1:{server.server_port}"),**kw)
    try:
        with Local() as session:
            client=Client(session);r=audit(("fixture","publisher","밈미",("밈미",),root+"/model",r"/work/[^/]+",[]),client)
        assert (r["works"],r["photo_candidates"],r["sitemaps"],r["search_requests"])==(3,3,2,1),r
        ok,photos=candidates('<article>밈미 <figure><img src="/press.jpg"><figcaption>밈미 사진=홍길동 기자</figcaption></figure><figure><img src="/uncredited.jpg"><figcaption>밈미</figcaption></figure></article>',root+"/article/1","news",("밈미",))
        assert ok and photos=={root+"/press.jpg"}
        assert not is_boundary("<article>Normal reporting</article><script src=\"captcha.js\"></script>")
        assert is_boundary("<main>Verify you are human</main>")
        print("OFFICIAL_SOURCE_FIXTURE",json.dumps({"works":3,"publisher_candidates":3,"news_candidates":1,"uncredited_candidates":0,"external_candidates":0,"sitemap_xml":2,"challenge_cases":2},ensure_ascii=False),flush=True)
    finally:server.shutdown();thread.join();server.server_close()

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--live",action="store_true");p.add_argument("--site",action="append",default=[]);a=p.parse_args()
    test_source_adapter()
    if a.live:
        for site in SITES:
            if a.site and site[0] not in a.site:continue
            with requests.Session() as session:
                print("OFFICIAL_SOURCE_LIVE",json.dumps(audit(site,Client(session)),ensure_ascii=False),flush=True)
        if not a.site:print("OFFICIAL_SOURCE_LIVE",json.dumps({"site":"chinokun_photo (X)","connection":"previously_blocked","works":None,"photo_candidates":None},ensure_ascii=False),flush=True)
