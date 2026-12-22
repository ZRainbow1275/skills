#!/usr/bin/env python3
"""公司调查入口。按需采集，分开管理材料、实际核读记录和公开报告。"""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
from uuid import uuid4

from build_report import build_report
from coverage_gate import coverage, blockers, fingerprint
from build_workbench import VIEWS
from material_review import (INDEX, check_readings, collection_files, digest, field_checks,
                             index_materials, local_files, relative_file, safe_inputs, save)
from research_workbench import audit_research, find_embedded_ledgers, init_ledger, text_value
from validate_dossier import load_json, validate_dossier

ROOT = Path(__file__).resolve().parent.parent
STATE, DOSSIER, LOG = "investigation-state.json", "dossier.json", "research-ledger.json"
REPORT = "company-report.html"
RENDER_INPUTS = (DOSSIER, LOG, "calculation-checks.json", "story.json")
RENDER_SCRIPTS = ("build_report.py", "company_page.py", "report_register.py", "build_workbench.py",
                  "atlas_model.py", "coverage_gate.py", "validate_dossier.py", "material_review.py")
PROVIDER = "research-cn-platforms"
DRIVER = "opencli_access.py"
LOCAL_ROUTE = "已有文件可用 read 直接核读。继续查获准的公司原件、监管披露和交易对方。"


def renderer_sha256():
    """Bind a build to portable renderer paths and bytes, never timestamps or sample reports."""
    assets = ROOT / "assets"
    paths = [p for p in (*assets.glob("*"), *(assets / "atlas").rglob("*"))
             if p.suffix.lower() in {".html", ".css", ".js"} and not p.name.lower().startswith("example")]
    paths.extend(ROOT / "scripts" / name for name in RENDER_SCRIPTS)
    files = {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in paths if p.is_file()}
    return digest(json.dumps(files, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def report_inputs(work):
    # Including only present files makes an optional file's arrival or removal a change.
    return {name: digest((work / name).read_bytes()) for name in RENDER_INPUTS if (work / name).is_file()}


def report_stale_reasons(work, report):
    if not report:
        return ["not_built"]
    reasons = []
    if not report.get("renderer_sha256"):
        reasons.append("renderer_missing")
    elif report["renderer_sha256"] != renderer_sha256():
        reasons.append("renderer_changed")
    if report.get("register") != fingerprint(work) or report.get("inputs") != report_inputs(work):
        reasons.append("inputs_changed")
    if report.get("path") != REPORT or not (work / REPORT).is_file():
        reasons.append("output_missing")
    elif digest((work / REPORT).read_bytes()) != report.get("sha256"):
        reasons.append("output_changed")
    return reasons


def find_provider(explicit=None):
    """Use a named installation or a sibling skill. Never recurse through the machine."""
    supplied = explicit or os.environ.get("CN_SKILL")
    if supplied:
        candidates = [Path(supplied).expanduser()]
    else:
        candidates = [ROOT.parent / PROVIDER, *sorted(ROOT.parent.glob("skill-*"))]
        found = shutil.which(DRIVER)
        if found:
            candidates.append(Path(found).resolve().parent.parent)
    for folder in candidates:
        entry, script = folder / "SKILL.md", folder / "scripts" / DRIVER
        if not entry.is_file() or not script.is_file():
            continue
        with entry.open(encoding="utf-8-sig") as stream:
            header = stream.read(4096).split("\n---", 1)[0]
        if re.search(r"(?m)^name:\s*[\"']?research-cn-platforms[\"']?\s*$", header):
            return script.resolve()
    return None


def notice(state, items):
    prior = state["notice"]
    # JSON object order may change on a process restart. One login can unlock
    # several tasks, so a new task on the same platform is not another request.
    unique = {(i.get("platform", ""), i["state"]): i["next_action"] for i in items}
    items = [{"platform": platform, "state": code, "next_action": unique[platform, code]}
             for platform, code in sorted(unique)]
    prior["new_items"] = [item for item in items if item not in prior["items"]]
    if items == prior["items"]:
        prior["action"] = "silent"
        return
    action = "close" if not items else "update" if prior["items"] else "create"
    prior.update(items=items, action=action, revision=prior["revision"] + 1)


def call_provider(driver, op, args, manifest):
    # Keep all machine-specific locations out of the saved case. No shell, login data or raw stderr.
    cmd = [sys.executable, "-B", "-X", "utf8", str(driver), op]
    for flag in ("cache_dir", "package"):
        value = getattr(args, flag, None)
        if value:
            cmd.extend(["--" + flag.replace("_", "-"), str(value.resolve())])
    if op in {"collect", "resume", "plan"}:
        cmd.extend(["--out-dir", str(args.work / "collection")])
        if manifest:
            cmd.extend(["--manifest", str(manifest.resolve())])
        if args.capabilities:
            cmd.extend(["--capabilities", str(args.capabilities.resolve())])
        if op != "plan" and args.page_budget is not None:
            cmd.extend(["--page-budget", str(args.page_budget)])
        for task in getattr(args, "review_task", []):
            cmd.extend(["--review-task", task])
    result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, check=False)
    try:
        payload = json.loads(result.stdout)
    except ValueError:
        payload = {}
    if not isinstance(payload, dict) or not payload.get("status") or (result.returncode and
            not (op == "setup" and payload["status"] == "needs_setup")):
        why = payload.get("reason") if isinstance(payload, dict) else None
        code = why if isinstance(why, str) and re.fullmatch(r"[a-z0-9_]{1,80}", why) else "check_input_or_runtime"
        raise ValueError(f"采集端 {op} 失败（{code}），核对清单、锁版配置及任务锁。{LOCAL_ROUTE}")
    return payload


def preflight(state, args, driver):
    caps = load_json(args.capabilities) if args.capabilities else {}
    if not isinstance(caps, dict):
        raise ValueError("能力文件应为对象")
    safe_inputs(caps)
    state["environment"] = {
        "python": sys.version.split()[0], "local_report": True, "collector": bool(driver),
        "tools": {key: bool(shutil.which(key)) for key in ("node", "npm", "pdftotext", "pdftoppm")},
        "host": {key: caps.get(key) if type(caps.get(key)) is bool else None
                 for key in ("public_http", "search", "browser", "opencli_bridge", "ocr")},
    }
    if args.manifest:
        plan = load_json(args.manifest)
        safe_inputs(plan)
        if not isinstance(plan, dict) or not isinstance(plan.get("tasks"), list) or not plan["tasks"]:
            raise ValueError("采集计划需要非空 tasks 数组")


def work_budget(state, work):
    limit = state.get("requested_works")
    if type(limit) is not int or limit <= 0:
        raise ValueError("请先让用户明确本公司采集多少篇去重全文，再用 start --works 正整数 登记")
    if not (work / "reading-register.jsonl").is_file():
        return limit
    result = coverage(work, load_json(work / DOSSIER), load_json(work / LOG))
    return max(0, limit - result["metrics"]["works"]["actual"])


def collect(state, args):
    if not work_budget(state, args.work):
        return {"status": "collection_complete", "next_action": "已达用户指定篇数，停止新增采集，按实核证和验收。"}
    driver = find_provider(args.cn_skill)
    preflight(state, args, driver)
    work = args.work
    plan_file = work / "collection-plan.json"
    manifest = args.manifest or (plan_file if plan_file.exists() else None)
    if not manifest and not (work / "collection/collection_state.json").exists():
        if args.command == "collect" or args.setup:
            raise ValueError("先用 --manifest 给出本案需要的只读任务")
        notice(state, [])
        return {}
    if not driver:
        notice(state, [{"state": "collector_missing", "next_action":
                        "启用 research-cn-platforms 或用 --cn-skill 指定安装目录。"}])
        state["collection"] = {"status": "blocked", "tasks": []}
        return {}
    if manifest:
        safe_inputs(load_json(manifest))
    doctor = call_provider(driver, "doctor", args, None)
    if args.setup and doctor["status"] != "ready":
        # The companion owns the npm lock, version check and isolated cache.
        doctor = call_provider(driver, "setup", args, None)
    state["runtime"] = {key: doctor.get(key) for key in
                        ("node", "npm", "opencli", "required_version", "status", "problem")}
    op = "plan" if args.command == "start" else args.command
    response = call_provider(driver, op, args, manifest)
    if args.manifest:
        save(plan_file, load_json(args.manifest))
    state["collection"] = {key: response[key] for key in ("status", "records", "tasks") if key in response}
    notice(state, (response.get("notice") or {}).get("items", []))
    save(work / STATE, state)
    if op != "plan" and (work / "collection/materials.json").exists():
        return {"review_queue": index_materials(work, collection_files(work / "collection"))}
    return {}


def new_case(args):
    work = args.work
    data = load_json(work / DOSSIER) if (work / DOSSIER).exists() else {}
    ledger = load_json(work / LOG) if (work / LOG).exists() else {}
    meta = data.get("meta", {})
    target = (args.target or meta.get("title") or "").strip()
    if not target:
        raise ValueError("新案请提供 --target 公司、品牌或网址")
    scope = args.scope or ("update" if ledger.get("mode") == "update" else "full")
    if scope == "limited" and not text_value(args.scope_note):
        raise ValueError("限定核查须以 --scope-note 写清可公开的范围，完整审计另存")
    if scope == "update" and not (work / "previous.json").is_file():
        raise ValueError("更新请在工作目录保留实际旧数据 previous.json 和待更新的 dossier.json")
    root = args.root_id or meta.get("root_id") or ledger.get("root_id") or "co-root"
    if not text_value(root) or meta.get("root_id", root) != root or ledger.get("root_id", root) != root:
        raise ValueError("根 ID 与原档案或研究日志不同，请核对任务目录")
    safe_inputs([target, root, args.scope_note])
    if not data:
        if scope == "update":
            raise ValueError("请在工作目录保留待更新的 dossier.json")
        # No facts, inferred identities or invented dates. This file deliberately fails the build gate.
        data = {"schema_version": 1, "meta": {"root_id": root, "title": target, "as_of": None, "summary": ""},
                **{k: [] for k in ("entities", "relationships", "sources", "claims", "evidence_manifest",
                                   "assets", "findings", "sections", "questions", "archives", "timeline")}}
        if not (work / DOSSIER).exists():
            save(work / DOSSIER, data)
    if not (work / LOG).exists():
        ledger = init_ledger(data, root_id=root, mode="update" if scope == "update" else "full")
        ledger["branches"][0]["subject"] = target
        if args.scope_note:
            ledger["scope"] = args.scope_note.strip()
        save(work / LOG, ledger)
    return {"version": 1, "root_id": root, "target": target, "scope": scope,
            "scope_note": (args.scope_note or "").strip(), "collection": {"status": "not_requested"},
            "notice": {"notice_id": uuid4().hex[:18], "revision": 0, "action": "silent", "items": []}}


def read_inputs(args):
    result = {}
    if args.fields:
        fields = load_json(args.fields)
        safe_inputs(fields)
        checks = field_checks(fields)
        key = digest(args.fields.read_bytes())[:16]
        destination = "field-checks/" + key + ".json"
        save(args.work / destination, checks)
        result["field_checks"] = destination
    if args.collection:
        result["review_queue"] = index_materials(args.work, collection_files(args.collection))
    if args.file:
        if args.url and len(args.file) > 1:
            raise ValueError("每份带 --url 的原件单独登记")
        files = local_files(args.file, args.content_scope, args.url)
        result.setdefault("review_queue", []).extend(index_materials(args.work, files, args.page))
    if not result:
        raise ValueError("read 需要 --file、--collection 或 --fields")
    return result


def check_layout(data, ledger):
    nav = data["meta"].get("navigation", [])
    archives = data.get("archives", [])
    override = ledger.get("report_structure_override")
    if (isinstance(override, dict) and text_value(override.get("user_instruction"))
            and text_value(override.get("reason"))):
        return []
    problems = []
    if len(nav) != 8 or len({x["target"] for x in nav}) != 8:
        problems.append("补齐八个不同入口的 meta.navigation")
    if len(archives) != 11 or any(not (a["entity_ids"] or a["source_ids"] or a["blocks"]
                                        or text_value(a.get("intro"))) for a in archives):
        problems.append("十一类档案逐项附内容或已查范围")
    return [{"code": "report_structure", "path": "meta.navigation / archives", "message": text}
            for text in problems]


def audit(state, args):
    work = args.work
    data = load_json(work / DOSSIER)
    ledger = load_json(work / LOG)
    previous = load_json(work / "previous.json") if state["scope"] == "update" else None
    safe_inputs(data)
    if find_embedded_ledgers(data):
        raise ValueError("研究日志不可嵌入公开资料")
    for row in data.get("assets", []) + data.get("evidence_manifest", []):
        if row.get("path") and not row.get("data_uri"):
            relative_file(work, row["path"])
    structure = validate_dossier(data, work, previous)
    research = audit_research(data, ledger, strict=True)
    limited = state["scope"] == "limited"
    errors = structure["errors"] + research["errors"]
    expected_mode = "update" if previous is not None else "full"
    if ledger.get("mode") != expected_mode or ledger.get("root_id") != state["root_id"]:
        errors.append({"code": "case_scope", "path": "mode", "message": "研究模式或根主体与最初登记不一致"})
    if not errors:
        errors += check_readings(work, data, ledger, previous)
        if state["scope"] == "full":
            errors += check_layout(data, ledger)
    if limited:
        # Gaps outside scope stay open. Every question we actually publish still needs its own support.
        errors += [entry for entry in research["open_items"] if entry["code"] in {
            "question_claims", "question_answer", "question_branch", "scope", "correction_surfaces"}]
        if not ledger.get("question_ids") or set(ledger.get("question_ids", [])) != {q["id"] for q in data.get("questions", [])}:
            errors.append({"code": "scope_questions", "path": "question_ids", "message": "限定题须登记并逐题核证"})
    report_coverage = coverage(work, data, ledger) if structure["ok"] else None
    if state["scope"] == "full" and report_coverage:
        errors.extend(blockers(report_coverage))
    ok = not errors and (limited or research["ready_for_completion"])
    result = {"scope": state["scope"], "coverage": report_coverage, "structure": structure, "research": research, "errors": errors,
              "can_build": ok, "full_research_ready": bool(ok and state["scope"] == "full")}
    save(work / "audit.json", result)
    pending = errors + ([] if limited else research["open_items"])
    summary = {"coverage": report_coverage, "can_build": ok, "full_research_ready": result["full_research_ready"],
               "audit": "audit.json", "problems": pending[:10], "open_items": len(research["open_items"])}
    if args.command == "stage" and state["scope"] == "full" and structure["ok"] and not research["errors"]:
        build_report(work / DOSSIER, work / "company-stage.html", work / LOG, stage=True, quiet=True)
        summary.update(stage="company-stage.html", status="stage_only", full_research_ready=False,
                       next_action="按缺口和未决分支继续核读，保留逐篇记录。")
    if ok and args.command == "build":
        build_report(work / DOSSIER, work / REPORT, None if limited else work / LOG, quiet=True,
                     views=args.views, view=args.view, scope_note=state["scope_note"] if limited else None)
        state["report"] = {"path": REPORT, "sha256": digest((work / REPORT).read_bytes()),
                           "renderer_sha256": renderer_sha256(), "register": fingerprint(work),
                           "inputs": report_inputs(work)}
        summary.update(report=REPORT, status="built_limited" if limited else "built",
                       next_action="实际打开成稿检查入口、关系、出处、手机和打印，再按授权交付。")
    return summary


def status(state, work):
    ledger = load_json(work / LOG)
    report = state.get("report")
    reasons = report_stale_reasons(work, report)
    progress = None
    if (work / DOSSIER).is_file():
        try:
            progress = coverage(work, load_json(work / DOSSIER), ledger)
        except (KeyError, TypeError, ValueError, AttributeError):
            if report and "inputs_changed" not in reasons:
                reasons.append("inputs_changed")
    if report and state["scope"] == "full" and progress and not progress["meets_minimum"]:
        reasons.append("coverage_incomplete")
    current = not reasons
    items = load_json(work / INDEX)["items"] if (work / INDEX).exists() else {}
    open_branches = [b["id"] for b in ledger["branches"] if b["status"] in {"queued", "active", "blocked"}]
    routes = Counter(route for i in items.values() for route in {o["route"] for o in i["origins"]})
    limit = state.get("requested_works")
    left = None
    if type(limit) is int and limit > 0 and progress:
        left = max(0, limit - progress["metrics"]["works"]["actual"])
    if current:
        action = "已生成当前数据的报告，检查实际交互与原文后交付。"
    elif report and "coverage_incomplete" not in reasons:
        if "inputs_changed" in reasons:
            action = "报告输入已变动。核对本案资料和实读记录，执行 audit 后再用 build 重建。"
        else:
            if "renderer_missing" in reasons:
                why = "旧报告缺少模板版本记录"
            elif "renderer_changed" in reasons:
                why = "报告模板或生成脚本已更新"
            else:
                why = "报告文件缺失或已改动"
            action = why + "。沿用原材料和原构建选项执行 build 重建报告，无需重新采集。"
    elif left == 0:
        action = "已达用户指定篇数，停止新增采集，按实核证和验收。"
    elif not limit:
        action = "新增采集前先让用户明确本公司采集篇数，再用 start --works 登记。"
    elif any(r in routes for r in ("vision", "read_and_vision")):
        action = "打开扫描页原图，核对页码、姓名和数值。填写实读日志与档案，执行 audit。"
    elif any(r in routes for r in ("read", "open_original", "inspect_fields")):
        action = "实读原文并记录定位、来源家族和新分支，再执行 audit。"
    elif routes:
        action = "沿目录或片段查找完整正文和原件。新任务追加到清单，再用 collect 读取。"
    elif any(t["state"] == "ready" for t in state["collection"].get("tasks", [])):
        action = "用 collect 和当前能力文件读取已准备的来源，其余分支保留。"
    else:
        action = LOCAL_ROUTE
    return {"requested_works": limit, "remaining_works": left,
            "coverage": progress, "target": state["target"], "scope": state["scope"], "root_id": state["root_id"],
            "environment": state.get("environment"), "runtime": state.get("runtime"),
            "collection": state["collection"], "notice": state["notice"],
            "material_routes": dict(routes),
            "attempts": len(ledger["attempts"]), "open_branches": open_branches, "report_current": current,
            "report_stale_reasons": reasons, "next_action": action}


def run(args):
    work = args.work
    state_path = work / STATE
    if not state_path.exists():
        if args.command != "start":
            raise ValueError("本案尚未登记，先运行 start --work DIR --target 名称")
        state = new_case(args)
        state["requested_works"] = args.works
        save(state_path, state)
    else:
        state = load_json(state_path)
        if args.command == "start":
            if (args.target and args.target != state["target"] or args.root_id and args.root_id != state["root_id"]
                    or args.scope and args.scope != state["scope"]
                    or args.scope_note and args.scope_note != state["scope_note"]):
                raise ValueError("此目录已有其他任务或范围，请用原目录 resume 或另建任务")
    if args.command == "start" and args.works is not None:
        state["requested_works"] = args.works
    state["notice"].update(action="silent", new_items=[])
    result = {}
    if args.command in {"start", "collect", "resume"}:
        result = collect(state, args)
    elif args.command == "read":
        result = read_inputs(args)
    elif args.command in {"audit", "build", "stage"}:
        result = audit(state, args)
    if args.command != "status":
        save(state_path, state)
    return {**status(state, work), **result}


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="command", required=True)
    for name, title in (("start", "开案、检查宿主能力与采集缺项"), ("collect", "调用已安装的国内平台技能"),
                        ("resume", "按原检查点继续采集"), ("read", "导入实际材料并安排正文或看图核读"),
                        ("status", "查看当前状态，不发起请求"), ("audit", "核查资料、原件和研究过程"),
                        ("stage", "仅生成带缺口标识的阶段材料，保留验收失败状态"),
                        ("build", "验收后构建含关系工作台的离线报告")):
        sub = subs.add_parser(name, help=title)
        sub.add_argument("--work", required=True, type=Path, help="独立调查目录")
        if name == "start":
            sub.add_argument("--works", help="用户指定的本公司累计去重全文采集篇数，首次必填")
            sub.add_argument("--target", help="目标名称、品牌或网址")
            sub.add_argument("--root-id", help="稳定根 ID，缺省沿用旧稿或 co-root")
            sub.add_argument("--scope", choices=["full", "limited", "update"], help="默认 full")
            sub.add_argument("--scope-note", help="限定任务必填，只写可公开的材料范围和问题")
        if name in {"start", "collect", "resume"}:
            for key in ("manifest", "capabilities", "cache-dir", "package", "cn-skill"):
                sub.add_argument("--" + key, type=Path)
            sub.add_argument("--setup", action="store_true", help="显式启用按需锁版安装")
            if name != "start":
                sub.add_argument("--page-budget", type=int, help="本轮最大读取页数")
                sub.add_argument("--review-task", action="append", default=[], help="已核对登录或回执的原任务 ID")
        if name == "read":
            sub.add_argument("--file", action="append", type=Path, help="指定本地文件，可以重复")
            sub.add_argument("--page", action="append", default=[], type=int, help="PDF 物理页码，生成供核对的页图")
            sub.add_argument("--url", help="可公开的来源 HTTPS 地址")
            sub.add_argument("--content-scope", choices=["full", "partial", "metadata", "snippet", "ocr"], default="full")
            sub.add_argument("--collection", type=Path, help="已有 evidence.jsonl 和 materials.json 所在目录")
            sub.add_argument("--fields", type=Path, help="字段及金额精度对照 JSON")
        if name == "build":
            sub.add_argument("--views")
            sub.add_argument("--view", choices=VIEWS)
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        args.work = args.work.expanduser().resolve()
        if args.work.is_relative_to(ROOT):
            raise ValueError("请在技能目录外建独立案件目录")
        if args.command == "start":
            if args.works is None:
                if not (args.work / STATE).is_file():
                    raise ValueError("请先让用户明确本公司采集多少篇去重全文，再用 --works 指定篇数")
            elif not re.fullmatch(r"[1-9][0-9]*", args.works):
                raise ValueError("--works 须为用户明确指定的正整数")
            else:
                args.works = int(args.works)
            args.work.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not args.work.is_dir():
            raise ValueError("工作目录不存在，请先运行 start")
        if any((args.work / k).is_symlink() for k in (
                STATE, *RENDER_INPUTS, INDEX, "collection", "materials", REPORT,
                ".investigation.sqlite", "collection-plan.json", "previous.json", "field-checks")):
            raise ValueError("案件文件及归档须位于本任务目录内")
        with closing(sqlite3.connect(args.work / ".investigation.sqlite", timeout=0)) as db:
            db.execute("BEGIN IMMEDIATE")
            output = run(args)
        print(json.dumps(output, ensure_ascii=False, allow_nan=False, indent=2))
        return 1 if output.get("can_build") is False else 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError, sqlite3.Error) as exc:
        print(json.dumps({"status": "input_error", "message": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
