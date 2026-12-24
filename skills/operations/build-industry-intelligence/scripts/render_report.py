#!/usr/bin/env python3
"""Render one offline report from a reviewed ledger and its matching audit."""
import argparse
import base64
from collections import defaultdict, deque
from datetime import datetime
import hashlib
from html import escape
from io import BytesIO
import json
import math
from pathlib import Path
import re
import sys
import unicodedata
from urllib.parse import unquote, urlsplit

import evidence

ASSETS = Path(__file__).resolve().parent.parent / 'assets'
SLOTS = ('overview','growth','product','unit','activity','social','demand','events')
KINDS = dict(stock='存量快照', flow='期间流量', rank='排名快照', rate='分组比率')
LABELS = dict(hot='热', weak='偏弱', middle='居中', sample='仅列读数', missing='缺读数')
PUBLIC_RISK = re.compile(
    r'(?:https?|ftp|mailto|file|data|javascript|tel)\s*:|//|www\.|@|(?:[a-z0-9-]+\.)+[a-z]{2,}(?![A-Za-z])'
    r'|(?:打开|点击|扫码|跳转|进入|查看).{0,20}(?:链接|来源|原帖|原文|官号|官网|聊天|私信|主页)'
    r'|(?:原文|来源|官网|地址|链接)\s*[→:]|[\u200b-\u200f\u202a-\u202e\ufeff]', re.I)


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def string(x):
    check(isinstance(x,str) and x.strip(), 'expected nonempty text')
    return x.strip()


def array(x, required=False):
    check(isinstance(x,list) and (not required or len(x)), 'expected a list of entries')
    return x


def h(s):
    return escape(str(s), quote=True)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def check_search(path, ledger, audit):
    """Check both directions of the export binding before rendering any section."""
    required = ledger.get('search_required', False)
    check(type(required) is bool, 'expected boolean search_required')
    if path is None:
        check(not required and 'search_audit_sha256' not in ledger,
              'this ledger needs --search-audit from the same export')
        return None
    s = json.loads(path.read_text(encoding='utf-8'))
    check(s['schema']=='industry.search-audit/1' and s['status'] in ('complete','shortfall'),
          'search audit is invalid')
    check(s['demo'] is audit['demo'] and s['input_sha256']==audit['input_sha256'],
          'search audit and evidence belong to different exports')
    frozen = json.dumps({k:v for k,v in s.items() if k!='input_sha256'}, ensure_ascii=False,
                        sort_keys=True, separators=(',',':'), allow_nan=False).encode('utf-8')
    check(digest(frozen)==ledger.get('search_audit_sha256'), 'search audit changed after export')
    f = s['funnel']
    for k in ('target','distinct','missing','verified_distinct'):
        check(type(f[k]) is int and f[k]==audit['coverage']['articles'][k], 'search count mismatch: '+k)
    confirmed = f.get('confirmed_distinct',f['distinct'])
    check(type(confirmed) is int and 0<=confirmed<=f['distinct'], 'invalid confirmed_distinct')
    remaining = max(0,f['target']-confirmed)
    check(f.get('remaining',remaining)==remaining and (s['status']!='complete' or not remaining),
          'search status disagrees with confirmed coverage')
    return s


def local(root, name):
    p = (root/string(name)).resolve()
    check(not Path(name).is_absolute() and root in p.parents and p.is_file(), 'expected local file under report folder')
    return p


def num(n, plus=False):
    if n is None:
        return '缺数'
    check(type(n) in (float,int) and math.isfinite(n), 'non-finite number')
    if n and abs(n) < .0001:
        shown = f'{n:.3g}'
    elif isinstance(n,int):
        shown = f'{n:,}'
    else:
        shown = f'{n:,.4f}'.rstrip('0').rstrip('.')
    return ('+' if plus and n>0 else '')+shown.replace('-', '−')


def pc(n, plus=False):
    return '缺数' if n is None else num(100*n,plus)+'%'


def stamp(s):
    string(s)
    t = datetime.fromisoformat(s.replace('Z', '+00:00'))
    check(t.utcoffset() is not None, 'expected timezone offset')
    return h(t.isoformat(sep=' ', timespec='auto' if t.microsecond or t.second else 'minutes'))


def attrs(values):
    return ' '.join(f'data-{k}="{h(v)}"' for k,v in values.items() if v is not None)


def grouped(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row['group']].append(row)
    return list(groups.values())


def raster(path):
    try:
        from PIL import Image, ImageOps
    except ImportError:
        raise ValueError('Local images require Pillow. Omit an unavailable image or use an environment with Pillow.')
    with Image.open(path) as im:
        check(im.format in ('PNG','JPEG','WEBP') and getattr(im,'n_frames',1)==1, 'use one static PNG, JPEG or WebP')
        check(im.width*im.height <= 40_000_000, 'image exceeds 40 MP')
        fmt = 'JPEG' if im.format == 'JPEG' else 'PNG'
        mode = 'RGB' if fmt=='JPEG' or ('A' not in im.mode and 'transparency' not in im.info) else 'RGBA'
        pix = ImageOps.exif_transpose(im).convert(mode)
        clean = Image.frombytes(mode,pix.size,pix.tobytes())
        buf = BytesIO()
        clean.save(buf,fmt,quality=94)
    return 'data:image/'+fmt.lower()+';base64,'+base64.b64encode(buf.getvalue()).decode()



def bar_row(name,value,lo,hi,shown,highlight=False):
    """A linear scale with zero baseline plus a searchable value for every bar."""
    zero = -lo/(hi-lo)*100 if hi!=lo else 0
    mark = ''
    if value is not None:
        length = abs(value)/(hi-lo)*100 if hi!=lo else 0
        left = zero-length if value<0 else zero
        tone = 'loss' if value<0 else 'tone0' if highlight else 'tone1'
        mark = f'<span class="band {tone}" style="left:{left:.8f}%;width:{length:.8f}%"></span>'
    baseline = f'<span class="zero" style="left:{zero:.8f}%"></span>' if lo<0 else ''
    return (f'<div class="bar-row"><span>{name}</span><div aria-hidden="true" class="track">{mark}{baseline}</div>'
            f'<b>{shown}</b></div>')


class Report:
    def __init__(self, path, audit_file, public, search_audit=None):
        self.public = public
        self.root = path.resolve().parent
        self.r = r = json.loads(path.read_text(encoding='utf-8'))
        check(r['schema']=='industry.report/1' and type(r['demo']) is bool, 'report schema or demo flag')
        self.a = a = json.loads(audit_file.read_text(encoding='utf-8'))
        check(a['schema']=='industry.audit/1' and a['status'] in ('complete','shortfall'), 'audit is invalid')
        raw = local(self.root,r['evidence_file']).read_bytes()
        check(digest(raw)==a['input_sha256'], 'ledger changed or audit belongs to another file')
        self.d = d = json.loads(raw.decode('utf-8'))
        check(a['demo'] is r['demo'] is d['demo'], 'demo flag mismatch')
        fresh = evidence.audit(d,r['demo'])
        check(all(a.get(k)==v for k,v in fresh.items()), 'audit disagrees with recomputed evidence')
        self.search = check_search(search_audit,d,a)
        self.plan = d['plan']
        self.rel = r.get('release',{})
        if public:
            check(self.rel.get('text_approved') is True, 'public release requires reviewed text')
        self.by_id = {x['id']: (k,x) for k in ('articles','objects','metrics','creatives','claims') for x in d[k]}
        self.links = {x['id']:x for x in a['claim_links']}
        self.index = {i:j for j,i in enumerate(self.by_id,1)}
        self.used = {}
        self.trace = dict(schema='industry.trace/1',demo=r['demo'],input_sha256=digest(raw),positions={},assets={},sources={})
        if self.search:
            self.trace['search_audit_sha256'] = d['search_audit_sha256']
        self.cache = {}
        self.series = {}
        self.products = {}
        self.growth = grouped(a['growth']) if 'growth' in r['sections'] else []
        self.measures = {x['id']:x for group in self.growth for x in group}
        self.creatives = a['creative_groups'] if 'social' in r['sections'] else []
        self.prepare()
        self.gaps = []
        self.short = a['status']=='shortfall' or bool(a.get('reviews')) or bool(self.search and self.search['status']=='shortfall')

    def t(self, value):
        value = string(value)
        if self.public:
            normalized = unicodedata.normalize('NFKC',unquote(value))
            check(not PUBLIC_RISK.search(normalized), 'public text contains an address or an external action; rewrite as a finding')
        return h(value)

    def prepare(self):
        if not self.public:
            return
        groups = self.growth+[g['rows'] for g in self.creatives]
        names = {r['product'] for rows in groups for r in rows}
        self.products = {n:self.t(self.rel['products'][n]) for n in names}
        check(len(set(self.products.values()))==len(names), 'product aliases collide')
        aliases = self.rel.get('series',{})
        seen, used = set(),set()
        for rows in groups:
            x = rows[0]
            anchor = set(row['id'] for row in rows).intersection(aliases)
            check(len(anchor)==1, 'supply exactly one public series label per group, e.g. '+x['id'])
            key = next(iter(anchor))
            used.add(key)
            dims = ('market','platform','metric','note','unit' if 'kind' in x else 'format')
            label = {k:self.t(aliases[key][k]) for k in dims}
            identity = (*label.values(),x.get('kind'),x.get('prev_start'),x.get('start'),x.get('end'))
            if 'kind' not in x:
                g = next(g for g in self.creatives if g['rows'] is rows)
                identity += (g['distribution'],g['age_hours'],g['time_basis'],g['selection'],g['direction'])
            check(identity not in seen, 'independent groups need distinguishable labels')
            seen.add(identity)
            for row in rows:
                self.series[row['id']] = label
        check(used==set(aliases), 'obsolete public series labels')
        frame_names = [self.t(self.rel['frames'][f['frame_id']]) for f in self.a['coverage']['frames'] if 'unit' in self.r['sections']]
        check(len(frame_names)==len(set(frame_names)), 'frame aliases collide')

    def product(self,row):
        return self.products[row['product']] if self.public else h(row['product'])

    def labels(self,g):
        if self.public:
            return self.series[g['rows'][0]['id'] if 'rows' in g else g['id']]
        fields = {k:h(g[k]) for k in ('market','platform','metric','format','unit') if k in g}
        fields['note'] = h(g['cohort'] if 'rows' in g else g['provider']+' · '+g['definition'])
        return fields

    def references(self, ids, spot, assets=()):
        array(ids,True)
        ids = list(dict.fromkeys(ids))
        extra = [self.r['media'][k]['source'] for k in assets]
        queue, found = deque(ids+extra), {}
        while queue:
            i = queue.popleft()
            if i in found:
                continue
            typ,x = self.by_id[i]
            if typ=='articles':
                check(x['status'] in ('full','page_verified'), 'unverified article cited at '+spot)
            if typ=='objects':
                check(x['status']=='coded', 'uncoded object at '+spot)
            found[i] = typ
            if typ=='claims':
                queue.extend(self.links[i]['evidence'])
            if typ in ('metrics','creatives'):
                queue.extend(x['sources'])
        if self.public:
            return ''
        self.trace['positions'][spot] = dict(ids=ids,chain=list(found),media=list(assets))
        self.used.update(found)
        anchors = ' '.join(f'<a href="#ref{self.index[i]}">{h(i)}</a>' for i in found)
        if len(found)>12:
            return f'<details class="refs"><summary>查看 {len(found)} 条依据</summary>{anchors}</details>'
        return f'<small class="refs">依据 {anchors}</small>'

    def ledger(self):
        if self.public:
            return ''
        blocks = []
        for i,typ in self.used.items():
            x = self.by_id[i][1]
            locator = x.get('read',{})
            role = dict(articles='原件',objects='对象',claims='判断',metrics='指标',creatives='素材')[typ]
            title = x.get('title') or x.get('product') or x.get('text') or x.get('note')
            items = [h(x[k]) for k in ('kind','provider','definition','cohort','test','captured_at','source_ref') if x.get(k)]
            items += [h(locator[k]) for k in ('locator','finding') if locator.get(k)]
            if x.get('url'):
                link = string(x['url'])
                parsed = urlsplit(link)
                check(parsed.scheme in ('http','https') and parsed.hostname and parsed.username is None, 'unsafe source address')
                items.append(f'<a href="{h(link)}" target="_blank" rel="noreferrer noopener">查原件 ↗</a>')
            dest = x.get('evidence',x.get('sources',[]))
            if dest:
                items.append(' '.join(f'<a href="#ref{self.index[k]}">{h(k)}</a>' for k in dest))
            self.trace['sources'][i] = dict(kind=typ,locator=locator.get('locator'),url=x.get('url'),source_ref=x.get('source_ref'),file_sha256=x.get('file_sha256'),linked=dest)
            blocks.append(f'<article class="record" id="ref{self.index[i]}" data-hit><b>{h(i)}　{role} · {h(title)}</b><p>{"　/　".join(items)}</p></article>')
        return '<section id="ledger"><h2>研究索引</h2>'+''.join(blocks)+'</section>'

    def image(self, key):
        if not key:
            return ''
        if key in self.cache:
            return self.cache[key]
        m = self.r['media'][key]
        if self.public and key not in self.rel.get('media',{}):
            return ''
        path = local(self.root,m['file'])
        data = path.read_bytes()
        sign = digest(data)
        if self.public:
            check(self.rel['media'][key]==sign, 'approved image has changed')
        url = raster(BytesIO(data))
        alt = self.t(m['alt'])
        caption = self.t(m['caption'])
        credit = ' · '+self.t(m['credit']) if m.get('credit') else ''
        self.trace['assets'][key] = dict(file=m['file'],sha256=sign,source=m['source'],caption=m['caption'],
                                         treatment=m['treatment'],credit=m.get('credit'))
        markup = (f'<figure><button class="zoom" type="button" aria-label="放大图像 · {alt}">'
                  f'<img loading="lazy" src="{url}" alt="{alt}"><span aria-hidden="true">＋</span></button>'
                  f'<figcaption>{caption}{credit}</figcaption></figure>')
        self.cache[key] = markup
        return markup

    def flow(self, edges):
        if not edges:
            return ''
        pieces = []
        for row in array(edges):
            src,edge,dst = [self.t(v) for v in array(row,True)]
            pieces.append(f'<li><b>{src}</b><span>{edge} →</span><b>{dst}</b></li>')
        return '<ol class="flow">'+''.join(pieces)+'</ol>'


    def chart(self, c, spot, slot):
        """Plot only audited values. Each figure has a separate private evidence position."""
        if c is None:
            return ''
        kind = c['kind']
        title = self.t(c['title'])
        keys = {'compare':{'metrics','value'},'trend':{'metrics'},'conversion':{'metric','cohort'},
                'tags':{'frame_id','labels'}}
        check(kind in keys and set(c)==keys[kind]|{'kind','title'}, 'unknown chart type or fields')
        if kind=='tags':
            check(slot=='unit', 'tag comparisons belong in unit')
            ids, meta, plot = self.tag_plot(c)
        else:
            ids = [c['metric']] if kind=='conversion' else array(c['metrics'],True)
            check(len(set(ids))==len(ids) and all(k in self.measures for k in ids),
                  'chart needs distinct audited metrics and a growth section')
            rows = [self.measures[k] for k in ids]
            x = rows[0]
            labels = self.labels(x)
            context = ' · '.join(labels[k] for k in ('market','platform','metric','unit','note'))
            dates = ' → '.join(stamp(x[k]) for k in ('prev_start','start','end') if x.get(k))
            if kind=='conversion':
                check(x['kind']=='rate', 'conversion needs a rate with a matched population')
                meta = f'{context} · {self.product(x)} · {self.t(c["cohort"])}<br>{dates}'
                raw = self.by_id[x['id']][1]
                lines = []
                for key, label in [('before','上期'),('after','本期')]:
                    n,den = raw[key],raw[key+'_den']
                    value = '零分母' if den==0 else pc(x[key])
                    count = f'{num(n)} / {num(den)}'
                    lines.append(bar_row(label, x[key], 0, 1, f'{count}　{value}', key=='after'))
                plot = ''.join(lines)+'<small>两期各用当期入组总数作分母，色条表示完成比例。</small>'
            elif kind=='compare':
                key = c['value']
                check(key in ('before','after','delta','relative') and x['kind'] in ('stock','flow')
                      and len({r['group'] for r in rows})==1, 'compare needs a single stock or flow group')
                values = [r[key] for r in rows if r[key] is not None]
                check(len(values)>=2, 'compare needs at least two comparable values')
                field = {'before':'期初' if x['kind']=='stock' else '上期',
                         'after':'期末' if x['kind']=='stock' else '本期','delta':'差额','relative':'相对增速'}[key]
                meta = f'{context} · {field} · 可比 {len(values)} / 所选 {len(rows)}<br>{dates}'
                lines = []
                lo,hi = min(0,min(values)),max(0,max(values))
                for r in sorted(rows,key=lambda r:(r[key] is None,-(r[key] or 0))):
                    v = r[key]
                    value = pc(v,True) if key=='relative' else num(v,key=='delta')
                    if key=='relative' and r['before'] is not None and r['before']<=0:
                        value = '零基数' if not r['before'] else '负基数'
                    if key in ('delta','relative'):
                        value += f'<small>{num(r["before"])} → {num(r["after"])}</small>'
                    lines.append(bar_row(self.product(r),v,lo,hi,value,v==max(values)))
                plot = ''.join(lines)
            else:
                meta,plot = self.trend(rows,context)
        refs = self.references(ids,spot+'/chart')
        return (f'<figure class="plot plot-{kind}"><figcaption><b>{title}</b><small>{meta}</small></figcaption>'
                f'{plot}{refs}</figure>')

    def trend(self, rows, context):
        """Connect timestamped snapshots only. A missing observation breaks both adjacent edges."""
        keys = ('market','product','platform','provider','metric','definition','unit','kind')
        x = rows[0]
        check(len(rows)>=2 and x['kind'] in ('stock','rank') and len({tuple(r[k] for k in keys) for r in rows})==1,
              'trend needs one stock or rank series with three or more dated snapshots')
        for a,b in zip(rows, rows[1:]):
            check(instant(a['end'])==instant(b['start']) and a['after']==b['before'],
                  'trend dates and shared snapshot values must agree in chronological order')
        obs = [(x['start'],x['before'])]+[(r['end'],r['after']) for r in rows]
        values = [v for t,v in obs if v is not None]
        check(len(values)>=3, 'trend needs at least three observed values')
        start,last = instant(obs[0][0]),instant(obs[-1][0])
        lo,hi = min(values),max(values)
        top,bottom = (lo,hi) if x['kind']=='rank' else (hi,lo)
        marks, table, prev = [],[],None
        for t,v in obs:
            table.append(f'<li>{stamp(t)}<strong>{num(v)}</strong></li>')
            if v is None:
                prev = None
                continue
            u = 12 + (instant(t)-start)/(last-start)*616
            y = 76 if hi==lo else 12 + (v-top)/(bottom-top)*128
            if prev:
                marks.append(f'<line x1="{prev[0]:.4f}" y1="{prev[1]:.4f}" x2="{u:.4f}" y2="{y:.4f}"/>')
            marks.append(f'<circle cx="{u:.4f}" cy="{y:.4f}" r="4"/>')
            prev = u,y
        meta = f'{context} · {self.product(x)} · 有值 {len(values)} / {len(obs)} 个时点'
        if x['kind']=='rank':
            meta += ' · 名次越靠前位置越高'
        plot = (f'<div class="curve"><small>{num(top)}</small><small>{num(bottom)}</small>'
                '<svg aria-hidden="true" viewBox="0 0 640 152" stroke="#006c60" stroke-width="2.8" fill="white">'
                +''.join(marks)+'</svg></div><ol class="stages">' + ''.join(table) + '</ol>')
        return meta,plot

    def tag_plot(self,c):
        frame = c['frame_id']
        matches = [f for f in self.a['coverage']['frames'] if f['frame_id']==frame and 'tags' in f]
        check(matches, 'tags needs head_n and a complete native top sample')
        f = matches[0]
        labels = {string(k):self.t(v) for k,v in c['labels'].items()}
        tags = set().union(*(v['counts'] for v in f['tags'].values()))
        check(labels and len(labels)==len(set(labels.values()))==len(c['labels']) and set(labels)<=tags,
              'select existing tags and give each a distinct display name')
        sample = {}
        for r in self.d['objects']:
            if r['frame_id']==frame and r['status']=='coded' and r['rank']<=f['target']:
                sample.setdefault(r['rank'],r)
        ids = [sample[k]['id'] for k in sorted(sample)]
        dates = [r['captured_at'] for r in sample.values()]
        name = self.t(self.rel['frames'][frame]) if self.public else h(f['site']+' · '+f['category'])
        meta = (f'{name} · 前 {f["target"]} 项 · 同一项可有多标签<br>'
                f'采样 {stamp(min(dates,key=instant))} → {stamp(max(dates,key=instant))}')
        groups = [('完整样本',f['tags'])]
        if 'excluding_top_creator' in f:
            groups.append(('移除一个最大供给者后',f['excluding_top_creator']))
            meta += f'<br>最大供给者占 {pc(f["top_creator_share"])}'
        else:
            meta += f'<br>供给者已知 {f["creator_known"]} / {f["target"]}，仅列完整样本'
        panels = []
        for label,group in groups:
            lines = []
            for k,display in labels.items():
                lines.append(f'<strong>{display}</strong>')
                for half,part in [('head',f'前 {f["head_n"]}'),('tail',f'后 {f["target"]-f["head_n"]}')]:
                    n = group[half]['n']
                    count = group[half]['counts'].get(k,0)
                    v = count/n if n else None
                    value = f'{count} / {n}　{pc(v)}' if n else '无余样'
                    lines.append(bar_row(part,v,0,1,value,half=='head'))
            panels.append('<div><b>'+label+'</b>'+''.join(lines)+'</div>')
        return ids,meta,'<div class="split-plot">'+''.join(panels)+'</div>'

    def swimlanes(self, ordered):
        spans = [(j,x) for j,x in enumerate(ordered,1) if 'window' in x]
        if not spans:
            return ''
        groups = defaultdict(list)
        dates = []
        for j,x in spans:
            start,end = array(x['window'],True)
            check(instant(start)<instant(end),'activity end must follow start')
            dates.extend((start,end))
            groups[self.t(x.get('lane','活动排期'))].append((j,x))
        left,right = min(dates,key=instant),max(dates,key=instant)
        duration = instant(right)-instant(left)
        lines = []
        for k,(group,items) in enumerate(groups.items()):
            lines.append(f'<h4>{group}</h4>')
            for j,x in sorted(items,key=lambda pair:instant(pair[1]['window'][0])):
                start,end = x['window']
                offset = (instant(start)-instant(left))/duration*100
                length = (instant(end)-instant(start))/duration*100
                dates = f'{stamp(start)} → {stamp(end)}'
                lines.append(f'<div class="lane-row" data-hit><div><a href="#activity-{j}">{self.t(x["title"])}</a>'
                             f'<small>{dates}</small></div><div class="track"><span class="band tone{k%3}" '
                             f'style="left:{offset:.8f}%;width:{length:.8f}%"></span></div></div>')
        return (f'<div class="schedule"><p class="sub">共用时间轴　{stamp(left)} → {stamp(right)}（末端不含）</p>'
                + ''.join(lines)+'</div>')

    def article(self, x, slot, j):
        tier = x['priority']
        check(type(tier) is int and tier in (0,1,2), 'priority 0, 1 or 2')
        title,body = self.t(x['title']),self.t(x['body'])
        media = array(x.get('media',[]))
        figures = ''.join(self.image(m) for m in media)
        refs = self.references(x['evidence'],f'{slot}/{j}',media)
        labels = ' · '.join(self.t(k) for k in [x.get('market'),x.get('label')] if k)
        badge = ('优先','跟进','观察')[tier]
        detail = ''
        if x.get('detail'):
            detail = f'<details><summary>展开细节</summary><p>{self.t(x["detail"])}</p></details>'
        line = self.flow(x.get('flow'))
        if x.get('signals'):
            line += '<dl>'+''.join(f'<div><dt>{self.t(a)}</dt><dd>{self.t(b)}</dd></div>' for a,b in x['signals'].items())+'</dl>'
        check('lane' not in x or (slot=='activity' and 'window' in x), 'lane needs an activity window')
        if 'window' in x:
            check(slot=='activity', 'event windows belong in activity')
            label = ' → '.join(stamp(v) for v in x['window'])
            line += f'<p class="tiny">{label}</p>'
        line += self.chart(x.get('chart'),f'{slot}/{j}',slot)
        if x.get('action'):
            line += f'<p class="action">下一步　{self.t(x["action"])}</p>'
        return (f'<article data-hit id="{slot}-{j}" class="story p{tier} {"illustrated" if figures else ""}">'
                f'<div><small><em>{badge}</em> {labels}</small><h3>{title}</h3><p>{body}</p>{line}{detail}{refs}</div>'
                +(f'<div class="pictures">{figures}</div>' if figures else '')+'</article>')

    def market_matrix(self):
        """Keep columns local. Match method and period exactly before juxtaposing markets."""
        pool = defaultdict(list)
        keys = ('platform','provider','metric','definition','unit','kind','prev_start','start','end')
        for rows in self.growth:
            first = rows[0]
            raw = self.by_id[first['id']][1]
            key = tuple(first[k] for k in keys)+(raw.get('cadence','elapsed'),)
            pool[key].append((self.labels(first),rows))
        out = []
        for groups in pool.values():
            if len(groups)<2:
                continue
            names = [s['market'] for s,r in groups]
            check(len(set(names))==len(names),'local markets need distinct labels')
            first = groups[0][1][0]
            sign = 1 if first['kind']=='rank' else -1
            for start in range(0,len(groups),5):
                group = groups[start:start+5]
                dims, lookups, products = [],[],{}
                for label,rows in group:
                    dims.append(f'<th scope="col">{label["market"]}<small>{label["metric"]} · {label["unit"]}</small></th>')
                    ordered = sorted([x for x in rows if x['after'] is not None],key=lambda x:sign*x['after'])
                    ranks = {}
                    for i,x in enumerate(ordered,1):
                        ranks.setdefault(x['after'],i)
                    column = {}
                    for x in rows:
                        p = self.product(x)
                        products[p] = None
                        v = x['after']
                        if v is None:
                            column[p]='<td>缺数</td>'
                        else:
                            rank = ranks[v]
                            depth = 0 if len(ordered)<2 else 1-(rank-1)/(len(ordered)-1)
                            show = pc(v) if first['kind']=='rate' else num(v)
                            column[p]=(f'<td style="background:rgba(0,118,104,{depth*.24:.4f})">{show}'
                                       f'<small>组内 {rank} / {len(ordered)}</small></td>')
                    lookups.append(column)
                rows = []
                for p in products:
                    cells = ''.join(col.get(p,'<td>组外</td>') for col in lookups)
                    rows.append(f'<tr data-hit><th scope="row">{p}</th>{cells}</tr>')
                explanation = '　'.join(f'{d["market"]} · {d["platform"]} · {d["note"]}' for d,r in group)
                dates = ' → '.join(stamp(first[k]) for k in ('prev_start','start','end') if first.get(k))
                out.append(f'<details class="matrix"><summary>地区对照 · {group[0][0]["metric"]} · 第 {start+1}–{start+len(group)} 个地区</summary>'
                           f'<p class="sub" data-hit>{dates}<br>{explanation}<br>各列为当地期末或本期读数。组内名次按当列有效样本计算，色深标前列，组外指该列未采此项。</p>'
                           f'<div class="scroll" tabindex="0" role="region" aria-label="地区对照"><table><thead><tr><th scope="col">产品 / 方案</th>{"".join(dims)}</tr></thead>'
                           f'<tbody>{"".join(rows)}</tbody></table></div></details>')
        return ''.join(out)

    def growth_tables(self):
        parts = []
        for n,rows in enumerate(self.growth,1):
            first = rows[0]
            labels,kind = self.labels(first),first['kind']
            base = max((abs(r['delta']) for r in rows if r['delta'] is not None),default=0) or 1
            columns = {'stock':['期初','期末','净变动'],'flow':['上期','本期','差额'],
                       'rank':['原位次','新位次','升降位次'],'rate':['上期','本期','差值（百分点）']}[kind]
            markup = []
            def best(key):
                vals = [r[key] for r in rows if r[key] is not None]
                if not vals:
                    return ''
                value = (min if key=='after' and kind=='rank' else max)(vals)
                if key != 'after' and value<=0:
                    return ''
                names = [self.product(r) for r in rows if r[key]==value]
                what = {'after':'排名最前' if kind=='rank' else '期末最高' if kind=='stock' else '本期最高',
                        'delta':'升幅最大' if kind=='rank' else '增量最大' if kind!='rate' else '升幅最大',
                        'relative':'增速最快'}[key]
                return f'<span>{what}　<b>{"、".join(names)}</b></span>'
            leaders = ''.join(best(k) for k in ('after','delta','relative')) if len(rows)>1 else ''
            abs_kind = kind in ('stock','flow')
            for x in sorted(rows,key=lambda r:(r['delta'] is None,-(r['delta'] or 0))):
                raw = self.by_id[x['id']][1]
                delta = x['delta']
                def show(k):
                    v = x[k]
                    if kind=='rate':
                        den = raw.get(k+'_den')
                        return ('零分母' if den==0 else pc(v))+f'<small>{num(raw[k])} / {num(den)}</small>'
                    return num(v)
                values = [show(k) for k in ('before','after')]
                if kind=='rank' and delta is not None:
                    read = ('↑ ' if delta>0 else '↓ ' if delta<0 else '持平 ')+num(abs(delta))
                else:
                    read = num(delta,True)
                half = abs(delta or 0)/base*50
                x0 = 50-half if (delta or 0)<0 else 50
                color = '#a33c27' if (delta or 0)<0 else '#007668'
                bar = (f'<svg class="change" aria-hidden="true" viewBox="0 0 100 6" preserveAspectRatio="none">'
                       f'<rect x="{x0:.8f}" width="{half:.8f}" height="6" fill="{color}"/>'
                       '<line x1="50" y1="0" x2="50" y2="6" stroke="#495b63" stroke-width=".65"/></svg>') if delta is not None else ''
                extra = ''
                if abs_kind:
                    rel = ('零基数' if x['state']=='zero_base' else '负基数' if x['before'] is not None and x['before']<0 else pc(x['relative'],True))
                    extra += f'<td>{rel}</td>'
                if first.get('additive'):
                    extra += f'<td>{pc(x.get("positive_share")) if x.get("positive_sum") else "无正增量"}</td>'
                source = self.references([x['id']],f'growth/group{n}/row{len(markup)+1}')
                data = attrs({k:x[k] for k in ('before','after','delta','relative')})
                markup.append(f'<tr data-hit {data}><th scope="row">{self.product(x)}{source}</th><td>{values[0]}</td><td>{values[1]}</td>'
                              f'<td class="delta"><b>{read}</b>{bar}</td>{extra}</tr>')
            dates = ' → '.join(stamp(first[k]) for k in ('prev_start','start','end') if first.get(k))
            head = '<th scope="col">产品 / 方案</th>'+''.join(f'<th scope="col">{k}</th>' for k in columns)
            sortkeys = [('delta',columns[2]),('after',columns[1]),('before',columns[0])]
            note = ''
            if abs_kind:
                head += '<th scope="col">相对增速</th>'
                sortkeys.append(('relative','相对增速'))
            if first.get('additive'):
                head += '<th scope="col">正增占比</th>'
                note = f' · 分母为正增合计 {num(first["positive_sum"])}，可计算 {first["valid_n"]}/{first["total_n"]} 项'
            choices = ''.join(f'<option value="{k}">{name}</option>' for k,name in sortkeys)
            order = f'<label>按 <select class="sort" aria-label="第{n}组排序">{choices}</select> 排序</label>' if len(rows)>1 else ''
            title = f'{labels["market"]}　{labels["metric"]}　<small>{labels["unit"]} · {KINDS[kind]}</small>'
            parts.append(f'<article class="group" data-market="{labels["market"]}" data-kind="{kind}">'
                         f'<header data-hit><h3>{title}</h3>{order}</header>'
                         f'<div class="sub" data-hit>{labels["platform"]} · {labels["note"]}{note}<br>{dates}</div>'
                         +(f'<div class="winners">{leaders}</div>' if leaders else '')
                         +'<div class="scroll" role="region" tabindex="0" aria-label="增长明细"><table>'
                         +f'<thead><tr>{head}</tr></thead><tbody>{"".join(markup)}</tbody></table></div></article>')
        return self.market_matrix()+filters(parts,'地区') if parts else ''

    def library(self):
        groups = []
        material = self.r.get('creative_notes',{})
        check(set(material).issubset(x['id'] for g in self.creatives for x in g['rows']), 'unknown creative in creative_notes')
        for n,g in enumerate(self.creatives,1):
            labels = self.labels(g)
            cards = []
            values = [row['value'] for row in g['rows'] if row['value'] is not None]
            peak = max(values,default=0)
            ranks = {}
            for j,v in enumerate(values,1):
                ranks.setdefault(v,j)
            for j,x in enumerate(g['rows'],1):
                src = self.by_id[x['id']][1]
                note = material.get(x['id'],{})
                media = [note['media']] if 'media' in note else []
                pict = self.image(media[0]) if media else ''
                rating = LABELS[x['label']]
                pct = '' if x['percentile'] is None else ' · 组内百分位 '+num(100*x['percentile'])
                start = '发布' if g['time_basis']=='published' else '初见'
                dates = f'{start} {stamp(src["published_at"])}<br>观察 {stamp(src["observed_at"])}'
                text = f'<p>{self.t(note["text"])}</p>' if 'text' in note else ''
                refs = self.references([x['id']],f'social/group{n}/row{j}',media)
                order,bar = '',''
                v = x['value']
                if v is not None and len(values)>1:
                    order = f' · 读数序位 {ranks[v]} / {len(values)}'
                    width = v/peak*100 if peak else 0
                    tone = {'hot':'tone0','weak':'loss'}.get(x['label'],'tone1')
                    bar = f'<div class="track" aria-hidden="true"><span class="band {tone}" style="left:0;width:{width:.8f}%"></span></div>'
                cards.append(f'<article data-hit data-rating="{x["label"]}" class="creative">{pict}<h4>{self.product(x)}</h4>'
                             f'<strong>{num(v)}</strong> <em class="{x["label"]}">{rating}</em>{order}{pct}{bar}{text}'
                             f'<small>{dates}</small>{refs}</article>')
            dist = dict(paid='付费',organic='自然',unknown='付费属性未知')[g['distribution']]
            pool = dict(panel='固定样本',census='全量',curated='精选',unknown='样本框未知')[g['selection']]
            method = dict(higher='数值降序',lower='数值升序',unknown='方向未定，数值降序')[g['direction']]
            age = '发布后' if g['time_basis']=='published' else '初见后'
            groups.append(f'<article class="group" data-market="{labels["market"]}"><header data-hit><h3>{labels["market"]}　'
                          f'{labels["platform"]} · {labels["format"]} · {dist}</h3></header>'
                          f'<p class="sub" data-hit>{labels["metric"]} · {age} {g["age_hours"]} 整小时 · {labels["note"]} · {pool} · {method}<br>'
                          f'有效 {g["n"]}/{len(cards)} 条 · {g["families"]} 个创意家族 · 强弱标记最低样本 {self.plan.get("creative_min_n",10)}'
                          +(' · 热 ≥ 80 分位，偏弱 ≤ 20 分位' if any(x['percentile'] is not None for x in g['rows']) else '')
                          +'</p><div class="gallery">'+''.join(cards)+'</div></article>')
        return filters(groups,'素材',True) if groups else ''

    def frames(self):
        cells = []
        for f in self.a['coverage']['frames']:
            name = self.t(self.rel['frames'][f['frame_id']]) if self.public else h(f['site']+' · '+f['category'])
            detail = f'选入 {f["shown"]} · 缺 {f["missing"]} · 受限 {f["blocked"]}'
            if f.get('require_top') and not f['native_top_complete']:
                detail += ' · 指定名次尚未齐全'
            if f.get('top_creator_share') is not None:
                detail += f' · 前 {f["target"]} 项中最大供给者占 {pc(f["top_creator_share"])}'
            cells.append(f'<div data-hit><b>{name}</b><strong>{f["distinct"]} / {f["target"]}</strong><small>{detail}</small></div>')
        return '<div class="frames">'+''.join(cells)+'</div>' if cells else ''

    def coverage_grid(self):
        cells = self.search.get('coverage',[])
        if not cells:
            return ''
        content = []
        def needs_work(x):
            return any(x.get(k) for k in ('failed','blocked','gap','partial','untried')) or not x.get('available')
        for x in sorted(cells,key=lambda x:(not needs_work(x),x.get('priority',0))):
            label = ' / '.join(h(x[k]) for k in ('market','language','platform','product') if k in x)
            route = ' · '.join(h(x[k]) for k in ('route','entry','sort','window','cell') if k in x)
            counts = ' · '.join(f'{title} {num(x[k])}' for k,title in
                          [('untried','未试'),('blocked','受限'),('failed','失败'),('partial','未收齐'),('zero','零命中')]
                          if x.get(k))
            def value(k):
                return num(x[k]) if k in x else '—'
            content.append(f'<tr data-hit><th scope="row">{label}<small>{route}</small></th>'
                           f'<td>{value("executed")} / {value("planned")}<small>完成 {value("available")}</small></td>'
                           f'<td>{counts or "—"}</td><td>{value("verified")} / {value("minimum")}'
                           f'<small>缺 {value("gap")}</small></td><td>{value("eligible")}'
                           f'<small>新增 {value("new_eligible")}</small></td></tr>')
        return (f'<p class="sub" data-hit>逐格核查 · {len(cells)} 格，缺件或未完成的格排在前面。'
                '同一查询可同时受限和未收齐。跨格复用的正文只计一次。横线表示该项未列。</p>'
                '<div class="scroll" role="region" tabindex="0" aria-label="逐格核查"><table><thead><tr>'
                '<th scope="col">市场 / 语言 / 平台 / 产品</th><th scope="col">执行 / 计划</th>'
                '<th scope="col">查询状态</th><th scope="col">已核 / 门槛</th><th scope="col">入计正文</th>'
                '</tr></thead><tbody>'+''.join(content)+'</tbody></table></div>')

    def search_panel(self):
        if not self.search or self.public:
            return ''
        s = self.search
        q,f = s.get('queries',{}),s['funnel']
        phases = [('hits','命中条目'),('candidates','候选原件'),('captured','已取件'),('full','实读正文'),
                  ('unique_full','去重正文'),('distinct','窗内正文'),('confirmed_distinct','确认正文')]
        strip = ''.join(f'<li>{name}<strong>{num(f[key])}</strong></li>' for key,name in phases if key in f)
        counts = '　'.join(f'{name} {num(q[k])}' for k,name in [('planned','已排'),('executed','执行'),
                         ('accessible','完成'),('untried','未试'),('blocked','受限'),('failed','失败'),
                         ('partial','未收齐'),('zero','明确零命中')] if k in q)
        checks = '　'.join(f'{name} {num(f[k])}' for k,name in
                           [('pending_duplicates','待核同稿'),('pending_short','待核短文'),('unmapped','未匹配查询格')] if f.get(k))
        issues = s.get('issues',[])
        rows = ''.join(f'<li data-hit>{h(msg)}</li>' for msg in issues)
        native = defaultdict(list)
        reasons = {(r['market'],r['platform']):r['basis'] for r in s.get('platform_exceptions',[]) if r['status']=='accepted'}
        for r in s.get('native_coverage',[]):
            state = '已核原帖' if r['observed'] else '缺原帖'
            if r['excepted'] and not r['observed']:
                why = reasons.get((r['market'],r['platform']))
                state = {'user_excluded':'用户排除','not_offered':'当地不适用'}.get(why,'按依据排除')
            native[r['market']].append(f'{h(r["platform"])} · {state}')
        channels = ''.join(f'<p data-hit><b>{h(market)}</b>　{"　".join(items)}</p>' for market,items in native.items())
        return (f'<details class="matrix collection"><summary data-hit>检索核查 · 待处理 {len(issues)} 项</summary>'
                f'<p data-hit>查询　{counts}</p><ol data-hit class="stages">{strip}</ol>'
                + (f'<p data-hit>{checks}</p>' if checks else '') + channels + self.coverage_grid()
                + (f'<ul>{rows}</ul>' if rows else '') + '</details>')

    def build(self):
        r = self.r
        sections = r['sections']
        check('overview' in sections and set(sections)<=set(SLOTS), 'expected overview and known section names')
        if self.plan['mode']=='full':
            check(set(sections)==set(SLOTS), 'full research requires eight named sections')
        bodies, nav = [], []
        for k,slot in enumerate((slot for slot in SLOTS if slot in sections),1):
            s = sections[slot]
            title = self.t(s['title'])
            nav.append(f'<a href="#s{k}"><i>{k:02}</i> {title}</a>')
            rows = array(s.get('items',[]))
            extras = {'growth':self.growth_tables,'social':self.library,'unit':self.frames}.get(slot,lambda:'')()
            gap = self.t(s['gap']) if s.get('gap') else ''
            check(rows or extras or gap, 'empty section needs a specific gap: '+slot)
            if gap:
                self.gaps.append(title+' · '+gap)
            ordered = sorted(rows,key=lambda row:row['priority'])
            axis_text = self.swimlanes(ordered) if slot=='activity' else ''
            stories = ''.join(self.article(x,slot,j) for j,x in enumerate(ordered,1))
            cards = '<div class="stories '+slot+'">'+stories+'</div>' if stories else ''
            body = (extras+cards if slot=='unit' else cards+extras)
            if gap:
                body = f'<p class="gap" data-hit>{gap}</p>'+body
            bodies.append(f'<section id="s{k}"><h2 data-hit><i>{k:02}</i>{title}</h2>{axis_text}{body}</section>')
        self.short = self.short or bool(self.gaps)
        if self.public:
            check(set(self.rel.get('media',{})).issubset(self.cache), 'approved media not in this report')
        ledger = self.ledger()
        if ledger:
            nav.append('<a href="#ledger">研究索引</a>')
        badge = ('<b>合成演示</b>' if r['demo'] else '')+('<b>样本或复核未齐 · 草稿</b>' if self.short else '')
        mode = '公开版' if self.public else '研究版'
        title = self.t(r['title'])
        focus = self.t(r['focus'])
        tags = ''.join(f'<span>{self.t(k)}</span>' for k in array(r['keywords'],True))
        a = self.a['coverage']['articles']
        confirmed = self.search['funnel'].get('confirmed_distinct',a['distinct']) if self.search else a['distinct']
        coverage = (f'独立正文 {confirmed} / {a["target"]} 篇 · 缺 {max(0,a["target"]-confirmed)} 篇' if a['target']
                    else f'独立正文 {confirmed} 篇')
        if confirmed<a['distinct']:
            coverage += f' · 另有 {a["distinct"]-confirmed} 篇暂未计入确认数'
        if self.search and self.search['status']=='shortfall':
            coverage += '<br>检索或抽查尚未完成'
        if a.get('unique_full'):
            phases = [('period','本期'),('prior','历史'),('post','期后'),('boundary','跨界'),('unknown','日期未知')]
            counts = ' · '.join(f'{label} {a["first_published"][k]}' for k,label in phases if a['first_published'].get(k))
            coverage += '<br>全部去重正文首发（含窗外和待核）　'+counts
        if a.get('verified_target'):
            coverage += f' · 已核原件 {a["verified_distinct"]} / {a["verified_target"]}'
        if 'unit' not in sections and self.a['coverage']['frames']:
            missing = sum(f['missing'] for f in self.a['coverage']['frames'])
            broken = sum(f['require_top'] and not f['native_top_complete'] for f in self.a['coverage']['frames'])
            if missing or broken:
                coverage += f'<br>对象缺 {missing} 项 · 未齐的榜单 {broken} 组'
        if self.a.get('reviews'):
            coverage += f' · 待人工复核 {len(self.a["reviews"])} 项'
        if 'evidence_start' in self.plan or 'evidence_end' in self.plan:
            left = self.plan.get('evidence_start',self.plan['period_start'])
            right = self.plan.get('evidence_end',min([self.plan['period_end'],self.plan['as_of']],key=instant))
            coverage += f'<br>入计窗口 {stamp(left)} → {stamp(right)}（末端不含）'
        if instant(self.plan['period_end'])>instant(self.plan['as_of']):
            coverage += ' · 报告期尚未结束'
        bounds = ' → '.join(stamp(self.plan[k]) for k in ('period_start','period_end'))
        period = f'报告期 {bounds}（末端不含）<br>截稿 {stamp(self.plan["as_of"])}'
        css,js = [(ASSETS/f'report.{ext}').read_text(encoding='utf-8') for ext in ('css','js')]
        meta = '合成演示 · ' if r['demo'] else ''
        return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>{meta}{title} · {mode}</title><style>{css}</style></head>
<body><a href="#s1" class="skip">跳到正文</a><div class="rail"><div class="bar">
<div class="mode">{mode} {badge}</div><div class="lookup"><input type="search" id="search" placeholder="搜索产品、指标、案例" aria-label="搜索全文">
<output id="count" aria-live="polite"></output><button id="prev" aria-label="上一处">↑</button><button id="next" aria-label="下一处">↓</button>
<button id="reset">清除</button></div></div><nav>{''.join(nav)}</nav></div>
<main><header class="hero" data-hit><div><small>{title}</small><h1>{focus}</h1><div class="tags">{tags}</div></div>
<div class="stamp"><b>{coverage}</b><p>{period}</p></div></header>{self.search_panel()}{''.join(bodies)}{ledger}
<footer>{title}　{mode} {badge}　{coverage}</footer></main>
<dialog aria-labelledby="picture-title"><header><b id="picture-title"></b><button id="close">关闭 ×</button></header>
<img id="big" alt=""></dialog><script>{js}</script></body></html>'''


def instant(s):
    stamp(s)
    return datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()


def filters(parts, name, ratings=False):
    select = ('<label>表现 <select class="rating"><option value="">全部</option>'
              +''.join(f'<option value="{k}">{v}</option>' for k,v in LABELS.items())+'</select></label>') if ratings else ''
    return (f'<div class="explorer"><div class="tools"><label>{name} <select class="market"><option value="">全部地区</option></select></label>'
            f'{select}<output aria-live="polite"></output><button class="clear">重置筛选</button></div>'+''.join(parts)+'</div>')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('report',type=Path)
    ap.add_argument('--audit',type=Path,required=True)
    ap.add_argument('--search-audit',type=Path,help='search audit bound to the same exported ledger')
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--public',action='store_true')
    args = ap.parse_args()
    try:
        out = args.out
        check(not out.is_symlink() and (not out.exists() or out.is_dir() and not any(out.iterdir())),
              'choose a fresh or empty output directory')
        report = Report(args.report,args.audit,args.public,args.search_audit)
        page = report.build()
        out.mkdir(parents=True,exist_ok=True)
        if not args.public:
            with (out/'trace.json').open('x',encoding='utf-8') as f:
                json.dump(report.trace,f,ensure_ascii=False,indent=2,allow_nan=False)
        with (out/'index.html').open('x',encoding='utf-8') as f:
            f.write(page)
        print(('DEMO ' if report.r['demo'] else '')+('DRAFT ' if report.short else '')+str(out/'index.html'))
        return 2 if report.short else 0
    except (OSError,KeyError,ValueError,TypeError,AttributeError,IndexError,OverflowError) as e:
        print('Cannot render:',e,file=sys.stderr)
        return 1


if __name__=='__main__':
    sys.exit(main())
