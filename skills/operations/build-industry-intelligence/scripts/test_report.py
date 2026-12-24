#!/usr/bin/env python3
"""Offline integration tests. Uses only the synthetic fixtures in this skill."""
import base64
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest

import evidence
import render_report
import style_audit


class ReportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for f in render_report.ASSETS.glob('calendar-*.png'):
            shutil.copy(f,self.root)
        self.r = json.loads((render_report.ASSETS/'report.synthetic.json').read_text(encoding='utf8'))
        self.d = json.loads((render_report.ASSETS/self.r['evidence_file']).read_text(encoding='utf8'))
        self.audit = self.root/'audit.json'
        self.file = self.root/'report.json'

    def prepare(self):
        self.file.write_text(json.dumps(self.r),encoding='utf8')
        data = json.dumps(self.d).encode()
        (self.root/self.r['evidence_file']).write_bytes(data)
        a = evidence.audit(self.d,True)
        a['input_sha256'] = hashlib.sha256(data).hexdigest()
        self.audit.write_text(json.dumps(a),encoding='utf8')

    def render(self,public=True):
        report = render_report.Report(self.file,self.audit,public)
        html = report.build()
        return report,html

    def test_private_and_public(self):
        marker = 'PRIVATE_MARKER_5042'
        self.d['articles'][0]['read']['finding'] += marker
        for row in self.d['metrics']:
            row['provider'] += marker
        self.r['media']['calA']['treatment'] += marker
        self.prepare()
        book,private = self.render(False)
        _,public = self.render()
        self.assertIn(marker,private)
        self.assertIn(marker,json.dumps(book.trace))
        self.assertIn('https://venue.invalid',private)
        self.assertNotRegex(public,r'PRIVATE_MARKER_5042|\.invalid|application/json|href="[^#]|https?://|打开原帖')
        self.assertEqual(8,public.count('<section '))
        self.assertEqual(3,public.count('src="data:image/'))
        self.assertEqual(6,public.count('data-rating='))
        self.assertIn('零基数',public)
        self.assertIn('缺数',public)
        self.assertIn('24 / 80',public)
        self.assertIn('合成演示',public)

    def test_png_metadata_removed_and_hash_checked(self):
        from PIL import Image,PngImagePlugin
        name = self.root/'calendar-a.png'
        with Image.open(name) as im:
            image = im.copy()
        meta = PngImagePlugin.PngInfo()
        meta.add_text('Location','PRIVATE_GEO')
        image.save(name,pnginfo=meta)
        self.prepare()
        with self.assertRaises(ValueError):
            self.render()
        self.r['release']['media']['calA'] = hashlib.sha256(name.read_bytes()).hexdigest()
        self.prepare()
        _,html = self.render()
        for src in re.findall(r'src="data:image/png;base64,([^"]+)"',html):
            data = base64.b64decode(src)
            self.assertNotIn(b'PRIVATE_GEO',data)
            self.assertNotIn('Location',Image.open(BytesIO(data)).info)

    def test_redaction(self):
        self.r['release']['media'].pop('calA')
        self.prepare()
        self.assertEqual(1,self.render()[1].count('src="data:image/'))
        for unsafe in ['打开官号原帖','进入Valen聊天','https://venue.invalid','www.host.invalid']:
            self.r['focus']=unsafe
            self.prepare()
            with self.assertRaises(ValueError):
                self.render()

    def test_wrong_batch_and_audit(self):
        self.prepare()
        a = json.loads(self.audit.read_text())
        a['growth'][0]['after'] = 5
        self.audit.write_text(json.dumps(a))
        with self.assertRaises(ValueError):
            self.render()
        (self.root/self.r['evidence_file']).write_bytes(b'{}')
        with self.assertRaises(ValueError):
            self.render()

    def test_two_markets(self):
        x = self.d['metrics'][0].copy()
        x.update(id='m99',market='QQ',before=12,after=8)
        self.d['metrics'].append(x)
        self.r['release']['series']['m99'] = dict(self.r['release']['series']['m1'],market='示例二区')
        self.prepare()
        _,html=self.render()
        self.assertIn('地区对照',html)
        self.assertIn('组内 1 / 1',html)
        self.assertIn('组外',html)
        self.assertIn('−4',html)

    def test_brief_and_shortfall(self):
        self.r['sections']={'overview':self.r['sections']['overview']}
        self.r['release']={'text_approved':True}
        self.d['plan'].update(mode='brief',article_target=3)
        self.prepare()
        rpt,html=self.render()
        self.assertEqual(1,html.count('<section '))
        self.assertTrue(rpt.short)
        self.assertIn('缺 1 篇',html)
        self.assertIn('草稿',html)

    def test_display_order_trace(self):
        items = self.r['sections']['demand']['items']
        items.reverse()
        self.prepare()
        report,_ = self.render(False)
        self.assertEqual(report.trace['positions']['demand/1']['ids'],items[1]['evidence'])


    def bind_search(self,status='complete',overrides=None,**fields):
        self.prepare()
        a = json.loads(self.audit.read_text())
        f = {k:a['coverage']['articles'][k] for k in ('distinct','target','missing','verified_distinct')}
        if overrides:
            f.update(overrides)
        s = dict(schema='industry.search-audit/1',demo=True,status=status,funnel=f,
                 issues=['INTERNAL_CHECK_501'] if status=='shortfall' else [],**fields)
        data = json.dumps(s,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8')
        self.d.update(search_required=True,search_audit_sha256=hashlib.sha256(data).hexdigest())
        self.prepare()
        s['input_sha256'] = json.loads(self.audit.read_text())['input_sha256']
        p = self.root/'search-audit.json'
        p.write_text(json.dumps(s),encoding='utf8')
        return p

    def cli(self,name,code,search=None,public=False):
        import subprocess,sys
        result = self.root/name
        cmd = [sys.executable,'-B',str(Path(render_report.__file__)),str(self.file),
               '--audit',str(self.audit),'--out',str(result)]
        if search:
            cmd.extend(['--search-audit',str(search)])
        if public:
            cmd.append('--public')
        run = subprocess.run(cmd,capture_output=True,text=True)
        self.assertEqual(code,run.returncode,run.stderr)
        if code==1:
            self.assertFalse(result.exists())
            return ''
        return (result/'index.html').read_text(encoding='utf8')

    def test_search_cli_and_public(self):
        self.prepare()
        self.cli('legacy',0)
        p = self.bind_search()
        self.cli('no-search',1)
        self.cli('missing-file',1,self.root/'absent')
        self.assertIn('检索核查', self.cli('ready',0,p))
        p = self.bind_search('shortfall',dict(confirmed_distinct=1,remaining=1))
        private = self.cli('draft',2,p)
        self.assertIn('INTERNAL_CHECK_501',private)
        public = self.cli('share',2,p,True)
        self.assertIn('独立正文 1 / 2 篇 · 缺 1 篇',public)
        self.assertIn('另有 1 篇暂未计入确认数',public)
        self.assertIn('草稿',public)
        self.assertNotIn('INTERNAL_CHECK_501',public)
        self.assertNotIn('检索核查',public)
        self.assertFalse((self.root/'share'/'trace.json').exists())

    def test_private_grid_and_pending_short(self):
        p = self.bind_search('shortfall',dict(confirmed_distinct=1,remaining=1,pending_short=1,pending_duplicates=0),
                             queries=dict(failed=1,partial=1),
                             native_coverage=[dict(market="QXZ",platform=k,observed=False,excepted=True)
                                              for k in ("x","tiktok")],
                             platform_exceptions=[dict(market="QXZ",platform=k,basis=b,status="accepted",reason="HIDDEN_PROOF")
                                                  for k,b in (("x","not_offered"),("tiktok","user_excluded"))],
                             coverage=[dict(cell='GRID_8173',product='Private & Issue',planned=2,executed=2,
                                            available=1,partial=1,failed=1,verified=1,minimum=2,gap=1)])
        private = self.cli('grid',2,p)
        self.assertIn('待核短文 1',private)
        self.assertNotIn('待核同稿',private)
        self.assertIn('逐格核查 · 1 格',private)
        self.assertIn('失败 1',private)
        self.assertIn('未收齐 1',private)
        self.assertIn('Private &amp; Issue',private)
        self.assertIn('GRID_8173',private)
        self.assertIn('x · 当地不适用',private)
        self.assertIn('tiktok · 用户排除',private)
        self.assertNotIn('HIDDEN_PROOF',private)
        public = self.cli('no-grid',2,p,True)
        self.assertNotRegex(public,'GRID_8173|Private|待核短文|逐格核查|待核同稿|QXZ|当地不适用|用户排除|HIDDEN_PROOF')
        self.assertIn('暂未计入确认数',public)

    def test_search_rejects_stale_and_invalid(self):
        p = self.bind_search()
        s = json.loads(p.read_text())
        for k,v in [('schema','industry.audit/1'),('status','shortfall'),
                    ('input_sha256','0'*64),('demo',False),('issues',['changed'])]:
            with self.subTest(field=k):
                p.write_text(json.dumps(dict(s,**{k:v})))
                with self.assertRaises(ValueError):
                    render_report.Report(self.file,self.audit,False,p)
        self.cli('invalid',1,self.bind_search('invalid'))
        for k in ('distinct','target','missing','verified_distinct'):
            with self.subTest(field=k):
                p = self.bind_search(overrides={k:999})
                with self.assertRaises(ValueError):
                    render_report.Report(self.file,self.audit,False,p)

    def test_plots_read_ledger(self):
        self.d['metrics'][0].update(before=2038,after=1990)
        self.prepare()
        book,private = self.render(False)
        _,public = self.render()
        self.assertIn('plot-compare',public)
        self.assertIn('−48',public)
        self.assertIn('plot-conversion',public)
        self.assertIn('24 / 80　30%',public)
        self.assertIn('无余样',public)
        self.assertIn('width:66.66666667%',public)
        self.assertIn('left:66.66666667%',public)
        self.assertEqual(public.count('class="lane-row"'),2)
        self.assertEqual(public.count('读数序位 2 / 5'),2)
        self.assertIn('o2',book.trace['positions']['unit/1/chart']['ids'])
        self.assertEqual(book.trace['positions']['growth/1/chart']['ids'],['m1','m2','m7'])
        self.assertIn('scene.invalid',private)
        self.assertNotIn('scene.invalid',public)

    def test_plots_reject_incompatible_and_private(self):
        item = self.r['sections']['growth']['items'][0]
        for c in [dict(kind='compare',metrics=['m1','m3'],value='after'),
                  dict(kind='compare',metrics=['m1','m1'],value='after'),
                  dict(kind='compare',metrics=['m1','m2'],value='after',values=[1,2]),
                  dict(kind='trend',metrics=['m1','m2']),
                  dict(kind='conversion',metric='m1',cohort='订单'),
                  dict(kind='conversion',metric='m4',cohort='https://venue.invalid')]:
            with self.subTest(chart=c):
                item['chart'] = dict(c,title='对照')
                self.prepare()
                with self.assertRaises(ValueError):
                    self.render()

    def test_tag_approved_alias_and_missing_creator(self):
        tags = self.r['sections']['unit']['items'][0]['chart']['labels']
        label = 'PRIVATE_TAG_8493'
        tags[label] = tags.pop('悬疑')
        self.d['objects'][0].update(tags=[label])
        self.d['objects'][1].pop('creator_id')
        self.prepare()
        _,public = self.render()
        self.assertNotIn(label,public)
        self.assertIn('供给者已知 1 / 2',public)
        tags['never seen'] = '独占'
        self.prepare()
        with self.assertRaises(ValueError):
            self.render()

    def test_timestamps_and_missing_snapshot(self):
        first = self.d['metrics'][0]
        mids = ['2026-12-01','2026-12-02','2026-12-03']
        times = [first['start']]+[s+'T00:00:00+08:00' for s in mids]+[first['end']]
        readings = [100,200,None,150,80]
        ids = ['m1','m8','m9','m10']
        self.r['release']['series']['m2']=self.r['release']['series']['m1'].copy()
        for j,k in enumerate(ids):
            row = dict(first,id=k,start=times[j],end=times[j+1],before=readings[j],after=readings[j+1])
            if j==0:
                self.d['metrics'][0]=row
            else:
                self.d['metrics'].append(row)
                self.r['release']['series'][k]=self.r['release']['series']['m1'].copy()
        self.r['sections']['growth']['items'][0]['chart'] = dict(kind='trend',title='中段缺测',metrics=ids)
        self.prepare()
        _,public = self.render()
        curve = re.search(r'<div class="curve">(.*?)</svg>',public).group(1)
        self.assertEqual(2,curve.count('<line '))
        self.assertEqual(4,curve.count('<circle '))
        self.assertIn('有值 4 / 5 个时点',public)
        self.d['metrics'][-1]['before'] = 0
        self.prepare()
        with self.assertRaises(ValueError):
            self.render()

    def test_prose(self):
        d = style_audit.summarize('# title\n\n'+'甲'*281+'\n\n|123|45|')
        self.assertEqual([1],d['long_paragraph_indices'])
        self.assertEqual(182,d['windows'])
        self.assertEqual(.01,d['mean_ttr'])
        self.assertEqual(0,d['entropy_bits'])
        self.assertIsNone(d['paragraph_cv'])
        self.assertIsNone(style_audit.summarize('甲。')['mean_ttr'])


if __name__=='__main__':
    unittest.main()
