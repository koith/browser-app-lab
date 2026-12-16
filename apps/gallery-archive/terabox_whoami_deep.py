"""Diagnostic only. Never prints cookies, raw bodies, or unmasked emails.
For any unmasked email found, prints only whether its sha256 equals the candidate hash."""
import hashlib, json, os, re, sys, urllib.request, urllib.parse
sys.path.insert(0, 'apps/mimmi-gallery/cloud/gateway')
from cookie_format import cookie_header
CAND = 'ca5d43029494b40b04cd669718154479246e9bb62b6ad4add54d1968eef9584c'  # sha256 of the owner's suspected login email
H = 'https://www.terabox.com'
BASE = 'app_id=250528&web=1&channel=dubox&clienttype=0'
EMAIL = re.compile(r'[A-Za-z0-9._%+*-]{1,64}@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
SAFE_NUM = re.compile(r'(quota|total|used|free|vip|level|type|expire|time|country|region|login|third|bind|provider|source|platform|oauth|google|apple|facebook|phone_bind|has_|is_)', re.I)
def get(path):
    sep = '&' if '?' in path else '?'
    req = urllib.request.Request(H + path + sep + BASE, headers={'Cookie': HDR, 'User-Agent': 'Mozilla/5.0', 'Referer': H + '/main'})
    with urllib.request.urlopen(req, timeout=25) as r: return r.read(400000).decode('utf-8', 'replace')
def mask(s):
    u, d = s.split('@', 1); return u[:3] + '*'*max(1,len(u)-3) + '@' + d
def report(model, path, body):
    emails = sorted(set(EMAIL.findall(body)))
    verdict = []
    for e in emails:
        if '*' in e: verdict.append(('masked', mask(e) if '*' not in e[:3] else e.split('@')[0][:3]+'****@'+e.split('@')[1], len(e.split('@')[0])))
        else: verdict.append(('UNMASKED', mask(e), 'MATCH_kimjiok777' if hashlib.sha256(e.lower().encode()).hexdigest()==CAND else 'NO_MATCH'))
    info = {}
    try:
        d = json.loads(body)
        def walk(o, p=''):
            if isinstance(o, dict):
                for k, v in o.items(): walk(v, f'{p}.{k}' if p else k)
            elif isinstance(o, list):
                for i, v in enumerate(o[:2]): walk(v, f'{p}[{i}]')
            elif isinstance(o, (int, float, bool)) or (isinstance(o, str) and len(o) < 40 and '@' not in o and not re.search(r'(token|cookie|ndus|bduss|sign|key|uk|uid|phone|name|avatar|url|head)', p, re.I)):
                if SAFE_NUM.search(p.split('.')[-1]): info[p] = o
        walk(d); errno = d.get('errno', d.get('error_code', '?')) if isinstance(d, dict) else '?'
    except Exception: errno = 'html'
    print('DEEP', model, path.split('?')[0], 'errno=' + str(errno), 'emails=' + json.dumps(verdict, ensure_ascii=False), json.dumps(info, ensure_ascii=False)[:900])
PATHS = ['/api/user/getinfo?need_selfinfo=1&need_secret_info=1&need_relation=0', '/passport/get_info', '/api/quota?checkexpire=1&checkfree=1',
         '/rest/2.0/membership/proxy/user?method=query', '/passport/account/info', '/passport/user/info', '/passport/get_bind_info', '/passport/bind/list',
         '/passport/thirdparty/list', '/api/user/setting', '/api/account/info', '/main', '/main?category=all', '/setting', '/account/setting', '/webmaster/index']
for model, var in (('yui', 'YUI_COOKIE'), ('mimmi', 'MIMMI_COOKIE')):
    HDR = cookie_header(os.environ.get(var, ''))
    if model == 'mimmi': PATHS = PATHS[:2]  # same account already confirmed; just re-check
    for p in PATHS:
        try: report(model, p, get(p))
        except Exception as e: print('DEEP', model, p.split('?')[0], 'err', type(e).__name__, getattr(e, 'code', ''))
