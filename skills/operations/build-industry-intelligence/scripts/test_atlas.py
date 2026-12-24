"""Regression tests for the single-file reader. All fixtures are synthetic."""
import json, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import atlas, batch_audit

def example():
    d=atlas.obj(atlas.ROOT/'assets/atlas.skeleton.json')
    d.update(title='测试',brand='T',issue='本期',scope='限测试',cutoff='今天',method=[['甲','乙']])
    for k in ['a','b']:
        d['sources'][k]=dict(short=k,title=k,note=k,date='2026-01-01',url='https://example.org/'+k,upstream=k)
    d['images']['img']=dict(alt='x',credit='y',ref='a',src='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
    for c in d['chapters']:
        c.update(title='观察|结论',refs=['a','b'],metrics=[['1','A','a']]*3)
        for f in ('lead','rival','action','reason','trigger','date'):c[f]=f
        for t in c['tiles']:
            t.update(title='读数',note='单位',tag='测试',refs=['a','b'])
            k=t['kind']
            t['rows']=[['a',2,3]]
            if k=='matrix':
                t.update(cols=['行','甲','乙'],details=[['甲','乙']],cells=[['a','b']],views=[dict(tab='观察'),dict(tab='反例',rows=[['b',-2,5]])])
            if k=='explore':t.update(cols=['对象','前','后'],rowRefs=['a'])
            if k=='chart':t['rows']+=[['b',3,1]]
            if k in ['chart','part','cloud','change']:t.update(labels=['甲','乙'])
            if k=='part':t.update(rows=[['供应',[3,2]]])
            if k=='bridge':t.update(rows=[['增量',4],['缺口',-7],['净减',-3,True]])
            if k=='replay':
                t.update(context='测试环境',method='browser',stop='未提交',precision='day',observed_at='2026-02-01',
                         rows=[[a,'结果','条件','说明'] for a in ['初始','变更','恢复']])
            if k=='gallery':t.update(rows=[['img','原件','说明']])
            if k=='scenario':t.update(unit='笔',knob='日均',formula='日均乘天数',min=0,max=3,rate=1,step=.1,start=0,periods=2,base=2)
    return d

class TestAtlas(unittest.TestCase):
    def test_reader(self):
        d=example()
        self.assertEqual(atlas.validate(d)['chapters'],8)
        d['title']='</script><img src=x>'
        s=atlas.page(d)
        self.assertNotIn('</script><img src=x>',s)
        self.assertIn("connect-src 'none'",s)
    def test_missing_chapter(self):
        d=example(); d['chapters'].pop()
        with self.assertRaises(ValueError):atlas.validate(d)
    def test_unbalanced(self):
        with self.assertRaises(ValueError):atlas.okrows(dict(kind='bridge',rows=[['甲',-3],['乙',2,True]]))
    def test_false_replay(self):
        d=example();d['chapters'][2]['tiles'][0]['method']='press_release'
        with self.assertRaises(ValueError):atlas.validate(d)
    def test_source(self):
        d=example(); d['chapters'][1]['tiles'][0]['cells'][0][1]='unknown'
        with self.assertRaises(ValueError):atlas.validate(d)
    def test_too_much_prose(self):
        d=example()
        for c in d['chapters']:
            for t in c['tiles']:
                if t['kind'] in ['bars','change','part','chart','bridge','cloud']:
                    t.update(kind='pair',rows=[['x','y','z']],views=[])
        with self.assertRaises(ValueError):atlas.validate(d)
    def test_independent(self):
        d=example(); d['sources']['b']['upstream']='a'
        with self.assertRaises(ValueError):atlas.validate(d)
    def test_file_link(self):
        with self.assertRaises(ValueError):atlas.uri('file:///etc/hosts')
    def test_missing_route(self):
        d=example();d['chapters'][0]['metrics'][0]=['1','A','a','missing']
        with self.assertRaises(ValueError):atlas.validate(d)
    def test_missing_receipt(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            obs='2026-01-03T16:00:00+08:00'
            d=dict(schema='industry.evidence/1',demo=False,
                   plan=dict(domain='测试',timezone='Asia/Shanghai',mode='full',target_basis='单测',article_target=5000,
                             period_start='2026-01-01T00:00:00+08:00',period_end=obs,as_of=obs,sites=[],object_frames=[],channel_plan=['平台']),
                   objects=[],metrics=[],creatives=[],claims=[],articles=[])
            r=dict(reader='甲',finding='实读发现',locator='第 1 段',date='2026-01-02',query='测试',publisher='乙',body='仅用于试验。'*20,url='https://localhost/a',title='标题')
            d['articles'].append(dict(id='A1',url=r['url'],work_id='w',upstream_id='x',title=r['title'],kind='article',status='full',
                                       body_sha256=atlas.ev.body_hash(r['body']),read={k:r[k] for k in ['reader','finding','locator']},
                                       published_at=r['date'],source_timezone='Asia/Shanghai',captured_at=obs))
            (p/'ledger').write_text(json.dumps(d))
            (p/'channels').write_text(json.dumps([dict(name='平台',q='测试',hits=1,status='reviewed',result='查验')]))
            (p/'reads').write_text(json.dumps(r))
            def run():return batch_audit.check(p/'ledger',[p/'reads'],p/'channels')
            self.assertEqual(run()['checked_ids'],['A1'])
            self.assertEqual(run()['status'],'shortfall')
            (p/'reads').write_text(json.dumps(dict(r,body='换稿')))
            self.assertEqual(run()['checked_ids'],[])
