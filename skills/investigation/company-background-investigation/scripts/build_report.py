#!/usr/bin/env python3
"""Build a portable, offline dossier HTML from its one JSON data source."""

import argparse
import base64
import copy
from html import escape
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from validate_dossier import load_json, print_report, read_asset, validate_dossier
from research_workbench import audit_research, find_embedded_ledgers
from build_workbench import render_workbench, VIEWS
from material_review import safe_inputs, check_readings
from coverage_gate import coverage, blockers, REGISTER
from report_register import prepare_register
from company_page import render_company


def build_report(input_path, output_path, research_ledger_path=None, *, views=None, view=None,
                 scope_note=None, quiet=False, stage=False):
    input_path = Path(input_path).resolve()
    output_path = Path(output_path).resolve()
    if input_path == output_path:
        raise ValueError("输出路径不能覆盖原始 JSON 数据文件")
    if research_ledger_path is not None and Path(research_ledger_path).resolve() == output_path:
        raise ValueError("输出路径不能覆盖独立研究日志")
    work = input_path.parent
    if output_path == work / REGISTER:
        raise ValueError("输出不能覆盖实读记录")
    if stage and (not research_ledger_path or output_path != work / "company-stage.html"):
        raise ValueError("阶段材料须使用本案日志并写入本案 company-stage.html")
    data = load_json(input_path)
    safe_inputs(data)
    if scope_note:
        safe_inputs(scope_note)
    private_paths = find_embedded_ledgers(data)
    if private_paths:
        raise ValueError("研究日志须独立保存，不能嵌入公开资料：" + ", ".join(private_paths))
    report = validate_dossier(data, input_path.parent)
    if not quiet:
        print_report(report)
    if not report["ok"]:
        raise ValueError("数据验证失败，未生成报告")
    heading = "资料预览 · 未验收"
    totals = None
    if research_ledger_path is not None:
        ledger = load_json(research_ledger_path)
        research_report = audit_research(data, ledger, strict=True)
        if research_report["errors"] or (not stage and not research_report["ready_for_completion"]):
            items = research_report.get("errors", []) + research_report.get("open_items", [])
            details = "; ".join(item.get("message", str(item)) for item in items[:8])
            raise ValueError("研究记录仍有待处理事项：" + details)
        if ledger["mode"] == "full":
            from investigation_run import check_layout
            totals = coverage(work, data, ledger)
            if not stage:
                errors = blockers(totals) + check_layout(data, ledger) + check_readings(work, data, ledger, None)
                if errors:
                    raise ValueError("完整深查未通过。" + "。".join(x["message"] for x in errors[:8]))
            heading = "阶段稿 · 完整深查待验收" if stage else "完整深查 · 达到最低要求"
        else:
            heading = "增量复核 · 仅覆盖本次变更"
    elif scope_note:
        heading = "限定核查 · 仅覆盖列明范围"
    embedded = copy.deepcopy(data)
    pool = prepare_register(work, embedded, totals)
    reader = dict(story={"chapters": []}, calc=[], open=[], local={}, bank={})
    reader.update(embedded.pop("presentation", {}))
    reader.update(pool=pool, n=len(pool))

    def remove_internal_refs(record):
        if isinstance(record, dict):
            record.pop("web_ref", None)
            for item in record.values():
                remove_internal_refs(item)
        elif isinstance(record, list):
            for item in record:
                remove_internal_refs(item)

    remove_internal_refs(embedded)
    remove_internal_refs(reader)
    for asset in embedded.get("assets", []):
        mime, raw = read_asset(asset, input_path.parent)
        asset["mime"] = mime
        asset["data_uri"] = "data:" + mime + ";base64," + base64.b64encode(raw).decode("ascii")
    assets_dir = Path(__file__).resolve().parent.parent / "assets"
    template = (assets_dir / "report.html").read_text(encoding="utf-8")
    def inline(ext, files):
        sep = "\n;" if ext == "js" else "\n"
        return sep.join((assets_dir / f"{name}.{ext}").read_text(encoding="utf-8") for name in files.split())

    css = inline("css", "report spotlight reader company map chronology")
    javascript = inline("js", "report spotlight reader sections chronology")

    def serialize(value):
        payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        return payload.translate({ord(c): f"\\u{ord(c):04x}" for c in "&<>\u2028\u2029"})

    note = f'<div class="report-scope"><strong>{escape(heading)}</strong> {escape(scope_note or "")}'
    if totals:
        rows = []
        for item in totals["metrics"].values():
            v, m, t = (item[k] for k in ("actual", "minimum", "target"))
            rows.append(f'<tr><th>{item["label"]}</th><td>{v:,}</td><td>{m:,}</td>'
                        f'<td>{item["gap"]:,}</td><td>{t:,}</td></tr>')
        w = totals["metrics"]["works"]
        note += (f'<details><summary>全文实读 {w["actual"]:,} / {w["minimum"]:,} 篇 · '
                 f'目标 {w["target"]:,} 篇　查看六项验收</summary><table><thead><tr>'
                 '<th>逐公司核算</th><th>已核</th><th>最低</th><th>缺口</th><th>目标</th>'
                 '</tr></thead><tbody>' + "".join(rows) + '</tbody></table>'
                 '全文按原作去重。图谱含有原文定位的主体和关系。资料库另存局部核查及待复核来源。</details>')
    note += "</div>"
    replacements = {"__DOSSIER_JSON__": serialize(embedded), "__DOSSIER_CSS__": css, "__DOSSIER_JS__": javascript,
                    "__DOSSIER_ATLAS__": render_workbench(data, views=views, view=view),
                    "__READER__": serialize(reader),
                    "__DOC_TITLE__": escape(embedded["meta"].get("title", "公司全景调查")),
                    "__COMPANY_HOME__": render_company(embedded, reader, note, limited=bool(scope_note and not research_ledger_path))}
    for token in replacements:
        if template.count(token) != 1:
            raise ValueError(f"模板占位符 {token} 必须恰好出现一次")
    if re.search(r"</\s*style", css, re.I) or re.search(r"</\s*script", javascript, re.I):
        raise ValueError("CSS/JS 模板含结束标签，不能安全内联")
    pattern = re.compile("|".join(re.escape(token) for token in replacements))
    html = pattern.sub(lambda match: replacements[match.group(0)], template)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # Keep the previous report intact if a build is interrupted.
    with tempfile.NamedTemporaryFile(dir=output_path.parent, delete=False) as temp:
        tmp_path = Path(temp.name)
    try:
        tmp_path.write_text(html, encoding="utf-8")
        os.replace(tmp_path, output_path)
    finally:
        tmp_path.unlink(missing_ok=True)
    return output_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dossier", type=Path, help="统一资料 JSON")
    parser.add_argument("--out", required=True, type=Path, help="输出 HTML 文件")
    parser.add_argument("--research-ledger", type=Path, help="独立研究日志；提供时执行完整研究过程检查")
    parser.add_argument("--views", help="启用的关系视图及顺序，默认 board,slice,trace,net")
    parser.add_argument("--view", choices=VIEWS, help="关系图首屏，须为已启用视图")
    parser.add_argument("--scope-note", help="在读者首页注明实际核查范围，仅填写可公开的文字")
    args = parser.parse_args()
    try:
        destination = build_report(args.dossier, args.out, args.research_ledger, views=args.views,
                                   view=args.view, scope_note=args.scope_note)
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        print("构建失败：" + str(exc), file=sys.stderr)
        return 1
    print("已生成：" + str(destination))
    return 0


if __name__ == "__main__":
    sys.exit(main())
