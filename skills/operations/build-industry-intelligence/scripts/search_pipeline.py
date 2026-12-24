#!/usr/bin/env python3
"""Queue and audit public/authorized industry research. See references/search-engine.md."""
import argparse
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import tempfile
import time
import unicodedata
from collections import Counter, defaultdict
from contextlib import contextmanager
from urllib.parse import urlsplit, parse_qsl, unquote
import zlib

import evidence as ev
from evidence import array, string, require, positive

CORE = ('tiktok', 'youtube', 'threads', 'x', 'instagram', 'facebook')
HOSTS = dict(tiktok=['tiktok.com'], youtube=['youtube.com','youtu.be'], threads=['threads.net','threads.com'],
             x=['x.com','twitter.com'], instagram=['instagram.com'], facebook=['facebook.com','fb.watch'])
ENTRIES = ('web','connector','feed','api','native','file')
DIMS = ('market','language','product','tier','question','section','intent','source','platform','entry','sort','start','end')
KINDS = ('search', 'fetch', 'read')
RETRY = ('rate_limit','timeout','temporary')
STOP = ('login','permission','paywall','captcha','robots','unavailable','policy')
REJECT = ('irrelevant','snippet','index_only','invalid_source','wrong_market','unavailable_text','wrong_language','non_document','duplicate')
SQL = """
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS queries (id TEXT PRIMARY KEY, cell TEXT, cfg TEXT, active INT, wave INT);
CREATE INDEX IF NOT EXISTS cells ON queries(cell,active,wave);
CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, kind TEXT, q TEXT REFERENCES queries(id), a TEXT,
 cursor TEXT, page INT, priority INT, entry TEXT, state TEXT, due REAL DEFAULT 0, tries INT DEFAULT 0,
 worker TEXT, lease TEXT UNIQUE, expires REAL, reason TEXT);
CREATE INDEX IF NOT EXISTS pending ON jobs(kind,state,entry,priority,due);
CREATE INDEX IF NOT EXISTS article_jobs ON jobs(a,kind);
CREATE TABLE IF NOT EXISTS events (n INTEGER PRIMARY KEY, job TEXT REFERENCES jobs(id), token TEXT UNIQUE,
 digest TEXT, worker TEXT, stamp TEXT, outcome TEXT, info TEXT);
CREATE INDEX IF NOT EXISTS job_events ON events(job);
CREATE TABLE IF NOT EXISTS docs (id TEXT PRIMARY KEY, identity TEXT UNIQUE, candidate TEXT, capture TEXT,
 body BLOB, article TEXT, review TEXT);
CREATE TABLE IF NOT EXISTS hits (job TEXT REFERENCES jobs(id), rank INT, a TEXT REFERENCES docs(id),
 ref TEXT, added INT, PRIMARY KEY(job,rank));
CREATE INDEX IF NOT EXISTS origins ON hits(a);
CREATE TABLE IF NOT EXISTS qa (id TEXT PRIMARY KEY, record TEXT);
CREATE TABLE IF NOT EXISTS history (n INTEGER PRIMARY KEY, op TEXT, stamp TEXT, details TEXT);
"""

def js(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',',':'), allow_nan=False)

def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def key(prefix, *parts):
    return prefix + digest(js(parts))[:16]

def now():
    return dt.datetime.now(ev.UTC).isoformat()

def note(db, op, data):
    db.execute("INSERT INTO history(op,stamp,details) VALUES(?,?,?)",(op,now(),js(data)))

def only(row, allowed):
    require(isinstance(row,dict), "object required")
    require(not set(row)-set(allowed.split()), "unknown fields: "+str(sorted(set(row)-set(allowed.split()))))

def safe(value):
    require(not re.search(r'(?i)(?:[?&]|\b)(?:access_token|refresh_token|api[_-]?key|auth|authorization|token|cookie|signature|x-amz-signature|password|secret)=|\bbearer\s+\S+',value),
            "redact credentials and use stable public references")
    return value

def check_url(url, demo):
    safe(url)
    require(not re.search(r'[\s\\\x00-\x1f]', url), "invalid URL")
    u = urlsplit(url)
    require(u.username is None and u.password is None, "credentials in URL")
    for k,_ in parse_qsl(u.query):
        safe('?'+k+'=')
    return ev.canonical(url, demo)

def wal_safe(version):
    # SQLite WAL-reset fix and explicitly documented maintenance backports.
    return version >= (3,51,3) or version in {(3,44,6),(3,50,7)}

def connect(path, init=False):
    if not init:
        require(Path(path).is_file(), "initialize DB first")
    db = sqlite3.connect(path, timeout=30, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    mode=db.execute("PRAGMA journal_mode").fetchone()[0]
    if not wal_safe(sqlite3.sqlite_version_info):
        if mode!='delete':
            require(db.execute("PRAGMA journal_mode=DELETE").fetchone()[0]=='delete',
                    "close other connections before changing journal mode")
        db.execute("PRAGMA synchronous=EXTRA")
    else:
        if init:
            db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
    if init:
        db.executescript(SQL)
    return db

@contextmanager
def tx(db, write=True):
    db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise

def config(db):
    r = db.execute("SELECT v FROM meta WHERE k='config'").fetchone()
    require(r, "empty run; initialize DB")
    return json.loads(r[0])

def ledger(c, articles, base=None):
    out = dict(schema='industry.evidence/1',demo=c['demo'],plan=c['plan'],articles=articles,search_required=True)
    if c['demo']:
        out.update(synthetic=True)
    if base is not None:
        only(base,'objects metrics creatives claims')
    for k in ev.TABLES[1:]:
        out[k] = (base or {}).get(k, [])
    return out

def queries(c):
    only(c,'schema demo scope plan markets windows routes retries page_limit qa_per_group')
    require(c['schema']=='industry.search/1' and type(c['demo']) is bool, 'invalid schema or demo flag')
    require(c['scope'] in ('open','limited'), 'invalid scope')
    ev.audit(ledger(c,[]),c['demo'])
    p = c['plan']
    if p['mode']=='full':
        require(c['scope']=='open' and p['article_target']>=5000, "full requires open scope and 5000+")
    if c['scope']=='open':
        require(p['mode']!='bounded' and p['article_target']>=1000, "open requires >=1000 documents")
    for k in ('retries','page_limit','qa_per_group'):
        positive(c.get(k,1),k)
    seen = set()
    for route in array(c,'routes'):
        only(route,'id language platform source entry sort priority question section intent templates fallback minimum markets tiers products windows')
        ident = string(route,'id')
        require(ident not in seen, "duplicate route")
        seen.add(ident)
        priority = positive(route['priority'],'priority')
        require(route['entry'] in ENTRIES and route['intent'] in ('discover','counter','verify','recheck'),"invalid entry or intent")
        opts = {k:string(route,k) for k in ('language','platform','source','entry','sort','question','section','intent')}
        minimum = route.get('minimum',1)
        require(type(minimum) is int and minimum>=0, "invalid minimum")
        for k in ('markets','tiers','products','windows','fallback'):
            if k in route:
                require(all(isinstance(x,str) and x.strip() for x in array(route,k)),k)
        require(array(route,'templates'), 'empty templates')
        matched = False
        route_products=set()
        for area in array(c,'markets'):
            only(area,'market language products')
            market = string(area,'market')
            if string(area,'language')!=opts['language'] or market not in route.get('markets',[market]):
                continue
            for obj in array(area,'products'):
                only(obj,'product tier aliases')
                product, tier = ev.strings(obj,'product','tier')
                if product not in route.get('products',[product]) or tier not in route.get('tiers',[tier]):
                    continue
                require(array(obj,'aliases'), 'aliases required')
                route_products.add(product)
                if len(obj['aliases'])>1:
                    require(any('{alias}' in t for t in route['templates']),
                            f'{ident}: include {{alias}} to actually search the declared aliases')
                for window in array(c,'windows'):
                    only(window,'label start end')
                    label, start, end = ev.strings(window,'label','start','end')
                    require(ev.time(start)<ev.time(end)<=ev.time(p['as_of']), 'query window must end at or before as_of')
                    if label not in route.get('windows',[label]):
                        continue
                    matched = True
                    params = dict(opts,market=market,product=product,tier=tier,start=start,end=end)
                    cell = key('g',ident,params,minimum)
                    for alias in obj['aliases']:
                        require(isinstance(alias,str) and alias.strip(), "empty alias")
                        for wave, forms in enumerate([route['templates'], *[[f] for f in route.get('fallback',[])]]):
                            for form in forms:
                                require(isinstance(form,str) and form.strip() and
                                        not re.search(r'[{}]', re.sub(r'\{(market|language|alias|product|tier|start|end)\}', '',form)),
                                        "invalid query template")
                                term = ''.join(alias.split()) if '#{alias}' in form else alias
                                text = safe(' '.join(form.format(alias=term,**params).split()))
                                yield dict(params, route=ident,cell=cell,alias=alias,window=label,query=text,
                                           query_id=key('q',cell,text),priority=priority,wave=wave,minimum=minimum)
        require(matched,"route matches no market/product/window: "+ident)
        if len(route_products)>1:
            require(all('{alias}' in t or '{product}' in t for t in route['templates']+route.get('fallback',[])),
                    f'{ident}: a multi-product route must specify {{alias}} or {{product}}')

def enqueue(db, q, kind='search', a='', cursor='', page=1, state='ready'):
    jid = key('j',kind,q['query_id'],a,cursor)
    db.execute("INSERT INTO jobs(id,kind,q,a,cursor,page,priority,entry,state) VALUES (?,?,?,?,?,?,?,?,?)",
               (jid,kind,q['query_id'],a,cursor,page,q['priority'],q['entry'],state))
    return jid

def initialize(db,c):
    with tx(db):
        if db.execute("SELECT 1 FROM meta").fetchone():
            require(config(db)==c,"plan frozen: use same config or a separate DB")
            return {'initialized':False,'reason':'unchanged'}
        db.execute('INSERT INTO meta VALUES(?,?)',('config',js(c)))
        counts = Counter()
        covered = set()
        for q in queries(c):
            active = int(q['wave']==0)
            if db.execute('INSERT OR IGNORE INTO queries VALUES(?,?,?,?,?)',(q['query_id'],q['cell'],js(q),active,q['wave'])).rowcount:
                if active:
                    enqueue(db,q)
                counts['active' if active else 'fallback']+=1
                covered.add((q['market'],q['language'],q['product'],q['tier']))
        require(counts['active'], 'no active queries')
        for m in c['markets']:
            require(array(m,'products'), 'no products')
            for p in m['products']:
                require((m['market'],m['language'],p['product'],p['tier']) in covered, "unplanned market/product/language")
        return dict(initialized=True,demo=c['demo'],**counts)

def lease(db,kind,worker,batch=1,ttl=1800,entry=None,article=None,hosts=None):
    require(1<=batch<=500 and 1<=ttl<=86400 and worker.strip(), "batch 1..500, ttl 1..86400 seconds, name worker")
    sql = """SELECT j.*,q.cfg FROM jobs j JOIN queries q ON j.q=q.id
          WHERE j.kind=? AND ((j.state IN ('ready','retry') AND j.due<=?) OR (j.state='leased' AND j.expires<=?))"""
    t = time.time()
    vals = [kind,t,t]
    if entry:
        sql+=' AND j.entry=?'
        vals.append(entry)
    if article:
        sql+=' AND j.a=?'
        vals.append(article)
    if hosts:
        require(kind=='fetch' and all(re.fullmatch(r'[a-z0-9.-]+',host) for host in hosts),'use exact lowercase host names for fetch')
        db.create_function('source_host',1,lambda url:urlsplit(url).hostname if url else None)
        marks=','.join('?' for _ in hosts)
        sql+=f" AND (SELECT source_host(json_extract(candidate,'$.url')) FROM docs WHERE id=j.a) IN ({marks})"
        vals.extend(hosts)
    records=[]
    with tx(db):
        demo = config(db)['demo']
        rows=db.execute(sql+" ORDER BY j.priority,j.page,j.rowid LIMIT ?",[*vals,batch]).fetchall()
        for job in rows:
            token = secrets.token_hex(16)
            db.execute("UPDATE jobs SET state='leased',worker=?,lease=?,expires=? WHERE id=?",(worker,token,t+ttl,job['id']))
            r = dict(job_id=job['id'],lease=token,kind=kind,worker=worker,expires=t+ttl,demo=demo,
                     query=json.loads(job['cfg']),page=job['page'],cursor_ref=job['cursor'])
            if job['a']:
                d = db.execute("SELECT candidate,capture FROM docs WHERE id=?",(job['a'],)).fetchone()
                r.update(article_id=job['a'],candidate=json.loads(d[0]))
                if d[1]:
                    r['capture']=json.loads(d[1])
            records.append(r)
    return records

def candidate(hit,demo):
    only(hit,'url title ref source_ref file_sha256 version')
    if 'url' in hit:
        require(not {'file_sha256','source_ref'}.intersection(hit), 'one source identity required')
        u=string(hit,'url')
        identity=check_url(u,demo)
        out=dict(url=u)
    else:
        ref,sha=ev.strings(hit,'source_ref','file_sha256')
        require(re.fullmatch(r'[A-Za-z0-9][a-zA-Z0-9_.-]{0,99}',ref) and re.fullmatch('[a-f0-9]{64}',sha)
                and len(set(sha))>1,'invalid private file identity')
        identity='private:'+sha
        out=dict(source_ref=ref,file_sha256=sha)
    for k in ('title','ref','version'):
        if k in hit:
            out[k]=safe(string(hit,k))
    return key('a',identity),identity,out

def search_page(db,c,q,j,r):
    hits=array(r,'hits')
    require(bool(hits)==(r['outcome']=='results'),"empty page must be explicitly zero")
    require(len(hits)<=5000, 'split page into <=5000 hits per job')
    new=0
    for rank,hit in enumerate(hits,1):
        a,u,cand=candidate(hit,c['demo'])
        version=cand.get('version') or (q['query_id'] if q['intent']=='recheck' else None)
        if version:
            u=js([u,version])
            a=key('a',u)
        added=db.execute('INSERT OR IGNORE INTO docs(id,identity,candidate) VALUES(?,?,?)',(a,u,js(cand))).rowcount
        if added:
            enqueue(db,q,'fetch',a)
            new+=1
        db.execute("INSERT INTO hits VALUES(?,?,?,?,?)",(j['id'],rank,a,cand.get('ref'),added))
    nxt=r.get('next_cursor')
    if nxt is not None:
        require(isinstance(nxt,str) and 0<len(nxt.strip())<=300, 'supply a non-secret cursor reference')
        safe(nxt)
        previous=db.execute("SELECT 1 FROM jobs WHERE q=? AND kind='search' AND cursor=?",(j['q'],nxt)).fetchone()
        require(not previous, 'cursor loop; record the stop reason instead')
        state='held' if j['page']%c.get('page_limit',50)==0 else 'ready'
        enqueue(db,q,cursor=nxt,page=j['page']+1,state=state)
        action=('confirm resume ' if state=='held' else 'next ')+nxt
    else:
        action=string(r,'stop_reason')
    return dict(observed=len(hits),added=new,next_action=action,has_more=nxt is not None)

def capture(db,j,q,r):
    title,raw,locator=ev.strings(r,'title','body','locator')
    require(type(r.get('complete')) is bool,"complete must be true or false after checking pagination")
    require(r.get('format') in ('main','lines','fragment'),"format must be main, lines or fragment")
    require(not r['complete'] or r['format']!='fragment','fragment cannot be complete')
    raw=r['body'].replace('\r\n','\n').replace('\r','\n')
    lines=raw.split('\n')
    cap=dict(title=title,locator=locator,format=r['format'],complete=r['complete'],
             captured_at=r['observed_at'],lines=len(lines),raw_sha256=digest(raw),tool=r['tool'])
    db.execute("UPDATE docs SET capture=?,body=? WHERE id=?",(js(cap),zlib.compress(raw.encode(),1),j['a']))
    if not db.execute("UPDATE jobs SET state='ready',reason=NULL,due=0,tries=0 WHERE kind='read' AND a=? AND state='retired'",
                      (j['a'],)).rowcount:
        enqueue(db,q,'read',j['a'])
    return cap

def body(db,a):
    d=db.execute("SELECT candidate,capture,body FROM docs WHERE id=?",(a,)).fetchone()
    require(d and d[2], "no stored source for "+a)
    raw=zlib.decompress(d[2]).decode()
    cap=json.loads(d[1])
    require(digest(raw)==cap['raw_sha256'],'captured text digest mismatch')
    return json.loads(d[0]),cap,raw.split('\n')

def fold(text):
    return ''.join(x for x in unicodedata.normalize('NFKC',text).casefold() if x.isalnum())

def mask_serial(text):
    normalized=unicodedata.normalize('NFKC',text).casefold()
    normalized=re.sub(r'(?<=第)[零一二三四五六七八九十百千万壹贰叁肆伍陆柒捌玖拾]+', '#',normalized)
    normalized=re.sub(r'\d+', '#',normalized)
    return ''.join(c for c in normalized if c.isalnum() or c=='#')

def text_traits(cand,cap,dense):
    body_key=fold(dense)
    titles=[fold(x) for x in (cap.get('title'),cand.get('title')) if x]
    return dict(body_chars=len(body_key),title_only=not body_key or any(body_key==x for x in titles),
                masked_body=digest(mask_serial(dense)))

def sketch(text):
    # Bottom-k character shingles work without a language-specific segmenter.
    t=fold(text)
    return sorted({zlib.crc32(t[i:i+9].encode()) for i in range(len(t)-8)})[:32] if len(t)>=80 else []

def read_row(db,c,q,j,r):
    cand,cap,lines=body(db,j['a'])
    require(r['raw_sha256']==cap['raw_sha256'], 'wrong captured text')
    require(ev.time(r['observed_at'])>=ev.time(cap['captured_at']), 'reading predates capture')
    kind,work,upstream,reader,loc,finding=ev.strings(r,'kind','work_id','upstream_id','reader','locator','finding')
    require(reader==j['worker'], 'reader must be the worker who reviewed this text')
    full=r['outcome']=='full'
    require(not full or (kind in ev.DOCUMENT and cap['complete'] and r.get('all_parts_read') is True),
            'full requires an eligible document, complete capture and explicit whole-work reading')
    require(not (kind in ev.DOCUMENT and q['source']=='social' and full and not r.get('document_basis')),
            'social originals are pages; explain any qualifying linked long-form document')
    spans=array(r,'spans')
    require(spans,'identify the main text by 1-based inclusive line ranges')
    selected=[]
    pos=0
    for lo,hi in spans:
        require(type(lo) is int and type(hi) is int and pos<lo<=hi<=len(lines),'spans must be ordered, non-overlapping and in bounds')
        selected+=lines[lo-1:hi]
        pos=hi
    if full and cap['format']=='main':
        require(spans==[[1,len(lines)]],'read the full main text')
    text='\n'.join(selected)
    dense=' '.join(unicodedata.normalize('NFKC',text).split())
    require(dense,'empty main text')
    traits=text_traits(cand,cap,dense) if full else {}
    if full:
        require(not traits['title_only'], 'title-only capture is not a full document; obtain the original or reject as snippet')
        checks=array(r,'checks')
        require(len(checks)==3,'three short anchors required')
        for i,s in enumerate(checks):
            require(isinstance(s,str) and 2<=len(s.strip())<=100 and
                    ' '.join(unicodedata.normalize('NFKC',s).split()) in dense[i*len(dense)//3:(i+1)*len(dense)//3+1],
                    f"anchor {i+1} absent from its third")
    read=dict(reader=reader,locator=loc,finding=finding)
    row=dict(id=j['a'],kind=kind,status='full' if full else 'page_verified',work_id=work,upstream_id=upstream,
             title=cap['title'],published_at=r['published_at'],captured_at=cap['captured_at'],read=read)
    for src,fields in ((r,('available_at','archive_locator','source_timezone')),(cand,('url','source_ref','file_sha256'))):
        row.update({k:src[k] for k in fields if k in src})
    if full:
        row['body_sha256']=ev.body_hash(text)
    ev.audit(ledger(c,[row]),c['demo'])
    market,lang,relevance,market_basis=ev.strings(r,'market','language','relevance','market_basis')
    require(any(market==m['market'] and lang==m['language'] for m in c['markets']),"unknown market/language")
    require(r.get('relevant') is True,'reject irrelevant materials with a reason')
    info=dict(market=market,language=lang,relevance=relevance,market_basis=market_basis,observed_at=r['observed_at'],
              raw_sha256=cap['raw_sha256'],spans=spans,sketch=sketch(text) if full else [],
              checks=[digest(s) for s in r.get('checks',[])],all_parts_read=full,**traits)
    for k in ('event','document_basis','native_id','publisher','product'):
        if k in r:
            info[k]=string(r,k)
    info.setdefault('product',q['product'])
    if info['product']!=q['product']:
        rows=db.execute("""SELECT DISTINCT q.cfg FROM hits h JOIN jobs j ON j.id=h.job
                           JOIN queries q ON q.id=j.q WHERE h.a=?""",(j['a'],))
        require(any(json.loads(x[0])['product']==info['product'] for x in rows),
                'product not represented by a discovery query for this source; add the new entity and search it first')
    db.execute("UPDATE docs SET article=?,review=? WHERE id=?",(js(row),js(info),j['a']))
    return {'article_id':j['a'],'read_sha256':digest(js([row,info]))}

def apply(db,c,r):
    jid,token,outcome,stamp,tool=ev.strings(r,'job_id','lease','outcome','observed_at','tool')
    fp=digest(js(r))
    old=db.execute("SELECT job,digest FROM events WHERE token=?",(token,)).fetchone()
    if old:
        require(old[0]==jid and old[1]==fp, "conflicting replay")
        return 'replayed'
    j=db.execute("SELECT j.*,q.cfg FROM jobs j JOIN queries q ON j.q=q.id WHERE j.id=?",(jid,)).fetchone()
    require(j and j['lease']==token and j['state']=='leased' and j['expires']>time.time(), 'stale lease for '+jid)
    safe(tool)
    t=ev.time(stamp)
    require(t<=dt.datetime.now(ev.UTC)+dt.timedelta(minutes=5) or c['demo'], "future observation")
    q=json.loads(j['cfg'])
    state,reason,due='done',None,0
    info=dict(tool=tool)
    if outcome in ('blocked','failed','retry','reject'):
        reason=string(r,'reason')
        detail=safe(string(r,'detail'))
        if outcome=='blocked':
            require(reason in STOP,'invalid access restriction')
            state='blocked'
        elif outcome=='retry':
            require(reason in RETRY,'retry only temporary errors')
            delay=positive(r.get('retry_after',30),'retry_after')
            require(reason!='rate_limit' or 'retry_after' in r,'rate limit: honor supplied retry_after, otherwise stop')
            state='retry' if j['tries']<c.get('retries',3) else 'failed'
            due=time.time()+max(delay,30*(2**min(j['tries'],12)))
        elif outcome=='reject':
            require(j['kind']!='search' and reason in REJECT,'invalid rejection')
            state='rejected'
        else:
            state='failed'
        info.update(reason=reason,detail=detail,next_action='retry after '+str(due) if state=='retry' else 'review '+reason)
    elif j['kind']=='search' and outcome in ('results','zero'):
        info.update(search_page(db,c,q,j,r))
    elif j['kind']=='fetch' and outcome=='text':
        info.update(capture(db,j,q,r))
    elif j['kind']=='read' and outcome in ('full','page_verified'):
        info.update(read_row(db,c,q,j,r))
    else:
        raise ValueError("outcome mismatch: "+j['kind']+' '+outcome)
    db.execute("UPDATE jobs SET state=?,reason=?,due=?,tries=tries+1,lease=NULL,expires=NULL WHERE id=?",
               (state,reason,due,jid))
    db.execute("INSERT INTO events(job,token,digest,worker,stamp,outcome,info) VALUES(?,?,?,?,?,?,?)",
               (jid,token,fp,j['worker'],stamp,state if outcome=='retry' else outcome,js(info)))
    return state

def ingest(db,records):
    # Each JSONL batch is atomic. Replaying an acknowledged body is a no-op.
    totals=Counter()
    with tx(db):
        c=config(db)
        for n,r in enumerate(records,1):
            try:
                totals[apply(db,c,r)]+=1
            except (KeyError,TypeError,ValueError) as exc:
                raise ValueError(f"record {n}: {exc}") from exc
    require(totals,'empty batch')
    return dict(totals)

def reopen(db,job,reason):
    with tx(db):
        j=db.execute("SELECT * FROM jobs WHERE id=?",(job,)).fetchone()
        require(j and reason.strip(),'job and reason required')
        if j['kind']=='fetch' and j['state']=='done':
            previous=db.execute('SELECT * FROM docs WHERE id=?',(j['a'],)).fetchone()
            require(previous['capture'] and not previous['article'] and not json.loads(previous['capture'])['complete'],
                    'only unaccepted incomplete captures may be reopened; use a new hit version to preserve accepted snapshots')
            reader=db.execute("SELECT state,expires FROM jobs WHERE a=? AND kind='read'",(j['a'],)).fetchone()
            require(reader and (reader['state']!='leased' or reader['expires']<=time.time()),
                    'finish the active reading before reacquiring this source')
            db.execute('CREATE TABLE IF NOT EXISTS prior_captures (n INTEGER PRIMARY KEY,a TEXT,stamp TEXT,capture TEXT,body BLOB)')
            db.execute('INSERT INTO prior_captures(a,stamp,capture,body) VALUES(?,?,?,?)',
                       (j['a'],now(),previous['capture'],previous['body']))
            db.execute("UPDATE jobs SET state='retired',lease=NULL,expires=NULL,reason='reacquire' WHERE a=? AND kind='read'",(j['a'],))
            db.execute('UPDATE docs SET capture=NULL,body=NULL WHERE id=?',(j['a'],))
        else:
            require(j['state'] in ('held','failed','blocked','rejected') or
                    (j['kind']=='read' and j['state']=='done'), 'only held/failed/authorized/rejected jobs or completed reads may be reopened')
        if j['kind']=='read':
            d=db.execute("SELECT article,review FROM docs WHERE id=?",(j['a'],)).fetchone()
            note(db,'withdraw',dict(job=job,article=d[0],review=d[1]))
            db.execute("UPDATE docs SET article=NULL,review=NULL WHERE id=?",(j['a'],))
        db.execute("UPDATE jobs SET state='ready',due=0,tries=0,reason=NULL WHERE id=?",(job,))
        note(db,'reopen',dict(job=job,reason=safe(reason)))
    return {'ready':job}

def expand(db,limit,extra=None):
    positive(limit,'limit')
    activated=[]
    with tx(db):
        c=config(db)
        if extra is not None:
            # Add targeted follow-ups, without changing the original scope, period or targets.
            only(extra,'routes reason markets')
            require(array(extra,'routes'), 'empty addendum')
            areas=extra.get('markets',c['markets'])
            known={(m['market'],m['language']) for m in c['markets']}
            require(all((m['market'],m['language']) in known for m in areas),'new products must use a planned market and language')
            excluded={(r['market'],r['platform']) for r in saved_exceptions(db) if r['basis']=='user_excluded'}
            for q in queries(dict(c,routes=extra['routes'],markets=areas)):
                require((q['market'],q['platform']) not in excluded,'cannot add routes excluded by the user')
                if db.execute("INSERT OR IGNORE INTO queries VALUES(?,?,?,?,?)",
                              (q['query_id'],q['cell'],js(q),int(q['wave']==0),q['wave'])).rowcount and not q['wave']:
                    enqueue(db,q)
                    activated.append(q['query_id'])
            note(db,'addendum',dict(reason=safe(string(extra,'reason')),activated=activated))
        else:
            result=report(db)[0]
            for item in result['next']:
                if item['action']!='expand':
                    continue
                for r in db.execute("SELECT id,cfg FROM queries WHERE cell=? AND wave=? AND active=0 ORDER BY id",
                                    (item['cell'],item['wave'])).fetchall():
                    q=json.loads(r['cfg'])
                    db.execute("UPDATE queries SET active=1 WHERE id=?",(r['id'],))
                    enqueue(db,q)
                    activated.append(r['id'])
                if len(activated)>=limit:
                    break
            note(db,'expand',activated)
    return dict(activated=activated)

def pairs(rows, reviews):
    """Flag suspicious clusters. Never auto-merge genuinely independent reporting."""
    seen, bins, flags = {},defaultdict(list), defaultdict(set)
    for row in rows:
        a=row['id']
        if row['status']!='full':
            continue
        info=reviews[a]
        if row['body_sha256'] in seen:
            continue
        seen[row['body_sha256']]=a
        title=fold(row['title'])
        sig=info['sketch']
        for kind,value in (('same_finding',mask_serial(row['read']['finding'])),('title',mask_serial(title)),
                          ('numbered_text',info.get('masked_body')),('event',info.get('event')),
                          ('cross_language',row['upstream_id'])):
            if not value:
                continue
            group=bins[kind,value]
            if kind=='cross_language':
                for other,lang in group:
                    if lang!=info['language']:
                        flags[kind,value].update((a,other))
                if not any(lang==info['language'] for _,lang in group):
                    group.append((a,info['language']))
            else:
                group.append(a)
                if len(group)>1:
                    flags[kind,value].update((group[0],a))
        if sig:
            # A capped inverted index limits work on repetitive boilerplate.
            matches=Counter(other for shingle in sig for other in bins['shingle',shingle])
            for other,hits in matches.most_common(3):
                if hits>=math.ceil(.68*max(len(sig),len(reviews[other]['sketch']))):
                    flags['near_text',other].update((other,a))
            for shingle in sig:
                if len(bins['shingle',shingle])<8:
                    bins['shingle',shingle].append(a)
    by_id={r['id']:r for r in rows}
    emitted=set()
    for (kind,_),members in sorted(flags.items()):
        ids=tuple(sorted(members))
        if ids not in emitted and len({by_id[a]['work_id'] for a in members})>1:
            emitted.add(ids)
            yield kind,list(ids)

def checks(db,c,rows,reviews,rejections):
    requests={}
    done={row[0] for row in db.execute("SELECT id FROM qa")}
    by_id={r['id']:r for r in rows}
    def add(k,ids):
        versions=[digest(js([by_id.get(a),reviews.get(a),rejections.get(a)])) for a in ids]
        ident=key('v',k,ids,versions)
        if ident not in done:
            requests[ident]=dict(check_id=ident,reason=k,article_ids=ids)
    suspect=set(); short=set()
    for kind,ids in pairs(rows,reviews):
        before=len(requests)
        add(kind,ids)
        if len(requests)>before:
            suspect.update(ids)
    groups=defaultdict(list)
    origins=defaultdict(list)
    for r in rows:
        a=r['id']
        v=reviews[a]
        if r['status']=='full' and v['body_chars']<80:
            before=len(requests)
            add('sample',[a])
            if len(requests)>before:
                short.add(a)
        groups[r['status'],v['market'],v['language'],r['kind']].append(a)
        origins[r['upstream_id']].append(a)
    for a,info in rejections.items():
        groups['reject',info['reason']].append(a)
    for g in groups.values():
        for a in sorted(g,key=lambda x:digest(x))[:c.get('qa_per_group',1)]:
            add('sample',[a])
    if origins:
        top=max(origins.values(),key=len)
        for i in sorted({0,len(top)//2,len(top)-1}):
            add('sample',[top[i]])
    for task in requests.values():
        if task['reason']=='sample' and task['article_ids'][0] in short:
            task['risk']='short_text'
    return list(requests.values()),suspect,short

def adjudicate(db,records):
    count=0
    with tx(db):
        todo={x['check_id']:x for x in report(db)[0]['checks']}
        for r in records:
            only(r,'check_id reviewer note decision differences')
            v,reviewer,detail,decision=ev.strings(r,'check_id','reviewer','note','decision')
            if v not in todo:
                old=db.execute("SELECT record FROM qa WHERE id=?",(v,)).fetchone()
                require(old and json.loads(old[0])['answer']==r,'stale QA id or conflicting replay')
                continue
            expected='pass' if todo[v]['reason']=='sample' else 'independent'
            require(decision==expected, f"expected {expected}; reopen affected reads to correct failures")
            if expected=='independent':
                differences=r.get('differences')
                ids=todo[v]['article_ids']
                require(isinstance(differences,dict) and set(differences)==set(ids),
                        'independent requires differences mapping every article ID to its original contribution and locator')
                details={mask_serial(string(differences,a)) for a in ids}
                require(len(details)==len(ids) and all(any(c.isalpha() for c in s) for s in details),
                        'verify specific contributions; numbered repetitions alone cannot resolve a duplicate cluster')
            db.execute("INSERT INTO qa VALUES(?,?)",(v,js(dict(request=todo.pop(v),answer=r,at=now()))))
            count+=1
    return dict(reviewed=count)

def events(db):
    for e in db.execute("""SELECT q.cfg,j.id,j.page,j.cursor,e.worker,e.stamp,e.outcome,e.info
                         FROM events e JOIN jobs j ON j.id=e.job JOIN queries q ON j.q=q.id
                         WHERE j.kind='search' ORDER BY e.n"""):
        x=json.loads(e['cfg'])
        info=json.loads(e['info'])
        ids=[]; checked=[]; added_ids=[]
        if e['outcome']=='results':
            for h in db.execute("""SELECT h.a,d.article IS NOT NULL,h.added FROM hits h JOIN docs d ON h.a=d.id
                                   WHERE h.job=? ORDER BY h.rank""",(e['id'],)):
                ids.append(h[0])
                if h[1]:
                    checked.append(h[0])
                if h[2]:
                    added_ids.append(h[0])
        yield dict(x, job_id=e['id'],worker=e['worker'],observed_at=e['stamp'],page=e['page'],cursor_ref=e['cursor'],
                   access_state=e['outcome'],observed=info.get('observed',0),added=info.get('added',0),
                   article_ids=ids,verified_ids=checked,added_ids=added_ids,**{k:v for k,v in info.items() if k not in ('observed','added')})

def native_post(platform,r,v):
    """Platform discovery pages, ads and support are separate from attributable original posts."""
    if r['kind']!='post' or r['status']!='page_verified' or not v.get('publisher') or not v.get('native_id'):
        return False
    u=urlsplit(r.get('url',''))
    host=(u.hostname or '').lower().rstrip('.')
    if not any(host==prefix+base for base in HOSTS[platform] for prefix in ('','www.','m.','mobile.','web.')):
        return False
    path=unicodedata.normalize('NFKC',unquote(u.path)).casefold()
    if re.search(r'/(?:ads?|ads-repository|advertis(?:ing|er)|business|help|support|search|explore|library|results|hashtag|tag|login)(?:/|$)',path):
        return False
    if host in ('youtu.be','fb.watch'):
        return len(path.strip('/'))>0
    if re.search(r'/(?:watch|story\.php|permalink\.php|photo\.php)/?$',path):
        return any(k in ('v','story_fbid','fbid') and val for k,val in parse_qsl(u.query))
    return bool(re.search(r'/(?:posts?|p|reels?|tv|videos?|shorts|status|live|photos?|permalink|stories)/[^/]+',path))

# Exceptions change applicability, never the count of observed posts or full documents.
PLATFORM_NAMES={'x':('x','twitter','推特'),'facebook':('facebook','脸书','臉書','페이스북'),
                'instagram':('instagram','ig','인스타그램','インスタグラム'),'threads':('threads','脆','스레드'),
                'youtube':('youtube','ユーチューブ','유튜브'),'tiktok':('tiktok','ティックトック','틱톡')}
PARENT_DOMAINS={
    'youtube':('google.com',),'tiktok':('bytedance.com',),
    'threads':('meta.com','instagram.com','facebook.com','fb.com'),
    'facebook':('meta.com','fb.com'),'instagram':('meta.com','facebook.com','fb.com')
}

def saved_exceptions(db):
    r=db.execute("SELECT v FROM meta WHERE k='platform_exceptions'").fetchone()
    return json.loads(r[0]) if r else []

def planned_channel(db,market,platform):
    return db.execute("""SELECT 1 FROM queries WHERE json_extract(cfg,'$.market')=?
                      AND json_extract(cfg,'$.platform')=? LIMIT 1""",(market,platform)).fetchone() is not None

def local_alternative(platform,r,v):
    if platform in CORE:
        return native_post(platform,r,v)
    entry=load(Path(__file__).resolve().parents[1]/'assets/social-platforms.json')['platforms'].get(platform)
    if not entry or r['kind']!='post' or r['status']!='page_verified' or not v.get('publisher') or not v.get('native_id'):
        return False
    u=urlsplit(r.get('url',''))
    hosts={h for t in entry['queries'] for h in re.findall(r'site:([a-z0-9.-]+)',t['template'])}
    host=(u.hostname or '').lower()
    path=unquote(u.path).strip('/').casefold()
    return (any(host==h or host.endswith('.'+h) for h in hosts) and '/' in path
            and not re.search(r'(?:^|[./])(?:search|ads?|help|business|support|login|library|sponsored)(?:[./]|$)',host+'/'+path))

def sentences(text):
    # Split on sentence punctuation, not arbitrary matching fragments or wrapped lines.
    return [part.strip() for part in re.split(r'(?<=[。！？.!?])',text) if part.strip()]

def normalized(text):
    return ' '.join(unicodedata.normalize('NFKC',text).casefold().split())

def market_word(r):
    label=normalized(string(r,'market_term') if 'market_term' in r else string(r,'market'))
    require(re.fullmatch(r"[\w .'-]{1,48}",label) and
            not re.search(r'不|勿|禁止|必须|必須|查|排除|除外|含|否|\b(not|never|include|exclude|except|must|without)\b',label),
            'give only the unambiguous geographical name as market_term')
    return label

def explicit_exclusion(r,task_text=None):
    """Accept only a verbatim, standalone, affirmative directive with one named target."""
    original=string(r,'user_quote')
    quote=normalized(original).removesuffix('.').removesuffix('。').strip()
    place=re.escape(market_word(r))
    site='(?:'+'|'.join(re.escape(x) for x in PLATFORM_NAMES[r['platform']])+')'
    target=rf'(?<![a-z0-9]){site}(?![a-z0-9])'
    require(re.search(place,quote) and re.search(target,quote),
            'user quotation must explicitly name the market and platform, use market_term for local spelling')
    # The whole clause must match. In particular a preceding negation, conditional,
    # third-party example or competing required-channel statement stays unresolved.
    direct=[
        rf'(?:请|請)?\s*{place}\s*(?:市场|市場|地区|地區)?\s*(?:请|請|明确|明確|仅|僅|只)?\s*(?:排除|剔除)\s*{site}',
        rf'(?:please )?(?:exclude|omit) {site} (?:from|for|in) (?:the )?{place}(?: study| market| report)?',
        rf'(?:for |in )?{place}(?: market)?[,:] (?:please )?(?:exclude|omit) {site}',
        rf'{place}(?:市場)?(?:では|は)\s*{site}\s*を(?:対象から)?除外(?:する|してください)',
    ]
    require(any(re.fullmatch(pattern,quote) for pattern in direct),
            'unresolved instruction: require an explicit standalone exclusion; never infer it from a named platform')
    if task_text is not None:
        parts=sentences(task_text)
        require(parts.count(original)==1 and not any(re.search(target,normalized(t)) for t in parts if t!=original),
                'use an intact directive; cropped or conflicting instructions must remain unresolved')
    return digest(js(['standalone-direction-v1',r['task_sha256'],original,r['market'],r['platform']]))

def source_day(value,anchor):
    """Require an actual, unambiguous effective day in the reviewed source sentence."""
    require(isinstance(value,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',value),'effective dates use YYYY-MM-DD')
    parsed=dt.date.fromisoformat(value)
    hits=[]
    for y,m,d in re.findall(r'(?<!\d)(\d{4})\s*(?:[-./]|年)\s*(\d{1,2})\s*(?:[-./]|月)\s*(\d{1,2})(?!\d)',anchor):
        hits.append(dt.date(int(y),int(m),int(d)))
    for m,name in enumerate(('january','february','march','april','may','june','july','august','september','october','november','december'),1):
        for pattern in (rf'\b{name}\s+(\d{{1,2}}),?\s+(\d{{4}})\b',rf'\b(\d{{1,2}})\s+{name}\s+(\d{{4}})\b'):
            for d,y in re.findall(pattern,anchor):
                hits.append(dt.date(int(y),m,int(d)))
    require(hits==[parsed],'effective day must match a single explicit date in its source sentence')
    return parsed

def service_interval(db,r,doc,v,p):
    """Conservative date and text checks. The separate review still verifies scope."""
    first,last=ev.strings(r,'service_anchor','end_anchor')
    require('effective_from' in r and 'effective_until' in r,'state the actual service interval independently of the report dates')
    _,cap,lines=body(db,doc['id'])
    require(cap['raw_sha256']==v['raw_sha256'],'changed service proof')
    parts=[sentence for lo,hi in v['spans'] for sentence in sentences('\n'.join(lines[lo-1:hi]))]
    require(first in parts and last in parts and parts.index(first)<parts.index(last),
            'service_anchor and end_anchor must be complete ordered sentences from the reviewed official spans')
    start,finish=normalized(first),normalized(last)
    require(market_word(r) in start,'official scope statement must name this market')
    context=' '.join((start,finish,normalized(r['reason'])))
    require(not re.search(r'登录|登入|登錄|认证|認証|授权|访问受限|無法存取|ログイン|アクセス制限|一時|临时|暫時|'
                          r'障害|维护|維護|暂停|部分|一部|のみ|未停止|未停服|没有停止|未終了|終了してい|'
                          r'(?:不|未|無|无|非|没有|尚未)(?:会|將|将)?(?:停止|终止|結束|结束|停服|关闭|關閉|退出)|'
                          r'login|log[ -]?in\b|sign[ -]?in\b|authenticat|credential|captcha|paywall|permission|'
                          r'temporar|outage|interruption|maintenance|partial|access denied|\bif\b|would|might',context),
            'access problems, partial or conditional interruptions do not establish service non-availability')
    if r['service_state']=='withdrawn':
        predicate=(r'(?:サービス|提供|運営).{0,65}(?:終了|撤退|廃止)(?:しました|となりました|した|いたしました)?[。.]?$|'
                   r'(?:停止提供服务|停止服务|停止运营|停服|停止營運|停止服務|终止服务|終止服務|退出市場|退出市场)|'
                   r'\b(?:service|operations?)\b.{0,60}\b(?:ended|closed|ceased|discontinued|withdrawn|shut down)\b')
        require(re.search(predicate,start) and not re.search(r'\b(?:not|never|no)\b|ない|ません|中止|尚未|不会|不會|取消',start),
                'official source must explicitly confirm full service withdrawal')
    else:
        require(re.search(r'未曾提供|从未提供|從未提供|提供していません|提供しておりません|'
                          r'\bnever (?:been )?(?:offered|available|provided)\b',start),
                'require an explicit statement of non-provision')
    zone=ev.ZoneInfo(r.get('effective_zone',p['timezone']))
    day=source_day(r['effective_from'],start)
    # Date alone gives no hour. Even the latest possible start must precede the report.
    require(dt.datetime.combine(day+dt.timedelta(days=1),dt.time(),zone)<=ev.time(p['period_start']),
            'service non-availability must cover the entire period, including its first instant')
    end=ev.time(p['period_end'])
    if r['effective_until'] is None:
        intervening=' '.join(normalized(t) for t in parts[parts.index(first)+1:] if t!=last)
        require(not re.search(r'再開しました|復旧しました|(?:恢复|恢復|重启|重啟)(?:了)?(?:运营|服务|服務)|'
                              r'\b(?:resumed|restored|reopened|restarted)\b',intervening),
                'reconcile possible service resumption before claiming an open end')
        require(re.search(r'(?:再開|復旧)(?:の)?予定(?:は|が)?(?:ありません|ございません|ない)|'
                          r'(?:暂无|暫無|没有|沒有|无|無)(?:恢复|恢復|重启|重啟)(?:服务|服務)?(?:计划|計畫|安排)|'
                          r'\bno (?:plans? to (?:resume|restore|reopen|restart)|(?:restoration|reopening|resumption) (?:is )?planned)\b',finish),
                'an open end requires an explicit source statement, not silence')
        require(ev.time(doc.get('available_at',doc['captured_at']))>=end and ev.time(r['reviewed_at'])>=end,
                'recheck the current official source through the report close')
    else:
        require(re.search(r'再開|復旧|恢复|恢復|重启|重啟|\b(?:resume[ds]?|restored|reopened|restarted)\b',finish),
                'use the actual service resumption statement')
        until=source_day(r['effective_until'],finish)
        require(dt.datetime.combine(until,dt.time(),zone)>=end,'service resumed before the report closed')

def exception_proof(db,c,r):
    p=c['plan']
    require(p['mode']=='full','platform exceptions apply only to full studies')
    m,k,basis,_,_,reviewer,at=ev.strings(r,'market','platform','basis','reason','scope_locator','reviewer','reviewed_at')
    require(k in CORE and m in {i['market'] for i in c['markets']},'unknown core platform or market')
    require(not planned_channel(db,m,k),'a planned platform must retain all of its requirements')
    when=ev.time(at)
    require(c['demo'] or when<=dt.datetime.now(ev.UTC)+dt.timedelta(minutes=5),'future review')
    common='market platform basis reason scope_locator reviewer reviewed_at'
    if basis=='user_excluded':
        only(r,common+' user_quote market_term task_sha256 directive_sha256')
        require(r.get('directive_sha256')==explicit_exclusion(r),'recheck the original task before applying this scope')
        task=db.execute("SELECT v FROM meta WHERE k='task_sha256'").fetchone()
        require(task and task[0]==r.get('task_sha256'),'missing or conflicting original task fingerprint')
        return digest(js(r))
    require(basis=='not_offered','only explicit exclusions or official non-availability qualify')
    only(r,common+' service_state period_start period_end official_id alternative_id corroborating_id'
                  ' service_anchor end_anchor effective_from effective_until effective_zone market_term')
    require(r.get('service_state') in ('never_offered','withdrawn'),'confirm full-period service unavailability')
    require(all(r.get(x)==p[x] for x in ('period_start','period_end')),'attest to the exact full report period')
    proof=[]; readers=set(); origins=set(); works=set(); sources=set()
    for field in ('official_id','alternative_id','corroborating_id'):
        if field=='corroborating_id' and field not in r:
            continue
        i=string(r,field)
        item=db.execute("SELECT article,review FROM docs WHERE id=? AND article IS NOT NULL",(i,)).fetchone()
        require(item,f"{field}: need a currently checked original")
        doc,v=map(json.loads,item)
        require(v['market']==m and v.get('publisher') and doc.get('published_at') and doc.get('url'),
                f"{field}: need dated and attributed originals for the same market")
        require(ev.time(v['observed_at'])<=when,f"{field}: review predates reading")
        src=ev.canonical(doc['url'],c['demo'])
        host=urlsplit(src).hostname
        require(doc['upstream_id'] not in origins and doc['work_id'] not in works and src not in sources,
                'use independent works and upstream sources')
        origins.add(doc['upstream_id']); works.add(doc['work_id']); sources.add(src)
        readers.add(doc['read']['reader'].casefold())
        routes=[json.loads(x[0]) for x in db.execute("""SELECT DISTINCT q.cfg FROM hits h JOIN jobs j ON j.id=h.job
                    JOIN queries q ON q.id=j.q WHERE h.a=?""",(i,))]
        routes=[q for q in routes if all(v[z]==q[z] for z in ('language','product','market'))]
        if field=='alternative_id':
            lo,hi=ev.publication_window(doc,ev.time(doc.get('available_at',doc['captured_at'])))
            require(ev.time(p['period_start'])<=lo and hi<ev.time(p['period_end']),'local alternative outside report period')
            require(any(q['source']=='social' and q['platform']!=k and ev.time(q['start'])<=lo and hi<ev.time(q['end'])
                        and local_alternative(q['platform'],doc,v) for q in routes),
                    'use a native post on an alternative local platform')
        else:
            require(doc['kind'] in ev.DOCUMENT|{'other'} and any(q['source']=='official' for q in routes),
                    f"{field}: require official documentary evidence")
            domains=tuple(HOSTS[k])+PARENT_DOMAINS.get(k,())
            require(any(host==h or host.endswith('.'+h) for h in domains),f"{field}: verify a platform or owner domain")
            if not any(host==h or host.endswith('.'+h) for h in HOSTS[k]):
                identity=normalized(' '.join([unquote(urlsplit(src).path),doc['title'],v['publisher'],doc['read']['finding']]))
                require(any(re.search(r'(?<![a-z0-9])'+re.escape(name)+r'(?![a-z0-9])',identity) for name in PLATFORM_NAMES[k]),
                        'identify the actual service on a shared owner domain')
            if field=='official_id':
                require(r['scope_locator']==doc['read']['locator'],'match the official service-scope locator exactly')
                service_interval(db,r,doc,v,p)
        proof.append([doc,v])
    require(reviewer.casefold() not in readers or 'corroborating_id' in r,
            'use an independent reviewer or another independent official source')
    return digest(js([r,proof]))

def register_exception(db,records,task_text=None):
    with tx(db):
        c=config(db)
        existing={(x['market'],x['platform']):x for x in saved_exceptions(db)}
        count=0
        for r in records:
            if r.get('basis')=='user_excluded':
                require(task_text and string(r,'user_quote') in task_text,'supply --task-source with the exact original task excerpt')
                require(not {'task_sha256','directive_sha256'}.intersection(r),'task fingerprint is computed from the source')
                r=dict(r,task_sha256=digest(task_text))
                require(r.get('platform') in CORE,'unknown core platform')
                r['directive_sha256']=explicit_exclusion(r,task_text)
                db.execute("INSERT OR IGNORE INTO meta VALUES('task_sha256',?)",(r['task_sha256'],))
            fp=exception_proof(db,c,r)
            row=dict(r,proof_sha256=fp)
            pair=(r['market'],r['platform'])
            if row==existing.get(pair):
                continue
            if r['basis']=='user_excluded':
                require(not db.execute('SELECT 1 FROM jobs WHERE worker IS NOT NULL LIMIT 1').fetchone(),
                        'declare explicit user exclusions before the first lease')
            if pair in existing:
                require(existing[pair]['basis']==r['basis'] and ev.time(r['reviewed_at'])>=ev.time(existing[pair]['reviewed_at']),
                        'incompatible replacement for platform exception')
            existing[pair]=row
            note(db,'platform_exception',row)
            count+=1
        db.execute("INSERT OR REPLACE INTO meta VALUES('platform_exceptions',?)",(js(list(existing.values())),))
    return dict(registered=count)

def withdraw_exception(db,market,platform,reviewer,reason):
    """Retire an official applicability decision without altering discovery or evidence."""
    require(reviewer.strip() and reason.strip(),'reviewer and withdrawal reason required')
    with tx(db):
        previous=saved_exceptions(db)
        selected=next((x for x in previous if (x['market'],x['platform'])==(market,platform)),None)
        require(selected and selected['basis']=='not_offered',
                'only official applicability decisions can be withdrawn; a changed user task needs a new plan')
        note(db,'withdraw_platform_exception',dict(previous=selected,reviewer=reviewer,reason=safe(reason)))
        db.execute("UPDATE meta SET v=? WHERE k='platform_exceptions'",(js([x for x in previous if x!=selected]),))
    return dict(withdrawn=True,market=market,platform=platform)

def platform_summary(db,c,covered):
    exceptions=[]; native=[]; issues=[]; eligible=set()
    for row in saved_exceptions(db):
        if row['basis']=='not_offered' and planned_channel(db,row['market'],row['platform']):
            exceptions.append(dict(row,status='superseded'))
            continue
        item=dict(row); fingerprint=item.pop('proof_sha256')
        try:
            require(exception_proof(db,c,item)==fingerprint,'exception evidence changed, review it again')
            exceptions.append(dict(row,status='accepted'))
            eligible.add((row['market'],row['platform']))
        except ValueError as err:
            exceptions.append(dict(row,status='invalid',issue=str(err)))
            issues.append(f"invalid platform exception: {row['market']}/{row['platform']} ({err})")
    if c['plan']['mode']=='full':
        for m in sorted({r['market'] for r in c['markets']}):
            for k in CORE:
                actual=(m,k) in covered
                exempt=(m,k) in eligible
                native.append(dict(market=m,platform=k,observed=actual,excepted=exempt))
                if not actual and not exempt:
                    issues.append(f"missing native material: {m}/{k}")
    return native,exceptions,issues

def audit_coverage(db,c,articles,reviews,counted,settled):
    cells={}; follow={}; by_query={}
    tried=set(); reached=set(); nonzero=set(); attributed=set()
    by_id={r['id']:r for r in articles}
    groups=ev.Clusters()
    for r in articles:
        aliases=[('work',r['work_id']),('source',ev.canonical(r['url'],c['demo']) if 'url' in r else r['file_sha256'])]
        if r.get('body_sha256'):
            aliases.append(('sha',r['body_sha256']))
        groups.add(r['id'],aliases)
    approved={groups.find(i) for i in counted}
    for r in db.execute("SELECT cfg,active,wave FROM queries ORDER BY rowid"):
        q=json.loads(r[0])
        k=q['cell']
        if not r[1]:
            follow[k]=min(follow.get(k,r[2]),r[2])
            continue
        by_query[q['query_id']]=k
        rec=cells.setdefault(k,dict({s:q[s] for s in (*DIMS,'cell','minimum','priority','route','window')},
            planned=0,executed=0,available=0,blocked=0,failed=0,partial=0,zero=0,pages=0,hits=0,added=0,
            settled=0,new_eligible=0,verified=set(),eligible=set(),undated=set(),dated=set(),last=[]))
        rec['planned']+=1
    for x in events(db):
        q=x['query_id']; rec=cells[by_query[q]]
        tried.add(q)
        if x['access_state'] not in ('zero','results'):
            continue
        reached.add(q)
        if x['observed']:
            nonzero.add(q)
        rec['pages']+=1
        rec['hits']+=x['observed']
        rec['added']+=x['added']
        added=set(x['added_ids'])
        rec['settled']+=len(added & settled)
        rec['last']=(rec['last']+[x['added']])[-2:]
        for a in x['verified_ids']:
            v=reviews[a]; r=by_id[a]
            if any(rec[k]!=v[k] for k in ('market','language','product')):
                continue
            stamp=ev.publication_window(r,ev.time(r.get('available_at',r['captured_at'])))
            if stamp and not(ev.time(rec['start'])<=stamp[0] and stamp[1]<ev.time(rec['end'])):
                continue
            group=groups.find(a)
            if r['status']=='full' and stamp and group in approved:
                rec['eligible'].add(group)
                if a in added and group not in attributed:
                    attributed.add(group)
                    rec['new_eligible']+=1
            if rec['platform'] in HOSTS and not native_post(rec['platform'],r,v):
                continue
            rec['verified'].add(group)
            rec['dated' if stamp else 'undated'].add(group)
    # Only a terminal, successfully returned page closes a query. Reopening replaces
    # its active state without deleting old failure records or previous successful pages.
    last={r['q']:r for r in db.execute("SELECT q,page,state FROM jobs WHERE kind='search' ORDER BY page")}
    completed={q for q,j in last.items() if j['state']=='done'}
    blocked={q for q,j in last.items() if j['state']=='blocked'}
    failed={q for q,j in last.items() if j['state']=='failed'}
    partial=reached-completed
    zero=completed-nonzero
    for ids,k in ((tried,'executed'),(blocked,'blocked'),(failed,'failed'),(partial,'partial'),
                  (zero,'zero'),(completed,'available')):
        for q in ids:
            cells[by_query[q]][k]+=1
    issues=[]; todo=[]
    social=set(); intents=set(); mapped=set()
    for r in cells.values():
        mapped.update(r['eligible'])
        r.update(verified=len(r['verified']),eligible=len(r['eligible']),dated=len(r['dated']),undated=len(r['undated']),
                 stalled=(r['last']==[0,0]),untried=r['planned']-r['executed'])
        r.update(reuse=r['eligible']-r['new_eligible'],
                 net_yield=r['new_eligible']/r['settled'] if r['settled'] else None)
        if r['dated']:
            social.add((r['market'],r['platform']))
        if r['available']:
            intents.add(r['intent'])
        r['gap']=max(0,r['minimum']-r['verified'])
        if r['gap'] or not r['available']:
            issues.append(f"{r['cell']} {r['market']}/{r['language']} {r['platform']} {r['section']} missing {r['gap']} or no completed query")
        if r['executed']:
            wave=follow.get(r['cell'])
            action='expand' if wave else 'add_route'
            todo.append(dict(action=action,wave=wave,**{k:r[k] for k in
                ('cell','priority','gap','stalled','eligible','added','settled','new_eligible','reuse','net_yield')}))
    for q in sorted(failed|blocked):
        issues.append(f"{q} search page {last[q]['page']} {last[q]['state']}: resolve before closing the query")
    if c['scope']=='open':
        for k in ('counter','recheck'):
            if k not in intents:
                issues.append('missing executed query intent: '+k)
    native,exceptions,extra_issues=platform_summary(db,c,social)
    issues.extend(extra_issues)
    todo.sort(key=lambda x:(-bool(x['gap']),x['priority'],-x['stalled'],-(x['net_yield'] or 0),
                            -x['new_eligible'],x['cell']))
    qs=dict(planned=len(by_query),executed=len(tried),blocked=len(blocked),failed=len(failed),partial=len(partial),
            zero=len(zero),accessible=len(completed),untried=len(by_query)-len(tried))
    unmatched=[i for i in sorted(counted) if groups.find(i) not in mapped]
    return list(cells.values()),issues,todo,qs,unmatched,native,exceptions

def report(db,base=None):
    c=config(db)
    rows=[]; reviews={}
    for r in db.execute("SELECT id,article,review FROM docs WHERE article IS NOT NULL ORDER BY id"):
        rows.append(json.loads(r[1]))
        info=reviews[r[0]]=json.loads(r[2])
        if rows[-1]['status']=='full' and 'body_chars' not in info:
            cand,cap,lines=body(db,r[0])
            dense=' '.join(line for lo,hi in info['spans'] for line in lines[lo-1:hi])
            info.update(text_traits(cand,cap,dense))
    source=ledger(c,rows,base)
    official=ev.audit(source,c['demo'])
    docs=official['coverage']['articles']
    counted=set(docs['counted_ids'])
    active=Counter(); rejects=Counter(); reasons=Counter()
    failures=[]; pending=[]; rejected={}
    for j in db.execute("""SELECT id,kind,state,a,q,reason,due,expires,worker FROM jobs
                         WHERE state NOT IN ('done','retired') ORDER BY priority,page,rowid"""):
        state=j['state']
        if state=='rejected':
            rejects[j['reason']]+=1
            rejected[j['a']]=dict(job_id=j['id'],reason=j['reason'],worker=j['worker'],read=j['kind']=='read')
            continue
        if state in ('blocked','failed'):
            reasons[j['reason']]+=1
            failures.append(dict(j))
            continue
        active[j['kind']+'_'+state]+=1
        if len(pending)<15:
            pending.append(dict(j))
    qa,suspect,short=checks(db,c,rows,reviews,rejected)
    blocked={x['a'] for x in failures if x['state']=='blocked' and x['kind']!='search'}
    settled=set(reviews)|set(rejected)|blocked
    title_only={a for a,v in reviews.items() if v.get('title_only')}
    provisional=counted-suspect-short-title_only
    coverage,gaps,todo,qs,unmatched,native,exceptions=audit_coverage(db,c,rows,reviews,provisional,settled)
    if title_only:
        gaps.append('withdraw title-only legacy records: '+','.join(sorted(title_only)))
    if unmatched:
        gaps.append('no matching discovery window, product, language or market: '+str(len(unmatched)))
    n,captured,whole,main=db.execute("""SELECT count(*),count(capture),coalesce(sum(json_extract(capture,'$.complete')),0),
                                  count(CASE WHEN json_extract(capture,'$.complete')=1 AND
                                  (json_extract(capture,'$.format')='main' OR json_extract(article,'$.status')='full') THEN 1 END)
                                  FROM docs""").fetchone()
    hits=db.execute("SELECT count(*) FROM hits").fetchone()[0]
    funnel={k:docs[k] for k in ('verified_distinct','full','unique_full','distinct','missing','target','duplicate_full','first_published')}
    effective=len(provisional)-len(unmatched)
    funnel.update(hits=hits,candidates=n,captured=captured,transport_complete=whole,full_text=main,reviewed=len(rows)+sum(r.get('read',False) for r in rejected.values()),
                  relevant=len(rows),upstreams=len(docs['counted_upstream_counts']),confirmed_distinct=effective,
                  pending_duplicates=len(counted & suspect),pending_short=len((counted-suspect)&short),
                  unmapped=len(unmatched),yield_per_candidate=effective/n if n else None,
                  yield_per_hit=effective/hits if hits else None,remaining=max(0,docs['target']-effective))
    issues=official['issues']+gaps
    if funnel['remaining']>docs['missing']:
        issues.append(f"confirmed documents still needed: {funnel['remaining']}")
    if qa:
        issues.append(f"quality checks open: {len(qa)}")
    if active:
        issues.append(f"unfinished jobs: {sum(active.values())}")
    unresolved=[x for x in failures if x['state']=='failed' and x['kind']!='search']
    if unresolved:
        issues.append(f"unresolved fetch/read failures: {len(unresolved)}")
    if not active and not qa and not funnel['remaining'] and not gaps:
        todo=[x for x in todo if x['gap'] or any(r['cell']==x['cell'] and not r['available'] for r in coverage)]
    if c['scope']=='open' and not source['claims']:
        issues.append("link checked originals to at least one decision claim")
    result=dict(schema='industry.search-audit/1',demo=c['demo'],scope=c['scope'],plan_sha256=digest(js(c)),
                status='shortfall' if issues else 'complete',issues=issues,queries=qs,funnel=funnel,coverage=coverage,
                checks=qa,unmapped_ids=unmatched,failures=failures,restrictions=dict(reasons),rejections=dict(rejects),pending=dict(active),
                next_jobs=pending,next=todo,claim_links=official['claim_links'])
    if c['plan']['mode']=='full':
        result.update(native_coverage=native,platform_exceptions=exceptions)
    source['search_audit_sha256']=digest(js(result))
    content=js(source)+'\n'
    result['input_sha256']=digest(content)
    return result,content

def atomic(path,parts):
    p=Path(path)
    with tempfile.NamedTemporaryFile(dir=p.parent,mode='w',encoding='utf-8',delete=False) as f:
        try:
            for part in parts:
                f.write(part)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            Path(f.name).unlink(missing_ok=True)
            raise
    os.replace(f.name,p)

def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def records(path):
    stream=sys.stdin if path=='-' else open(path,encoding='utf-8')
    try:
        for line in stream:
            if line.strip():
                yield json.loads(line)
    finally:
        if path!='-':
            stream.close()

def guide(result):
    p=result['pending']
    for kind in ('read','fetch','search'):
        if p.get(kind+'_ready'):
            return f"lease DB --kind {kind} --worker NAME --batch 3   领任务后逐件提交真实回执"
    if any(k.endswith('_held') for k in p):
        return "核分页上限与续页授权，reopen DB JOB_ID --reason BASIS"
    if p:
        return "查 next_jobs 的 expires 和 due，等待租约或限流到期。过期后原命令继续领"
    if result['checks']:
        return "sample DB 查看抽查和疑似同稿。复核后 check DB QA.jsonl，错件用 reopen 撤回改正"
    if result['next'] and any(r['action']=='expand' for r in result['next']):
        return "expand DB --limit 10 启用缺格的下一批备选检索式"
    if result['issues']:
        return "查 issues、coverage 和 failures。换独立入口用 expand DB --extra ROUTES.json，补齐后带 --base 导出"
    return "export DB --out LEDGER.json --audit SEARCH.json [--base EXTRA.json]，再运行 evidence.py"

def social_routes(c,language,platforms,entry):
    directory=load(Path(__file__).resolve().parents[1]/'assets/social-platforms.json')
    require(any(m['language']==language for m in c['markets']),'use one of the planned languages')
    routes=[]
    for slug in platforms:
        options=[r for r in directory['platforms'][slug]['queries'] if r['route']==entry]
        require(options,f'{slug} has no {entry} template, use a supported route')
        first=options[0]
        later=[r['template'] for r in options[1:] if r['sort']==first['sort']]
        routes.append(dict(id=f'{slug}-{language}-{entry}',language=language,platform=slug,entry=entry,
            source='social',question='本地用户采用、放弃或改选的证据是什么？',section='social',intent='verify',
            templates=[first['template']],fallback=later,sort=first['sort'],priority=2,minimum=0))
    return dict(reason='核实本地平台原件及对照',routes=routes)

def parser():
    p=argparse.ArgumentParser(description=__doc__)
    cmds=p.add_subparsers(dest='cmd',required=True)
    def sub(name,help):
        s=cmds.add_parser(name,help=help)
        s.add_argument('db',type=Path)
        return s
    sub('init','freeze scope and enqueue matched queries').add_argument('config',type=Path)
    s=sub('lease','lease ready jobs as JSONL; expired leases recover automatically')
    s.add_argument('--kind',choices=KINDS,required=True)
    s.add_argument('--worker',required=True)
    s.add_argument('--batch',type=int,default=1)
    s.add_argument('--ttl',type=int,default=1800)
    s.add_argument('--entry',choices=ENTRIES)
    s.add_argument('--article')
    s.add_argument('--host',action='append')
    s=sub('renew','extend a current lease')
    s.add_argument('job')
    s.add_argument('lease')
    s.add_argument('--ttl',type=int,default=1800)
    for name,help in [('ingest','accept worker JSONL or - for stdin'),('check','accept QA JSONL or - for stdin')]:
        sub(name,help).add_argument('file')
    s=sub('exception','register explicit exclusions or verified regional non-availability')
    s.add_argument('file')
    s.add_argument('--task-source',type=Path,help='verbatim UTF-8 user task for explicit exclusions')
    s=sub('withdraw','retire a prior official service exception while preserving history')
    s.add_argument('market')
    s.add_argument('platform',choices=CORE)
    s.add_argument('--reviewer',required=True)
    s.add_argument('--reason',required=True)
    s=sub('reopen','resume held job, revisit failed job or withdraw a reading')
    s.add_argument('job')
    s.add_argument('--reason',required=True)
    s=sub('show','return captured text, current read and job IDs')
    s.add_argument('article')
    s.add_argument('--start',type=int,default=1)
    s.add_argument('--lines',type=int,default=80)
    s=sub('social','draft local platform queries to review before expand --extra')
    s.add_argument('--language',required=True)
    s.add_argument('--platforms',nargs='+',default=CORE)
    s.add_argument('--entry',choices=('web','native'),default='web')
    s.add_argument('--out',type=Path,required=True)
    s=sub('pool','list candidate and lease metadata without article text')
    s.add_argument('--kind',choices=('fetch','read'),default='fetch')
    s.add_argument('--state',default='ready')
    s.add_argument('--limit',type=int,default=100)
    s.add_argument('--offset',type=int,default=0)
    s=sub('sample','list QA tasks as JSONL')
    s.add_argument('--limit',type=int,default=20)
    s=sub('expand','activate alternate queries for gaps, or add routes')
    s.add_argument('--limit',type=int,default=10)
    s.add_argument('--extra',type=Path)
    for kind in ('status','export'):
        s=sub(kind,'audit coverage and give next action' if kind=='status' else 'bind evidence ledger to search audit')
        s.add_argument('--out',type=Path,required=kind=='export')
        s.add_argument('--trace',type=Path)
        s.add_argument('--base',type=Path)
        if kind=='export':
            s.add_argument('--audit',type=Path,required=True)
    return p

def run(a,db):
    cmd=a.cmd
    if cmd=='init':
        return initialize(db,load(a.config))
    if cmd=='lease':
        for r in lease(db,a.kind,a.worker,a.batch,a.ttl,a.entry,a.article,a.host):
            print(js(r))
    elif cmd=='renew':
        require(1<=a.ttl<=86400,"ttl 1..86400")
        t=time.time()
        with tx(db):
            r=db.execute("UPDATE jobs SET expires=? WHERE id=? AND lease=? AND expires>? AND state='leased'",
                         (t+a.ttl,a.job,a.lease,t))
            require(r.rowcount,'stale lease')
        return dict(expires=t+a.ttl)
    elif cmd=='ingest':
        return ingest(db,records(a.file))
    elif cmd=='check':
        return adjudicate(db,records(a.file))
    elif cmd=='exception':
        return register_exception(db,records(a.file),a.task_source.read_bytes().decode('utf-8') if a.task_source else None)
    elif cmd=='withdraw':
        return withdraw_exception(db,a.market,a.platform,a.reviewer,a.reason)
    elif cmd=='reopen':
        return reopen(db,a.job,a.reason)
    elif cmd=='expand':
        return expand(db,a.limit,load(a.extra) if a.extra else None)
    elif cmd=='social':
        require(a.out.resolve() not in [Path(str(a.db)+suffix).resolve() for suffix in ('','-wal','-shm','-journal')], 'output must differ from database')
        extra=social_routes(config(db),a.language,a.platforms,a.entry)
        atomic(a.out,[js(extra)+'\n'])
        return dict(routes=len(extra['routes']),out=str(a.out),next_step='复核本地词、入口和筛选，再用 expand DB --extra ROUTES.json')
    elif cmd=='pool':
        positive(a.limit,'limit')
        for r in db.execute('''SELECT j.id,j.q,d.id,d.candidate,j.entry FROM jobs j JOIN docs d ON j.a=d.id
                             WHERE j.kind=? AND j.state=? ORDER BY j.priority,j.page,j.rowid LIMIT ? OFFSET ?''',
                             (a.kind,a.state,a.limit,a.offset)):
            print(js(dict(job_id=r[0],query_id=r[1],article_id=r[2],candidate=json.loads(r[3]),entry=r[4])))
    elif cmd=='sample':
        with tx(db,False):
            for x in report(db)[0]['checks'][:positive(a.limit,'limit')]:
                print(js(x))
    elif cmd=='show':
        positive(a.start,'start'); positive(a.lines,'lines')
        with tx(db,False):
            d=db.execute("SELECT candidate,capture,article,review FROM docs WHERE id=?",(a.article,)).fetchone()
            require(d,"unknown article")
            jobs=[dict(x) for x in db.execute("SELECT id,kind,state,reason,q FROM jobs WHERE a=?",(a.article,))]
            print(js(dict(article_id=a.article,jobs=jobs,**{k:json.loads(d[k]) for k in d.keys() if d[k]})))
            if d['capture']:
                _,_,lines=body(db,a.article)
                for n in range(a.start-1,min(a.start-1+a.lines,len(lines))):
                    print(f'{n+1}\t{lines[n]}')
    elif cmd in ('status','export'):
        paths=[Path(str(a.db)+suffix).resolve() for suffix in ('','-wal','-shm','-journal')]
        paths.extend(x.resolve() for x in (a.out,getattr(a,'audit',None),a.trace,a.base) if x)
        require(len(paths)==len(set(paths)),'keep input, DB, audit, trace and output paths separate')
        with tx(db,False):
            out,content=report(db,load(a.base) if a.base else None)
            if a.trace:
                atomic(a.trace,(js(r)+'\n' for r in events(db)))
            if cmd=='export':
                atomic(a.out,[content])
                atomic(a.audit,[js(out)+'\n'])
            elif a.out:
                atomic(a.out,[js(out)+'\n'])
        if a.out:
            print(js(dict(status=out['status'],demo=out['demo'],funnel=out['funnel'],pending=out['pending'],
                          issues=out['issues'][:5],next_step=guide(out),out=str(a.out))))
        else:
            print(js(out))
        return 0 if out['status']=='complete' else 2

def main():
    args=parser().parse_args()
    try:
        db=connect(args.db,args.cmd=='init')
        try:
            value=run(args,db)
            if type(value) is int:
                return value
            if value is not None:
                print(js(value))
            return 0
        finally:
            db.close()
    except (ValueError,KeyError,TypeError,AttributeError,OverflowError,OSError,sqlite3.Error) as exc:
        print(js(dict(schema='industry.search-audit/1',status='invalid',issues=[str(exc)],
                      next_step='修正字段或失效租约后重交该批。仅使用本次成功导出的成对台账和审计。')),file=sys.stderr)
        return 1

if __name__=='__main__':
    sys.exit(main())
