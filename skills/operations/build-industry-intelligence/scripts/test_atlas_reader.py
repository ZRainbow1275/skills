"""Synthetic inputs for the built-in visual renderer; no issue artifacts are installed."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import atlas
import atlas_bundle
from test_atlas import example

def report():
    d=example()
    d['reads']=[['2026-01-01','样例','订阅','履约记录','到期续订数发生变化','https://example.org/b','book-7']]
    d['editions']=[dict(title='合作手册',date='本期',ref='a',url='https://example.org/a',pages=['https://example.org/p1'])]
    d['tables']=[dict(title='服务原表',ref='b',cols=['组','新增'],rows=[['东区',0],['北区',None]])]
    d['locators']={'book-7':['续订',4,2]}
    first=d['chapters'][0]
    first['metricPlots']=[dict(tile='item13',series=0),None,dict(tile='item21',view=1,row=0)]
    d['chapters'][1]['tiles'][0]['views'][1].update(title='方向已改变',note='次期 · 份',take='重新核算')
    return d

class TestReader(unittest.TestCase):
    def test_auto_theme(self):
        d=example()
        page=atlas.page(d)
        self.assertIn('name="atlas-renderer" content="atlas/2"',page)
        self.assertNotIn('/*@atlas-',page)
        self.assertNotIn(atlas_bundle.MARKER,page)
        self.assertNotIn('<script src=',page)
        for tag in ['.leadchart','function indicator','function shelf','function art(','function figTable','data-grid','data-art','prefers-reduced-motion']:
            self.assertIn(tag,page)
        self.assertIsNone(atlas.choose_cover(d))
        d['images']['img']['role']='photo'
        self.assertEqual(atlas.choose_cover(d),'img')
        d['images']['img']['role']='screen'
        d['chapters'][0]['cover']='img'
        with self.assertRaises(ValueError):atlas.validate(d)
    def test_reading_layers(self):
        d=report()
        atlas.validate(d)
        with TemporaryDirectory() as folder:
            p=Path(folder)/'receipts'
            receipt={'url':'https://example.org/b','body':'本期续订','query':'private-query'}
            p.write_text(json.dumps(receipt),encoding='utf-8')
            page=atlas.page(d,receipts=[p])
            self.assertNotIn('private-query',page)
            self.assertNotIn('本期续订',page)
            self.assertIn('方向已改变',page)
            self.assertIn('合作手册',page)
            d['locators']['book-7'][2]=0
            with self.assertRaises(ValueError):atlas.page(d,receipts=[p])
    def test_reader_binding(self):
        for change in [
            lambda d:d['chapters'][0]['metricPlots'][0].update(series=3),
            lambda d:d['chapters'][0]['metricPlots'][0].update(values=[1,2,3]),
            lambda d:d['chapters'][0]['metricPlots'][2].update(row=-1),
            lambda d:d['tables'][0]['rows'].append(['X']),
            lambda d:d['tables'][0].update(ref='unknown'),
            lambda d:d['editions'][0].update(pages=['file:///bad']),
            lambda d:d['editions'][0].update(url='https://example.org/b'),
            lambda d:d['chapters'][1]['tiles'][0]['views'][1].update(id='new'),
            lambda d:d['locators'].update(missing=['',0,None]),
            lambda d:d['reads'].append(d['reads'][0]),
            lambda d:d['sources']['a'].update(url='https://example.org/?access_token=abc')]:
            d=report();change(d)
            with self.assertRaises(ValueError):atlas.validate(d)
    def test_canonical_render_after_audit(self):
        d=report()
        full='https://example.org/b?doc=1&u_asig=transient&u_atoken=temporary#part'
        d['reads'][0][5]=full
        r=atlas.prepare_reader(d)
        self.assertEqual(r['reads'][0][5],'https://example.org/b?doc=1#part')
        self.assertEqual(d['reads'][0][5],full)
        self.assertFalse(atlas_bundle.PRIVATE.search('if (a&&key===current) render()'))
        self.assertTrue(atlas_bundle.PRIVATE.search('https://example.org/b?key=temporary'))
