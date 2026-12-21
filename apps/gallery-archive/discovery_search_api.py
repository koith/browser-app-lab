"""Optional search-provider adapters. Quota is reserved before requests."""
import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
from urllib.error import HTTPError, URLError

DEFAULT_DAILY=20
MAX_DAILY=100
CACHE_DAYS=7
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): return None

def config(env=None):
    env=os.environ if env is None else env
    for p in ('TAVILY','SERPER'):
        if env.get(p+'_API_KEY'):return p.lower(),env[p+'_API_KEY']
    return None,None

def utc_day():return datetime.now(timezone.utc).date().isoformat()

def reserve(state,day,limit,enabled):
    if not 0<=limit<=MAX_DAILY:raise ValueError('daily quota out of range')
    state=dict(state);used=state.get('reserved',0) if state.get('day')==day else 0
    if not isinstance(used,int) or used<0:raise ValueError('invalid reservation')
    n=max(0,limit-used) if enabled else 0
    return {'day':day,'reserved':used+n},n

def read_json(path,default):
    return json.loads(path.read_text()) if path.exists() else default

class SearchAPI:
    def __init__(self,previous=None,allowance=0,env=None,transport=None):
        self.provider,self.key=config(env)
        self.allowance=max(0,min(MAX_DAILY,allowance))
        self.cache=dict((previous or {}).get('api_cache',{}))
        self.calls=0;self.hits=0;self.failures=0;self.blocked=False
        self.transport=transport or self.request
        now=datetime.now(timezone.utc).timestamp()
        self.cache={k:v for k,v in self.cache.items() if 0<=now-v.get('cached_at',0)<=CACHE_DAYS*86400}
    def request(self,query,domains):
        if self.provider=='tavily':
            url='https://api.tavily.com/search';headers={'Authorization':'Bearer '+self.key}
            payload={'query':query,'search_depth':'basic','max_results':10,'include_domains':sorted(domains),'include_raw_content':False,'include_images':False,'include_answer':False,'auto_parameters':False,'safe_search':True}
            field='results';link='url'
        else:
            url='https://google.serper.dev/search';headers={'X-API-KEY':self.key}
            domain_filter=' OR '.join('site:'+x for x in sorted(domains))
            payload={'q':query+' ('+domain_filter+')','num':10}
            field='organic';link='link'
        headers['Content-Type']='application/json'
        req=Request(url,data=json.dumps(payload).encode(),headers=headers,method='POST')
        with build_opener(NoRedirect()).open(req,timeout=15) as r:
            raw=r.read(1_000_001)
            if len(raw)>1_000_000:raise ValueError('response too large')
            data=json.loads(raw)
        return [(x.get(link),x.get('title')) for x in data.get(field,[]) if isinstance(x,dict)]
    def search(self,query,domains):
        if not domains:return []
        # Cache contains only public, approved-origin URL and heading metadata.
        key=hashlib.sha256(json.dumps([query,sorted(domains)],ensure_ascii=False).encode()).hexdigest()
        if key in self.cache:
            self.hits+=1;return [tuple(x) for x in self.cache[key]['results']]
        if not self.key or self.blocked or self.calls>=self.allowance:return []
        self.calls+=1
        try:
            raw=self.transport(query,domains)
            results=[]
            for url,title in raw:
                if not isinstance(url,str) or not isinstance(title,str):continue
                p=urlsplit(url)
                if p.scheme=='https' and p.hostname in domains and not p.username and not p.password:
                    results.append([url,title[:180]])
            results=results[:10]
        except HTTPError as e:
            self.failures+=1
            if e.code in (401,403,429):self.blocked=True
            return []
        except (URLError,TimeoutError,OSError,ValueError,TypeError):
            self.failures+=1;return []
        self.cache[key]={'cached_at':datetime.now(timezone.utc).timestamp(),'results':results}
        return [tuple(x) for x in results]
    def summary(self):
        return {'provider':self.provider,'enabled':bool(self.key),'reserved_for_run':self.allowance,'requests':self.calls,'cache_hits':self.hits,'failures':self.failures,'cache_entries':len(self.cache)}

def main():
    p=argparse.ArgumentParser();p.add_argument('--quota',type=Path,required=True);p.add_argument('--allowance',type=Path,required=True);p.add_argument('--limit',type=int,default=DEFAULT_DAILY);a=p.parse_args()
    _,key=config();prev=read_json(a.quota,{})
    state,n=reserve(prev,utc_day(),a.limit,bool(key))
    a.allowance.write_text(str(n))
    if key:
        a.quota.parent.mkdir(parents=True,exist_ok=True)
        a.quota.write_text(json.dumps(state)+'\n')
    print('SEARCH_API_RESERVATION',json.dumps({'enabled':bool(key),'allowance':n,'limit':a.limit}))
if __name__=='__main__':main()
