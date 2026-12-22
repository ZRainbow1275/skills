"""Offline regression cases for the research process contract. All records are synthetic."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from research_workbench import (FACETS, SURFACES, audit_research, find_embedded_ledgers,
                                init_ledger, main)


def synthetic_case(industry="制造"):
    product, audience = ("流量组件", "采购单位") if industry == "制造" else ("数字课程", "订阅学校")
    names = {"co": "样例" + industry + "公司", "per": "样例合伙人", "peer": "样例维护方", "item": product}
    source_ids = ["S1", "S2", "S3"]
    sources = [{"id": n, "title": "合成原件" + n, "kind": "first_party", "observed_at": "2002-01-01",
                "url": "https://example.invalid/" + n} for n in source_ids]
    entities = [{"id": k, "name": v, "type": t} for (k, v), t in
                zip(names.items(), ("company", "person", "company", "product"))]
    edges = [{"id": i, "from": a, "to": b, "type": typ, "label": label, "sources": [s]} for i, a, b, typ, label, s in (
        ("R1", "per", "co", "ownership", "直接持股", "S1"),
        ("R2", "per", "peer", "employment", "任维护负责人", "S2"),
        ("R3", "peer", "item", "operation", "受理维护", "S3"))]
    answers = ["登记文件将样例合伙人列为股东。", f"公司向{audience}交付{product}。",
               "股东还在有独立登记的样例维护方任职。", f"维护记录将{product}的维修交给维护方。",
               f"{audience}按交付验收单结算。", "归档的首次交付清单标明产品进入使用期的日期。",
               "合同将维护与日常交付分别列明。", "登记快照列明存续状态，裁判及监管公开记录另有查询范围。"]
    claim_sources = ["S1", "S2", "S2", "S3", "S2", "S2", "S3", "S1"]
    extra = [("合同附件载明产品编号及版次。", "S3"), ("原始设计署名为样例维护方。", "S3"),
             ("生产或编辑交付由样例维护方完成。", "S3"), ("权利文件列根公司为产品权利人。", "S2"),
             ("销售与发行由根公司签约。", "S2"), ("样例维护方按登记名称签订项目合同。", "S2"),
             ("出资协议已签署，接收方为根公司，形式为一笔直接出资。", "S1")]
    dossier = {"meta": {"root_id": "co", "core_ids": list(names)}, "entities": entities, "relationships": edges,
               "sources": sources, "claims": [{"id": f"C{i}", "text": ans, "locator": f"合成文件第{i + 1}行",
                                               "source_ids": [claim_sources[i]]} for i, ans in enumerate(answers)],
               "questions": [{"id": f"Q{i}", "question": name, "answer": answers[i], "claim_ids": [f"C{i}"]}
                             for i, name in enumerate(("治理", "交付", "关联", "产品", "结算", "发展", "团队", "公开记录"))]}
    dossier["claims"].extend({"id": f"C{i}", "text": statement, "locator": "合成协议各项签章及附件",
                              "source_ids": [sid]} for i, (statement, sid) in enumerate(extra, 8))
    ledger = init_ledger(dossier)
    ledger["scope"] = f"复核{industry}公司的交付、维护、付款关系与岗位责任"
    branches = {row["subject_id"]: row for row in ledger["branches"]}
    bids = {key: row["id"] for key, row in branches.items()}
    ledger["required_entity_ids"] = ["per"]
    for key, row in branches.items():
        row.update(status="resolved", claim_ids=["C0"] if key == "per" else ["C3"] if key in ("peer", "item") else ["C1"],
                   attempt_ids=["A1", "A2", "A3"], question_ids=list(ledger["question_ids"]),
                   result=names[key] + "在原始登记、签章或履约材料中的职责已按各面向列明",
                   reopen_when="出现新的登记、合同、版本或角色更正")
        facet_claims = {"co": ["C0", "C0", "C2", "C1"], "per": ["C0", "C2", None, "C2"],
                        "peer": ["C13", "C2", "C2", "C3"],
                        "item": ["C8", "C9", "C10", "C11", "C3", "C12", "C4", "C1"]}
        for facet, cid in zip(FACETS[row["kind"]], facet_claims[key]):
            row["facets"][facet] = ({"status": "resolved", "claim_ids": [cid]} if cid else
                                    {"status": "not_applicable", "reason": "同日完整股东表仅列一位出资人，本次没有共同出资人。"})
    found = {
        "S1": ("per", "股东"), "S2": ("peer", "维护机构"), "S3": ("item", "被维护的产品")
    }
    for idx, (sid, (target, role)) in enumerate(found.items(), 1):
        ledger["attempts"].append({"id": f"A{idx}", "route": ["registry", "procurement", "counterparty"][idx - 1],
                "source_id": sid, "origin_family": sid, "reading": "original", "target": "https://example.invalid/" + sid,
                "date": "2002-01-01", "query": names[target] + role, "result": "对应合成记录的具名关系",
                "locator": "责任栏第2行", "discoveries": [{"subject": names[target], "entity_id": target,
                            "role": role, "disposition": "branch", "branch_id": bids[target]}]})
    branches["peer"]["parent_id"] = bids["per"]
    branches["item"]["parent_id"] = bids["peer"]
    gap = dict(id="B-gap", parent_id="B0", subject="公开裁判及监管记录", anchor_id="co", path=[], kind="issue",
               priority="P1", priority_reason="关系到合同履行", question="是否存在影响交付的在办事件？",
               question_ids=["Q7"], trigger_source_ids=["S1"], status="public_gap", reason="按法人编号和期间在两类公开记录均未检出",
               attempt_ids=["A4", "A5"], claim_ids=[], facets={}, reopen_when="取得案号、决定书或新的主体名称")
    ledger["branches"].append(gap)
    for i, route in enumerate(["court", "regulator"], 4):
        ledger["attempts"].append(dict(id=f"A{i}", route=route, reading="no_hit", query="目标法人编号＋2001年度",
                  date="2002-01-01", target="https://example.invalid/" + route, origin_family=route, result="查询范围内未检出"))
    for key in ledger["directions"]:
        ledger["directions"][key] = {"status": "covered", "branch_ids": ["B0"]}
    ledger["directions"]["public_records"] = {"status": "public_gap", "branch_ids": ["B-gap"]}
    ledger["rounds"] = [
        {"phase": "discovery", "branch_ids": ["B0"], "attempt_ids": ["A1"], "result": "从登记发现股东"},
        {"phase": "expansion", "branch_ids": [bids["peer"]], "attempt_ids": ["A2"], "result": "按职务发现维护主体"},
        {"phase": "countercheck", "branch_ids": [bids["item"], "B-gap"], "attempt_ids": ["A3", "A4", "A5"],
         "alternative": "维护是否实际上由渠道或项目客户承担？", "result": "核对合同角色与公开争议范围"}]
    return dossier, ledger


def codes(dossier, ledger):
    report = audit_research(dossier, ledger, strict=True)
    return {x["code"] for x in report["errors"] + report["open_items"]}


class ResearchTests(unittest.TestCase):
    def test_two_industries_bounded_gap_and_inapplicable(self):
        for industry in ("制造", "教育出版"):
            d, l = synthetic_case(industry)
            self.assertEqual(codes(d, l), set(), industry)

    def test_star_and_blank_slots_never_clear_full_mode(self):
        d, _ = synthetic_case()
        d["entities"] = d["entities"][:2]
        d["relationships"] = d["relationships"][:1]
        d["meta"]["core_ids"] = ["co", "per"]
        d["claims"] = []
        for q in d["questions"]:
            q.update(answer="见目录", claim_ids=[])
        ledger = init_ledger(d)
        self.assertTrue(audit_research(d, ledger)["ok"])
        self.assertTrue({"missing_round", "open_priority", "question_answer", "question_claims"} <= codes(d, ledger))

    def test_full_question_structure_requires_explicit_user_instruction(self):
        d, l = synthetic_case()
        kept = {"Q0", "Q1", "Q2", "Q3", "Q4", "Q7"}
        d["questions"] = [q for q in d["questions"] if q["id"] in kept]
        l["question_ids"] = [q["id"] for q in d["questions"]]
        for branch in l["branches"]:
            branch["question_ids"] = [qid for qid in branch["question_ids"] if qid in kept]
        self.assertNotIn("question_structure_override", init_ledger(d))
        self.assertIn("question_scope", codes(d, l))
        l["question_structure_override"] = {"count": 6, "user_instruction": "按采购表中的六问逐项回答",
                                            "reason": "六项问题对应采购表的六项决定"}
        self.assertFalse(codes(d, l))
        l["question_structure_override"]["count"] = 7
        self.assertIn("question_scope", codes(d, l))
        l["question_structure_override"]["count"] = 6
        l["question_ids"].pop()
        self.assertIn("question_scope", codes(d, l))
        l["question_ids"].append("Q7")
        for field in ("user_instruction", "reason"):
            value = l["question_structure_override"].pop(field)
            self.assertIn("question_override", codes(d, l))
            l["question_structure_override"][field] = value

    def test_missing_key_branch_and_discovered_role(self):
        d, l = synthetic_case()
        l["branches"] = [b for b in l["branches"] if b.get("subject_id") != "per"]
        self.assertTrue({"unrouted_discovery", "missing_required_branch"} <= codes(d, l))
        d, l = synthetic_case()
        l["attempts"][1]["discoveries"][0].pop("disposition")
        self.assertIn("unrouted_discovery", codes(d, l))

    def test_capital_facets_and_nonapplicability(self):
        d, l = synthetic_case()
        row = dict(id="B-cap", parent_id="B0", subject="根公司的直接资本认购", subject_id="co", anchor_id="co",
                   path=[], kind="capital", priority="P1", priority_reason="解释资本款归属", question="款项由谁接收？",
                   question_ids=["Q0"], trigger_source_ids=["S1"], claim_ids=["C14"], attempt_ids=["A1"],
                   status="resolved", result="认购主体与接收方按原件登记", reopen_when="公布交割或收款材料",
                   facets={k: {"status": "resolved", "claim_ids": ["C14"]} for k in FACETS["capital"]})
        l["branches"].append(row)
        row["facets"]["vehicle_governance"] = {"status": "not_applicable", "reason": "直接认购协议列明付款方与接收方；交易未使用中间载体。"}
        self.assertFalse(codes(d, l))
        del row["facets"]["instrument_stage"]
        self.assertIn("missing_facet", codes(d, l))

    def test_broken_path_and_unread_source(self):
        d, l = synthetic_case()
        next(b for b in l["branches"] if b.get("subject_id") == "item")["path"] = ["R3"]
        self.assertIn("branch_path", codes(d, l))
        d, l = synthetic_case()
        d["sources"] = d["sources"][1:]
        self.assertIn("attempt_source", codes(d, l))
        d, l = synthetic_case()
        l["attempts"][2]["reading"] = "excerpt"
        self.assertIn("claim_unread", codes(d, l))
        self.assertIn("path_unread", codes(d, l))

    def test_reposts_do_not_close_a_gap(self):
        d, l = synthetic_case()
        d["sources"].append(dict(id="copy", url="https://example.invalid/copy", origin_id="S1", kind="media"))
        for idx, source, reading in ((3, "S1", "original"), (4, "copy", "reproduction")):
            l["attempts"][idx].update(source_id=source, reading=reading, locator="第2段",
                                      discoveries=[], origin_family="S1")
        self.assertIn("gap_routes", codes(d, l))
        l["attempts"][4]["origin_family"] = "false_independence"
        self.assertTrue({"gap_routes", "origin_family"} <= codes(d, l))

    def test_distinct_original_records_with_internal_source_links(self):
        d, l = synthetic_case()
        for idx, sid, kind in ((3, "court-doc", "court"), (4, "regulator-doc", "official")):
            d["sources"].append(dict(id=sid, title="合成公共原件", url="#source-" + sid,
                                     kind=kind, observed_at="2002-01-01"))
            l["attempts"][idx].update(source_id=sid, reading="original", locator="公布范围说明",
                                      target="provided/" + sid + ".txt", discoveries=[], origin_family=sid)
        self.assertFalse(codes(d, l))
        l["attempts"][4]["target"] = l["attempts"][3]["target"]
        self.assertIn("gap_routes", codes(d, l))

    def test_correction_and_leak(self):
        d, l = synthetic_case()
        l["branches"][0]["trigger_source_ids"] = ["S1"]
        l["corrections"] = [dict(id="U1", kind="error", source_id="S1", branch_id="B0", claim_ids=["C0"],
                       result="登记资料修正职务", reviewed=sorted(SURFACES), stale_phrases=["样例合伙人担任总经理"])]
        self.assertFalse(codes(d, l))
        d["entities"][1]["summary"] = "样例合伙人担任总经理"
        self.assertIn("stale_correction", codes(d, l))
        d["extra"] = {"nested": l}
        self.assertEqual(find_embedded_ledgers(d), ["$.extra.nested"])
        self.assertIn("embedded_ledger", codes(d, l))
        d["extra"] = {"nested": json.dumps(l)}
        self.assertEqual(find_embedded_ledgers(d), ["$.extra.nested"])
        del d["extra"]
        l["corrections"][0]["reviewed"].remove("network")
        self.assertIn("correction_surfaces", codes(d, l))

    def test_update_can_focus_and_init_never_overwrites(self):
        d, l = synthetic_case()
        l.update(mode="update", question_ids=["Q0"], baseline={"reference": "合成旧稿 v1", "as_of": "2001-12-31"})
        l["branches"] = [l["branches"][0]]
        l["branches"][0]["question_ids"] = ["Q0"]
        l["attempts"] = l["attempts"][:3]
        for a in l["attempts"]:
            a["discoveries"] = []
        l["required_entity_ids"] = []
        l["rounds"] = [
            dict(phase="expansion", branch_ids=["B0"], attempt_ids=["A1"], result="复查登记"),
            dict(phase="countercheck", branch_ids=["B0"], attempt_ids=["A2"],
                 alternative="核对旧称是否同一法人", result="核对事件有效日期")]
        for direction in l["directions"]:
            l["directions"][direction] = {"status": "unchanged", "reason": "本次只更新根主体登记"}
        l["directions"]["identity"] = {"status": "covered", "branch_ids": ["B0"]}
        self.assertFalse(codes(d, l))
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            p = Path(folder) / "research-ledger.json"
            self.assertEqual(main(["init", "--root-id", "co", "--ledger", str(p)]), 0)
            original = p.read_bytes()
            self.assertEqual(main(["init", "--root-id", "changed", "--ledger", str(p)]), 2)
            self.assertEqual(p.read_bytes(), original)
            self.assertEqual(json.loads(original)["root_id"], "co")

    def test_malformed_roots_and_logs_return_diagnostics(self):
        d, l = synthetic_case()
        for bad in ([], None, "legacy"):
            self.assertFalse(audit_research(d, bad, strict=True)["ok"])
        for bad in ([], {}, None):
            d["meta"]["root_id"] = bad
            self.assertIn("root_mismatch", codes(d, l))
        d, l = synthetic_case()
        l["attempts"] = [None, []]
        l["rounds"] = {}
        self.assertTrue({"array", "object", "reference"} <= codes(d, l))


if __name__ == "__main__":
    unittest.main()
