import json
import tempfile
import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from coverage_gate import coverage, REGISTER, blockers, fingerprint


class CoverageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.d = dict(meta={"root_id": "r", "as_of": "2026-01-01"}, questions=[{"id":"q"}],
                      sources=[], relationships=[], entities=[{"id": "r", "name": "合成对象甲"}])
        self.ledger = {"attempts": []}

    def row(self, i):
        return dict(work_id=str(i), case_name="合成对象甲", kind="report", publisher="合成样例",
                    title=f"年度资料{i}", url=f"https://example.org/{i}", locator="第2页",
                    method="host", reviewer="合成测试", read_at="2026-01-01", finding=f"交易对手{i}",
                    review_note=f"已核对第{i}项附件", question_id="q", scope="full", decision="accepted")

    def check(self, rows):
        with (self.work / REGISTER).open("w") as f:
            for row in rows:
                print(json.dumps(row), file=f)
        return coverage(self.work, self.d, self.ledger)

    def test_thresholds_do_not_replace_other_tests(self):
        for n in (2999, 3000, 4999, 5000):
            result = self.check(self.row(i) for i in range(n))
            self.assertEqual("coverage_works" in {x["code"] for x in blockers(result)}, n < 3000)
            self.assertEqual(result["metrics"]["works"]["to_target"], max(0, 5000-n))
            self.assertFalse(result["meets_minimum"])

    def test_rejects_foreign_abstract_indirect_copies(self):
        rows = [self.row(1), self.row(2), dict(self.row(3), url="https://www.example.org/1?utm_source=a#p",work_id="2"),
                dict(self.row(4),scope="excerpt"), dict(self.row(5),case_name="乙"), dict(self.row(6),kind="index"),
                dict(self.row(7),method="download"),dict(self.row(8),review_note=""),
                dict(self.row(9),method="text",body_path="../missing"),dict(self.row(10),title="年度资料1")]
        result = self.check(rows)
        self.assertEqual(result["metrics"]["works"]["actual"],1)
        self.assertEqual(result["excluded"]["duplicate"],3)

    def test_full_volume_passes_only_with_refs_and_connected_graph(self):
        rows = [self.row(i) for i in range(3000)]
        for i, row in enumerate(rows[:300]):
            sid = "S"+str(i)
            row.update(source_id=sid)
            self.d["sources"].append(dict(id=sid,url=row["url"]))
            self.ledger["attempts"].append(dict(source_id=sid,reading="original",result="实读",
                                                locator="原件第1页",read_method="host"))
            self.d["entities"].append(dict(id=sid,type="company" if i<250 else "person",
                                           name=f"主体{i}",summary="合成用例",sources=[sid]))
            self.d["relationships"].append({"from":"r","to":sid,"label":"业务","detail":"服务合约","sources":[sid]})
        self.d["entities"][0].update(summary="起点",type="company",sources=["S0"])
        result = self.check(rows)
        self.assertTrue(result["meets_minimum"])
        self.assertFalse(result["meets_target"])
        before = fingerprint(self.work)
        self.assertFalse(self.check(rows[1:])["meets_minimum"])
        self.assertNotEqual(before, fingerprint(self.work))
        for edge in self.d["relationships"]:
            edge.update(status="candidate")
        self.assertEqual(self.check(rows)["metrics"]["subjects"]["actual"],0)
