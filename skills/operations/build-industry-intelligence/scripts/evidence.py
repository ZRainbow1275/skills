#!/usr/bin/env python3
"""Audit report ledgers and calculate strictly comparable growth and creative groups.
No network access. Python 3.9+ with an IANA time zone database.
"""
import argparse
import datetime as dt
import hashlib
import json
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

UTC = dt.timezone.utc
DOCUMENT = {"article", "report", "filing", "paper", "notice", "transcript"}
OTHER = {"post", "review", "index", "card", "data", "other"}
TABLES = ("articles", "objects", "metrics", "creatives", "claims")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def string(row, key):
    s = row.get(key)
    require(isinstance(s, str) and s.strip(), f"{row.get('id', 'plan')}.{key} requires text")
    return s.strip()


def strings(row, *keys):
    return tuple(string(row, k) for k in keys)


def array(row, key):
    a = row.get(key)
    require(isinstance(a, list), f"{key} requires an array")
    return a


def positive(n, name):
    require(type(n) is int and n > 0, f"{name} requires a positive integer")
    return n


def number(n, name):
    require(n is None or (type(n) in (int, float) and math.isfinite(n)), f"{name} requires a finite number or null")
    return n


def time(s):
    require(isinstance(s, str) and 'T' in s, f"missing datetime with offset: {s!r}")
    t = dt.datetime.fromisoformat(s.removesuffix('Z') + ('+00:00' if s.endswith('Z') else ''))
    require(t.tzinfo is not None, f"missing UTC offset: {s!r}")
    return t.astimezone(UTC)


def key_of(values):
    data = json.dumps(values, ensure_ascii=False, separators=(',', ':')).encode()
    return hashlib.sha256(data).hexdigest()[:16]


def body_hash(text):
    """Canonical fingerprint of the full main text, without navigation or ads."""
    normalized = " ".join(unicodedata.normalize("NFKC", text).split())
    require(normalized, "empty body")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def canonical(url, demo):
    u = urlsplit(url)
    require(u.scheme in ('http', 'https') and u.hostname and not u.username and not u.password,
            "source must be an HTTP(S) URL without credentials")
    host = u.hostname.lower()
    if not demo:
        require(not host.endswith(('.invalid', '.test', '.example')) and
                not re.search(r"(^|\.)example\.(com|net|org)$", host), "synthetic domain in live input")
    params = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
              if not k.lower().startswith('utm_') and k.lower() not in ('fbclid', 'gclid', 'msclkid')]
    return urlunsplit((u.scheme, u.netloc.lower(), u.path or '/', urlencode(sorted(params)), ''))


class Clusters:
    """Transitive union of article aliases, URL versions, and exact text copies."""
    def __init__(self):
        self.parent, self.keys = {}, {}

    def find(self, i):
        p = self.parent
        p.setdefault(i, i)
        while i != p[i]:
            p[i] = p[p[i]]
            i = p[i]
        return i

    def add(self, i, keys):
        for k in keys:
            a, b = self.find(i), self.find(self.keys.setdefault(k, i))
            self.parent[max(a, b)] = min(a, b)


def phase(t, start, end):
    return "unknown" if t is None else "prior" if t < start else "period" if t < end else "post"


def publication_window(row, stamp):
    s = row['published_at']
    if s is None:
        return None
    if isinstance(s, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", s):
        zone = ZoneInfo(string(row, 'source_timezone'))
        midnight = dt.datetime.combine(dt.date.fromisoformat(s), dt.time(), zone)
        upper = midnight + dt.timedelta(days=1, microseconds=-1)
        return midnight.astimezone(UTC), min(upper.astimezone(UTC), stamp)
    return time(s), time(s)


def available(r, cutoff, collected):
    stamp = time(r['captured_at'])
    require(stamp <= collected, f"{r['id']}: capture after as_of or collected_until")
    if stamp > cutoff:
        string(r, 'archive_locator')
    then = time(r.get('available_at', r['captured_at']))
    require(then <= min(stamp, cutoff), f"{r['id']}: unavailable at as_of")
    return then


def articles(rows, demo, start, end, cutoff, collected, floor, ceiling, target):
    uf, dates, full, provenance, captured = Clusters(), {}, [], {}, {}
    verified = Clusters()
    statuses = Counter()
    for r in rows:
        i, kind, status = strings(r, 'id', 'kind', 'status')
        require(kind in DOCUMENT | OTHER and status in {'lead', 'blocked', 'page_verified', 'full'}, f"{i}: kind/status")
        if 'source_ref' in r:
            require('url' not in r and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}', string(r, 'source_ref')),
                    f"{i}: use one opaque private source_ref without local paths")
            sha = string(r, 'file_sha256')
            require(re.fullmatch(r'[0-9a-f]{64}', sha) and len(set(sha)) > 1, f"{i}: invalid file SHA256")
            url = 'private:' + sha
        else:
            url = canonical(string(r, 'url'), demo)
        stamp = captured[i] = available(r, cutoff, collected)
        statuses[status] += 1
        if status in {'lead', 'blocked'}:
            continue
        work, origin, _ = strings(r, 'work_id', 'upstream_id', 'title')
        publication = publication_window(r, stamp)
        require(publication is None or publication[0] <= stamp, f"{i}: publication after capture")
        read = r.get('read')
        require(isinstance(read, dict), f"{i}: read receipt required")
        strings(read, 'locator', 'finding', 'reader')
        provenance[i] = {origin}
        verified.add(i, [('url', url), ('work', work)])
        if kind not in DOCUMENT:
            continue
        keys = [('url', url), ('work', work)]
        if status == 'full':
            sha = string(r, 'body_sha256')
            require(re.fullmatch(r'[0-9a-f]{64}', sha) and len(set(sha)) > 1, f"{i}: full-text SHA256")
            if 'body' in r:
                require(body_hash(string(r, 'body')) == sha, f"{i}: body hash mismatch")
            keys.append(('sha', sha))
            verified.add(i, [('sha', sha)])
            full.append(i)
        uf.add(i, keys)
        dates[i] = publication
    first, upstream = {}, {}
    for i, publication in dates.items():
        k = uf.find(i)
        require(upstream.setdefault(k, provenance[i]) == provenance[i],
                f"{i}: inconsistent upstream_id in the same document cluster")
        if publication is not None:
            first[k] = tuple(min(x, y) for x, y in zip(publication, first.get(k, publication)))
    groups = defaultdict(list)
    for i in full:
        groups[uf.find(i)].append(i)
    windows, eligible = Counter(), []
    for root, members in groups.items():
        when, upper = first.get(root, (None, None))
        period = phase(when, start, end)
        windows[period if period == phase(upper, start, end) else 'boundary'] += 1
        if when is not None and when >= floor and upper < ceiling:
            eligible.append(min(members))
    count = len(eligible)
    by_id = {row['id']: row for row in rows}
    origins, receipts = Counter(), defaultdict(list)
    for i in sorted(eligible):
        origin = next(iter(provenance[i]))
        origins[origin] += 1
        locator, finding = strings(by_id[i]['read'], 'locator', 'finding')
        receipts[(origin, body_hash(locator), body_hash(finding))].append(i)
    stats = dict(target=target, records=len(rows), by_status=dict(statuses), full=len(full),
                 counted_upstream_counts=dict(origins), max_upstream_share=max(origins.values())/count if count else None,
                 receipt_collisions=[ids for ids in receipts.values() if len(ids)>1],
                 verified_distinct=len({verified.find(i) for i in provenance}),
                 duplicate_full=len(full)-len(groups), unique_full=len(groups), first_published=dict(windows),
                 distinct=count, missing=max(0, target-count), counted_ids=sorted(eligible),
                 duplicate_clusters=[sorted(ids) for ids in groups.values() if len(ids) > 1])
    return stats, provenance, captured


def objects(plan, rows, demo, start, end, cutoff, collected, provenance, captured):
    frames, unique, selections = {}, defaultdict(set), defaultdict(set)
    ranks, stats, batches, details = defaultdict(dict), defaultdict(Counter), {}, defaultdict(dict)
    sites = array(plan, 'sites')
    require(all(isinstance(s, str) and s.strip() and s == s.strip() for s in sites)
            and len({s.casefold() for s in sites}) == len(sites), "sites must be unique")
    for frame in array(plan, 'object_frames'):
        f, site, category = strings(frame, 'frame_id', 'site', 'category')
        require(f not in frames and site in sites, f"{f}: duplicate frame or unknown site")
        m = positive(frame['minimum'], 'minimum')
        frames[f] = dict(frame_id=f, site=site, category=category, target=m)
        native = plan['domain'].strip().casefold() == 'airp' and category.casefold() == 'popular'
        strict = frame.get('require_top', native)
        require(type(strict) is bool and (strict or not native or plan['mode'] != 'full'),
                f"{f}: full AIRP popular requires native top window")
        frames[f]['require_top'] = strict
        if 'head_n' in frame:
            head = positive(frame['head_n'], 'head_n')
            require(head < m, f"{f}: head_n must leave room for a comparison")
            frames[f]['head_n'] = head
        left = time(frame['window_start']) if 'window_start' in frame else start
        right = time(frame['window_end']) if 'window_end' in frame else cutoff
        require(left <= right <= cutoff, f"{f}: invalid sampling window")
        batches[f] = (left, right)
    if plan['domain'].strip().casefold() == 'airp' and plan['mode'] == 'full':
        popular = [v for v in frames.values() if v['category'].casefold() == 'popular']
        require(sites and set(sites) == {v['site'] for v in popular} and
                (demo or all(v['target'] >= 500 for v in popular)),
                "AIRP requires native popular sample >= 500 at EACH listed site")
    for r in rows:
        i, f, status = strings(r, 'id', 'frame_id', 'status')
        require(f in frames and status in {'slot', 'blocked', 'coded'}, f"{i}: unknown frame or object status")
        stamp = captured[i] = available(r, cutoff, collected)
        lo, hi = batches[f]
        require(lo <= stamp <= hi, f"{i}: outside sampling window")
        show = r.get('show', False)
        require(type(show) is bool and (not show or status == 'coded'), f"{i}: only coded objects may be shown")
        stats[f][status] += 1
        if status != 'coded':
            continue
        native, _, url = strings(r, 'native_id', 'note', 'url')
        canonical(url, demo)
        rank = positive(r['rank'], f"{i}.rank")
        require(all(isinstance(t, str) and t.strip() for t in array(r, 'tags')), f"{i}: invalid tags")
        unique[f].add(native)
        if 'creator_id' in r:
            string(r, 'creator_id')
        if native not in details[f] or rank < details[f][native]['rank']:
            details[f][native] = r
        if show:
            selections[f].add(native)
        ranks[f].setdefault(rank, set()).add(native)
        provenance[i] = {string(r, 'upstream_id') if 'upstream_id' in r else frames[f]['site']}
        stats[f][phase(stamp, start, end)] += 1
    output = []
    for f, info in frames.items():
        n, m, h = len(unique[f]), info['target'], stats[f]
        indexed = [ids for rank, ids in ranks[f].items() if rank <= m]
        top = len(indexed) == m and all(len(ids) == 1 for ids in indexed) and len(set.union(*indexed)) == m
        result = dict(**info, coded=h['coded'], slot=h['slot'], blocked=h['blocked'],
                      duplicates=h['coded']-n, distinct=n, shown=len(selections[f]), missing=max(0, m-n),
                      native_top_complete=top, post_records=h['post'])
        if 'head_n' in info and top:
            sample = [r for r in details[f].values() if r['rank'] <= m]
            creators = Counter(r['creator_id'] for r in sample if r.get('creator_id'))
            result['creator_known'] = sum(creators.values())
            def tags(items):
                return dict(n=len(items), counts=dict(Counter(t for r in items for t in set(r['tags']))))
            def split(items):
                return dict(head=tags([r for r in items if r['rank'] <= info['head_n']]),
                            tail=tags([r for r in items if r['rank'] > info['head_n']]))
            result['tags'] = split(sample)
            if result['creator_known'] == m:
                largest, count = creators.most_common(1)[0]
                result['top_creator_share'] = count/m
                result['excluding_top_creator'] = split([r for r in sample if r['creator_id'] != largest])
        output.append(result)
    return output


def trace(row, provenance, captured, when=None):
    ids = array(row, 'sources')
    i = row['id']
    require(ids and all(k in provenance and k in captured for k in ids), f"{i}: sources require checked original rows")
    require(when is None or max(captured[k] for k in ids) >= when, f"{i}: sources predate the measurement")
    return set().union(*(provenance[k] for k in ids))


def periods(a, b, c, cadence, zone):
    if cadence == 'elapsed':
        return b-a == c-b
    x, y, z = [t.astimezone(zone).replace(tzinfo=None) for t in (a, b, c)]
    if cadence == 'local':
        return y-x == z-y
    if cadence == 'month':
        months = [t.year*12+t.month for t in (x, y, z)]
        return all(t.day == 1 and t.time() == dt.time() for t in (x, y, z)) and months[1]-months[0] == months[2]-months[1] == 1
    return False


def growth(rows, cutoff, zone, provenance, captured):
    results, seen = [], set()
    keys = ['market', 'platform', 'provider', 'metric', 'definition', 'unit', 'kind']
    for r in rows:
        i, product = strings(r, 'id', 'product')
        dims = dict(zip(keys, strings(r, *keys)))
        kind = dims['kind']
        require(kind in {'stock', 'flow', 'rate', 'rank'}, f"{i}: invalid kind")
        b, c = time(r['start']), time(r['end'])
        require(b < c <= cutoff, f"{i}: measurement window")
        a, cadence = None, r.get('cadence', 'elapsed')
        if kind in {'flow', 'rate'}:
            a = time(r['prev_start'])
            require(a < b and periods(a, b, c, cadence, zone), f"{i}: unequal periods, check cadence")
        group = key_of([*dims.values(), str(a), str(b), str(c), cadence])
        require((group, product) not in seen, f"{i}: duplicate product in comparable group")
        seen.add((group, product))
        x, y = [number(r[k], i) for k in ('before', 'after')]
        if kind == 'rank':
            for v in (x, y):
                if v is not None:
                    positive(v, f"{i}: rank")
        elif kind == 'rate':
            def share(n, den):
                d = number(den, i)
                require(d is None or d >= 0, f"{i}: negative denominator")
                require(n is None or (d is not None and 0 <= n <= d), f"{i}: rate needs 0 <= numerator <= denominator")
                return n/d if n is not None and d else None
            x, y = share(x, r['before_den']), share(y, r['after_den'])
        origins = trace(r, provenance, captured, c if y is not None else b)
        state, delta, relative = 'missing', None, None
        if x is not None and y is not None:
            if kind == 'rank':
                delta = x-y
            elif kind == 'rate':
                delta = round((y-x)*100, 12)
            else:
                delta = y-x
                relative = delta/x if x > 0 else None
            state = ('zero_base' if x == 0 and kind in ('stock', 'flow') else
                     'decrease' if delta < 0 else 'ok')
            provenance[i] = origins
        additive = r.get('additive', False)
        require(type(additive) is bool and (not additive or kind in ('stock', 'flow')), f"{i}: invalid additive flag")
        results.append(dict(id=i, product=product, **dims, group=group, start=r['start'], end=r['end'],
                            prev_start=r.get('prev_start'), before=x, after=y, delta=delta, relative=relative,
                            state=state, additive=additive))
    for _, block in groupby(sorted(results, key=lambda r:r['group']), key=lambda r:r['group']):
        block = list(block)
        require(len({r['additive'] for r in block}) == 1, "inconsistent additive flags within group")
        if block[0]['additive']:
            values = [r['delta'] for r in block if r['delta'] is not None]
            total = sum(max(0, v) for v in values)
            for r in block:
                v = r['delta']
                r.update(positive_sum=total, valid_n=len(values), total_n=len(block),
                         positive_share=max(0,v)/total if v is not None and total else None)
    return results


def creatives(rows, cutoff, minimum, provenance, captured):
    keys = ['platform', 'market', 'format', 'distribution', 'metric', 'cohort']
    bins, seen = {}, set()
    for r in rows:
        i, native, family, product = strings(r, 'id', 'native_id', 'family_id', 'product')
        dims = dict(zip(keys, strings(r, *keys)))
        require(dims['distribution'] in {'paid', 'organic', 'unknown'}, f"{i}: distribution")
        dims['direction'] = r.get('direction', 'unknown')
        dims['selection'] = r.get('selection', 'unknown')
        require(dims['direction'] in ('higher','lower','unknown') and
                dims['selection'] in ('panel','census','curated','unknown'), f"{i}: direction or selection")
        identity = (dims['platform'].casefold(), native)
        require(identity not in seen, f"{i}: duplicate placement, select one snapshot")
        seen.add(identity)
        t, u = time(r['published_at']), time(r['observed_at'])
        require(t <= u <= cutoff, f"{i}: creative observation time")
        dims['age_hours'] = int((u-t).total_seconds()//3600)
        dims['time_basis'] = r.get('time_basis', 'published')
        require(dims['time_basis'] in ('published', 'first_seen'), f"{i}: time_basis")
        v = number(r['value'], i)
        require(v is None or v >= 0, f"{i}: negative creative metric")
        origins = trace(r, provenance, captured, u)
        if v is not None:
            provenance[i] = origins
        k = key_of(list(dims.values()))
        g = bins.setdefault(k, dict(group=k, **dims, rows=[]))
        g['rows'].append(dict(id=i, product=product, family_id=family, value=v,
                              percentile=None, label='missing' if v is None else 'sample'))
    for g in bins.values():
        items = g['rows']
        sign = 1 if g['direction'] == 'lower' else -1
        items.sort(key=lambda r:(r['value'] is None, sign*(r['value'] or 0), r['id']))
        n = g['n'] = sum(r['value'] is not None for r in items)
        g['families'] = len({r['family_id'] for r in items if r['value'] is not None})
        if (n < minimum or g['age_hours'] == 0 or g['distribution'] == 'unknown' or g['families'] < minimum
                or g['direction'] != 'higher' or g['selection'] not in ('panel','census')
                or g['time_basis'] != 'published'):
            continue
        above = 0
        for v, tied in groupby(items, key=lambda r:r['value']):
            if v is None:
                break
            block = list(tied)
            p = (n-above-len(block)/2)/n
            for row in block:
                row.update(percentile=p, label='hot' if p >= .8 else 'weak' if p <= .2 else 'middle')
            above += len(block)
    return list(bins.values())


def claims(rows, provenance, cutoff):
    out = []
    for r in rows:
        i, kind, _ = strings(r, 'id', 'kind', 'text')
        require(kind in {'fact', 'inference', 'forecast', 'causal'}, f"{i}: claim kind")
        ids = array(r, 'evidence')
        require(ids and all(q in provenance for q in ids), f"{i}: missing, unchecked or unavailable evidence")
        if kind in {'inference', 'forecast'}:
            string(r, 'test')
        if kind == 'forecast':
            strings(r, 'observable', 'reverse')
            require(time(r['recheck_at']) > cutoff, f"{i}: recheck_at must follow as_of")
        if kind == 'causal':
            design = r.get('design')
            require(isinstance(design, dict) and design.get('method') in {'randomized', 'quasi'}, f"{i}: causal design")
            strings(design, 'comparison', 'outcome', 'checks', 'limits')
        origins = set().union(*(provenance[q] for q in ids))
        out.append(dict(id=i, kind=kind, evidence=ids, upstream_ids=sorted(origins), upstream_count=len(origins)))
    return out


def audit(d, demo=False):
    require(d['schema'] == 'industry.evidence/1' and d['demo'] is demo and
            (demo or not d.get('synthetic')), "schema, synthetic flag or --demo mismatch")
    p = d['plan']
    strings(p, 'domain', 'target_basis')
    zone = ZoneInfo(string(p, 'timezone'))
    start, end, cutoff = [time(p[k]) for k in ('period_start', 'period_end', 'as_of')]
    floor = time(p.get('evidence_start', p['period_start']))
    ceiling = time(p['evidence_end']) if 'evidence_end' in p else min(end,cutoff)
    collected = time(p.get('collected_until', p['as_of']))
    require(floor <= start < end and start < ceiling <= cutoff <= collected, "plan window")
    require(p['mode'] in ('full', 'brief', 'bounded'), "plan.mode")
    target = p['article_target']
    if p['mode'] in ('brief','bounded') and type(target) is int and target == 0:
        positive(p.get('verified_target'), 'verified_target')
    else:
        positive(target, 'article_target')
    require(demo or p['mode'] != 'full' or target >= 5000, "full study requires >= 5000 distinct documents")
    minimum = positive(p.get('creative_min_n', 10), 'creative_min_n')
    require(minimum >= 5, "creative_min_n must be >= 5 for this labeling policy")
    ids = [string(r, 'id') for table in TABLES for r in array(d, table)]
    require(len(ids) == len(set(ids)), "duplicate ledger id")
    docs, provenance, captured = articles(d['articles'], demo, start, end, cutoff, collected, floor, ceiling, target)
    frames = objects(p, d['objects'], demo, start, end, cutoff, collected, provenance, captured)
    moves = growth(d['metrics'], cutoff, zone, provenance, captured)
    groups = creatives(d['creatives'], cutoff, minimum, provenance, captured)
    links = claims(d['claims'], provenance, cutoff)
    issues = []
    if docs['missing']:
        issues.append(f"documents missing: {docs['missing']}")
    if 'verified_target' in p:
        docs['verified_target'] = positive(p['verified_target'], 'verified_target')
        if docs['verified_distinct'] < docs['verified_target']:
            issues.append(f"checked sources missing: {docs['verified_target']-docs['verified_distinct']}")
    for f in frames:
        if f['missing']:
            issues.append(f"{f['frame_id']} missing: {f['missing']}")
        elif f['require_top'] and not f['native_top_complete']:
            issues.append(f"{f['frame_id']} native top ranks incomplete")
    if end > cutoff:
        issues.append("report period is still open")
    reviews = []
    if docs['receipt_collisions']:
        reviews.append("Review identical reading receipts from the same upstream before accepting coverage")
    return dict(schema='industry.audit/1', demo=demo, status='shortfall' if issues else 'complete', reviews=reviews,
                coverage=dict(articles=docs, frames=frames), growth=moves, creative_groups=groups,
                claim_links=links, issues=issues)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--demo', action='store_true', help='Only for a ledger explicitly marked demo=true')
    args = parser.parse_args()
    if args.out and args.out.resolve() == args.input.resolve():
        parser.error("audit output must differ from input")
    d = {}
    try:
        raw = args.input.read_bytes()
        d = json.loads(raw.decode('utf-8'))
        result = audit(d, args.demo)
        result['input_sha256'] = hashlib.sha256(raw).hexdigest()
        data = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
        code = 0 if result['status'] == 'complete' else 2
    except (ValueError, OverflowError, TypeError, KeyError, AttributeError, OSError) as exc:
        demo = args.demo or bool(isinstance(d, dict) and (d.get('demo') or d.get('synthetic')))
        data = json.dumps(dict(schema='industry.audit/1', demo=demo, status='invalid', issues=[str(exc)]), ensure_ascii=False)
        code = 1
    if args.out:
        args.out.write_text(data+'\n', encoding='utf-8')
    else:
        print(data)
    return code


if __name__ == '__main__':
    sys.exit(main())
