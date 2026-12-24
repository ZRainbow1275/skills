"""Match native web-reading receipts to the frozen ledger and channel review."""
import argparse, collections, hashlib, json, re
from pathlib import Path
import evidence as ev

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def check(ledger, files, channels):
    book=json.loads(Path(ledger).read_text('utf8'))
    ac=ev.audit(book)
    wanted=set(ac['coverage']['articles']['counted_ids'])
    selected={r['url']:r for r in book['articles'] if r['id'] in wanted}
    ev.require(len(selected)==len(wanted),'ambiguous ledger URL')
    checked=set()
    counts=collections.Counter()
    terms=set()
    findings=set()
    issues=list(ac['issues'])+list(ac['reviews'])
    raw=0
    for p in files:
        with Path(p).open(encoding='utf8') as stream:
            for line in stream:
                if not line.strip():
                    continue
                r=json.loads(line)
                raw+=1
                a=selected.get(r.get('url'))
                if not a or ev.body_hash(r.get('body',''))!=a['body_sha256']:
                    continue
                k=a['id']
                if any(a['read'][f]!=r.get(f) for f in ('reader','locator','finding')):
                    continue
                if (r.get('title'),r.get('date'))!=(a['title'],a['published_at']):
                    continue
                if k in checked:
                    continue
                for f in ('publisher','query','body','title','date','locator','finding','reader'):
                    ev.require(isinstance(r.get(f),str) and r[f].strip(),k+' missing '+f)
                finding=ev.body_hash(r['finding'])
                ev.require(finding not in findings and finding!=ev.body_hash(a['title']),k+' recycled note')
                ev.require(not r['body'].rstrip().endswith(('…','...')) and len(r['body'].strip())>=60,k+' short or truncated body')
                ev.require(r.get('type') not in ('post','forum','snippet','index','comment','reply','headline'),k+' outside article class')
                findings.add(finding)
                terms.add(r['query'])
                counts[r['reader']]+=1
                checked.add(k)
    if checked!=wanted:
        issues.append('missing original receipts: '+str(len(wanted-checked)))
    c=json.loads(Path(channels).read_text('utf8'))
    ev.require(c and isinstance(c,list),'channel review is required')
    for row in c:
        ev.strings(row,'name','q','status','result')
        ev.require(type(row['hits'])==int and row['hits']>=0,'invalid search hit count')
        ev.require(row['status'] in ('reviewed','gap','not_applicable','pending'),'invalid channel review')
        if row['status']=='pending':
            issues.append('unreviewed: '+row['name'])
    ev.require(set(book['plan'].get('channel_plan',[])) and
               set(book['plan']['channel_plan'])=={r['name'] for r in c},'planned channels differ')
    return dict(schema='industry.native-audit/1',status='shortfall' if issues else 'complete',
                issues=issues,input_sha256=sha(ledger),receipt_sha256=[sha(f) for f in files],
                review_sha256=sha(channels),channel_review=c,checked_ids=sorted(checked),
                funnel=dict(received=raw,distinct_queries=len(terms),confirmed_distinct=len(checked),
                            remaining=max(0,book['plan']['article_target']-len(checked))),
                per_reader=dict(counts))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('ledger')
    parser.add_argument('--receipts',nargs='+',required=True)
    parser.add_argument('--channels',required=True)
    parser.add_argument('--out',required=True)
    p=parser.parse_args()
    result=check(p.ledger,p.receipts,p.channels)
    with open(p.out,'x',encoding='utf8') as f:
        json.dump(result,f,ensure_ascii=False)
    print(result['status'],result['funnel'])
    if result['issues']:
        raise SystemExit(result['issues'])
if __name__=='__main__':
    main()
