"""Print a masked account identity for each archive secret. Never prints cookies or raw bodies."""
import json, os, re, sys, urllib.request
sys.path.insert(0, 'apps/mimmi-gallery/cloud/gateway')
from cookie_format import cookie_header
HOSTS = ['www.terabox.com', 'www.1024tera.com', 'www.terabox.app', 'www.4funbox.com']
PATHS = ['/passport/get_info', '/api/user/getinfo?need_selfinfo=1', '/rest/2.0/membership/proxy/user?method=query', '/api/check/login', '/api/uinfo']
KEY = re.compile(r'(mail|name|nick|phone|account|uk|login|user)', re.I)
def mask(v):
    s = str(v)
    if '@' in s:
        u, d = s.split('@', 1); return (u[:4] + '***' if len(u) > 4 else u[:1] + '***') + '@' + d
    if len(s) > 6: return s[:3] + '***' + s[-2:]
    return s
def walk(o, out, p=''):
    if isinstance(o, dict):
        for k, v in o.items(): walk(v, out, f'{p}.{k}' if p else k)
    elif isinstance(o, list):
        for i, v in enumerate(o[:3]): walk(v, out, f'{p}[{i}]')
    elif o not in (None, '', 0) and KEY.search(p.split('.')[-1]) and not re.search(r'(token|cookie|ndus|bduss|sign|key)', p, re.I):
        out[p] = mask(o)
for model, var in (('yui', 'YUI_COOKIE'), ('mimmi', 'MIMMI_COOKIE')):
    sec = os.environ.get(var, '')
    if not sec: print('WHOAMI', model, 'secret_missing'); continue
    hdr = cookie_header(sec)
    for h in HOSTS:
        for path in PATHS:
            req = urllib.request.Request(f'https://{h}{path}', headers={'Cookie': hdr, 'User-Agent': 'Mozilla/5.0', 'Referer': f'https://{h}/'})
            try:
                with urllib.request.urlopen(req, timeout=20) as r: body = r.read(200000)
                d = json.loads(body)
            except Exception as e:
                print('WHOAMI', model, h + path.split('?')[0], 'err', type(e).__name__); continue
            out = {}; walk(d, out)
            print('WHOAMI', model, h + path.split('?')[0], 'errno=' + str(d.get('errno', d.get('error_code', '?'))), json.dumps(out, ensure_ascii=False)[:600])
