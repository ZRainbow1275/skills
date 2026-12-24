"""Offline checks of the edition gate. No production evidence is generated."""

from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import edition_checks
import test_report


class EditionTest(unittest.TestCase):
    def test_sample_label_is_fixed(self):
        doc = dict(edition='sample', scope_note='只核对三家门店的价目表', label='正式周报')
        self.assertEqual(edition_checks.verify(doc), {'label': '调研样报'})
        for note in (None, '', '  \t', 5, []):
            with self.subTest(note=note), self.assertRaises(ValueError):
                edition_checks.verify(dict(doc, scope_note=note))

    def test_unknown_editions_and_missing_inputs(self):
        for doc in (None, {}, [], {'edition': 'draft'}, {'edition': 'FULL'}):
            with self.subTest(doc=doc), self.assertRaises(ValueError):
                edition_checks.verify(doc)
        for missing in range(3):
            paths = [Path('report'), Path('audit'), Path('search')]
            paths[missing] = None
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, '同时提供'):
                edition_checks.verify({'edition': 'full'}, *paths)

    def test_private_build_and_bound_audits(self):
        # Reuse the legacy renderer's real, explicitly synthetic, two-audit fixture.
        case = test_report.ReportTest()
        case.setUp()
        self.addCleanup(case.doCleanups)
        search = case.bind_search(overrides={'confirmed_distinct': 2})

        def verify():
            edition_checks.verify({'edition': 'full'}, case.file, case.audit, search)

        with self.assertRaisesRegex(ValueError, '非演示'):
            verify()
        case.r['sections'].pop('growth')
        case.prepare()
        with self.assertRaisesRegex(ValueError, 'eight named sections'):
            verify()
        search.write_text('{}', encoding='utf-8')
        with self.assertRaises(ValueError):
            verify()
        search.unlink()
        with self.assertRaises(ValueError):
            verify()


class FullEditionTest(unittest.TestCase):
    """Exercise post-build rules without inventing 5,000 reading receipts."""

    def setUp(self):
        self.paths = Path('report'), Path('audit'), Path('search')
        self.book = SimpleNamespace(
            build=Mock(), r={'demo': False},
            plan=dict(mode='full', article_target=5000, as_of='2026-12-08T10:00:00+08:00'),
            a={'status': 'complete'}, short=False,
            search=dict(status='complete', issues=[], funnel=dict(confirmed_distinct=5001)),
            trace=dict(input_sha256='a'*64, search_audit_sha256='b'*64),
            by_id={
                'a': ('articles', dict(status='full', url='https://venue.invalid/a')),
                'v': ('articles', dict(status='page_verified', url='https://venue.invalid/v')),
                'o': ('objects', dict(status='coded', url='https://venue.invalid/o')),
            })
        self.doc = dict(edition='full', sources=[
            dict(id=k.upper(), ledger_id=k, url=row['url'])
            for k, (_, row) in self.book.by_id.items()],
            pages=[dict(sources=['A', 'O']), dict(sources=['A', 'V'])])
        renderer = patch.object(edition_checks.render_report, 'Report', return_value=self.book)
        self.renderer = renderer.start()
        self.addCleanup(renderer.stop)

    def verify(self):
        return edition_checks.verify(self.doc, *self.paths)

    def test_results_use_ledger_coverage_and_distinct_citations(self):
        result = self.verify()
        self.renderer.assert_called_once_with(*self.paths[:2], public=False, search_audit=self.paths[2])
        self.book.build.assert_called_once_with()
        self.assertEqual(result, dict(label='正式周报', confirmed_distinct=5001, target=5000,
                                      cited_sources=3, **self.book.trace))

    def test_legacy_draft_after_build(self):
        self.book.build.side_effect = lambda: setattr(self.book, 'short', True)
        with self.assertRaises(ValueError):
            self.verify()

    def test_as_of_matches_the_same_instant(self):
        self.doc['as_of'] = '2026-12-08T02:00:00Z'
        self.assertEqual(self.verify()['label'], '正式周报')
        for value in ('2026-12-08T02:00:01Z', '2026-12-08T10:00:00', None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.doc['as_of'] = value
                self.verify()

    def test_wrong_mode_or_incomplete_audits(self):
        for obj, key, value in ((self.book.plan, 'mode', 'brief'),
                                (self.book.a, 'status', 'shortfall'),
                                (self.book.search, 'status', 'shortfall'),
                                (self.book.search, 'issues', ['open review'])):
            with self.subTest(field=key), patch.dict(obj, {key: value}), self.assertRaises(ValueError):
                self.verify()

    def test_confirmed_count_must_reach_both_thresholds(self):
        for target, count in ((2, 4999), (5001, 5000), (5000, None), (5000, '6000')):
            self.book.plan['article_target'] = target
            self.book.search['funnel'] = dict(distinct=6000, confirmed_distinct=count)
            with self.subTest(target=target, count=count), self.assertRaises(ValueError):
                self.verify()

    def test_source_bindings(self):
        source = self.doc['sources'][0]
        for row in (None, '', source, dict(source, id='D', ledger_id='v'),
                    dict(source, id='E', ledger_id='missing'), dict(id='F', url=source['url'])):
            with self.subTest(row=row), self.assertRaises(ValueError):
                edition_checks.verify(dict(self.doc, sources=self.doc['sources'] + [row]), *self.paths)
        for kind, status in (('articles', 'lead'), ('articles', 'blocked'),
                             ('objects', 'slot'), ('claims', 'full'), ('metrics', 'coded')):
            self.book.by_id['a'] = kind, dict(status=status, url=source['url'])
            with self.subTest(kind=kind, status=status), self.assertRaises(ValueError):
                self.verify()

    def test_every_page_uses_registered_source_ids(self):
        for sources in ([], None, 'A', ['a'], ['A', 'X'], [{}], [True]):
            with self.subTest(sources=sources), self.assertRaises(ValueError):
                self.doc['pages'][1]['sources'] = sources
                self.verify()


if __name__ == '__main__':
    unittest.main()
