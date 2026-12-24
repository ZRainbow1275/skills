"""Render an eight-chapter interactive research atlas. No network or dependencies."""
import json, re, hashlib, argparse, sys, base64, math
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
from collections import Counter
import evidence as ev
import batch_audit

ROOT=Path(__file__).resolve().parents[1]
KEYS='overview growth product unit activity social demand events'.split()
GRAPH=set('bars part chart change bridge matrix cloud'.split())
OTHER=set('gallery explore flow pair timeline replay scenario'.split())
def require(x,msg):
    if not x: raise ValueError(msg)
def word(d,key,n=10000):
    v=ev.string(d,key)
    require(len(v)<=n,key+' too long')
    return v
def obj(path):
    return json.loads(Path(path).read_text('utf8'))
def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def uri(url):
    from urllib.parse import unquote_plus
    a=urlsplit(url)
    require(a.scheme in ('http','https') and a.hostname and not a.username and not a.password and not re.search(r'(?i)[?&](auth|signature|token|secret|key|password|cookie|api_key|access_token|sig|x-amz-signature|x-goog-signature)=',unquote_plus(url)) and not re.search(r"[\x00-\x20<>]",url),'unsafe URL')
def sane(v):
    return type(v) in (int,float) and math.isfinite(v)
def okrows(o):
    k=o['kind']
    require(k in GRAPH|OTHER,'unrecognised component '+str(k))
    if k=='scenario':
        require(all(sane(o[p]) for p in 'rate min max step start periods base'.split()) and o['step']>0 and o['periods']>0 and o['min']<=o['rate']<=o['max'],'scenario range')
        return
    a=o['rows']
    require(isinstance(a,list) and len(a)>0 and all(isinstance(r,list) and len(r)>=2 for r in a),'missing rows')
    if k in ('matrix','explore'):
        require(all(len(r)==len(o['cols']) for r in a),'matrix columns')
        if k=='matrix':
            require(all(v is None or sane(v) for r in a for v in r[1:]),'heat values')
            for z in ('details','cells','display','paths'):
                if z in o:require(len(a)==len(o[z]) and all(len(r)==len(o['cols'])-1 for r in o[z]),'heat '+z)
            require(0<=o.get('active',0)<len(a)*(len(o['cols'])-1),'bad active cell')
            for row in o.get('paths',[]):
                for item in row:
                    require(not item or isinstance(item,str),'invalid drill link')
        else:
            require(len(o['rowRefs'])==len(a) and all(0<=i<len(o['cols']) for i in o.get('filters',[])),'explorer source/column')
    if k=='chart':
        require(1<=len(o['labels'])<=7 and len(a)>=2 and all(len(r)==len(o['labels'])+1 and all(v is None or sane(v) for v in r[1:]) for r in a) and any(v is not None for r in a for v in r[1:]),'trend')
    if k=='part':
        require(all(len(r[1])==len(o['labels'])<=7 and all(sane(v) and v>=0 for v in r[1]) and sum(r[1])>0 for r in a),'exclusive parts')
    if k in ('bars','bridge'): require(all(sane(r[1]) for r in a),'invalid quantity')
    if k=='bridge':
        total=0
        for i,r in enumerate(a):
            if len(r)>2 and r[2]:
                if i:require(abs(total-r[1])<.00001,'bridge not balanced')
                total=r[1]
            else:total+=r[1]
    if k in ('cloud','change'):
        require(len(o['labels'])==2 and all(sane(r[1]) and sane(r[2]) for r in a),'two measured series')
        if k=='cloud':require(all(min(r[1:3])>=0 for r in a),'negative scatter axes')
    if k in ('gallery','pair','flow','timeline'):require(all(len(r)==3 for r in a),'triple required')
    if k=='replay':
        require(len(a)>=3 and len(set(r[0] for r in a))>=3 and all(len(r)==4 and all(isinstance(v,str) and v.strip() for v in r) for r in a),'interaction needs at least 3 observations')
        for f in ('context','stop','method','observed_at'):word(o,f)
        require(o['method'] in ['computer_use','browser','device','app'],'live interaction required')
        if o.get('precision')=='day':ev.dt.date.fromisoformat(o['observed_at'])
        else:ev.time(o['observed_at'])
def validate(d):
    require(isinstance(d.get('reads'),list) and all(isinstance(r,list) and len(r)==7 and all(isinstance(q,str) and q.strip() for q in r) for r in d['reads']),'reading index')
    require(d.get('method') and all(len(r)==2 for r in d['method']),'methods')
    require(d['schema']=='industry.atlas/1','schema')
    for f in ['brand','title','cutoff','issue','scope']:word(d,f)
    require([s['key'] for s in d['chapters']]==KEYS,'eight ordered chapters')
    require(bool(d['images']),'missing originals')
    db=d['sources']
    for k,s in db.items():
        require(re.fullmatch('[A-Za-z0-9_-]+',k),'source ID')
        uri(s['url'])
        for f in ['title','date','note','upstream']:word(s,f)
    for v in d['images'].values():
        require(v['ref'] in db and re.fullmatch(r'data:image/(?:jpeg|webp|png);base64,[A-Za-z0-9+/=]+',v['src']),'image data or citation')
        b=base64.b64decode(v['src'].split(',')[1],validate=True)
        require(b.startswith((b'\x89PNG\r\n\x1a\n',b'\xff\xd8\xff')) or (b[:4]==b'RIFF' and b[8:12]==b'WEBP'),'image signature')
        word(v,'alt');word(v,'credit')
    ids=set();counts=Counter();multi=0;occupied=set('shade label x dataset menu find lib base mode raw judgement method list readcsv zoom subset csvphone'.split())|{'ch'+str(i) for i in range(8)}
    for s in d['chapters']:
        for key,n in [('label',12),('title',38),('lead',112),('action',78),('reason',450),('rival',340),('trigger',320),('date',70)]:word(s,key,n)
        require(len(s['metrics'])==3 and all(len(x) in (3,4) and x[2] in db for x in s['metrics']),'three linked readings')
        require(s['refs'] and set(s['refs'])<=set(db),'chapter references')
        for k in s['metrics']:require(k[2] in s['refs'],'metric without chapter reference')
        require(len(s['tiles'])>=3,'each chapter needs evidence and counterevidence')
        pos=0;local=Counter()
        for t in s['tiles']:
            key=word(t,'id')
            require(re.fullmatch(r'[a-zA-Z][\w-]+',key) and key not in ids and key not in KEYS and key not in occupied,'repeated or reserved anchor '+key)
            ids.add(key)
            for f,n in [('title',47),('tag',12),('note',110)]:word(t,f,n)
            require(len(t.get('take',''))<=95,'move commentary into detail '+key)
            require(type(t['span'])==int and t['span'] in [4,5,6,7,8,12] and pos+t['span']<=12,'grid overflow '+key)
            pos=(pos+t['span'])%12
            require(t['refs'] and set(t['refs'])<=set(db),'unresolved sources '+key)
            counts[t['kind']]+=1;local[t['kind']]+=1
            if t.get('views'):
                for u in t['views']:
                    require(isinstance(u,dict) and not set(u)&{'id','kind','span','views','refs','tag'},'switch must preserve chart identity')
                    word(u,'tab',48)
                    for fld,n in [('title',47),('note',110),('take',95)]:
                        if fld in u:word(u,fld,n)
                require(len(t['views'])>=2 and all('tab' in v for v in t['views']),'tabs')
                multi+=1
            for v in [t]+[dict(t,**u) for u in t.get('views',[])]:
                okrows(v)
                if 'printNote' in v:word(v,'printNote',160)
                if 'highlight' in v:require(type(v['highlight'])is int and v['highlight']>=0,'highlight index')
                for row in v.get('paths',[]):
                    for join in row:
                        if join and join.startswith('group|'):
                            require(join[6:] in d.get('groups',{}),'unknown evidence subset')
                allref=set(v.get('rowRefs',[]))|{u for r in v.get('cells',[]) for u in r if u}
                if v['kind']=='gallery':allref|={d['images'][r[0]]['ref'] for r in v['rows']}
                if v['kind'] in ('bars','cloud'):allref|={r[3] for r in v['rows'] if len(r)>3 and r[3]}
                require(allref<=set(t['refs']),'cell reference not bound '+key+' '+str(allref-set(t['refs'])))
        require(pos==0,'unclosed row '+s['key'])
        require(sum(local[k] for k in GRAPH)>=1,'each chapter needs quantitative evidence')
        if s['key']=='product':require(local['replay'],'live interaction record')
        if s['key']=='overview':require(len({db[i]['upstream'] for i in s['refs']})>=2,'independent sources needed')
    for s in d['chapters']:
        for k in s['metrics']:
            if len(k)==4:require(k[3] in ids,'metric route')
    require(all(set(g)<=set(x[6] for x in d['reads']) for g in d.get('groups',{}).values()),'outside index')
    quantitative=sum(counts[k] for k in GRAPH)
    require(quantitative*2>=sum(counts.values()),'graphs must be at least half the panels')
    require(counts['matrix']>=2 and counts['explore']>=1 and counts['gallery']>=1 and multi>=2,'missing heatmap, explorer, originals or metric switches')
    require(len(GRAPH&set(counts))>=4,'at least four data encodings')
    validate_reader(d)
    return dict(chapters=8,tiles=sum(counts.values()),quantitative=quantitative,toggles=multi,kinds=dict(counts))
def approved(d,ledger,search,audit,receipts=None,channels=None):
    book=obj(ledger);audit_in=obj(audit);scan=obj(search)
    ac=ev.audit(book)
    require(ac['status']=='complete' and not ac['reviews'] and book['plan']['mode']=='full','research ledger incomplete')
    require(ac=={k:v for k,v in audit_in.items() if k!='input_sha256'} and audit_in['input_sha256']==digest(ledger),'ledger and audit differ')
    require(scan['status']=='complete' and not scan.get('issues') and scan['input_sha256']==digest(ledger),'missing search review')
    target=max(5000,book['plan']['article_target'])
    ids=ac['coverage']['articles']['counted_ids']
    require(len(ids)==scan['funnel']['confirmed_distinct']>=target,'verified full reads below target')
    if scan.get('schema')=='industry.native-audit/1':
        require(receipts and channels and batch_audit.check(ledger,receipts,channels)==scan,'native receipts or channel review changed')
        require(len(scan['checked_ids'])==len(ids) and set(ids)==set(scan['checked_ids']),'search receipts differ')
        require(scan['receipt_sha256'] and scan['review_sha256'] and sum(scan['per_reader'].values())==len(ids),'missing batch fingerprints')
        require(scan['funnel']['remaining']==0 and scan['funnel']['distinct_queries']>0,'incomplete batch')
    else:
        require(scan.get('schema')=='industry.search-audit/1' and not scan['demo'] and scan['funnel']['remaining']==0,'invalid search pipeline export')
    require(len(book['claims'])>=len(d['chapters']) and all(any(cl['text']==c['lead'] and set(d['sources'][s]['ledger_id'] for s in c['refs'])<=set(cl['evidence']) for cl in book['claims']) for c in d['chapters']),'unmatched chapter claims')
    require(d['as_of']==book['plan']['as_of'],'wrong cutoff')
    by={r['id']:r for r in book['articles']}
    for s in d['sources'].values():
        require(s['ledger_id'] in by and by[s['ledger_id']]['status'] in ('full','page_verified') and by[s['ledger_id']]['url']==s['url'],'no ledger original')
    for c in d['chapters']:
        for t in c['tiles']:
            if t['kind']=='replay':
                observed=t['observed_at']
                require(observed<=d['as_of'][:10] if t.get('precision')=='day' else ev.time(observed)<=ev.time(d['as_of']),'interaction after cutoff')
    require(len(d['reads'])==len(ids) and {r[6] for r in d['reads']}==set(ids),'missing index entries')
    for r in d['reads']:
        a=by[r[6]]
        require(a['url']==r[5] and a['title']==r[3] and a['published_at']==r[0] and a['read']['finding']==r[4],'mismatched reading entry')
        uri(r[5])
    return target
# A theme is part of the built-in renderer. Editorial inputs contain facts and
# references, never arbitrary JavaScript, custom CSS or decorative plot points.
def valid_id(k):
    return isinstance(k,str) and re.fullmatch(r'[\w.-]+',k) and k not in {
        '__proto__','constructor','prototype','toString','valueOf'}

def clean_url(s):
    # Keep citations byte-exact through audit. Drop transient redirect parameters
    # from the reader only, preserving meaningful query components and fragments.
    from urllib.parse import urlsplit,urlunsplit,unquote_plus
    p=urlsplit(s)
    keep=[pair for pair in p.query.split('&')
          if unquote_plus(pair.partition('=')[0]).lower() not in ('u_atoken','u_asig')]
    return s if len(keep)==len(p.query.split('&')) else urlunsplit(p._replace(query='&'.join(keep)))

def validate_reader(d):
    sources=d['sources']
    require(all(valid_id(k) for k in sources),'unsafe source ID')
    for k,img in d['images'].items():
        require(valid_id(k),'unsafe image ID')
        if 'title' in img:word(img,'title',80)
        if 'role' in img:require(img['role'] in ('photo','art','table','screen','document'),'image role')
        for kf in ('filename','file'):
            if kf in img:require(re.fullmatch(r'[\w .-]+\.(?:jpe?g|png|webp)',img[kf],re.I),'image filename')
    by_id={r[6]:r for r in d['reads']}
    require(len(by_id)==len(d['reads']),'duplicate reading ID')
    for r in d['reads']:uri(r[5])
    for k,loc in d.get('locators',{}).items():
        require(k in by_id and isinstance(loc,list) and len(loc)==3,'locator ID/shape')
        text,size,at=loc
        require(isinstance(text,str) and len(text)<=100 and len(text.split())<=20,'locator text')
        require(size is None or type(size)is int and size>=len(text),'locator length')
        require(at is None or text and type(at)is int and at>=0 and size is not None and at+len(text)<=size,'locator range')
    for kind in ['editions','tables']:
        objects=d.get(kind,[])
        require(isinstance(objects,list),kind+' list')
        for obj_ in objects:
            word(obj_,'title',150)
            require(obj_['ref'] in sources,'unbound evidence')
            if 'url' in obj_:
                uri(obj_['url'])
                require(obj_['url']==sources[obj_['ref']]['url'],'source URL mismatch')
            if kind=='editions':
                word(obj_,'date',60)
                word(obj_,'url')
                pages=obj_['pages']
                require(isinstance(pages,list) and pages and len(set(pages))==len(pages),'empty or repeated page')
                for url in pages:uri(url)
            else:
                cols=obj_['cols']
                require(isinstance(cols,list) and len(cols)>=2 and all(isinstance(k,str) and k.strip() for k in cols),'table headers')
                require(isinstance(obj_['rows'],list) and obj_['rows'] and all(isinstance(r,list) and len(r)==len(cols)
                    and all(x is None or sane(x) or isinstance(x,str) for x in r) for r in obj_['rows']),'table dimensions')
    tiles={t['id']:t for c in d['chapters'] for t in c['tiles']}
    for i,c in enumerate(d['chapters']):
        if c.get('cover') is not None:
            require(i==0 and c['cover'] in d['images'],'cover image')
            require(d['images'][c['cover']].get('role') not in ('table','screen','document'),'keep evidence uncropped')
        config=c.get('metricPlots',[None]*3)
        require(isinstance(config,list) and len(config)==3,'three metric plot slots')
        for spec in config:
            if spec is None:continue
            require(isinstance(spec,dict) and set(spec)<=set('tile view row series direction reference'.split()),'metric plot fields')
            require(spec.get('tile') in tiles,'metric plot must reference a chart')
            t=tiles[spec['tile']]
            views=t.get('views') or [{}]
            view=spec.get('view',0)
            require(type(view)is int and 0<=view<len(views),'unknown metric view')
            o={**t,**views[view]};kind=o['kind']
            require(kind in GRAPH,'metric plot kind')
            if 'row' in spec:
                require(kind in ('matrix','change','part') and type(spec['row'])is int and 0<=spec['row']<len(o['rows']),'metric row')
            if 'series' in spec:
                require(kind=='chart' and type(spec['series'])is int and 0<=spec['series']<len(o['labels']),'metric series')
            if kind=='cloud':require(spec.get('direction') in ('up','down','flat'),'metric count direction')
            elif 'direction' in spec:raise ValueError('direction requires cloud')
            if 'reference' in spec:require(kind in ('chart','matrix','change','bars','bridge') and sane(spec['reference']),'metric reference')
    for key,group in d.get('bundles',{}).items():
        require(key in sources and isinstance(group,list) and group and set(group)<=set(sources),'unresolved bundle')

def choose_cover(d):
    c=d['chapters'][0]
    if 'cover' in c:return c['cover']
    # Documentary captures, tables and posters are shown in full in the viewer.
    for key,img in d['images'].items():
        if img.get('role') in ('photo','art'):return key
    for key,img in d['images'].items():
        if 'role' in img:continue
        alt=img['alt']
        if re.search(r'原表|图表|海报|扫描|截图|价目|图解|条款|说明书|水印|广告|table|chart|screenshot|poster|document',alt,re.I):continue
        if re.search(r'实景|照片|官图|宣传照|摄影|航拍|现场照|全景|photo|landscape|panorama',alt,re.I):return key
    return None

def prepare_reader(d,receipts=None):
    # Never copy receipt bodies, query history or any other private research layer
    # to the browser. Only explicitly supplied, verified short locators are quoted.
    import copy
    d=copy.deepcopy(d)
    public=set('schema brand title issue scope cutoff as_of groups sources images method reads chapters editionLabel bundles editions tables locators'.split())
    d={k:v for k,v in d.items() if k in public}
    d['chapters'][0]['cover']=choose_cover(d)
    locators=d.setdefault('locators',{})
    if receipts:
        urls={r[5]:r[6] for r in d['reads']}
        seen=set()
        for path in receipts:
            with Path(path).open(encoding='utf-8-sig') as f:
                for line_ in f:
                    if not line_.strip():continue
                    r=json.loads(line_);k=urls.get(r.get('url'))
                    if k is None or k in seen or not isinstance(r.get('body'),str):continue
                    body=r['body']
                    if k in locators:
                        text,size,at=locators[k]
                        if size not in (None,len(body)) or text and not (text in body if at is None else body.startswith(text,at)):continue
                        locators[k]=[text,len(body),body.index(text) if text and at is None else at]
                    else:locators[k]=['',len(body),None]
                    seen.add(k)
        require(set(locators)<=seen,'locator not in corresponding receipt')
    for entry in d['reads']:entry[5]=clean_url(entry[5])
    for a in list(d['sources'].values())+d.get('editions',[])+d.get('tables',[]):
        if 'url' in a:a['url']=clean_url(a['url'])
        if 'pages' in a:a['pages']=[clean_url(u) for u in a['pages']]
    return d

def page(d,*,verified=False,receipts=None):
    d=prepare_reader(d,receipts)
    package=ROOT/'assets'
    def asset(name):return (package/name).read_text('utf8')
    css=asset('atlas.css')+'\n'+asset('atlas-theme.css')
    js=asset('atlas.js')
    for name in ('atlas-shelf','atlas-figures','atlas-lead'):
        marker='/*@'+name+'*/'
        require(js.count(marker)==1,'missing renderer fragment '+name)
        js=js.replace(marker,asset(name+'.js'))
    require('</script' not in js.lower() and '</style' not in css.lower(),'unsafe renderer fragment')
    raw=json.dumps(d,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    status='verified' if verified else 'proof'
    title=escape(d['title']+' · '+d['issue'])
    desc=escape(d['chapters'][0]['lead'],quote=True)
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#0c2d3e">
<meta name="atlas-release" content="{status}"><meta name="atlas-renderer" content="atlas/2">
<meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; connect-src 'none'; object-src 'none'; form-action 'none'">
<title>{title}</title><meta name="description" content="{desc}"><style>{css}</style></head>
<body><header></header><aside></aside><div id="shade"></div><main></main>
<dialog aria-labelledby="label"><div class="top split"><h2 id="label"></h2><button class="icon" id="x" aria-label="关闭"></button></div><div class="inner"></div></dialog>
<noscript><h1>{title}</h1><p>{desc}</p><p>请使用启用 JavaScript 的浏览器打开离线图表。</p></noscript>
<script type="application/json" id="dataset">{raw}</script><script>{js}</script></body></html>'''


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('input',type=Path)
    for k in ('ledger','search','audit'):ap.add_argument('--'+k,type=Path)
    ap.add_argument('--out',required=True,type=Path)
    ap.add_argument('--receipts',type=Path,nargs='+')
    ap.add_argument('--channels',type=Path)
    ap.add_argument('--proof',action='store_true',help='internal layout checks only')
    a=ap.parse_args()
    try:
        d=obj(a.input);stats=validate(d)
        if a.proof:
            d['editionLabel']='排版校对 · 未签发'
            d['title']='校对稿 · '+d['title']
        else:
            require(all((a.ledger,a.search,a.audit)),'three evidence files required')
            approved(d,a.ledger,a.search,a.audit,a.receipts,a.channels)
            d['editionLabel']=d['cutoff']+' · '+format(len(d['reads']),',')+' 篇去重核读'
        require(a.out.suffix=='.html','expected .html')
        html=page(d,verified=not a.proof,receipts=a.receipts)
        with a.out.open('x',encoding='utf8') as f:f.write(html)
        stats.update(renderer='atlas/2',release='proof' if a.proof else 'verified',cover='image' if choose_cover(d) else 'chart',
                     images=len(d['images']),sources=len(d['sources']),reads=len(d['reads']),
                     figure_views=sum(max(1,len(t.get('views',[]))) for c in d['chapters'] for t in c['tiles'] if t['kind'] in GRAPH))
        print(json.dumps(stats,ensure_ascii=False))
    except (ValueError,KeyError,OSError,AttributeError,TypeError,ArithmeticError,IndexError) as e:
        sys.exit('atlas: '+str(e))
if __name__=='__main__':main()
