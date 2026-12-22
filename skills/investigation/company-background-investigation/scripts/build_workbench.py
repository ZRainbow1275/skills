#!/usr/bin/env python3
"""Generate a single offline corporate atlas, or its embeddable report fragment."""

import argparse
from html import escape
import json
from pathlib import Path
import re
import sys

from atlas_model import atlas_model
from research_workbench import find_embedded_ledgers
from validate_dossier import load_json, validate_dossier

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "atlas"
MODULES = ("query", "main", "route", "map", "slice", "trace", "net", "panel", "control", "run")
VIEWS = ("board", "slice", "trace", "net")


def _views(views, view):
    if views is None:
        views = VIEWS
    elif isinstance(views, str):
        views = [item.strip() for item in views.split(",")]
    if (not isinstance(views, (list, tuple)) or not views
            or any(key not in VIEWS for key in views) or len(views) != len(set(views))):
        raise ValueError("视图请用 board,slice,trace,net 的非空子集，每种至多一次")
    if view is None:
        view = views[0]
    if view not in views:
        raise ValueError("首屏 --view 必须属于已启用的 --views")
    return list(views), view


def render_workbench(dossier, *, views=None, view=None, standalone=False):
    """Render a validated dossier. build_report and build_workbench do file validation."""
    if find_embedded_ledgers(dossier):
        raise ValueError("研究日志须独立保存")
    model = atlas_model(dossier)
    model["views"], model["view"] = _views(views, view)
    model["embedded"] = not standalone
    payload = json.dumps(model, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    for char in ("&", "<", ">", "\u2028", "\u2029"):
        payload = payload.replace(char, f"\\u{ord(char):04x}")
    css = (ASSETS / "style.css").read_text(encoding="utf-8")
    js = "\n".join((ASSETS / f"{name}.js").read_text(encoding="utf-8") for name in MODULES)
    if re.search(r"</\s*style", css, re.I) or re.search(r"</\s*script", js, re.I):
        raise ValueError("工作台模板含不安全的结束标签")
    tokens = {"__ATLAS_CSS__": css, "__ATLAS_JSON__": payload, "__ATLAS_JS__": js}
    template = (ASSETS / "fragment.html").read_text(encoding="utf-8")
    if any(template.count(token) != 1 for token in tokens):
        raise ValueError("工作台模板缺少占位符或占位符重复")
    fragment = re.sub("|".join(tokens), lambda match: tokens[match.group(0)], template)
    if not standalone:
        return fragment
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>{escape(model["meta"]["title"])} · 关系分析工作台</title>
<style>html{{color-scheme:light dark}}body{{margin:0 auto;max-width:1440px}}</style>
</head>
<body>
{fragment}</body>
</html>
"""


def build_workbench(input_path, output_path, *, views=None, view=None):
    src, dest = Path(input_path).resolve(), Path(output_path).resolve()
    if src == dest:
        raise ValueError("输出路径不能覆盖原始 JSON 数据文件")
    data = load_json(src)
    report = validate_dossier(data, src.parent)
    if not report["ok"]:
        raise ValueError("资料校验失败 " + " / ".join(item["path"] + " " + item["message"]
                                                 for item in report["errors"][:8]))
    html = render_workbench(data, views=views, view=view, standalone=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(html, encoding="utf-8")
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dossier", type=Path, help="已核定的公开调查 JSON")
    parser.add_argument("--out", required=True, type=Path, help="离线 HTML 文件")
    parser.add_argument("--views", help="启用的视图及顺序，默认 board,slice,trace,net")
    parser.add_argument("--view", choices=VIEWS, help="首屏视图，默认取启用的第一种")
    args = parser.parse_args()
    try:
        output = build_workbench(args.dossier, args.out, views=args.views, view=args.view)
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        print("构建失败 " + str(exc), file=sys.stderr)
        return 1
    print("已生成 " + str(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
