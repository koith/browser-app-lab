"""Conservative bibliographic matching; no photo/network access."""
import re
import unicodedata

PUBLISHERS=r'Art\s*Gravia|Cream\s*Soda|DJAWA|MAXIM|CRAZY\s*GIANT|SWEETBOX|SWTB|Milky\s*Bomb|Yo-U|PUSSYLET|BCUT'
SERIALS={'artgravia','creamsoda','sweetbox','swtb','pussylet','crazygiant'}
NOISE=re.compile(r'持续更新|作品合集|写真合集|图片合集|写真作品推荐|作品目录资料页|更新情况|出生地|职业[:：]|昵称[:：]|资料上|后续新增|创作方向|图集预览|介绍|profile|biography|about us|collection of|作品紹介|プロフィール|(?:^|\s)更新[:：]',re.I)

def norm(s):
    return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',str(s)).casefold()))

def publisher_key(value):
    return re.sub(r'[^a-z0-9]','',''.join(str(value or '').casefold().split()))

def publisher_number(title, publisher=None, album_id=''):
    # Catalogue NO.### is often only a site's row number, not an issue.
    text=unicodedata.normalize('NFKC', title)
    p=re.search(PUBLISHERS,text,re.I)
    pub=publisher_key(p[0] if p else publisher)
    if pub not in SERIALS: return None
    if pub=='swtb': pub='sweetbox'
    if p:
        tail=text[p.end():]
        v=re.search(r'(?i)\b(?:vol(?:ume)?\.?|issue|no\.)\s*[-:#]?\s*(\d{1,5})\b',tail)
        if v:return pub,int(v[1])
        if pub=='artgravia':
            v=re.match(r'\s*[-:#]?\s*(\d{1,5})\b',tail)
            if v:return pub,int(v[1])
    if pub=='artgravia':
        v=re.search(r'(?i)artgravia[-_ ]?(\d{1,5})\b',album_id)
        if v:return pub,int(v[1])
    return None

def title_key(title,names):
    t=unicodedata.normalize('NFKC',title).casefold()
    # Remove only catalogue decoration; retain series, part and edition.
    t=re.sub(r'\bno\.\s*\d+\b|作品编号\s*\d+\s*[:：]?',' ',t)
    t=re.sub(r'[\[（(【]\s*\d+\s*p(?:\s*\d+\s*v)?[^\]）)】]*[\]）)】]',' ',t,flags=re.I)
    t=re.sub(r'\b\d+p\d+v\b',' ',t,flags=re.I)
    t=re.sub(r'(?<=[a-z])\s*\([가-힣]{2,12}\)',' ',t)
    t=re.sub(r'[\[（(【][^\]）)】]{0,100}(?:\d\s*(?:p\b|photos?\b|gb\b|mb\b|videos?\b)|ai\s*(?:enhanced|보정)|公開|공개)[^\]）)】]*[\]）)】]',' ',t,flags=re.I)
    t=re.sub(r'\b\d+\s*(?:p\b|photos?\b|videos?\b|gb\b|mb\b)',' ',t)
    t=re.sub(r'\b(?:ai\s*enhanced|page\s*\d+|full\s*\.?\s*ver|full|s\s*\.?\s*ver|photo\s*set|photograph)\b',' ',t)
    t=re.sub(PUBLISHERS,' ',t,flags=re.I)
    t=re.sub(r'\b(?:photo|photos|photobook|gallery|public|preview|sample|samples|english|language|cosplay|sexy girl)\b|사진\s*미리보기|공개\s*(?:사진|샘플|웹판|본)?|写真套图|写真|화보|グラビア',' ',t)
    for n in sorted(names,key=len,reverse=True):
        n=unicodedata.normalize('NFKC',n).casefold()
        if n.isascii():t=re.sub(r'(?<!\w)'+re.escape(n)+r'(?!\w)',' ',t)
        else:t=t.replace(n,' ')
    t=re.sub(r'\((?:\?+|ミップ|デプワ|미미|유이)\)',' ',t)
    t=re.sub(r'\bvol(?:ume)?\.?\s*(\d+)',r' vol \1 ',t)
    t=re.sub(r'\b(?:ver|version)\s*([ab])\b',r' ver \1 ',t)
    return norm(t)

def title_valid(title,names):
    if not isinstance(title,str) or not 5<=len(title)<=112 or NOISE.search(title): return False
    if len(re.findall(r'[。！？；;]',title))>=1 or title.count('，')>=2:return False
    if len(title.split())>22:return False
    k=title_key(title,names)
    if len(k)<3:return False
    if re.fullmatch(r"(?:s\s+)?(?:1st|2nd|3rd|first|second|third)\s+(?:book|photo book)",k): return False
    if re.fullmatch(r'(?:\d+|vol\s*\d+|1st|2nd|3rd|first|second|third|作品|写真|图集|coser|도서)',k) and not publisher_number(title):return False
    if re.search(r'白色护士|黑兔造型|护士装写真|韩国coser',title,re.I) and not re.search(r'\b(?:vol|no)\.?\s*\d+',title,re.I):return False
    return True

def keys(title,names):
    k=title_key(title,names)
    # Names after a publisher are often secondary model credits; only remove
    # explicit variants of the same title, never numbers or part markers.
    out={k,k.replace('rudy 2 ','rudy2 '),k.replace('rudy2 ','rudy ')}-{''}
    holiday=re.match(r'^(christmas special 20\d{2})(?:\s+super sonico)?$',k)
    if holiday:out.add(holiday[1])
    short=re.search(r'(?i)^(.+?)\s*\(([a-z][a-z0-9 &:-]{3,60})\)\s*$',str(title))
    if short and not re.search(r'\b(?:part|vol|ver|photo|video|sample|preview)\b',short[2],re.I):
        alias=title_key(short[1],names)
        if len(alias)>=5:out.add(alias)
    return out

def index_known(known,names):
    titlekeys=set();pubnums=set()
    for obj in known:
        row=obj if isinstance(obj,dict) else {'title':obj}
        title=row.get('title','')
        if not title:continue
        titlekeys.update(keys(title,names))
        pn=publisher_number(title,row.get('publisher'),row.get('id',''))
        if pn:pubnums.add(pn)
    return titlekeys,pubnums

def classify(title,names,index,publisher=None):
    if not title_valid(title,names):return 'not_title'
    titlekeys,pubnums=index
    pn=publisher_number(title,publisher)
    if pn and pn in pubnums:return 'existing_issue'
    k=title_key(title,names)
    if keys(title,names)&titlekeys and not (pn and re.fullmatch(r'vol \d+',k)):return 'existing_title'
    # A bare series name is not proof of a missing edition when numbered
    # editions of the same title are already owned. Keep it for review.
    if any(re.fullmatch(re.escape(k)+r' (?:vol|part|ver) (?:\d+|[ab])',x) or re.fullmatch(re.escape(k)+r' [ab] ver',x) for x in titlekeys):return 'ambiguous_edition'
    if k.endswith(' i') and k[:-2] in titlekeys:return 'ambiguous_edition'
    return 'candidate'

def candidate_key(title,names,publisher=None):
    pn=publisher_number(title,publisher)
    if pn:return f'{pn[0]}:issue:{pn[1]}'
    # Publisher only (without a true issue) is not an identity by itself.
    return title_key(title,names)

def clean_record(row,names):
    row=dict(row); title=row['title']; pn=publisher_number(title,row.get('publisher'))
    local=re.search(r'(?i)\bno\.\s*(\d+)|作品编号\s*(\d+)',title)
    row['catalogue_row_number']=next((v for v in local.groups() if v),None) if local else None
    row['issue_number']=str(pn[1]) if pn else None
    row['normalized_title']=title_key(title,names)
    return row
