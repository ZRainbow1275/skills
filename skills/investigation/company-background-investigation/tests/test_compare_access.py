"""Offline paired collections. No platform, browser or user data is used."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from compare_access import compare, main


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def change(path, **fields):
    data = json.loads(path.read_bytes())
    data.update(fields)
    path.write_bytes(encode(data))


def sample(root, name, items, *, status="bounded", args=None, depth=1, host=False,
           platform="zhihu", day=None, controls=None, modify=None):
    """Make a small native-shaped archive, including task, receipt and original hashes."""
    folder = root / name
    for sub in ("receipts", "archive"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    task = dict(id=name, platform=platform, command="search", args=args or {"query": "虚构样本"})
    fp = sha(encode(task))
    task["max_pages"] = depth
    at = "2026-01-%02dT04:00:00Z" % (day or (1 if name == "a" else 2))
    records = []
    for i, (source, scope, text) in enumerate(items, 1):
        row = dict(record_id=name + str(i), platform=platform, source_id=source,
                   source_url="https://example.org/secret?mid=1&utm_source=" + str(i),
                   title="内部标题", author="内部作者", captured_at=at, route="ui" if host else "opencli:zhihu/search",
                   content_scope=scope, text=text, content_hash=sha(text.encode()) if text else None,
                   collection_status={"full": "OK_FULL", "snippet": "SEARCH_SNIPPET",
                                      "metadata": "INDEX_ONLY", "partial": "OK_PARTIAL"}[scope],
                   citation_locator=f"data[{i}]", query_context=dict(task_id=name, page=1, arguments=task["args"]))
        records.append(row)
    raw = encode({"data": records})
    path = "archive/" + sha(raw) + ".json"
    (folder / path).write_bytes(raw)
    obs = (dict(route="host_import") if host else
           dict(adapter=dict(access="read", browser=True, site=platform, name="search"), exit_code=0))
    receipt = dict(attempt=1, page=1, records=records, request_id="request-" + name,
                   observed=obs, captured_at=at, more=False if status in ("done", "empty") else None,
                   fingerprint=fp, total=0 if status == "empty" else None,
                   files=[dict(path=path, sha256=sha(raw), bytes=len(raw))])
    if modify:
        modify(receipt)
    stamp = dict(name=name + "-00001.json", sha256=sha(encode(receipt)))
    (folder / "receipts" / stamp["name"]).write_bytes(encode(receipt))
    job = dict(task=task, fingerprint=fp, state=status, attempts=[stamp])
    (folder / "checkpoint.json").write_bytes(encode(dict(runtime="2.1.0", jobs={name: job})))
    state = dict(id=name, platform=platform, command="search", state=status, records=len(records),
                 completed_pages=1, observed_evidence="receipts/" + stamp["name"], total=receipt["total"])
    (folder / "collection_state.json").write_bytes(encode(dict(tasks=[state])))
    (folder / "evidence.jsonl").write_bytes(b"".join(encode(dict(r, same_as=[])) for r in records))
    access = dict(login="logged_out" if name == "a" else "logged_in", verified_by="platform_ui",
                  environment="private-browser-A", sort="default", time_window="all", receipt_sha256=stamp["sha256"])
    access.update(controls or {})
    (folder / "access.json").write_bytes(encode(dict(tasks={name: access})))
    return folder


class AccessTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.items = [("private-source", "snippet", "摘要")]
        self.before = sample(self.root, "a", self.items)
        self.after = sample(self.root, "b", self.items)

    def check(self, reason=None):
        report = compare(self.before, self.after, "a", "b")
        if reason:
            self.assertIn(reason, report["reasons"], report)
            self.assertIsNone(report["delta"])
        else:
            self.assertTrue(report["comparable"], report)
        return report

    def visible_sample(self, name, *, n=0, capture="首批", status=None, claimed=None,
                       login=None, edit=None):
        login = login or ("logged_out" if name == "a" else "logged_in")

        def mark(receipt):
            for item in receipt["records"]:
                item["query_context"].update(login=login, capture=capture)
                item["content_kind"] = "answer"
            if edit:
                edit(receipt["records"][1:])
            page = receipt["records"][0]
            page.update(content_kind="visible_search_page", excerpt="页面记录",
                        metrics=dict(visible_count=n if claimed is None else claimed))
            page["query_context"]["surface_status"] = status or ("visible" if n else "empty_with_login")
        items = [("page", "metadata", "")] + [(str(i), "snippet", "摘录") for i in range(n)]
        return sample(self.root, name, items, host=True, modify=mark, controls=dict(login=login))

    def repeat(self):
        report = compare(self.before, self.after, "a", "b", repeat_login=True)
        self.assertEqual(report["mode"], "repeat_login")
        self.assertIsNone(report["delta"])
        self.assertEqual(report["comparable"], report["stability"] is not None)
        return report

    def test_repeat_login_visible_sources_and_topics(self):
        def edit(rows):
            rows[0].update(source_id="11", source_url="https://www.zhihu.com/question/7/answer/11?x=1")
            rows[1].update(source_id="12")
            rows[1]["query_context"]["question_id"] = 7
            rows[2].update(content_kind="article", source_id="11", source_url="https://zhuanlan.zhihu.com/p/11")

        def edit_again(rows):
            edit(rows)
            rows[1].update(source_id="13")
            rows[1]["query_context"]["question_id"] = "8"

        self.visible_sample("a", n=3, login="logged_in", edit=edit)
        self.visible_sample("b", n=3, edit=edit_again)
        self.check("before.login_unverified")
        report = self.repeat()
        self.assertEqual(report["before"]["counts"]["topics"], 2)
        self.assertEqual(report["after"]["counts"]["topics"], 3)
        metrics = report["stability"]
        self.assertEqual(metrics["sources"], dict(added=1, lost=1, retained=2, union=4, jaccard=0.5,
                                                   net=0, added_lines=[3], lost_lines=[3]))
        self.assertEqual(metrics["topics"]["jaccard"], 2 / 3)
        self.assertIsNone(metrics["bodies"]["jaccard"])
        self.assertNotIn("zhihu.com", json.dumps(report))

    def test_repeat_unknown_and_conflicting_question(self):
        self.visible_sample("a", n=1, login="logged_in")
        self.visible_sample("b", n=1)
        report = self.repeat()
        self.assertIsNone(report["stability"]["topics"])
        self.assertEqual(report["stability"]["sources"]["jaccard"], 1)

        def conflict(rows):
            rows[0]["source_url"] = "https://www.zhihu.com/question/7/answer/11"
            rows[0]["query_context"]["question_id"] = "8"

        self.visible_sample("b", n=1, edit=conflict)
        self.assertIn("after.question_id_conflict", self.repeat()["reasons"])

    def test_repeat_both_logins_and_controls_required(self):
        self.assertIn("before.login_unverified", self.repeat()["reasons"])
        sample(self.root, "a", self.items, controls=dict(login="logged_in"))
        for reason, kwargs in (
            ("after.login_unverified", dict(controls=dict(login="logged_out"))),
            ("after.login_unverified", dict(controls=dict(receipt_sha256="stale"))),
            ("arguments_mismatch", dict(args={"query": "另一关键词"})),
            ("platform_mismatch", dict(platform="weibo")),
            ("time_order_unverified", dict(day=1)),
            ("reused_receipt", dict(modify=lambda p: p.update(request_id="request-a"))),
        ):
            with self.subTest(reason=reason):
                sample(self.root, "b", self.items, **kwargs)
                self.assertIn(reason, self.repeat()["reasons"])

    def test_repeat_cli_excludes_guest_delta(self):
        sample(self.root, "a", self.items, controls=dict(login="logged_in"))
        for expected in (0, 1, 2):
            if expected == 1:
                change(self.after / "receipts/b-00001.json", page=3)
            if expected == 2:
                (self.after / "checkpoint.json").unlink()
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                code = main(["--repeat-login", "--before", str(self.before), "--after", str(self.after),
                             "--task", "a", "--after-task", "b"])
            self.assertEqual(code, expected)
            report = json.loads(stream.getvalue())
            self.assertEqual(report["mode"], "repeat_login")
            self.assertIsNone(report["delta"])
            self.assertEqual(report["stability"] is not None, code == 0)

    def test_visible_guest_marker_excluded(self):
        self.before, self.after = self.visible_sample("a"), self.visible_sample("b", n=3)
        r = self.check()
        self.assertEqual(r["before"]["counts"]["sources"], 0)
        self.assertEqual(r["before"]["counts"]["duplicate_sources"], 0)
        self.assertEqual(r["after"]["counts"]["sources"], 3)
        self.assertEqual(r["delta"]["sources"]["added_lines"], [2, 3, 4])
        self.assertEqual(r["after"]["scope"], "visible_content_only")

    def test_visible_block_is_not_guest_zero(self):
        self.before = self.visible_sample("a", status="network_error")
        self.after = self.visible_sample("b", n=1)
        self.check("before.unverified_guest_view")

    def test_no_signed_in_page_as_guest_zero(self):
        self.before, self.after = self.visible_sample("a"), self.visible_sample("b")
        self.check("after.unverified_guest_view")

    def test_disallow_different_visible_filters(self):
        self.before, self.after = self.visible_sample("a"), self.visible_sample("b", n=1, capture="两页")
        self.check("capture_mismatch")

    def test_visible_count_checks_receipt(self):
        self.before, self.after = self.visible_sample("a"), self.visible_sample("b", n=3, claimed=8)
        self.check("after.invalid_visibility_sample")

    def test_body_upgrade_reposts_duplicates_and_provenance(self):
        sample(self.root, "a", self.items + [("lost", "full", "旧文"), ("lost", "full", "旧文")],
               host=True, modify=lambda p: p.update(duplicates=2, rows_returned=5))
        sample(self.root, "b", [("private-source", "full", "正文 内容"), ("new", "full", "正文\n内容"),
                                ("new", "partial", "片段")], host=True)
        report = self.check()
        self.assertEqual(report["before"]["counts"]["adapter_duplicates"], 2)
        self.assertEqual(report["after"]["counts"]["duplicate_sources"], 1)
        self.assertEqual(report["after"]["counts"]["duplicate_bodies"], 1)
        self.assertEqual(report["delta"]["sources"],
                         dict(added=1, lost=1, retained=1, net=0, added_lines=[2], lost_lines=[2]))
        self.assertEqual(report["delta"]["full_sources"]["added"], 2)
        self.assertEqual(report["delta"]["bodies"]["added"], 1)
        for secret in ("example.org", "private", "内部", "正文", "虚构样本", "request-"):
            self.assertNotIn(secret, json.dumps(report, ensure_ascii=False))

    def test_url_fallback_and_real_zero(self):
        sample(self.root, "a", [], status="empty")
        sample(self.root, "b", [(None, "metadata", ""), (None, "metadata", "")])
        self.assertEqual(self.check()["delta"]["sources"]["added"], 1)
        sample(self.root, "a", [], status="done")
        self.check("before.empty_unconfirmed")

    def test_empty_without_receipt_is_unmeasured(self):
        sample(self.root, "a", [], status="empty")
        path = self.before / "checkpoint.json"
        data = json.loads(path.read_bytes())
        data["jobs"]["a"]["attempts"] = []
        path.write_bytes(encode(data))
        self.assertIsNone(self.check("before.no_receipt")["before"]["counts"])

    def test_unverified_login_and_missing_or_stale_proof(self):
        for controls in ({"login": "logged_out"}, {"verified_by": "flag"}, {"receipt_sha256": "stale"}):
            sample(self.root, "b", self.items, controls=controls)
            self.assertIsNone(self.check("after.login_unverified")["after"]["counts"])
        (self.after / "access.json").unlink()
        self.check("after.login_unverified")

    def test_controls_and_observation_order(self):
        for key, value in (("sort", "latest"), ("time_window", "2025"), ("environment", "other")):
            sample(self.root, "b", self.items, controls={key: value})
            self.check(key + "_mismatch")
        for key, kwargs in (("arguments_mismatch", dict(args={"query": "其他"})),
                            ("platform_mismatch", dict(platform="weibo")),
                            ("max_pages_mismatch", dict(depth=2)), ("route_mismatch", dict(host=True)),
                            ("time_order_unverified", dict(day=1))):
            with self.subTest(key=key):
                sample(self.root, "b", self.items, **kwargs)
                self.check(key)

    def test_blocked_public_or_partial_not_zero(self):
        for status in ("needs_login", "needs_connector", "verification_required", "ready"):
            sample(self.root, "a", [], status=status)
            self.assertIsNone(self.check("before.blocked")["before"]["counts"])
        sample(self.root, "a", self.items, modify=lambda p: p["observed"]["adapter"].update(browser=False))
        self.check("before.no_session_route")
        sample(self.root, "a", self.items, status="partial", depth=2)
        self.check("before.incomplete_depth")

    def test_receipts_evidence_archive_and_scope(self):
        receipt = self.after / "receipts" / "b-00001.json"
        receipt.unlink()
        self.check("after.invalid_or_missing_evidence")
        sample(self.root, "b", self.items)
        change(receipt, request_id="other")
        self.check("after.receipt_changed")
        sample(self.root, "b", self.items)
        change(self.after / "evidence.jsonl", title="改过的标题")
        self.check("after.evidence_mismatch")
        sample(self.root, "b", self.items)
        next((self.after / "archive").iterdir()).write_bytes(b"changed")
        self.check("after.invalid_or_missing_evidence")
        sample(self.root, "b", [("b", "full", "   ")])
        self.check("after.unverified_body")

    def test_two_pages_and_earlier_receipt_binding(self):
        for name in ("a", "b"):
            folder = sample(self.root, name, self.items, depth=2)
            receipts = folder / "receipts"
            page = json.loads((receipts / f"{name}-00001.json").read_bytes())
            page.update(page=2, attempt=2, request_id=f"{name}-2")
            row = page["records"][0]
            row.update(record_id=f"{name}-2", source_id="next")
            row["query_context"]["page"] = 2
            raw = encode({"data": [row]})
            path = "archive/" + sha(raw) + ".json"
            (folder / path).write_bytes(raw)
            page["files"] = [dict(path=path, bytes=len(raw), sha256=sha(raw))]
            with (folder / "evidence.jsonl").open("ab") as stream:
                stream.write(encode(row))
            stamp = dict(name=f"{name}-00002.json", sha256=sha(encode(page)))
            (receipts / stamp["name"]).write_bytes(encode(page))
            for filename, branch in (("checkpoint.json", "jobs"), ("access.json", "tasks"),
                                     ("collection_state.json", "tasks")):
                file = folder / filename
                data = json.loads(file.read_bytes())
                target = data[branch]
                if filename == "checkpoint.json":
                    target[name]["attempts"].append(stamp)
                elif filename == "access.json":
                    target[name]["receipt_sha256"] = stamp["sha256"]
                else:
                    target[0].update(completed_pages=2, records=2, observed_evidence="receipts/" + stamp["name"])
                file.write_bytes(encode(data))
        self.assertEqual(self.check()["delta"]["sources"]["retained"], 2)
        change(self.before / "receipts/a-00001.json", page=2)
        self.check("before.receipt_changed")

    def test_contradictory_context_owner_or_reused_request(self):
        def conflicting(p):
            p["records"][0]["query_context"].update(login="logged_out")

        sample(self.root, "b", self.items, modify=conflicting)
        self.check("after.context_conflict")
        sample(self.root, "b", self.items, modify=lambda p: p.update(request_id="request-a"))
        self.check("reused_receipt")
        sample(self.root, "b", self.items)
        path = self.after / "checkpoint.json"
        checkpoint = json.loads(path.read_bytes())
        checkpoint["jobs"]["b"]["owner"] = "different-browser"
        path.write_bytes(encode(checkpoint))
        self.check("owner_mismatch")

    def test_cli_result_codes_and_redaction(self):
        for expected in (0, 1, 2):
            if expected == 1:
                (self.before / "access.json").unlink()
            if expected == 2:
                (self.before / "checkpoint.json").write_text("sensitive error", encoding="utf-8")
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                code = main(["--before", str(self.before), "--after", str(self.after), "--task", "a",
                             "--after-task", "b"])
            self.assertEqual(code, expected)
            self.assertEqual(json.loads(stream.getvalue())["comparable"], code == 0)
            self.assertNotIn("sensitive", stream.getvalue())


if __name__ == "__main__":
    unittest.main()
