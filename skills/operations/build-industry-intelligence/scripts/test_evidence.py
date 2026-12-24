"""Only synthetic data. Run python scripts/test_evidence.py."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from evidence import audit, body_hash

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT/'assets/evidence.synthetic.json'


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.d = json.loads(FIXTURE.read_text(encoding='utf8'))

    def result(self):
        return audit(self.d, demo=True)

    def test_full_text_and_transitive_deduplication(self):
        a = self.result()['coverage']['articles']
        self.assertEqual((a['records'], a['full'], a['distinct']), (7, 4, 2))
        self.assertEqual(a['duplicate_clusters'], [['a1', 'a3', 'a4']])
        for kind in ('article', 'post', 'index', 'card', 'review', 'data'):
            x = dict(self.d['articles'][0], id=kind, kind=kind, url='https://venue.invalid/a1?utm_term=x#p=5',
                     work_id=kind, body='人工合成'+kind, body_sha256=body_hash('人工合成'+kind))
            self.d['articles'].append(x)
        self.assertEqual(self.result()['coverage']['articles']['distinct'], 2)

    def test_hash_and_receipt(self):
        row = self.d['articles'][0]
        row['body'] += 'X'
        with self.assertRaisesRegex(ValueError, 'mismatch'):
            self.result()
        del row['body'], row['read']
        with self.assertRaisesRegex(ValueError, 'read'):
            self.result()

    def test_dates_and_old_origin(self):
        self.d['articles'][0].update(published_at='2026-11-25', source_timezone='Asia/Shanghai')
        self.assertEqual(self.result()['status'], 'shortfall')
        self.d['plan']['evidence_start'] = '2026-11-24T00:00:00+08:00'
        self.assertEqual(self.result()['status'], 'complete')
        self.d['articles'][0]['captured_at'] = '2027-01-01T00:00:00Z'
        with self.assertRaisesRegex(ValueError, 'as_of'):
            self.result()

    def test_objects_and_author_concentration(self):
        f = self.result()['coverage']['frames'][0]
        self.assertEqual((f['coded'], f['distinct'], f['shown']), (3, 2, 1))
        self.assertTrue(f['native_top_complete'])
        self.assertEqual(f['excluding_top_creator']['head']['n'], 0)
        self.d['objects'].pop(1)
        f = self.result()['coverage']['frames'][0]
        self.assertFalse(f['native_top_complete'])
        self.d['objects'].pop(1)
        self.assertEqual(self.result()['status'], 'shortfall')

    def test_real_full_targets_checked_before_any_data(self):
        self.d.update(demo=False, synthetic=False)
        with self.assertRaisesRegex(ValueError, '5000'):
            audit(self.d)
        self.d['plan']['article_target'] = 5000
        for table in ('articles', 'objects', 'metrics', 'creatives', 'claims'):
            self.d[table] = []
        with self.assertRaisesRegex(ValueError, 'EACH'):
            audit(self.d)
        for frame in self.d['plan']['object_frames']:
            frame['minimum'] = 500
        self.assertEqual(audit(self.d)['coverage']['articles']['missing'], 5000)

    def test_growth(self):
        m = {r['id']:r for r in self.result()['growth']}
        self.assertEqual([m['m1']['delta'], m['m2']['relative'], m['m4']['delta'], m['m5']['delta']], [1000,4,10,5])
        self.assertAlmostEqual(m['m1']['positive_share'],1000/1240)
        self.assertIsNone(m['m6']['delta'])
        self.assertIsNone(m['m7']['relative'])
        self.d['metrics'][4]['before'] = 0
        with self.assertRaisesRegex(ValueError, 'rank'):
            self.result()

    def test_cadence_and_rate(self):
        row = self.d['metrics'][2]
        row.update(prev_start='2026-10-01T00:00:00+08:00',start='2026-11-01T00:00:00+08:00',end='2026-12-01T00:00:00+08:00')
        with self.assertRaisesRegex(ValueError, 'unequal'):
            self.result()
        row['cadence']='month'
        self.assertEqual(self.result()['growth'][2]['relative'], .2)
        self.d['metrics'][3]['after_den']=5
        with self.assertRaisesRegex(ValueError, 'denominator'):
            self.result()

    def test_heat(self):
        def labels():
            return [r['label'] for r in self.result()['creative_groups'][0]['rows']]
        self.assertEqual(labels(), ['hot','middle','middle','middle','weak','missing'])
        self.d['creatives'][1]['family_id'] = self.d['creatives'][0]['family_id']
        self.assertEqual(labels()[0], 'sample')
        self.d['creatives'][1]['platform']='其他测试平台'
        self.assertEqual(len(self.result()['creative_groups']), 2)
        self.d['creatives'][3]['native_id'] = self.d['creatives'][0]['native_id']
        with self.assertRaisesRegex(ValueError, 'duplicate placement'):
            self.result()

    def test_claims(self):
        self.assertEqual(self.result()['claim_links'][1]['upstream_count'], 2)
        q = self.d['claims'][0]
        for ref in ('s1', 'm6', 'c6', 'o6', 'missing'):
            q['evidence']=[ref]
            with self.assertRaisesRegex(ValueError, 'evidence'):
                self.result()
        q.update(kind='causal', evidence=['a1'])
        with self.assertRaisesRegex(ValueError, 'causal'):
            self.result()

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'synthetic.json'
            for flags, status in [([],1),(['--demo'],0),(['--demo'],2)]:
                if status==2:
                    self.d['plan']['article_target']+=1
                p.write_text(json.dumps(self.d),encoding='utf8')
                proc = subprocess.run([sys.executable,str(ROOT/'scripts/evidence.py'),str(p),*flags],
                                      capture_output=True, encoding='utf8')
                self.assertEqual(proc.returncode, status, proc.stderr)
                self.assertTrue(json.loads(proc.stdout)['demo'])

    def test_synthetic_capacity(self):
        self.d['objects'].pop(2)  # drop the deliberately repeated native card in slot 3
        self.d['plan']['article_target']=5000
        doc = self.d['articles'][0]
        for i in range(4998):
            body = f'synthetic test {i}'
            self.d['articles'].append(dict(doc,id='mock-'+str(i),url=f'https://venue.invalid/test/{i}',
                                            work_id=f'test-{i}',body=body,body_sha256=body_hash(body)))
        for n, frame in enumerate(self.d['plan']['object_frames']):
            frame['minimum']=500
            for i in range(3,501):
                self.d['objects'].append(dict(self.d['objects'][0],id=f'test-{n}-{i}',native_id=str(i),
                                              frame_id=frame['frame_id'],rank=i,show=False,
                                              url=f'https://{frame["site"]}/objects/{i}'))
        result = self.result()
        self.assertTrue(result['demo'])
        self.assertEqual(result['coverage']['articles']['distinct'],5000)
        self.assertEqual(len(result['coverage']['articles']['receipt_collisions'][0]),4999)
        self.assertTrue(result['reviews'])
        self.assertEqual([f['distinct'] for f in result['coverage']['frames']], [500,500])
        self.assertEqual(result['status'],'complete')

    def test_post_period_and_replay(self):
        item = self.d['articles'][1]
        item.update(published_at=self.d['plan']['period_end'])
        self.assertEqual(self.result()['status'],'shortfall')
        self.d['plan'].update(evidence_end='2026-12-07T21:00:00+08:00',collected_until='2026-12-15T00:00:00+08:00')
        item.update(available_at=item['captured_at'],captured_at='2026-12-12T22:00:00+08:00',archive_locator='mock archive')
        self.assertEqual(self.result()['status'],'complete')
        del item['archive_locator']
        with self.assertRaisesRegex(ValueError, 'archive_locator'):
            self.result()

    def test_unknown_age_and_curated_pools(self):
        for k,v in [('time_basis','first_seen'),('selection','curated'),('direction','lower')]:
            self.setUp()
            for item in self.d['creatives']:
                item[k] = v
            self.assertEqual(self.result()['creative_groups'][0]['rows'][0]['label'],'sample')

    def test_private_sheet(self):
        self.d['plan'].update(mode='bounded',domain='other',sites=[],object_frames=[],
                              article_target=0,verified_target=1,target_basis='只审一份工作簿（合成）')
        sheet=self.d['articles'][4]
        del sheet['url']
        sheet.update(source_ref='synthetic-01',file_sha256=body_hash('workbook'),published_at=None)
        self.d.update(articles=[sheet],claims=[],objects=[],creatives=[])
        self.assertEqual(self.result()['status'],'complete')
        self.d.update(articles=[],metrics=[])
        self.assertEqual(self.result()['status'],'shortfall')


if __name__=='__main__':
    unittest.main(verbosity=2)
