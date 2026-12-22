"""Offline end-to-end tests of the portable company investigation entry point."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
from test_research_workbench import synthetic_case
from build_report import build_report
from coverage_gate import LIMITS
from investigation_run import DOSSIER, LOG, main, notice
from material_review import (INDEX, collection_files, digest, field_checks, inspect,
                             load_json, safe_inputs, save)


def complete_case():
    """Supply publication fields to the existing synthetic, strictly audited case."""
    data, ledger = synthetic_case()
    data["schema_version"] = 1
    data["meta"].update(title="合成案例", as_of="2002-01-01", summary="按合成记录核对交付与维护。")
    for entity in data["entities"]:
        entity.update(summary=entity["name"] + "参与合成案例", sources=["S1"])
    for claim in data["claims"]:
        claim.update(kind="fact", entity_ids=["co"], published_at=None, effective_at=None,
                     as_of=None, accessed_at="2002-01-01")
    for i, question in enumerate(data["questions"]):
        question["sources"] = data["claims"][i]["source_ids"]
    data["sections"] = [{"id": ident, "title": title, "blocks": [
        {"text": data["questions"][i]["answer"], "sources": data["questions"][i]["sources"],
         "claim_ids": ["C" + str(i)]}]} for ident, title, i in (
        ("ownership", "股东", 0), ("operations", "业务", 1), ("cases", "交付", 3), ("staff", "团队", 6))]
    data["meta"]["navigation"] = [{"target": k, "label": v} for k, v in (
        ("overview", "公司"), ("ownership", "股东"), ("network", "关系"), ("operations", "业务"),
        ("cases", "交付"), ("staff", "团队"), ("questions", "问题"), ("archives", "档案"))]
    data["archives"] = [{"id": f"F{i}", "title": title, "entity_ids": ["co"],
                         "source_ids": ["S1"], "blocks": []} for i, title in enumerate(
        ("登记", "法域", "人员", "案例", "关系", "资本", "网站", "岗位", "争议", "发展", "来源"))]
    return data, ledger


class PipelineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name) / "带空格的 案件"
        self.work.mkdir()
        self.report = self.work / "company-report.html"

    def cli(self, command, *extra, expect=0):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            actual = main([command, "--work", str(self.work), *map(str, extra)])
        self.assertEqual(actual, expect, stream.getvalue())
        return json.loads(stream.getvalue())

    def seed(self):
        data, ledger = complete_case()
        save(self.work / DOSSIER, data)
        save(self.work / LOG, ledger)
        return data, ledger

    def test_explicit_user_budget_before_start(self):
        for extra in [[], ["--works", "0"], ["--works", "-5"], ["--works", "1.2"], ["--works", "尽量多"]]:
            self.cli("start", "--target", "合成公司", *extra, expect=2)
            self.assertFalse((self.work / DOSSIER).exists())
        state = self.cli("start", "--target", "合成公司", "--works", "47")
        self.assertEqual(state["remaining_works"], 47)
        self.assertEqual(self.cli("resume")["requested_works"], 47)
        self.assertEqual(self.cli("start", "--works", "52")["remaining_works"], 52)
        p = self.work / "investigation-state.json"
        old = load_json(p)
        del old["requested_works"]
        save(p, old)
        self.assertIsNone(self.cli("status")["requested_works"])
        for command in ["resume", "collect", "start"]:
            self.cli(command, expect=2)
        self.assertEqual(self.cli("start", "--works", "15")["requested_works"], 15)

    def test_stop_at_requested_volume(self):
        self.seed()
        self.cli("start", "--works", "3")
        (self.work / "reading-register.jsonl").touch()
        cov = {"metrics": {"works": {"actual": 3}}, "meets_minimum": False}
        with patch("investigation_run.coverage", return_value=cov), patch("investigation_run.call_provider") as provider:
            for command in ["collect", "resume", "start"]:
                result = self.cli(command)
                self.assertEqual(result["status"], "collection_complete")
                self.assertEqual(result["remaining_works"], 0)
            provider.assert_not_called()

    def test_unread_volume_blocks_both_outputs(self):
        self.seed()
        self.cli("start", "--works", "3000")
        out = self.cli("build", expect=1)
        self.assertEqual(out["coverage"]["metrics"]["works"]["gap"], 3000)
        self.assertFalse(out["full_research_ready"])
        self.assertFalse(self.report.exists())
        with self.assertRaisesRegex(ValueError, "全文实读"):
            build_report(self.work / DOSSIER, self.report, self.work / LOG, quiet=True, scope_note="范围")
        self.cli("stage", expect=1)
        self.assertIn("阶段稿", (self.work / "company-stage.html").read_text(encoding="utf-8"))
        self.assertFalse(self.report.exists())

    def test_start_does_not_invent_facts_or_overwrite(self):
        new = self.cli("start", "--works", "3000", "--target", "合成企业")
        self.assertEqual(new["scope"], "full")
        data = load_json(self.work / DOSSIER)
        self.assertFalse(data["entities"])
        self.assertFalse(data["claims"])
        self.assertIsNone(data["meta"]["as_of"])
        data["meta"]["title"] = "新标题"
        save(self.work / DOSSIER, data)
        self.cli("start", "--works", "3000", "--target", "另一公司", expect=2)
        self.cli("resume")
        self.assertEqual(load_json(self.work / DOSSIER), data)
        self.cli("build", expect=1)
        self.assertFalse(self.report.exists())

    @patch.dict(LIMITS, {k: (0, t) for k, (_, t) in LIMITS.items()})
    def test_strict_success_without_node_and_failed_rebuild(self):
        _, ledger = self.seed()
        with patch.dict(os.environ, {"PATH": ""}):
            state = self.cli("start", "--works", "3000")
            self.assertFalse(state["environment"]["tools"]["node"])
            status = self.cli("build")
        self.assertTrue(status["full_research_ready"])
        html = self.report.read_text(encoding="utf-8")
        self.assertIn('"views":["board","slice","trace","net"]', html)
        self.assertIn('id="networkExtra"', html)
        self.assertNotIn("ledger_version", html)
        self.assertIn("atlas:locate", html)
        ledger["rounds"].pop()
        save(self.work / LOG, ledger)
        result = self.cli("build", expect=1)
        self.assertFalse(result["report_current"])
        self.assertIn("missing_round", {r["code"] for r in result["problems"]})
        self.assertEqual(html, self.report.read_text(encoding="utf-8"))

    @patch.dict(LIMITS, {k: (0, t) for k, (_, t) in LIMITS.items()})
    def test_strict_layout_and_user_override(self):
        data, ledger = self.seed()
        self.cli("start", "--works", "3000")
        data["archives"].pop()
        save(self.work / DOSSIER, data)
        self.cli("build", expect=1)
        ledger["report_structure_override"] = {"user_instruction": "将两份档案合并", "reason": "沿用已有合并目录"}
        save(self.work / LOG, ledger)
        self.cli("build", "--views", "slice,net", "--view", "net")
        self.assertIn('"views":["slice","net"],"view":"net"', self.report.read_text(encoding="utf-8"))

    def test_limited_keeps_full_open_and_requires_read_answers(self):
        _, ledger = self.seed()
        self.cli("start", "--works", "3000", "--scope", "limited", expect=2)
        ledger["rounds"] = []
        save(self.work / LOG, ledger)
        self.cli("start", "--works", "3000", "--scope", "limited", "--scope-note", "只查合成材料 <修订版>")
        result = self.cli("build")
        self.assertEqual(result["status"], "built_limited")
        self.assertFalse(result["full_research_ready"])
        self.assertGreater(result["open_items"], 0)
        self.assertIn("只查合成材料 &lt;修订版&gt;", self.report.read_text(encoding="utf-8"))
        ledger["attempts"][0]["reading"] = "excerpt"
        save(self.work / LOG, ledger)
        self.cli("build", expect=1)

    def test_update_checks_previous(self):
        data, ledger = self.seed()
        ledger["mode"] = "update"
        ledger["baseline"] = {"reference": "previous.json", "as_of": "2002-01-01"}
        save(self.work / LOG, ledger)
        self.cli("start", "--works", "3000", "--scope", "update", expect=2)
        save(self.work / "previous.json", data)
        self.cli("start", "--works", "3000", "--scope", "update")
        self.assertFalse(self.cli("build")["full_research_ready"])
        data["archives"].pop()
        save(self.work / DOSSIER, data)
        self.assertIn("unexplained_removal", {x["code"] for x in self.cli("audit", expect=1)["problems"]})

    def test_existing_dossier_only_no_collector(self):
        self.assertFalse((self.work / "collection").exists())
        env = dict(os.environ, PATH="", PYTHONDONTWRITEBYTECODE="1")
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/build_report.py"),
            str(ROOT / "assets/example-data.json"), "--out", str(self.report)], cwd=self.work,
            env=env, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('id="ia-54k"', self.report.read_text(encoding="utf-8"))
        self.assertFalse((self.work / "collection").exists())

    def test_notice_groups_and_ignores_reordering_after_restart(self):
        state = {"notice": {"notice_id": "one", "revision": 0, "items": []}}
        first = [{"platform": p, "id": i, "state": "needs_login", "next_action": "在原客户端续登"}
                 for i,p in enumerate(("beta", "alpha", "beta"))]
        notice(state, first)
        self.assertEqual(len(state["notice"]["new_items"]), 2)
        notice(state, first[::-1])
        self.assertEqual((state["notice"]["action"], state["notice"]["revision"]), ("silent", 1))
        notice(state, [first[0]])
        self.assertEqual(state["notice"]["new_items"], [])
        notice(state, [])
        self.assertEqual(state["notice"]["action"], "close")
        self.assertEqual(state["notice"]["notice_id"], "one")

    def test_no_provider_keeps_local_route(self):
        plan = self.work / "tasks.json"
        save(plan, {"tasks": [{"id": "a", "platform": "zhihu", "command": "search"}]})
        result = self.cli("start", "--works", "3000", "--target", "模拟", "--manifest", plan, "--cn-skill", self.work / "absent")
        self.assertEqual(result["notice"]["action"], "create")
        self.assertEqual(self.cli("status")["notice"]["action"], "silent")
        source = self.work / "原件.txt"
        source.write_text("甲乙双方分别签订协议。", encoding="utf-8")
        self.assertEqual(self.cli("read", "--file", source)["material_routes"], {"read": 1})

    def test_intake_shell_excerpt_and_exact_mirrors(self):
        self.cli("start", "--works", "3000", "--target", "模拟")
        source = self.work / "材料.html"
        source.write_text("<nav>资料目录</nav><article><script>danger()</script></article><div>推荐</div>", encoding="utf-8")
        self.assertEqual(self.cli("read", "--file", source)["material_routes"], {"empty_shell": 1})
        source.write_text("<article>实际原文</article>", encoding="utf-8")
        for suffix in ("a", "b"):
            self.cli("read", "--file", source, "--url", "https://example.invalid/"+suffix)
        result = self.cli("read", "--file", source, "--content-scope", "snippet")
        self.assertEqual(len(load_json(self.work / INDEX)["items"]), 2)
        self.assertEqual(result["review_queue"][0]["origins"], 3)
        self.assertIn("summary_only", result["material_routes"])

    @patch.dict(LIMITS, {k: (0, t) for k, (_, t) in LIMITS.items()})
    def test_materials_gate_and_mutation(self):
        _, ledger = self.seed()
        self.cli("start", "--works", "3000")
        for attempt in ledger["attempts"][:3]:
            attempt["read_method"] = "host"
        raw = self.work / "s.txt"
        raw.write_text("合成原稿", encoding="utf-8")
        item = self.cli("read", "--file", raw, "--content-scope", "snippet")["review_queue"][0]
        ledger["attempts"][0].update(material_id=item["id"], read_method="text")
        save(self.work / LOG, ledger)
        self.assertIn("not_body", {e["code"] for e in self.cli("audit", expect=1)["problems"]})
        raw.write_text("已实读的合成登记", encoding="utf-8")
        original = self.cli("read", "--file", raw)["review_queue"][0]
        ledger["attempts"][0]["material_id"] = original["id"]
        save(self.work / LOG, ledger)
        self.cli("build")
        ledger["attempts"][1]["material_id"] = original["id"]
        save(self.work / LOG, ledger)
        self.assertIn("mirror_source", {e["code"] for e in self.cli("audit", expect=1)["problems"]})
        (self.work / original["path"]).write_bytes(b"changed")
        self.cli("build", expect=2)

    @patch.dict(LIMITS, {k: (0, t) for k, (_, t) in LIMITS.items()})
    def test_scan_requires_vision_and_page(self):
        _, ledger = self.seed()
        self.cli("start", "--works", "3000")
        for attempt in ledger["attempts"][:3]:
            attempt["read_method"] = "host"
        file = self.work / "scan.pdf"
        file.write_bytes(b"%PDF-1.5\nsynthetic\n%%EOF")
        with patch("material_review.shutil.which", return_value="test"), patch(
                "material_review.poppler", return_value=b"\x0c\x0c"):
            item = self.cli("read", "--file", file)["review_queue"][0]
        self.assertIn("vision", item["routes"])
        ledger["attempts"][0].update(material_id=item["id"])
        save(self.work / LOG, ledger)
        report = self.cli("audit", expect=1)
        self.assertTrue({"vision_reading", "vision_pages"} <= {x["code"] for x in report["problems"]})
        ledger["attempts"][0].update(read_method="vision", pages=[2])
        save(self.work / LOG, ledger)
        self.cli("audit")

    def test_receipt_links_hash_and_relative_path(self):
        root = self.work / "in"
        root.mkdir()
        source = root / "body.txt"
        raw = "合成正文".encode()
        source.write_bytes(raw)
        record = {"record_id": "one", "source_url": "https://example.invalid/1", "content_scope": "full",
                  "content_hash": digest(raw), "text": raw.decode(), "collection_status": "OK_FULL"}
        item = {"path": "body.txt", "sha256": digest(raw), "bytes": len(raw), "record_id": "one",
                "captured_at": "2001-01-02", "representation": "extracted_text", "origin_url": record["source_url"]}
        save(root / "materials.json", [item])
        (root / "evidence.jsonl").write_text(json.dumps(record)+"\n", encoding="utf-8")
        self.assertEqual(list(collection_files(root))[0][0], raw)
        for problem in (dict(path="../outside"),dict(bytes=1),dict(sha256="0"*64),dict(record_id="other")):
            save(root / "materials.json", [{**item, **problem}])
            with self.assertRaises(ValueError):
                list(collection_files(root))

    def test_decimal_typing_and_empty_fields(self):
        items = field_checks([{"name": "缺少", "projected": 0}, {"name": "留空", "raw": "—"},
            {"name": "零", "raw": 0}, {"name": "代码", "raw": "002300"},
            {"name": "同口径", "raw": "12345.67", "reported": "1.23", "scale": "10000"},
            {"name": "末尾精度", "raw": "12345.67", "reported": "1.2300", "scale": "10000"},
            {"name": "中点", "raw": "1.005", "reported": "1.01"},
            {"name": "大数", "raw": "9007199254740993", "reported": "9007199254740993.00"}])
        self.assertEqual([r["normalized"] for r in items[:4]], [None, None, 0, "002300"])
        self.assertEqual([r["amount_check"] for r in items[4:]], ["rounding", "different", "rounding", "equal"])
        self.assertEqual(items[4]["difference_raw_unit"], "45.67")

    def test_private_fields_and_injection(self):
        for sample in ({"cookie": "redacted"}, {"url": "https://example.invalid/?xsec_token=redacted"}):
            with self.assertRaises(ValueError):
                safe_inputs(sample)
        data, _ = self.seed()
        for private in ("collection_state", "material-index", "credential_refs"):
            save(self.work / DOSSIER, {**data, private: {}})
            with self.assertRaises(ValueError):
                build_report(self.work / DOSSIER, self.report, quiet=True)
        data["meta"]["title"] = "</script><script>unsafe()</script>"
        save(self.work / DOSSIER, data)
        build_report(self.work / DOSSIER, self.report, quiet=True)
        self.assertNotIn(data["meta"]["title"], self.report.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
