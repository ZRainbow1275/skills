import json
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from validate_dossier import validate_dossier

class TrendsTest(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/'assets'/'example-data.json').read_text(encoding='utf-8'))
        sid=self.data['sources'][0]['id']
        self.pts=[dict(label=str(i),value=v,sources=[sid]) for i,v in enumerate((3,None,-2))]
        self.data['trends']=[dict(title='经营净额',unit='万元',scope='合并',note='两期',points=self.pts)]
    def codes(self):
        return {x['code'] for x in validate_dossier(self.data,ROOT/'assets')['errors']}
    def test_signed_gap(self):
        self.assertFalse(self.codes())
    def test_missing_source(self):
        self.pts[0]['sources']=[]
        self.assertIn('trend_sources',self.codes())
    def test_repeated_label(self):
        self.pts[2]['label']='0'
        self.assertIn('trend_duplicate',self.codes())
    def test_sparse(self):
        self.pts[2]['value']=None
        self.assertIn('trend_sparse',self.codes())
    def test_invalid(self):
        for v in (False,'8',float('inf')):
            self.pts[0]['value']=v
            self.assertIn('trend_value',self.codes())
    def bridge(self):
        self.data['trends'][0]['style']='waterfall'
        for p,v in zip(self.pts,(3,-5,-2)):
            p.update(value=v,basis='同期差额及原数')
    def test_waterfall_cross_zero(self):
        self.bridge()
        self.assertFalse(self.codes())
    def test_waterfall_wrong_total(self):
        self.bridge()
        self.pts[2]['value']=2
        self.assertIn('bridge_total',self.codes())
    def test_waterfall_gap(self):
        self.bridge()
        self.pts[1]['value']=None
        self.assertIn('bridge_shape',self.codes())
    def test_waterfall_missing_basis(self):
        self.bridge()
        self.pts[1].pop('basis')
        self.assertTrue(self.codes())

    def spotlight(self):
        self.data['trends'][0]['style']='line'
        self.pts[1]['value']=1
        ids=self.pts[0]['sources']
        edge=next(r for r in self.data['relationships'] if r.get('sources') and r.get('status','current')=='current')
        p=dict(title='回款',trend=0,axis_title='经营净额',headline='现金流转负',
               caption='同一口径比较',check='对照下期净额',sources=ids)
        r=dict(title='经营关系',nodes=[edge['from'],edge['to']])
        c=dict(kind='对照',title='分项如何变化',scope='本年',unit='万元',note='原数',labels=['年中','年末'],
               options=[['本期',[1,2],'上升','本期对照'],['上期',[3,2],'下降','上期对照']],sources=ids)
        self.data['meta']['spotlight']=dict(label='示例',sector='行业',deck=[p],routes=[r],contrast=c)
        return p,r,c

    def test_focus_ok(self):
        self.spotlight()
        self.assertFalse(self.codes())

    def test_focus_invalid_trend(self):
        p,_,_=self.spotlight()
        for i in (-1, True, 5, '0'):
            p['trend']=i
            self.assertIn('focus_trend', self.codes())

    def test_focus_sources_and_gap(self):
        p,_,_=self.spotlight()
        p['sources']=[]
        self.pts[1]['value']=None
        self.assertTrue({'focus_sources','focus_gap'}.issubset(self.codes()))

    def test_focus_real_links(self):
        _,route,_=self.spotlight()
        route['nodes'].append('absent-node')
        self.assertIn('focus_route',self.codes())

    def test_contrast_lengths(self):
        _,_,c=self.spotlight()
        c['options'][1][1].pop()
        self.assertIn('contrast_shape',self.codes())
