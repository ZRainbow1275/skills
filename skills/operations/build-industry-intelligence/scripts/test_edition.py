"""Render the independent example and exercise reader contract failures."""
from copy import deepcopy
import json
import unittest
import edition

class EditionReaderTest(unittest.TestCase):
    def setUp(self):
        self.doc=json.loads((edition.ASSETS/'edition.example.json').read_text(encoding='utf-8'))

    def render(self):
        return edition.build(self.doc,edition.ASSETS,edition.verify(self.doc))

    def test_single_file(self):
        page=self.render()
        self.assertEqual(page.count('<article id='),8)
        self.assertIn('调研样报',page)
        self.assertNotIn('<script src=',page)
        self.assertNotIn('<link rel="stylesheet"',page)
        self.assertIn('data-sort',page)
        self.assertIn('data-step',page)

    def test_locked_form(self):
        base=deepcopy(self.doc)
        for change in (
            lambda x:x['pages'][0].update(title='缺'*46),
            lambda x:x['pages'].pop(),
            lambda x:x['pages'][0].update(links=[]),
            lambda x:x['pages'][0]['cards'][1].update(kind='facts'),
            lambda x:x['pages'][0]['cards'][3].update(kind='table'),
            lambda x:x['pages'][0]['cards'][0].update(span=3),
            lambda x:x['pages'][1].update(sources=['missing']),
            lambda x:x['pages'][2]['cards'][0].update(rows=[['1','2','3','4']]*3),
            lambda x:x['pages'][3]['cards'][0].update(row_sources=['S1']),
            lambda x:x['pages'][3]['cards'][0].update(group=12),
            lambda x:x['theses'][0].update(rival=''),
            lambda x:x['sources'][0].update(url='javascript:void(0)'),
            lambda x:x['pages'][0].update(links=[['bad',120]]),
        ):
            self.doc=deepcopy(base)
            change(self.doc)
            with self.assertRaises(ValueError): self.render()

    def test_escape(self):
        self.doc['pages'][0]['lead']='<i>untrusted</i>'
        self.assertIn('&lt;i&gt;untrusted&lt;/i&gt;',self.render())

    def test_real_edition_must_be_audited(self):
        self.doc['edition']='full'
        with self.assertRaises(ValueError): self.render()

    def test_scenario_boundaries(self):
        c=dict(kind='scenario', rate=3, min=2, max=4, step=1, start=1.1,
               periods=2, goal=8, rate_label='速率',result_label='合计',unit='份')
        self.assertIn('7.10',edition.scenario(c))
        c['rate']=8
        with self.assertRaises(ValueError): edition.scenario(c)
