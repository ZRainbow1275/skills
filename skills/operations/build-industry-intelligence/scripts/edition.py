#!/usr/bin/env python3
"""Build the eight-section, self-contained HTML reader from a reviewed edition."""
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
import argparse, base64, datetime, json, math, re, sys
from decimal import Decimal
from edition_checks import verify
ASSETS=Path(__file__).resolve().parent.parent/'assets'
SLOTS=('overview','growth','product','unit','activity','social','demand','events')
KINDS={'metric','facts','bars','line','table','explorer','replay','photo','scenario','timeline'}
def need(ok,why):
    if not ok: raise ValueError(why)
def h(x):
    return escape(str(x),quote=True)
def nonempty(x):
    return isinstance(x,str) and bool(x.strip())
def number(v):
    return type(v) in (int,float) and math.isfinite(v)
def check_fields(x,keys,ctx):
    for k in keys.split(): need(nonempty(x.get(k)),f'{ctx} missing {k}')
def f(v):
    return f'{v:,}' if type(v) is int else str(v)
def rows(c,n):
    a=c['rows']
    need(a and all(isinstance(row,list) and len(row)==n for row in a),c['title']+' row width')
    return a
def validate(d):
    check_fields(d,'title brand issue as_of scope_note','edition')
    need(d['schema']=='industry.edition/2','schema')
    need(datetime.datetime.fromisoformat(d['as_of']).tzinfo,'as_of timezone')
    need([s[0] for s in d['sections']]==list(SLOTS) and all(len(s)==2 and nonempty(s[1]) for s in d['sections']),'eight ordered sections')
    src=set()
    need(isinstance(d.get('pages'),list) and isinstance(d.get('sources'),list),'pages and sources arrays')
    for s in d['sources']:
        check_fields(s,'id title url date locator','source')
        need(isinstance(s['url'],str) and not any(c.isspace() for c in s['url']),'URL whitespace')
        u=urlsplit(s['url'])
        need(u.scheme in ('http','https') and u.hostname and not u.username and not u.password and not re.search(r'(?i)[?&](?:token|signature|key|auth|session|password|cookie)=',s['url']),'source URL')
        need(re.fullmatch('[a-zA-Z0-9_-]+',s['id']) and s['id'] not in src,'duplicate or unsafe source id')
        src.add(s['id'])
    pages=d['pages']
    need(tuple(dict.fromkeys(p['section'] for p in pages))==SLOTS and [SLOTS.index(p['section']) for p in pages]==sorted(SLOTS.index(p['section']) for p in pages),'group pages by section')
    for i,p in enumerate(pages,1):
        for link in p.get('links',[]):
            need(len(link)==2 and type(link[1]) is int and 1<=link[1]<=len(pages) and nonempty(link[0]),'invalid page link')
        check_fields(p,'tab title lead action note',f'page {i}')
        need(len(p['title'])<=45 and len(p['lead'])<=165 and len(p['action'])<=130,f'page {i}: split long title, lead or action')
        need(isinstance(p['sources'],list) and p['sources'] and set(p['sources'])<=src,f'page {i} unresolved source')
        need(2<=len(p['cards'])<=8,f'page {i} needs 2 to 8 panels')
        width=0
        for c in p['cards']:
            check_fields(c,'kind title',f'p{i}')
            need(c['kind'] in KINDS and c['span'] in (3,4,5,6,7,8,9,12),'unknown panel or span')
            need(c.get('tone','') in ('','navy','mint','clay','ice','green'), 'tone')
            width+=c['span']
            need(width<=12,f'p{i} broken grid')
            if width==12: width=0
            if 'to' in c: need(type(c['to']) is int and 1<=c['to']<=len(pages),'jump target')
            if 'source' in c: need(c['source'] in p['sources'],'unbound panel')
            if c['kind'] in ('photo','replay'): need(c.get('source') in p['sources'],'bind observation to source')
            if c['kind']=='replay':
                check_fields(c,'context stop','replay')
                states=rows(c,4)
                need(len(states)>=3 and all(all(nonempty(q) for q in row) for row in states) and len({row[0] for row in states})>=3,'replay needs three distinct actions')
                if d['edition']=='full':
                    check_fields(c,'observed_at method','verified interaction')
                    need(c['method'] in ('browser','computer_use','app','device'),'unknown interaction method')
                    when=datetime.datetime.fromisoformat(c['observed_at'])
                    need(when.tzinfo and when<=datetime.datetime.fromisoformat(d['as_of']),'walkthrough outside cutoff')
            if c['kind']=='explorer':
                need(all(v in p['sources'] for v in c['row_sources']) and len(c['row_sources'])==len(c['rows']),'unbound row')
        need(width==0,f'p{i} incomplete row')
    first=pages[0]['cards']
    need([(c['kind'],c['span']) for c in first[:3]]==[('metric',4)]*3,'cover requires three metric cards of span 4')
    need(any(c['kind'] in ('bars','line','scenario') for c in first[3:]),'cover needs a chart')
    need(any(link[1]>1 for link in pages[0].get('links',[])),'cover needs a link to evidence')
    kinds={c['kind'] for p in pages for c in p['cards']}
    need('explorer' in kinds and 'replay' in kinds and len(kinds & {'bars','line','table','scenario'})>=2,'need explorer, replay, two chart forms')
    need(isinstance(d['theses'],list),'theses must be an array')
    for s in d['theses']:
        check_fields(s,'claim basis rival trigger date','thesis')
        need(isinstance(s['sources'],list) and s['sources'] and set(s['sources'])<=src,'thesis evidence')
        need(len(set(s['sources']))>=2,'two checks per headline thesis')
        if d['edition']=='full':
            hit=[x for x in d['sources'] if x['id'] in s['sources']]
            need(len({x['ledger_id'] for x in hit})>=2,'two ledger records for a thesis')
            need(all(nonempty(x.get('upstream')) for x in hit) and len({x['upstream'] for x in hit})>=2,'provide independent evidence for the headline claim')
    need(len(d['theses'])>0,'missing headline thesis')
    if d['edition']=='full':
        need(any(c['kind']=='photo' for p in pages for c in p['cards']),'full edition needs verified original media')
    for a in d.get("method",[]):
        check_fields(a,"title before standard measured","method")
        need(set(a.get('sources',[]))<=src,'missing reference in method')
    need(any(c['kind']=='replay' for p in pages if p['section']=='product' for c in p['cards']),'product needs a real walkthrough')
    return {s['id']:s for s in d['sources']}
def media(c,root):
    check_fields(c,'file credit alt','media')
    path=(root/c['file']).resolve()
    need(path.is_relative_to(root.resolve()),'media must be in report workspace')
    b=path.read_bytes()
    mime=next((m for sig,m in [(b'\xff\xd8\xff','jpeg'),(b'\x89PNG\r\n\x1a\n','png'),(b'RIFF','webp')] if b.startswith(sig)),None)
    need(mime and (mime!='webp' or b[8:12]==b'WEBP'),'unsupported image')
    return f'<button class="photo" data-image aria-label="放大原图"><img loading="lazy" src="data:image/{mime};base64,{base64.b64encode(b).decode()}" alt="{h(c["alt"])}"><span>⤢</span></button><small>{h(c["credit"])}</small>'
def bars(c):
    a=rows(c,3)
    need(all(number(v) for _,v,_ in a),'bar data')
    lo=min(0,min(v for _,v,_ in a))
    hi=max(0,max(v for _,v,_ in a))
    span=(hi-lo) or 1
    z=-lo/span*100
    out=''
    for i,(label,v,shown) in enumerate(a):
        color='neg' if v<0 else 'strong' if i in c.get('accent',[]) else ''
        out+=f'<div class="bar {color}"><span>{h(label)}</span><div class="track"><em style="left:{z:.3f}%"></em><i style="left:{(min(v,0)-lo)*100/span:.3f}%;width:{abs(v)*100/span:.3f}%"></i></div><b>{h(shown)}</b></div>'
    return '<div class="bars">'+out+'</div>'
def line(c):
    a=rows(c,2)
    need(len(a)>=3 and all(number(v) for _,v in a),'line needs three measured values')
    vals=[r[1] for r in a]
    if 'ref' in c: vals.append(c['ref'])
    lo=min(vals); hi=max(vals); span=(hi-lo) or 1
    y=lambda v:130-(v-lo)*100/span
    x=lambda i:30+520*i/(len(a)-1)
    points=' '.join(f'{x(i)},{y(v)}' for i,(_,v) in enumerate(a))
    ref=''
    if 'ref' in c:
        ref=f'<line x1="20" x2="560" y1="{y(c["ref"])}" y2="{y(c["ref"])}" stroke="#b85836" stroke-dasharray="4 5" />'
    dots=''.join(f'<g transform="translate({x(i)},{y(v)})"><circle r="4.5" fill="{"#b15036" if i==len(a)-1 else "#007363"}"/><text text-anchor="middle" y="-11" font-weight="650">{h(v)}</text><text y="{158-y(v)}" text-anchor="middle">{h(l)}</text></g>' for i,(l,v) in enumerate(a))
    return f'<div class="scroll"><svg role="img" aria-label="{h(c["title"])}" class="curve" viewBox="0 0 580 172"><path fill="#00836b0e" d="M30 138 L{points} L550 138Z"/>{ref}<polyline stroke="#007363" stroke-width="3.2" fill="none" points="{points}"/>{dots}</svg></div>'
def table(c,db):
    cols=c['columns']
    a=rows(c,len(cols))
    exp=c['kind']=='explorer'
    head=''.join(f'<th scope="col">'+(f'<button data-sort="{j}">{h(v)} <i>↕</i></button>' if exp else h(v))+'</th>' for j,v in enumerate(cols))
    body=''
    for i,row in enumerate(a):
        tds=''
        for j,v in enumerate(row):
            display='—' if v is None else f'{v:+.1%}' if j in c.get('percents',[]) else f(v)
            attr=' class="minus"' if number(v) and v<0 else ''
            val='' if v is None else h(v)
            tds+=f'<td data-value="{val}"{attr}>{h(display)}</td>'
        extra=f'<td><button class="mark" data-src="{h(c["row_sources"][i])}" aria-label="查看第{i+1}行依据">↗</button></td>' if exp else ''
        body+=f'<tr>{tds}{extra}</tr>'
    if exp: head+='<th>出处</th>'
    tools=''
    if exp:
        j=c['group']
        need(type(j) is int and 0<=j<len(cols) and all(type(v) is int and 0<=v<len(cols) for v in c.get('percents',[])),'explorer column index')
        groups=list(dict.fromkeys(str(r[j]) for r in a))
        pick=''.join(f'<option>{h(g)}</option>' for g in groups)
        tools=f'<div class="tools"><input type="search" placeholder="筛选明细…" aria-label="筛选明细"><select data-group="{j}" aria-label="分组"><option value="">全部{h(cols[j])}</option>{pick}</select><output>{len(a)} 条</output><button class="clear">重置</button></div>'
    return f'<div class="{"explorer" if exp else "simple"}">{tools}<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div></div>'
def scenario(c):
    check_fields(c,'unit rate_label result_label','scenario')
    rate,start,step,periods,goal=[c[k] for k in ('rate','start','step','periods','goal')]
    need(all(number(v) for v in (rate,start,step,periods,goal,c['min'],c['max'])) and 0<periods and step>0 and c['min']<=rate<=c['max'],'scenario values')
    return f'''<div class="scenario" data-start="{start}" data-periods="{periods}" data-goal="{goal}">
    <label>{h(c["rate_label"])}<b></b><input aria-label="{h(c['rate_label'])}" type="range" min="{c['min']}" max="{c['max']}" step="{step}" value="{rate}"></label>
    <div class="ticks"><span>{c['min']}</span><span>{c['max']}</span></div>
    <div class="output"><span>{h(c['result_label'])}</span><strong>{Decimal(str(start))+Decimal(str(rate))*Decimal(str(periods)):.2f}</strong><span>{h(c['unit'])}</span><b></b></div><button class="reset">复原</button></div>'''
def card(c,root,db):
    k=c['kind']
    if k=='metric':
        b=f'<strong class="big">{h(c["value"])}</strong><p>{h(c["body"])}</p>'
    elif k in ('timeline','facts'):
        b=''.join(f'<div class="fact"><b>{h(a)}</b><span>{h(v)}</span></div>' for a,v in rows(c,2))
    elif k=='bars': b=bars(c)
    elif k=='line': b=line(c)
    elif k in ('table','explorer'): b=table(c,db)
    elif k=='photo': b=media(c,root)
    elif k=='scenario': b=scenario(c)
    elif k=='replay':
        a=rows(c,4)
        opts=''.join(f'<button data-step="{i}" aria-pressed="{str(i==0).lower()}">{h(v[0])}</button>' for i,v in enumerate(a))
        stages=''.join(f'<div class="state" data-state="{i}"><b>{h(l)}</b><strong>{h(v)}</strong><span>{h(u)}</span><p>{h(t)}</p></div>' for i,(l,v,u,t) in enumerate(a))
        b=f'<small>{h(c["context"])}</small><div class="steps">{opts}</div><div aria-live="polite">{stages}</div><small>{h(c["stop"])}</small>'
    else: raise ValueError(k)
    top=f'<button class="jump" data-go="{c["to"]}" aria-label="前往第{c["to"]}页">↗</button>' if 'to' in c else ''
    note=f'<small>{h(c["caption"])}</small>' if c.get('caption') else ''
    unit=f'<small class="unit">{h(c["unit"])}</small>' if 'unit' in c else ''
    return f'<section class="panel {k} {c.get("tone","")}" style="--s:{c["span"]}"><div class="pt"><h3>{h(c["title"])}</h3>{unit}{top}</div>{b}{note}</section>'
def build(d,root,cert):
    db=validate(d)
    chapters=dict(d['sections'])
    pages=d['pages']
    def refs(ids):
        return ''.join(f'<button data-src="{sid}">{h(sid)}</button>' for sid in ids)
    nav='';content=''
    for i,(slot,name) in enumerate(chapters.items(),1):
        ids=[j for j,p in enumerate(pages,1) if p['section']==slot]
        nav+=f'<button data-go="{ids[0]}" data-ch="{i}"><em>{i:02}</em><span>{h(name)}</span><small>{len(ids):02}</small></button>'
    for i,p in enumerate(pages,1):
        j=SLOTS.index(p['section'])+1
        title=h(p['title'])
        if p.get('focus'):
            need(p['focus'] in p['title'],'focus must occur in title')
            title=title.replace(h(p['focus']),'<span>'+h(p['focus'])+'</span>',1)
        cards=''.join(card(c,root,db) for c in p['cards'])
        links=''.join(f'<button data-go="{no}">{h(label)}　→</button>' for label,no in p.get('links',[]))
        content+=f'''<article id="p{i}" data-idx="{i}" data-ch="{j}" data-name="{h(chapters[p["section"]])}" data-tab="{h(p["tab"])}">
        <div class="kicker">{j:02}　{h(chapters[p["section"]])}　 /　{h(p["tab"])}</div>
        <h2>{title}</h2><p class="lead">{h(p['lead'])}</p><div class="grid">{cards}</div>
        <footer><div class="action"><b>{h(p.get('verb','研判'))}</b><span>{h(p['action'])}</span></div><div class="fine">{h(p['note'])}</div><div class="cross">{links}</div>
        <div class="refs"><button data-list="{i}">本页依据 ↗</button>{refs(p['sources'][:5])}<span>{i:02}　/　{len(pages):02}</span></div></footer></article>'''
    sources=''.join(f'<section class="source" id="src-{k}" data-hits="{" ".join(str(i) for i,p in enumerate(pages,1) if k in p["sources"])}"><small>{k}　·　{h(s["date"])}</small><h3><a href="{h(s["url"])}" target="_blank" rel="noreferrer noopener">{h(s["title"])} ↗</a></h3><p>{h(s["locator"])}</p></section>' for k,s in db.items())
    claims=''.join(f'<section class="thesis"><h3>{h(t["claim"])}</h3><p>{h(t["basis"])}</p><p><b>另一种解释　</b>{h(t["rival"])}</p><p><b>{h(t["date"])}　</b>{h(t["trigger"])}</p><div class="refs">{refs(t["sources"])}</div></section>' for t in d['theses'])
    method=''.join(f'<section class="thesis"><h3>{h(a["title"])}</h3><p><b>对照　</b>{h(a["before"])}</p><p><b>规范　</b>{h(a["standard"])}</p><p><b>本期　</b>{h(a["measured"])}</p><div class="refs">{refs(a.get("sources",[]))}</div></section>' for a in d.get('method',[]))
    method_btn='<button id="methodlink">编制与验收 <span>↗</span></button>' if method else ''
    header=f'<header class="mast"><button id="menu" aria-label="目录">☰</button><strong>{h(d["brand"])}</strong><h1>{h(d["title"])}</h1><div>{h(d["issue"])} <span>{h(cert["label"])}</span></div></header>'
    return '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'"><title>'''+h(d['title']+' · '+d['issue'])+'''</title><style>'''+(ASSETS/'edition.css').read_text(encoding='utf8')+'''</style><body>'''+header+'''
    <div class="layout"><aside><div class="eyebrow">INDUSTRY INTELLIGENCE</div><button id="find">搜索全文 <kbd>/</kbd></button><nav>'''+nav+'''</nav><div class="extras"><button id="claims">判断与复核 <span>↗</span></button><button id="evidence">证据索引 <span>'''+str(len(db))+'''</span></button>'''+method_btn+'''</div><small class="asof">资料截止<br>'''+h(d['as_of'][:10])+''' · '''+h(d['as_of'][11:16])+'''<br>UTC'''+h(d['as_of'][-6:])+'''</small></aside>
    <main><div id="bar"><div id="tabs"></div><div class="paging"><button id="prev" aria-label="上一页">‹</button><b id="count" aria-live="polite"></b><button id="next" aria-label="下一页">›</button><button id="mode">长卷</button><button id="expand" title="切换宽屏" aria-label="切换宽屏">⛶</button></div></div>'''+content+'''
    <div id="lower"><span>←　→　翻页　　 /　搜索</span><button id="turn">下一页 →</button></div></main></div>
    <dialog aria-labelledby="dtitle"><div class="dh"><b id="dtitle"></b><button id="close" aria-label="关闭">×</button></div>
    <div class="area"><div id="method">'''+method+'''</div><div id="lookup"><input type="search" id="q" aria-label="搜索全文" placeholder="搜索标题、指标、记录与依据…"><div id="results"></div></div>
    <div id="decisions"><p class="scope">'''+h(d['scope_note'])+'''</p>'''+claims+'''</div><div id="sources"><button id="all">查看全部来源</button>'''+sources+'''</div>
    <figure><img alt=""><figcaption></figcaption></figure></div></dialog><script>'''+(ASSETS/'edition.js').read_text(encoding='utf8')+'''</script></body></html>'''
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('input',type=Path)
    for k in ('report','audit','search'): ap.add_argument('--'+k,type=Path)
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args()
    try:
        d=json.loads(a.input.read_text(encoding='utf8'))
        cert=verify(d,a.report,a.audit,a.search)
        page=build(d,a.input.parent,cert)
        need(a.out.suffix.lower()=='.html','choose .html file')
        with a.out.open('x',encoding='utf8') as out: out.write(page)
        print(cert,len(page.encode()),a.out)
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,OSError,OverflowError) as e:
        sys.exit(f'Edition rejected: {e}')
if __name__=='__main__': main()
