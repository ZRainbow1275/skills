import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from coverage_gate import REGISTER
from report_register import prepare_register


class ReportRegisterTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.path = self.work / REGISTER
        self.data = dict(meta={"root_id": "r", "as_of": "2026-01-02"},
                         entities=[{"id": "other", "name": "乙"}, {"id": "r", "name": "甲"}],
                         questions=[{"id": "Q1"}, {"id": "Q2"}], sources=[])

    def row(self, i, **changes):
        sid = f"S{i}"
        url = f"https://example.org/{i}"
        self.data["sources"].append(dict(id=sid, url=url, kind="official", reviewed=True))
        row = dict(source_id=sid, case_name="甲", question_id="Q1", work_id=f"W{i}",
                   url=url, kind="filing", title=f"公告{i}", publisher="合成发布方",
                   locator="第1页", read_at="2026-01-01", reviewer="内部人员",
                   method="host", scope="full", decision="accepted",
                   finding=f"交易事项{i}", review_note=f"核对附件{i}中的金额")
        row.update(changes)
        return row

    def save(self, *rows):
        self.path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    def check(self, expected, totals=None):
        result = prepare_register(self.work, self.data, totals)
        self.assertEqual(set(result), set(expected))
        self.assertEqual({s["id"]: s["reviewed"] for s in self.data["sources"] if "reviewed" in s},
                         {sid: True for sid in expected})
        return result

    def test_no_register_blank_or_malformed(self):
        self.row(1)
        self.row(2)
        self.data["sources"][1]["reviewed"] = False
        self.check([])
        for content in ("", "\n  \t\n", "bad json\nnull\n[]\n{}\n"):
            self.path.write_text(content, encoding="utf-8")
            self.data["sources"][0]["reviewed"] = True
            self.check([])

    def test_same_public_projection_with_or_without_spotlight_and_totals(self):
        row = self.row(1, question_id="Q2", web_ref="internal", batch="internal",
                       prior_support="internal", research_ledger={"attempts": []})
        self.data["sources"][0].pop("reviewed")
        self.row(2)
        self.save(row)
        (self.work / "research-ledger.json").write_text("not for rendering", encoding="utf-8")
        for spotlight in (False, True):
            if spotlight:
                self.data["meta"]["spotlight"] = {"label": "示例"}
            for totals in (None, {"company": "甲"}):
                self.assertEqual(self.check(["S1"], totals),
                                 {"S1": {"q": "Q2", "note": row["review_note"]}})
        self.check([], {"company": "乙"})
        self.data["meta"]["root_id"] = "other"
        self.check([])

    def test_transitive_deduplication_keeps_first_linked_rows_own_note(self):
        first = self.row(1, question_id="Q2", url="https://www.example.org/1/?utm_source=x#p2")
        bridge = self.row(2, source_id=None, work_id=first["work_id"])
        same_title = self.row(3, title=bridge["title"])
        same_read = self.row(4, finding=same_title["finding"], review_note=same_title["review_note"])
        self.save(bridge, first, same_title, same_read, self.row(5), self.row(6, source_id=None))
        result = self.check(["S1", "S5"])
        self.assertEqual(result["S1"], {"q": "Q2", "note": first["review_note"]})

    def test_mismatches_and_non_readings_do_not_count(self):
        invalid = [dict(scope="excerpt"), dict(decision="rejected"), dict(kind="index"),
                   dict(method="download"), dict(method="text"), dict(case_name="乙"),
                   dict(question_id="Q9"), dict(source_id="absent"), dict(review_note=" "),
                   dict(read_at="2026-01-03"), dict(published_at="2026-01-02"),
                   dict(url="https://example.org/wrong"), dict(locator=""), dict(finding="")]
        self.save(self.row(0), *(self.row(i, **change) for i, change in enumerate(invalid, 1)))
        self.check(["S0"])

    def test_file_hash_checked_again_and_shared_copies_count_once(self):
        body = self.work / "body.txt"
        body.write_bytes(b"original")
        digest = hashlib.sha256(body.read_bytes()).hexdigest()
        self.save(*(self.row(i, method=method, body_path=body.name, body_sha256=digest)
                    for i, method in enumerate(("vision", "text"))))
        self.check(["S0"])
        body.write_bytes(b"replaced")
        self.check([])

    def test_internal_private_and_unreadable_materials(self):
        rows = []
        for i, change in enumerate((dict(kind="user"), dict(status="partial"),
                                    dict(status="unavailable"), dict(status="excerpt_only"),
                                    dict(visibility="internal"), dict(public=False))):
            rows.append(self.row(i))
            self.data["sources"][-1].update(change)
        self.save(*rows, self.row(6, private=True), self.row(7, url="https://example.org/7#token=x"),
                  self.row(8, internal=True), self.row(9, visibility="Restricted"))
        self.check([])

    def test_private_notes_stay_out_of_the_report(self):
        notes = ["内部备注，不得公开", "见 /home/demo/notes", "示例联系 13800000000",
                 "见 materials/sample.pdf", "内部核读记录", "record_id=sample",
                 "联系 test@example.org", "https://example.org/doc?signature=x",
                 "Bearer exampleexample", "research-ledger.json", "Cookie: sample",
                 '{"ledger_version":1,"branches":[]}', "<script>sample</script>"]
        self.save(self.row(0, review_note_public=False),
                  *(self.row(i, review_note=note) for i, note in enumerate(notes, 1)))
        result = self.check([f"S{i}" for i in range(len(notes) + 1)])
        self.assertTrue(all(value == {"q": "Q1", "note": ""} for value in result.values()))

    def test_external_register_link_is_ignored(self):
        self.save(self.row(1))
        inner = self.work / "inner"
        inner.mkdir()
        try:
            (inner / REGISTER).symlink_to(self.path)
        except OSError as exc:
            self.skipTest(str(exc))
        self.work = inner
        self.check([])
