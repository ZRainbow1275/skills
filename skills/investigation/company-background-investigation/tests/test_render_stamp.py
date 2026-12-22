"""Offline report freshness checks. Never alter the installed renderer for a test."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import investigation_run as run
import test_investigation_run as pipeline
from coverage_gate import LIMITS, REGISTER
from material_review import load_json, save


class RenderStampTests(unittest.TestCase):
    cli = pipeline.PipelineTests.cli

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.state = self.work / run.STATE
        self.html = self.work / run.REPORT
        data, ledger = pipeline.complete_case()
        save(self.work / run.DOSSIER, data)
        save(self.work / run.LOG, ledger)
        provider = patch.object(run, "call_provider", side_effect=AssertionError("unexpected collection"))
        provider.start()
        self.addCleanup(provider.stop)

    def limited_build(self):
        self.cli("start", "--works", "1", "--scope", "limited", "--scope-note", "核对合成材料")
        result = self.cli("build")
        self.assertTrue(result["report_current"])
        self.assertFalse(result["full_research_ready"])
        self.assertEqual(result["report_stale_reasons"], [])
        stamp = load_json(self.state)["report"]["renderer_sha256"]
        self.assertRegex(stamp, r"^[a-f0-9]{64}$")
        self.assertNotIn(stamp, self.html.read_text(encoding="utf-8"))

    def stale(self, *reasons):
        result = self.cli("status")
        self.assertFalse(result["report_current"])
        self.assertCountEqual(result["report_stale_reasons"], reasons)
        return result["next_action"]

    def test_renderer_tracks_templates_atlas_and_generators_only(self):
        root = self.work / "renderer"
        tracked = ("assets/report.html", "assets/report.css", "assets/spotlight.js",
                   "assets/atlas/fragment.html", "assets/atlas/style.css", "assets/atlas/net.js",
                   "scripts/build_report.py", "scripts/company_page.py", "scripts/report_register.py",
                   "scripts/build_workbench.py", "scripts/atlas_model.py")
        with patch.object(run, "ROOT", root):
            before = run.renderer_sha256()
            for name in tracked:
                with self.subTest(name=name):
                    path = root / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(b"v1")
                    added = run.renderer_sha256()
                    self.assertNotEqual(before, added)
                    path.write_bytes(b"v2")
                    before = run.renderer_sha256()
                    self.assertNotEqual(added, before)
            for name in ("assets/example-report.html", "assets/example.css", "assets/atlas/example.js",
                         "scripts/compare_access.py", "SKILL.md"):
                (root / name).write_bytes(b"ignored")
            self.assertEqual(before, run.renderer_sha256())
            (root / "assets/atlas/net.js").unlink()
            self.assertNotEqual(before, run.renderer_sha256())

    def test_renderer_upgrade_and_unsigned_legacy_case_rebuild_offline(self):
        self.limited_build()
        state = load_json(self.state)
        del state["report"]["renderer_sha256"]
        del state["requested_works"]
        save(self.state, state)
        self.assertIn("无需重新采集", self.stale("renderer_missing"))
        self.assertEqual(load_json(self.state), state)
        self.cli("collect", expect=2)
        self.assertTrue(self.cli("build")["report_current"])
        with patch.object(run, "renderer_sha256", return_value="a" * 64):
            action = self.stale("renderer_changed")
            self.assertIn("build", action)
            self.assertIn("无需重新采集", action)
            self.assertTrue(self.cli("build")["report_current"])
            self.assertEqual(load_json(self.state)["report"]["renderer_sha256"], "a" * 64)

    def test_optional_inputs_added_edited_removed_and_other_changes(self):
        self.limited_build()
        for name in ("story.json", "calculation-checks.json"):
            path = self.work / name
            save(path, {})
            self.assertIn("audit", self.stale("inputs_changed"))
            self.assertTrue(self.cli("build")["report_current"])
            path.write_bytes(b"{}  ")
            self.stale("inputs_changed")
            path.unlink()
            self.stale("inputs_changed")
            self.cli("build")
        for name in (run.DOSSIER, run.LOG, REGISTER):
            with self.subTest(name=name):
                path = self.work / name
                original = path.read_bytes() if path.exists() else b""
                path.write_bytes(original + b"\n")
                self.stale("inputs_changed")
                with patch.object(run, "renderer_sha256", return_value="b" * 64):
                    self.stale("inputs_changed", "renderer_changed")
                path.write_bytes(original)
                self.assertTrue(self.cli("status")["report_current"])
        self.html.write_bytes(b"edited")
        self.stale("output_changed")
        self.html.unlink()
        self.stale("output_missing")

    def test_stage_and_rejected_rebuild_cannot_refresh_a_full_report(self):
        self.cli("start", "--works", "3000")
        self.cli("stage", expect=1)
        self.assertNotIn("report", load_json(self.state))
        with patch.dict(LIMITS, {key: (0, goal) for key, (_, goal) in LIMITS.items()}):
            self.assertTrue(self.cli("build")["full_research_ready"])
        old = load_json(self.state)["report"]
        with patch.object(run, "renderer_sha256", return_value="c" * 64):
            self.stale("renderer_changed", "coverage_incomplete")
            self.assertFalse(self.cli("build", expect=1)["can_build"])
            self.assertEqual(load_json(self.state)["report"], old)


if __name__ == "__main__":
    unittest.main()
