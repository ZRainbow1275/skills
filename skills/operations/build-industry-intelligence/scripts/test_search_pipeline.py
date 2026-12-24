#!/usr/bin/env python3
"""Offline synthetic checks. --stress 10000 measures queue throughput, never research volume."""
import copy
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import search_pipeline as sp

ROOT=Path(__file__).resolve().parents[1]
STAMP='2025-03-10T12:00:00+00:00'

def fixture(n=1):
    return dict(schema='industry.search/1',scope='limited',demo=True,
       plan=dict(domain='synthetic retail',mode='bounded',timezone='UTC',period_start='2025-03-01T00:00:00+00:00',
                 period_end='2025-03-11T00:00:00+00:00',as_of='2025-03-12T00:00:00+00:00',
                 article_target=n,target_basis='Synthetic bounded frame for offline tests',sites=[],object_frames=[]),
       markets=[dict(market='GB',language='en',products=[dict(product='Demo',tier='local',aliases=['Demo'])])],
       windows=[dict(label='week',start='2025-03-01T00:00:00+00:00',end='2025-03-11T00:00:00+00:00')],
       routes=[dict(id='source',platform='web',source='official',entry='web',sort='date',priority=1,
                    question='Price change?',section='product',intent='discover',language='en',
                    templates=['{alias} old prices'],fallback=['{alias} new prices'],minimum=1)])

def result(job,outcome,**fields):
    return dict(job_id=job['job_id'],lease=job['lease'],observed_at=STAMP,tool='offline-test',outcome=outcome,**fields)

def page(job,items=(),**fields):
    return result(job,'results' if items else 'zero',hits=[dict(url='https://news.example/'+str(i)) for i in items],
                  stop_reason='fixture end',**fields)

def captured(job,text=None,complete=True):
    i=job['article_id']
    data=text or ' '.join(hashlib.sha256((i+str(k)).encode()).hexdigest() for k in range(4))
    return result(job,'text',title='Synthetic '+i,body=data,locator='fixture file',complete=complete,
                  format='main' if complete else 'fragment')

def reading(db,job,**changes):
    i=job['article_id']
    _,cap,lines=sp.body(db,i)
    dense=' '.join(' '.join(lines).split())
    parts=[dense[j*len(dense)//3:j*len(dense)//3+7] for j in range(3)]
    rec=result(job,'full',kind='report',work_id=i,upstream_id='origin-'+i,reader=job['worker'],
               locator='synthetic p.1',finding='fixture fact '+i,published_at='2025-03-05',source_timezone='UTC',
               market='GB',language='en',relevant=True,relevance='fixture price decision',market_basis='GB catalogue',
               all_parts_read=True,spans=[[1,len(lines)]],checks=parts,raw_sha256=cap['raw_sha256'])
    rec.update(changes)
    return rec

def sample_pass(q):
    return dict(check_id=q['check_id'],reviewer='offline test only',decision='pass',note='Synthetic fixture expected')

class Pipeline(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.path=Path(self.t.name)/'db'
        self.db=sp.connect(self.path,True)
        self.addCleanup(self.db.close)
    def init(self,c=None):
        return sp.initialize(self.db,c or fixture())
    def lease(self,k,**kw):
        return sp.lease(self.db,k,'tester',**kw)[0]
    def audit(self):
        return sp.report(self.db)[0]
    def send(self,*rows):
        return sp.ingest(self.db,rows)
    def prepare(self,items=(1,),texts=None):
        self.send(page(self.lease('search'),items))
        fetch=sp.lease(self.db,'fetch','tester',len(items))
        self.send(*(captured(j,texts[i] if texts else None) for i,j in enumerate(fetch)))
        return sp.lease(self.db,'read','tester',len(items))
    def test_legacy_runtime_and_backports(self):
        self.assertTrue(sp.wal_safe((3,51,3)) and sp.wal_safe((3,50,7)))
        self.assertFalse(sp.wal_safe((3,51,2)))
        path=Path(self.t.name)/'old.db'
        with patch.object(sp.sqlite3,'sqlite_version_info',(3,45,0)):
            db=sp.connect(path,True)
            self.assertEqual(db.execute('PRAGMA journal_mode').fetchone()[0],'delete')
            self.assertEqual(db.execute('PRAGMA synchronous').fetchone()[0],3)
            db.close()
    def test_social_drafts_and_fresh_snapshots(self):
        c=fixture()
        self.init(c)
        extra=sp.social_routes(c,'en',sp.CORE,'web')
        self.assertEqual({q['platform'] for q in extra['routes']},set(sp.CORE))
        r=dict(c['routes'][0],id='check',intent='recheck',templates=['{alias} revision'])
        sp.expand(self.db,10,dict(routes=[r],reason='check correction'))
        for i in range(2):
            self.send(page(self.lease('search'),['1']))
        self.assertEqual(self.audit()['funnel']['candidates'],2)
        jobs=sp.lease(self.db,'fetch','tester',2)
        self.send(*(captured(j) for j in jobs))
        jobs=sp.lease(self.db,'read','tester',2)
        self.send(*(reading(self.db,j,upstream_id='same',work_id='one') for j in jobs))
        self.assertEqual(self.audit()['funnel']['distinct'],1)
    def test_frozen_scope_and_real_targets(self):
        c=fixture(999)
        c.update(scope='open',demo=False)
        c['plan']['mode']='brief'
        with self.assertRaisesRegex(ValueError,'1000'):
            self.init(c)
        c['plan'].update(mode='full',article_target=4999)
        with self.assertRaisesRegex(ValueError,'5000'):
            self.init(c)
        c['plan']['article_target']=5000
        self.init(c)
        self.assertFalse(self.init(c)['initialized'])
        c['plan']['article_target']=6000
        with self.assertRaisesRegex(ValueError,'frozen'):
            self.init(c)
        self.assertEqual(len([s for s in self.audit()['issues'] if 'native material' in s]),6)
    def test_grid_and_addendum(self):
        c=sp.load(ROOT/'assets/search.example.json')
        self.assertEqual(self.init(c)['active'],16)
        self.assertEqual(self.audit()['queries']['untried'],16)
        route=dict(c['routes'][0],id='new',templates=['{alias} follow up'],fallback=[])
        extra=dict(routes=[route],reason='new competitor')
        self.assertEqual(len(sp.expand(self.db,10,extra)['activated']),4)
        self.assertEqual(sp.expand(self.db,10,extra)['activated'],[])
    def test_idempotent_pagination_and_aliases(self):
        self.init()
        r=page(self.lease('search'),['1','1?utm_medium=a','1#top'],next_cursor='page-2')
        self.send(r)
        self.assertEqual(self.send(r),dict(replayed=1))
        with self.assertRaisesRegex(ValueError,'conflicting'):
            self.send(dict(r,hits=[]))
        job=self.lease('search')
        self.assertEqual(job['cursor_ref'],'page-2')
        with self.assertRaisesRegex(ValueError,'cursor loop'):
            self.send(page(job,[2],next_cursor='page-2'))
        self.send(page(job))
        z=self.audit()
        self.assertEqual((z['funnel']['hits'],z['funnel']['candidates'],z['queries']['zero']),(3,1,0))
        self.assertEqual(sp.lease(self.db,'fetch','wrong host',hosts=['other.example']),[])
        self.assertTrue(sp.lease(self.db,'fetch','ok',hosts=['news.example']))
    def test_failed_batch_is_atomic(self):
        self.init()
        j=self.lease('search')
        bad=page(j,[1])
        bad['hits'].append(dict(url='https://news.example/?api_key=x'))
        with self.assertRaisesRegex(ValueError,'redact'):
            self.send(bad)
        self.assertEqual(self.audit()['funnel']['hits'],0)
        self.send(page(j,[1]))
        self.assertEqual(self.audit()['funnel']['hits'],1)
    def test_concurrent_expiry_and_retry(self):
        self.init()
        other=sp.connect(self.path)
        self.addCleanup(other.close)
        t=time.time()
        with patch.object(sp.time,'time',return_value=t):
            a=self.lease('search',ttl=1)
            self.assertFalse(sp.lease(other,'search','b'))
        with patch.object(sp.time,'time',return_value=t+2):
            b=sp.lease(other,'search','b')[0]
            with self.assertRaisesRegex(ValueError,'stale'):
                self.send(page(a,[1]))
            self.send(result(b,'retry',reason='rate_limit',retry_after=150,detail='wait 150 s'))
        with patch.object(sp.time,'time',return_value=t+151):
            self.assertFalse(sp.lease(other,'search','b'))
        with patch.object(sp.time,'time',return_value=t+153):
            j=self.lease('search')
            self.send(result(j,'blocked',reason='login',detail='requires authorization'))
        r=self.audit()
        self.assertEqual((r['queries']['blocked'],r['queries']['zero'],r['status']),(1,0,'shortfall'))
        self.assertEqual(len(sp.expand(self.db,1)['activated']),1)
    def test_interruption_before_commit(self):
        self.init()
        job=self.lease('search')
        path=Path(self.t.name)/'pending.jsonl'
        path.write_text(sp.js(page(job,[9])))
        code="""import os,sys,search_pipeline as p
db=p.connect(sys.argv[1])
db.execute("BEGIN IMMEDIATE")
p.apply(db,p.config(db),p.load(sys.argv[2]))
os._exit(37)
"""
        cp=subprocess.run([sys.executable,'-B','-c',code,str(self.path),str(path)],cwd=ROOT/'scripts',check=False)
        self.assertEqual(cp.returncode,37)
        self.assertEqual(self.audit()['funnel']['candidates'],0)
        self.send(sp.load(path))
        self.assertEqual(self.audit()['funnel']['candidates'],1)
    def test_no_snippet_or_social_inflation(self):
        self.init()
        self.send(page(self.lease('search'),[1]))
        self.send(captured(self.lease('fetch'),complete=False))
        j=self.lease('read')
        with self.assertRaisesRegex(ValueError,'complete capture'):
            self.send(reading(self.db,j))
        self.send(reading(self.db,j,kind='post',outcome='page_verified',all_parts_read=False,checks=[]))
        z=self.audit()['funnel']
        self.assertEqual((z['full_text'],z['verified_distinct'],z['distinct']),(0,1,0))
    def test_forged_anchor_relevance_identity_and_date(self):
        self.init()
        j=self.prepare()[0]
        for mod in [dict(raw_sha256='0'*64),dict(reader='wrong'),dict(all_parts_read=False),dict(spans=[[2,2]]),
                    dict(checks=['fake']*3),dict(relevant=False),dict(kind='post'),dict(published_at='2025-03-13')]:
            with self.assertRaises(ValueError):
                self.send(reading(self.db,j,**mod))
        self.send(reading(self.db,j,published_at='2025-02-26'))
        z=self.audit()['funnel']
        self.assertEqual((z['full'],z['unique_full'],z['distinct']),(1,1,0))
    def test_same_hash_work_and_cross_language(self):
        c=fixture(4)
        c['markets'].append(dict(c['markets'][0],language='fr'))
        c['routes'].append(dict(c['routes'][0],language='fr',id='fr'))
        self.init(c)
        a,b,d,e=self.prepare((1,2,3,4),['one two three four five six seven eight nine ten']*2+[None,None])
        self.send(page(self.lease('search')))
        self.send(reading(self.db,a,upstream_id='same'),reading(self.db,b,upstream_id='same'),
                  reading(self.db,d,upstream_id='same',language='fr'),reading(self.db,e,upstream_id='same',work_id=a['article_id']))
        r=self.audit()
        self.assertEqual((r['funnel']['distinct'],r['funnel']['verified_distinct']),(2,2))
        self.assertTrue(any(q['reason']=='cross_language' for q in r['checks']))
        self.assertLess(r['funnel']['confirmed_distinct'],2)
    def test_near_duplicate_and_withdrawal(self):
        self.init(fixture(2))
        text=''.join(hashlib.sha256(str(s).encode()).hexdigest() for s in range(7))
        a,b=self.prepare((1,2),[text,'new prefixed title '+text])
        self.send(*(reading(self.db,j) for j in (a,b)))
        r=self.audit()
        self.assertTrue(any(q['reason']=='near_text' for q in r['checks']))
        self.assertEqual((r['status'],r['funnel']['confirmed_distinct']),('shortfall',0))
        sp.reopen(self.db,b['job_id'],'translated duplicate')
        self.send(reading(self.db,self.lease('read'),work_id=a['article_id'],upstream_id='origin-'+a['article_id']))
        self.assertEqual(self.audit()['funnel']['distinct'],1)
    def test_dual_hash_claims_and_review(self):
        self.init()
        j=self.prepare()[0]
        self.send(reading(self.db,j))
        self.assertEqual(self.audit()['status'],'shortfall')
        qa=[sample_pass(x) for x in self.audit()['checks']]
        sp.adjudicate(self.db,qa)
        self.assertEqual(sp.adjudicate(self.db,qa)['reviewed'],0)
        claim=dict(id='c',kind='fact',text='synthetic',evidence=[j['article_id']])
        audit,blob=sp.report(self.db,dict(claims=[claim]))
        self.assertEqual(audit['status'],'complete')
        self.assertEqual(audit.pop('input_sha256'),sp.digest(blob))
        self.assertEqual(json.loads(blob)['search_audit_sha256'],sp.digest(sp.js(audit)))
        with self.assertRaises(ValueError):
            sp.report(self.db,dict(claims=[dict(claim,evidence=['missing'])]))
        with self.assertRaises(ValueError):
            sp.report(self.db,dict(articles=[]))

    def test_conditional_templates_and_route_minimum(self):
        c=fixture()
        c['markets'][0]['products'][0]['aliases']=['Demo','Alias']
        c['routes'][0]['templates']=['generic price']
        with self.assertRaisesRegex(ValueError,'alias'):
            self.init(c)
        c=fixture()
        c['routes'].append(dict(c['routes'][0],id='higher',minimum=4))
        self.init(c)
        a,b=sp.lease(self.db,'search','tester',2)
        self.send(page(a,[1]),page(b,[1]))
        self.send(captured(self.lease('fetch')))
        j=self.lease('read')
        with self.assertRaisesRegex(ValueError,'product not represented'):
            self.send(reading(self.db,j,product='unregistered'))
        self.send(reading(self.db,j))
        r=self.audit()
        sp.adjudicate(self.db,[sample_pass(x) for x in r['checks']])
        r=self.audit()
        self.assertEqual([cell['gap'] for cell in r['coverage']],[0,3])
        self.assertEqual(r['status'],'shortfall')
    def test_empty_middle_page_and_failed_end(self):
        self.init()
        self.send(page(self.lease('search'),[1],next_cursor='second'))
        self.send(page(self.lease('search'),next_cursor='third'))
        last=self.lease('search')
        self.send(result(last,'failed',reason='unparsed',detail='lost continuation'))
        self.send(captured(self.lease('fetch')))
        self.send(reading(self.db,self.lease('read')))
        sp.adjudicate(self.db,[sample_pass(x) for x in self.audit()['checks']])
        r=self.audit()
        self.assertEqual((r['queries']['failed'],r['queries']['partial'],r['funnel']['distinct']),(1,1,1))
        self.assertEqual(r['status'],'shortfall')
        sp.reopen(self.db,last['job_id'],'adapter repaired')
        self.send(page(self.lease('search')))
        r=self.audit()
        self.assertEqual((r['status'],r['queries']['failed'],r['queries']['zero']),('complete',0,0))
    def test_incomplete_empty_query_is_not_zero(self):
        c=fixture()
        c['markets'][0]['products'][0]['aliases']=['Demo','Alias']
        self.init(c)
        a,b=sp.lease(self.db,'search','tester',2)
        self.send(page(a),page(b,next_cursor='next'))
        self.assertEqual(self.audit()['queries']['zero'],1)
        last=self.lease('search')
        self.send(result(last,'blocked',reason='permission',detail='quota'))
        q=self.audit()['queries']
        self.assertEqual((q['zero'],q['accessible'],q['partial'],q['blocked']),(1,1,1,1))
    def test_unaccepted_fragment_reacquisition(self):
        self.init()
        self.send(page(self.lease('search'),[1]))
        f=self.lease('fetch')
        self.send(captured(f,text='unavailable tail',complete=False))
        self.send(result(self.lease('read'),'reject',reason='unavailable_text',detail='incomplete'))
        sp.reopen(self.db,f['job_id'],'authorized complete version')
        self.assertEqual(self.db.execute('SELECT count(*) FROM prior_captures').fetchone()[0],1)
        self.assertFalse(sp.lease(self.db,'read','tester'))
        new=self.lease('fetch')
        self.assertEqual(new['article_id'],f['article_id'])
        self.send(captured(new))
        self.send(reading(self.db,self.lease('read')))
        self.assertEqual(self.audit()['funnel']['distinct'],1)
        with self.assertRaisesRegex(ValueError,'accepted'):
            sp.reopen(self.db,new['job_id'],'must use another snapshot')
    def test_net_yield_counts_first_discovery_only(self):
        c=fixture(10)
        c['routes'].append(dict(c['routes'][0],id='echo',templates=['{alias} echo']))
        self.init(c)
        a,b=sp.lease(self.db,'search','tester',2)
        self.send(page(a,[1,2,3,4]),page(b,[1,2,3,4,5]))
        self.send(*(captured(j) for j in sp.lease(self.db,'fetch','tester',10)))
        self.send(*(reading(self.db,j) for j in sp.lease(self.db,'read','tester',10)))
        r=self.audit()
        first,echo=r['coverage']
        self.assertEqual((first['new_eligible'],echo['new_eligible'],echo['reuse']),(4,1,4))
        self.assertEqual((first['net_yield'],echo['net_yield']),(1,1))
        self.assertEqual(r['next'][0]['cell'],first['cell'])
    def test_native_identity_and_platform_path(self):
        v=dict(native_id='101',publisher='author')
        for p,link in {'twitter':'x.com/test/status/101','youtube':'youtube.com/watch?v=101',
                       'tiktok':'tiktok.com/@test/video/101','facebook':'facebook.com/test/posts/101',
                       'threads':'threads.net/@test/post/101','instagram':'instagram.com/reel/101'}.items():
            row=dict(kind='post',status='page_verified',url='https://'+link)
            slug='x' if p=='twitter' else p
            self.assertTrue(sp.native_post(slug,row,v))
            self.assertFalse(sp.native_post(slug,row,dict(native_id='101')))
            self.assertFalse(sp.native_post(slug,dict(row,kind='index'),v))
        for p,u in [('x','ads.x.com/ads-repository/ads/101'),('facebook','facebook.com/ads/library/'),
                    ('youtube','support.youtube.com/watch?v=101'),('threads','threads.net/search')]:
            self.assertFalse(sp.native_post(p,dict(kind='post',status='page_verified',url='https://'+u),v))
    def test_title_only_and_numbered_variations(self):
        self.init(fixture(3))
        self.send(page(self.lease('search'),[1,2,3]))
        fetch=sp.lease(self.db,'fetch','tester',3)
        self.send(*(dict(captured(j,text=f'第{n}号 料金改定。新規料金は{n}円から翌月適用です。'),
                        title=f'第{n}号料金改定新規料金は{n}円から翌月適用です' if not n else f'第{n}号 料金改定')
                    for n,j in enumerate(fetch)))
        t,a,b=sp.lease(self.db,'read','tester',3)
        with self.assertRaisesRegex(ValueError,'title-only'):
            self.send(reading(self.db,t))
        self.send(result(t,'reject',reason='snippet',detail='only the title'))
        self.send(reading(self.db,a,finding='Price revision number 1'),reading(self.db,b,finding='Price revision number 2'))
        r=self.audit()
        self.assertEqual(r['funnel']['confirmed_distinct'],0)
        self.assertEqual(len([x for x in r['checks'] if x.get('risk')=='short_text']),2)
        sp.adjudicate(self.db,[sample_pass(x) for x in r['checks'] if x['reason']=='sample'])
        r=self.audit()
        self.assertEqual(r['funnel']['confirmed_distinct'],0)
        cluster=next(x for x in r['checks'] if x['reason']!='sample')
        ans=dict(sample_pass(cluster),decision='independent')
        with self.assertRaisesRegex(ValueError,'differences'):
            sp.adjudicate(self.db,[ans])
        ans['differences']={k:'serial '+str(i) for i,k in enumerate(cluster['article_ids'])}
        with self.assertRaisesRegex(ValueError,'numbered'):
            sp.adjudicate(self.db,[ans])
    def test_short_original_remains_eligible_after_review(self):
        self.init()
        j=self.prepare(texts=['A notice to registered subscribers. Existing contracts keep the original price.'])[0]
        self.send(reading(self.db,j,kind='notice'))
        r=self.audit()
        self.assertEqual((r['funnel']['pending_short'],r['funnel']['confirmed_distinct']),(1,0))
        sp.adjudicate(self.db,[sample_pass(x) for x in r['checks']])
        r=self.audit()
        self.assertEqual((r['status'],r['funnel']['confirmed_distinct']),('complete',1))
    def test_discovery_window_mismatch(self):
        c=fixture()
        c['windows'][0]['end']='2025-03-03T00:00:00+00:00'
        c['routes'][0]['minimum']=0
        self.init(c)
        self.send(reading(self.db,self.prepare()[0]))
        sp.adjudicate(self.db,[sample_pass(x) for x in self.audit()['checks']])
        r=self.audit()
        self.assertEqual((r['funnel']['distinct'],r['funnel']['confirmed_distinct'],r['funnel']['unmapped']),(1,0,1))
        self.assertEqual(r['status'],'shortfall')

    def full_config(self):
        c=fixture(5000)
        c.update(scope='open')
        c['plan']['mode']='full'
        return c
    def exception_row(self,**extra):
        row=dict(market='GB',platform='x',basis='user_excluded',reason='explicit exclusion from test task',
                 scope_locator='task details line 3',reviewer='reviewer',reviewed_at='2025-03-11T09:30:00+00:00',
                 user_quote='Exclude X from the GB study.')
        return dict(row,**extra)
    def test_user_exclusions_only_before_lease(self):
        c=self.full_config()
        self.init(c)
        e=self.exception_row()
        task='Scope for the test. Exclude X from the GB study. Exclude Instagram from the GB study.'
        with self.assertRaisesRegex(ValueError,'task-source'):
            sp.register_exception(self.db,[e])
        with self.assertRaisesRegex(ValueError,'explicitly name'):
            sp.register_exception(self.db,[dict(e,platform='tiktok')],task)
        with self.assertRaisesRegex(ValueError,'exact original'):
            sp.register_exception(self.db,[dict(e,user_quote='Exclude X in GB')],task)
        for bad in [dict(basis='unpopular'),dict(market='ZZ'),dict(platform='forum'),dict(user_quote='')]:
            with self.assertRaises(ValueError):
                sp.register_exception(self.db,[dict(e,**bad)],task)
        self.assertEqual(sp.register_exception(self.db,[e],task)['registered'],1)
        self.assertEqual(sp.register_exception(self.db,[e],task)['registered'],0)
        r=self.audit()
        self.assertEqual(r['funnel']['remaining'],5000)
        self.assertEqual(sum(x['observed'] for x in r['native_coverage']),0)
        self.assertEqual(sum(x['excepted'] for x in r['native_coverage']),1)
        self.assertEqual(len([s for s in r['issues'] if 'native material' in s]),5)
        with self.assertRaisesRegex(ValueError,'excluded by the user'):
            sp.expand(self.db,1,dict(reason='conflict',routes=[dict(c['routes'][0],platform='x')]))
        self.lease('search')
        with self.assertRaisesRegex(ValueError,'before the first lease'):
            sp.register_exception(self.db,[dict(e,platform='instagram',user_quote='Exclude Instagram from the GB study.')],task)
    def test_existing_channel_cannot_be_exempted(self):
        c=self.full_config()
        c['routes'][0]['platform']='x'
        self.init(c)
        with self.assertRaisesRegex(ValueError,'planned platform'):
            sp.register_exception(self.db,[self.exception_row()],'Exclude X from the GB study.')
    def test_task_direction_and_uncertain_boundaries(self):
        self.init(self.full_config())
        original=self.exception_row()
        for statement in ('GB must include X.', 'Do not exclude X from the GB study.',
                          'If time runs short, exclude X from the GB study.', 'Exclude X from the GB study?',
                          'GB不要排除 X。','GB必须查 X。','GB不得排除 X。'):
            with self.assertRaises(ValueError):
                sp.register_exception(self.db,[dict(original,user_quote=statement)],statement)
        for text in ('Never '+original['user_quote'], 'Example: '+original['user_quote'],
                     original['user_quote']+' Correction: X is required in GB.'):
            with self.assertRaisesRegex(ValueError,'intact directive'):
                sp.register_exception(self.db,[original],text)
        self.assertEqual(len(self.audit()['platform_exceptions']),0)
        self.assertEqual(self.audit()['funnel']['remaining'],5000)
    def official_case(self,first='GB service ended on 2025-02-14.',last='Service resumed on 2025-03-11.',
                      effective='2025-02-14',until='2025-03-11',extra='',capture_time=STAMP):
        c=self.full_config()
        c['routes'].append(dict(c['routes'][0],id='channel',platform='youtube',source='social'))
        self.init(c)
        a,b=sp.lease(self.db,'search','tester',2)
        self.send(result(a,'results',hits=[dict(url='https://help.x.com/en/fixture-only')],stop_reason='end'),
                  result(b,'results',hits=[dict(url='https://www.youtube.com/watch?v=fixture')],stop_reason='end'))
        x,y=sp.lease(self.db,'fetch','tester',2)
        self.send(dict(captured(x,first+' '+extra+' '+last),observed_at=capture_time),captured(y))
        official,post=sp.lease(self.db,'read','tester',2)
        self.send(reading(self.db,official,kind='notice',outcome='page_verified',publisher='test service issuer',
                          observed_at=capture_time,checks=[]),
                  reading(self.db,post,kind='post',outcome='page_verified',publisher='local demo creator',native_id='fixture'))
        e=self.exception_row(basis='not_offered',service_state='withdrawn',period_start=c['plan']['period_start'],
            period_end=c['plan']['period_end'],scope_locator='synthetic p.1',reason='fixture service territory',
            official_id=official['article_id'],alternative_id=post['article_id'],service_anchor=first,end_anchor=last,
            effective_from=effective,effective_until=until)
        del e['user_quote']
        return e,official,post
    def test_official_scope_must_match_actual_effective_date(self):
        e,_,_=self.official_case()
        for bad in [dict(effective_from='2025-02-12'),dict(effective_until='2025-03-18'),
                    dict(service_anchor='GB service ended on 2025-02-12.'),dict(end_anchor='Nobody knows.'),
                    dict(service_state='never_offered'),dict(reason='Login permission unavailable')]:
            with self.assertRaises(ValueError):
                sp.register_exception(self.db,[dict(e,**bad)])
        self.assertEqual(sp.register_exception(self.db,[e])['registered'],1)
    def test_late_withdrawal_and_mismatched_dates(self):
        e,_,_=self.official_case(first='GB service ended on 2025-03-06.',effective='2025-03-06')
        with self.assertRaisesRegex(ValueError,'entire period'):
            sp.register_exception(self.db,[e])
        with self.assertRaisesRegex(ValueError,'single explicit date'):
            sp.register_exception(self.db,[dict(e,effective_from='2025-02-15')])
    def test_partial_or_login_only(self):
        e,_,_=self.official_case(first='The GB login service ended on 2025-02-14.')
        with self.assertRaisesRegex(ValueError,'access problems'):
            sp.register_exception(self.db,[e])
    def test_early_resumption(self):
        e,_,_=self.official_case(last='Service resumed on 2025-03-06.',until='2025-03-06')
        with self.assertRaisesRegex(ValueError,'before the report closed'):
            sp.register_exception(self.db,[e])
    def test_open_end_requires_fresh_check(self):
        e,_,_=self.official_case(last='No resumption is planned.',until=None)
        with self.assertRaisesRegex(ValueError,'report close'):
            sp.register_exception(self.db,[e])
    def test_contradictory_resumption(self):
        e,_,_=self.official_case(last='No resumption is planned.',until=None,
            extra='Service resumed on 2025-03-06.',capture_time='2025-03-11T03:30:00+00:00')
        with self.assertRaisesRegex(ValueError,'reconcile'):
            sp.register_exception(self.db,[e])
    def test_withdraw_or_supersede_official_proof(self):
        e,_,_=self.official_case(last='No resumption is planned.',until=None,
                                 capture_time='2025-03-11T03:30:00+00:00')
        sp.register_exception(self.db,[e])
        self.assertTrue(sp.withdraw_exception(self.db,'GB','x','reviewer','contradiction')['withdrawn'])
        self.assertFalse(self.audit()['platform_exceptions'])
        self.assertEqual(sum(n['excepted'] for n in self.audit()['native_coverage']),0)
        sp.register_exception(self.db,[e])
        sp.expand(self.db,1,sp.social_routes(sp.config(self.db),'en',['x'],'web'))
        audit=self.audit()
        self.assertEqual(audit['platform_exceptions'][0]['status'],'superseded')
        self.assertIn('missing native material: GB/x',audit['issues'])
        self.send(result(self.lease('search'),'results',hits=[dict(url='https://x.com/test/status/101')],stop_reason='end'))
        self.send(captured(self.lease('fetch')))
        self.send(reading(self.db,self.lease('read'),kind='post',outcome='page_verified',publisher='poster',native_id='101'))
        audit=self.audit()
        self.assertNotIn('missing native material: GB/x',audit['issues'])
        self.assertFalse(any('invalid platform exception' in s for s in audit['issues']))
        self.assertEqual(sum(n['excepted'] for n in audit['native_coverage']),0)
        self.assertEqual(sum(n['observed'] for n in audit['native_coverage']),2)
        self.assertEqual(audit['funnel']['remaining'],5000)
    def test_official_exception_review_and_withdrawal(self):
        e,official,post=self.official_case()
        for bad in [dict(period_start=STAMP),dict(official_id='no'),dict(alternative_id=official['article_id']),
                    dict(reviewer='tester'),dict(service_state='low_usage'),dict(scope_locator='not the original')]:
            with self.assertRaises(ValueError):
                sp.register_exception(self.db,[dict(e,**bad)])
        self.assertEqual(sp.register_exception(self.db,[e])['registered'],1)
        r=self.audit()
        self.assertEqual(r['platform_exceptions'][0]['status'],'accepted')
        self.assertEqual(r['funnel']['confirmed_distinct'],0)
        self.assertEqual(sum(x['observed'] for x in r['native_coverage']),1)
        self.assertEqual(sum(x['excepted'] for x in r['native_coverage']),1)
        sp.reopen(self.db,post['job_id'],'new information')
        r=self.audit()
        self.assertEqual(r['platform_exceptions'][0]['status'],'invalid')
        self.assertEqual(sum(x['excepted'] for x in r['native_coverage']),0)
        self.assertEqual(sum(x['observed'] for x in r['native_coverage']),0)

def stress(n):
    import resource
    started=time.monotonic()
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'synthetic.db'
        db=sp.connect(path,True)
        sp.initialize(db,fixture(n))
        for offset in range(0,n,500):
            p=sp.lease(db,'search','synthetic')[0]
            args={'next_cursor':str(offset+500)} if offset+500<n else {}
            event=page(p,range(offset,min(offset+500,n)),**args)
            sp.ingest(db,[event])
            assert sp.ingest(db,[event])==dict(replayed=1)
        db.close()
        for stage in ('fetch','read'):
            db=sp.connect(path)
            while True:
                batch=sp.lease(db,stage,'synthetic',200)
                if not batch:
                    break
                out=[captured(j) if stage=='fetch' else reading(db,j) for j in batch]
                sp.ingest(db,out)
                assert sp.ingest(db,out)==dict(replayed=len(batch))
            db.close()
        db=sp.connect(path)
        audit,_=sp.report(db)
        assert audit['demo'] and audit['funnel']['distinct']==n
        assert audit['status']=='shortfall'
        # Random fixture IDs occasionally have identical digit-masked patterns.
        # Verify each flagged group contains different generated bodies before simulating a review.
        answers=[]; reviewed=0
        for x in audit['checks']:
            answer=sample_pass(x)
            if x['reason']!='sample':
                differences={}
                for a in x['article_ids']:
                    _,cap,_=sp.body(db,a)
                    token=cap['raw_sha256'].translate(str.maketrans('0123456789','ghijklmnop'))
                    differences[a]='fixture body signature '+token
                assert len(set(differences.values()))==len(x['article_ids'])
                answer.update(decision='independent',differences=differences)
                reviewed+=1
            answers.append(answer)
        sp.adjudicate(db,answers)
        final,blob=sp.report(db)
        assert final['status']=='complete'
        assert sp.ev.audit(json.loads(blob),True)['coverage']['articles']['distinct']==n
        db.close()
        print(sp.js(dict(demo=True,synthetic=True,rows=n,seconds=round(time.monotonic()-started,2),
                         peak_rss_platform_units=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,db_bytes=path.stat().st_size,
                         fixture_groups_checked=reviewed,replayed=n*2+((n+499)//500),result='synthetic capacity only')))

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--stress':
        stress(int(sys.argv[2]))
    else:
        unittest.main()
