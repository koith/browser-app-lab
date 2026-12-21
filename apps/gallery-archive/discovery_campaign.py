"""Bounded public catalogue metadata discovery. Never loads images or archives."""
import argparse
import base64
import json
import re
import time
import unicodedata
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urlsplit, urljoin, parse_qs
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from urllib.robotparser import RobotFileParser
from candidate_refine import classify,index_known,candidate_key,clean_record,title_valid,title_key
from discovery_search_api import SearchAPI

ROOT = Path(__file__).resolve().parent
TERMS = ('화보', '写真', 'photobook', 'グラビア')
AGENT = 'PublicCatalogueMetadata/1.0'
LIMIT = 2_000_000
TRUSTED = {'official', 'public_profile', 'press'}


def norm(text):
    return ' '.join(re.findall(r'\w+', unicodedata.normalize('NFKC', text).casefold()))


def model_queries(names):
    return list(dict.fromkeys(f'"{name}" {word}' for word in TERMS for name in names))


def identity(text, names):
    value = norm(text)
    # A short, ambiguous alias alone is not enough to attribute a work.
    return any(re.search(r'(?<!\w)' + re.escape(norm(n)) + r'(?!\w)', value)
               if n.isascii() else norm(n) in value for n in names if len(norm(n)) >= 2)


class Markup(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.rows = []
        self.links = []
        self.forms = []
        self.form = None
        self.feed(html)
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag=='form': self.form={'attrs':attrs,'controls':[],'unsafe':False}
        if self.form is not None:
            if any(k in attrs for k in ('formaction','formmethod','onsubmit')): self.form['unsafe']=True
            if tag in ('input','select','textarea') and attrs.get('name') and 'disabled' not in attrs:
                self.form['controls'].append((tag,attrs))
        if tag not in {'img','meta','link','input','br','hr','source','wbr','area','embed','param','col','base'}:
            self.stack.append([tag, attrs, []])
    def handle_endtag(self, tag):
        if tag=='form' and self.form is not None:
            self.forms.append(self.form); self.form=None
        idx = next((i for i in range(len(self.stack)-1,-1,-1) if self.stack[i][0] == tag), None)
        if idx is None: return
        while len(self.stack)>idx:
            t,a,parts = self.stack.pop()
            txt = ' '.join(' '.join(parts).split())
            if t in {'h1','h2','h3','li','p','tr','blockquote','title'} and txt:
                self.rows.append((t,txt))
            if t=='a' and txt and a.get('href'):
                self.links.append((a['href'],txt,any(x[0]=='h2' for x in self.stack)))
            if self.stack and t not in {'script','style','nav','footer'}:
                self.stack[-1][2].append(txt)
    def handle_data(self, data):
        if self.stack and not any(x[0] in {'script','style','nav','footer','noscript'} for x in self.stack):
            self.stack[-1][2].append(data)


def metadata(title):
    number = re.search(r'(?i)\b(?:vol(?:ume)?\.?|no\.?|issue)\s*[-:#]?\s*(\d{1,5})',title)
    date = re.search(r'\b(20\d\d[-./]\d{1,2}[-./]\d{1,2})\b',title)
    publisher = re.search(r'(?i)\b(DJAWA|ArtGravia|Cream\s*Soda|MAXIM|CRAZY\s*GIANT)\b',title)
    return {'publisher':publisher[0] if publisher else None,
            'issue_number':number[1] if number else None,
            'date':date[1] if date else None}


def work_key(title,names):
    value = norm(title)
    for name in sorted(names,key=len,reverse=True):
        value = re.sub(r'(?<!\w)'+re.escape(norm(name))+r'(?!\w)',' ',value)
    value = re.sub(r'\b(?:public|samples?|preview|photos?|photobook|gallery)\b',' ',value)
    return ' '.join(value.split())


def extract(html, model_names, portfolio=False, confirmed_only=False, dedicated=False):
    page = Markup(html)
    tags={'h1','h2','title'} if confirmed_only else {'h1','h2','h3','li','tr','blockquote','p'}
    rows = [text for tag,text in page.rows if tag in tags]
    if portfolio:
        rows += [title for url,title,_ in page.links if '/portfolio/' in url]
    out = []
    for title in rows:
        if not title_valid(title,model_names):continue
        if not identity(title,model_names) and not (dedicated and not confirmed_only and re.search(r'(?i)\bno\.\s*\d+',title)):continue
        # Only explicit work-like evidence, not generic profiles or news prose.
        if not (metadata(title)['issue_number'] or re.search(r'(?i)photobook|写真|화보|グラビア|DJAWA|ArtGravia|Cream\s*Soda|MAXIM|CRAZY\s*GIANT',title)):
            continue
        if len(title_key(title,model_names)) >= 3:
            out.append(title)
    return list(dict.fromkeys(out))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None


class Reader:
    def __init__(self):
        self.opener=build_opener(NoRedirect())
        self.robots={}
        self.blocked=set()
        self.status=Counter()
        self.search_http=0
        self.internal_http=0
        self.forms_by_model={}
        self.search_denied=False
    def raw(self,url,html=True):
        host=urlsplit(url).hostname
        if host in self.blocked: return None
        if host=='www.bing.com' and urlsplit(url).path=='/search': self.search_http+=1
        try:
            with self.opener.open(Request(url,headers={'User-Agent':AGENT,'Accept':'text/html' if html else 'text/plain'}),timeout=10) as r:
                if html and 'html' not in r.headers.get('Content-Type','').lower():
                    self.status['not_html']+=1; return None
                data=r.read(LIMIT+1)
                if len(data)>LIMIT: self.status['oversized']+=1; return None
                text=data.decode(r.headers.get_content_charset() or 'utf-8',errors='replace')
                if html and (re.search(r'<title>\s*(?:just a moment|access denied|security check|verify you are human|captcha)',text,re.I) or re.search(r'<(?:form|iframe)\b[^>]*(?:challenge-form|captcha)',text,re.I) or any(re.search(r'성인\s*인증|본인인증|로그인이 필요|로그인 후 이용|age verification|sign in to continue',t,re.I) for _,t in Markup(text).rows)):
                    self.blocked.add(host); self.status['access_boundary']+=1; return None
                self.status['ok']+=1
                return text
        except HTTPError as e:
            self.status[f'http_{e.code}']+=1
            if e.code in (401,403,429): self.blocked.add(host)
        except (URLError,TimeoutError,OSError): self.status['network_error']+=1
        return None
    def get(self,url,allowed):
        p=urlsplit(url)
        if p.scheme!='https' or p.hostname not in allowed or p.username or p.password or p.port not in (None,443): return None
        if re.search(r'\.(?:jpe?g|png|webp|gif|zip|rar|7z|mp4|pdf)(?:$|/)',p.path,re.I): return None
        if p.hostname in self.blocked: return None
        if p.hostname not in self.robots:
            robots=self.raw(f'https://{p.hostname}/robots.txt',False)
            # Fail closed if the site's rules cannot be read.
            if robots is None: self.blocked.add(p.hostname); return None
            parser=RobotFileParser(); parser.parse(robots.splitlines()); self.robots[p.hostname]=parser
        if not self.robots[p.hostname].can_fetch(AGENT,url): self.status['robots_denied']+=1; return None
        time.sleep(1)
        return self.raw(url)
    def register_forms(self,model,url,html):
        for f in Markup(html).forms:
            attrs=f['attrs']; controls=f['controls']
            if f['unsafe'] or attrs.get('method','get').lower()!='get' or len(controls)!=1: continue
            tag,control=controls[0]; name=control['name']; kind=control.get('type','text').lower()
            if tag!='input' or kind not in ('text','search') or not re.fullmatch(r'[\w-]{1,40}',name): continue
            if kind!='search' and name.lower() not in ('q','s','search','query','keyword','keywords'): continue
            action=urljoin(url,attrs.get('action') or url); p=urlsplit(action)
            if p.scheme!='https' or p.hostname!=urlsplit(url).hostname or p.query or p.username or p.password: continue
            pair=(action,name)
            rows=self.forms_by_model.setdefault(model,[])
            if pair not in rows: rows.append(pair)
    def internal_search(self,model,query):
        results=[]
        for action,name in self.forms_by_model.get(model,[])[:2]:
            url=action+'?'+urlencode({name:query}); host=urlsplit(url).hostname
            before=self.status.copy()
            html=self.get(url,{host})
            # Count only a request sent, not a preflight denial.
            delta=self.status-before
            if any(k not in ('robots_denied',) for k in delta): self.internal_http+=1
            if not html: continue
            for href,title,_ in Markup(html).links:
                link=urljoin(action,href); p=urlsplit(link)
                if p.scheme=='https' and p.hostname==host and p.path not in ('/',urlsplit(action).path):
                    if any(t in norm(title) for t in norm(query).split() if len(t)>=4): results.append((link,title))
        return list(dict.fromkeys(results))[:10]
    def search(self,query):
        if self.search_denied: return []
        before=self.status['robots_denied']
        html=self.get('https://www.bing.com/search?'+urlencode({'q':query}),{'www.bing.com'})
        if not html:
            if self.status['robots_denied']>before: self.search_denied=True
            return []
        results=[]
        for href,title,in_heading in Markup(html).links:
            if not in_heading: continue
            p=urlsplit(href)
            if p.hostname in {'www.bing.com','bing.com'}:
                enc=parse_qs(p.query).get('u',[''])[0]
                if enc.startswith('a1'):
                    try: href=base64.urlsafe_b64decode(enc[2:]+'='*(-len(enc[2:])%4)).decode()
                    except (ValueError,UnicodeError): continue
            if urlsplit(href).scheme=='https': results.append((href,title))
        return list(dict.fromkeys(results))[:10]


def run(names, known, sources, reader, previous=None, budget=48, api=None):
    prev=previous or {}
    candidates={}; rejected=dict(prev.get('rejected_candidates',{})); refine_counts=Counter(); alias_hits={m:Counter() for m in names}
    indices={m:index_known(known[m],names[m]) for m in names}
    def add_row(row,old_id=None):
        m=row['model'];title=row['title'];why=classify(title,names[m],indices[m],row.get('publisher'))
        row=clean_record(row,names[m])
        if why!='candidate':
            key=old_id or m+':'+title
            rejected[key]={**row,'reason':why}
            refine_counts[m+':'+why]+=1
            return
        cid=m+':'+candidate_key(title,names[m],row.get('publisher'))
        target=candidates.setdefault(cid,row)
        for field in ('sources','confirmed_sources'):
            for e in row.get(field,[]):
                if e not in target.setdefault(field,[]):target[field].append(e)
        if old_id is not None and target is not row:refine_counts[m+':duplicate']+=1
    for old_id,row in prev.get('candidates',{}).items():add_row(row,old_id)
    initial=set(candidates)
    def lists(src,html):
        m=src['model'];url=src['url']
        dedicated=src.get('mode')=='numbered' and any(identity(t,names[m]) for tag,t in Markup(html).rows if tag in ('h1','title'))
        titles=extract(html,names[m],src.get('mode')=='portfolio',dedicated=dedicated)
        for alias in names[m]:
            alias_hits[m][alias]+=sum(identity(t,[alias]) for t in titles)
        return titles

    trusted={m:{urlsplit(s['url']).hostname for s in sources if s['model']==m and s['tier'] in TRUSTED} for m in names}
    stages=[]; queries_seen=set(); visited=set(); seen_hosts=set(); confirmed_before={k for k,v in candidates.items() if v.get('confirmed_sources')}
    def record(m,title,url,tier,confirmed=False):
        add_row({'model':m,'title':title,**metadata(title),'sources':[{'url':url,'tier':tier}],'confirmed_sources':[url] if confirmed else []})
    for depth in range(1,4):
        before=set(candidates); before_hosts=set(seen_hosts); requests=0
        before_confirmed={k for k,v in candidates.items() if v['confirmed_sources']}
        before_http=getattr(reader,'search_http',None)
        before_internal=getattr(reader,'internal_http',0)
        if depth==1:
            for src in sources:
                m=src['model']; url=src['url']; host=urlsplit(url).hostname
                html=reader.get(url,{host}); visited.add(url)
                if not html: continue
                seen_hosts.add(host)
                if src['tier'] in TRUSTED and hasattr(reader,'register_forms'): reader.register_forms(m,url,html)
                for title in lists(src,html):
                    record(m,title,url,src['tier'])
            queues={m:model_queries(ns) for m,ns in names.items()}
        else:
            queues={m:[] for m in names}
            for row in candidates.values():
                m=row['model']; title=row['title']
                # Different forms on successive rounds; unknown titles are never
                # required to match an existing album ID.
                q=f'"{names[m][0]}" "{title}"' if depth==2 else f'"{title}" '+(row['publisher'] or names[m][-1])
                queues[m].append(q)
        while requests<budget and any(queues.values()):
            for m,queue in queues.items():
                if not queue or requests>=budget: continue
                q=queue.pop(0); qkey=(m,q)
                if qkey in queries_seen: continue
                queries_seen.add(qkey); requests+=1
                hits=api.search(q,trusted[m]) if api else []
                if not hits:hits=reader.search(q)
                if not hits and hasattr(reader,'internal_search') and reader.internal_http-before_internal<12:
                    hits=reader.internal_search(m,q)
                for url,title in hits:
                    host=urlsplit(url).hostname
                    if host not in trusted[m]: continue
                    if url in visited: continue
                    visited.add(url)
                    html=reader.get(url,trusted[m])
                    if not html: continue
                    seen_hosts.add(host)
                    for observed in extract(html,[n for n in names[m] if len(norm(n))>=3 and n.casefold()!='yui'] or names[m],confirmed_only=True):
                        record(m,observed,url,'verified_public_page',confirmed=True)
        stages.append({'stage':depth,'new_candidates':len(set(candidates)-before),'search_attempts':requests,'search_requests':requests if before_http is None else reader.search_http-before_http,'internal_search_requests':getattr(reader,'internal_http',0)-before_internal,'new_domains':len(seen_hosts-before_hosts),'new_confirmed':len({k for k,v in candidates.items() if v['confirmed_sources']}-before_confirmed),'new_photos':0})
    # A short catalogue heading can be an alias of one longer unresolved
    # candidate. Do not count it as a second work; retain evidence for review.
    for key,row in list(candidates.items()):
        if row.get('confirmed_sources') or row.get('issue_number'):continue
        k=row['normalized_title']
        if len(k.split())!=1 or len(k)<5:continue
        matches=[other for other,v in candidates.items() if other!=key and v['model']==row['model'] and v['normalized_title'].startswith(k+' ')]
        if len(matches)==1:
            rejected[key]={**row,'reason':'ambiguous_short_alias','possible_candidate':matches[0]}
            refine_counts[row['model']+':ambiguous_short_alias']+=1
            del candidates[key]
    confirmed={k for k,v in candidates.items() if v['confirmed_sources']}
    return {'schema_version':1,'candidates':candidates,'rejected_candidates':rejected,'api_cache':api.cache if api else prev.get('api_cache',{}),'stages':stages,'summary':{'new_candidates':len(set(candidates)-initial),'new_confirmed':len(confirmed-confirmed_before),'new_candidates_confirmed':len((set(candidates)-initial)&confirmed),'new_photos':0,'known_candidates':len(candidates),'by_model':{m:{'remaining_candidates':sum(v['model']==m for v in candidates.values()),'confirmed':sum(v['model']==m and bool(v['confirmed_sources']) for v in candidates.values()),'new_photos':0,'alias_hits':dict(alias_hits[m])} for m in names},'refinement':dict(refine_counts),'api':api.summary() if api else {},'status':dict(reader.status)}}


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--previous',type=Path);p.add_argument('--budget',type=int,default=48);p.add_argument('--api-allowance',type=int,default=0);a=p.parse_args()
    db=json.loads((ROOT/'source-names.json').read_text());names={m:[x['name'] for x in rows] for m,rows in db['model_names'].items()}
    names['yui']=list(dict.fromkeys(names.get('yui',[])+['심유이','심혜성','Yui Sim','ゆい','沈慧圣','沈惠星','super_yuisan']))
    known={m:[] for m in names}
    for m in names:
        folder=ROOT.parent/f'{m}-gallery'
        for file in ('stored-albums.json','owner-index.json'):
            path=folder/file
            if path.exists():known[m]+=[r for r in json.loads(path.read_text()).get('albums',[]) if r.get('title') and r.get('images')]
        ids={r['id'] for r in known[m] if r.get('id')}
        path=folder/'public-work-pages.json'
        if path.exists():known[m]+=[r for r in json.loads(path.read_text()).get('albums',[]) if r.get('id') in ids and r.get('title')]
        for work,rows in db['works'].items():
            if work.startswith(m+':') and work.split(':',1)[1] in ids:known[m]+=[{'title':x['name']} for x in rows]
    sources=json.loads((ROOT/'global_source_registry.json').read_text())['sources']
    # Existing independently recorded public publisher and press origins.
    sources += [dict(model=m,tier=t,url=u,mode='reference') for m,t,u in (
        ('mimmi','press','https://www.gosiweek.com/article/1065603550456241'),
        ('mimmi','official','https://www.artgravia.com/'),
        ('mimmi','official','https://www.cream-soda.co.kr/mimmi'),
        ('yui','official','https://www.artgravia.com/'),
    )]
    prev=json.loads(a.previous.read_text()) if a.previous and a.previous.exists() else None
    result=run(names,known,sources,Reader(),prev,a.budget,SearchAPI(prev,a.api_allowance))
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    assert json.loads(a.out.read_text())==result
    print('DISCOVERY_RESULT',json.dumps({'stages':result['stages'],'summary':result['summary']},ensure_ascii=False),flush=True)

if __name__=='__main__': main()

