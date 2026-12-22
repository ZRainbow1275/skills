#!/usr/bin/env python3
"""离线比较两个独立采集目录中同条件的登录前后样本。输出状态、计数、证据行号和异常代码。

每侧在 collection/access.json 登记原客户端或官方连接器实测结果，按任务 ID 绑定末次收据。
{"tasks":{"q":{"login":"logged_out","verified_by":"platform_ui","environment":"browser-A",
"sort":"default","time_window":"all","receipt_sha256":"末次成功收据的 SHA-256"}}}
默认后侧用 logged_in。--repeat-login 要求两侧均为 logged_in，只比较复采稳定性。
verified_by 也可为 official_connector。环境只用匿名代号。
导入时保留 query_context.arguments、page、原始 route 和采集时间。原件与收据不作修改。
"""

import argparse
from collections import Counter, namedtuple
from datetime import datetime
import json
from pathlib import Path
import re
from urllib.parse import parse_qsl, urlsplit

from material_review import digest, relative_file, safe_inputs, verify
from validate_dossier import load_json

Sample = namedtuple("Sample", "groups times requests")
SUCCESS = {"done", "bounded", "empty", "partial"}
STATES = SUCCESS | {"needs_setup", "needs_login", "needs_connector", "needs_configuration",
                    "needs_entitlement", "verification_required", "forbidden", "rate_limited",
                    "host_handoff", "held_by_host", "network_error", "ready", "reconcile",
                    "empty_unconfirmed", "account_changed", "review_required", "pending"}
SCOPE = {"full": "OK_FULL", "partial": "OK_PARTIAL", "metadata": "INDEX_ONLY",
         "snippet": "SEARCH_SNIPPET", "transcript": "OK_PARTIAL", "ocr": "OK_PARTIAL"}
INVALID = (OSError, ValueError, TypeError, AttributeError, KeyError, IndexError, RecursionError, OverflowError)


class Unusable(Exception):
    """Only constant, non-sensitive codes reach the report."""


def require(ok, code):
    if not ok:
        raise Unusable(code)


def pack(value):
    # Match research-cn-platforms' checkpoint fingerprint exactly.
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def timestamp(value):
    at = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(at.tzinfo, "time_unverified")
    return at.timestamp()


def known(value):
    return isinstance(value, str) and value.strip().lower() not in {
        "", "-", "unknown", "unverified", "n/a", "null", "未知", "未核验"}


def source_key(row):
    """Prefer the platform ID. Retain identity parameters when using public links."""
    url = urlsplit(row["source_url"])
    require(url.scheme in {"http", "https"} and url.hostname, "missing_source")
    if known(row.get("source_id")):
        return ("id", row["source_id"].strip())
    require(row["query_context"].get("source_url_basis") != "query_endpoint_only", "missing_source")
    query = sorted((k, v) for k, v in parse_qsl(url.query, keep_blank_values=True)
                   if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid"})
    return ("url", url.netloc.lower(), url.path or "/", tuple(query))


def zhihu_topic(row, source):
    """Merge answers by question, keeping each article in its own ID namespace."""
    if row["content_kind"] != "answer":
        return source
    url = urlsplit(row["source_url"])
    match = (re.fullmatch(r"/question/([0-9]+)(?:/answer/[0-9]+)?/?", url.path)
             if url.hostname in {"zhihu.com", "www.zhihu.com", "m.zhihu.com"} else None)
    qid = row["query_context"].get("question_id")
    if qid is not None:
        require(re.fullmatch(r"[0-9]+", str(qid)) and (not match or match[1] == str(qid)),
                "question_id_conflict")
        return ("question", str(qid))
    return ("question", match[1]) if match else None


def pages_for(folder, job, state):
    task = job["task"]
    attempts = job["attempts"]
    require(attempts, "no_receipt")
    require(not job.get("pending") and not job.get("auth_failed"), "unresolved_attempt")
    pages = []
    for i, stamp in enumerate(attempts, 1):
        name = f"{task['id']}-{i:05d}.json"
        require(name == stamp["name"], "receipt_mismatch")
        raw = relative_file(folder, "receipts/" + name).read_bytes()
        require(digest(raw) == stamp["sha256"], "receipt_changed")
        p = json.loads(raw)
        require(p["fingerprint"] == job["fingerprint"] and p["attempt"] == i
                and p["page"] == len(pages) + 1, "receipt_mismatch")
        if "records" not in p and i < len(attempts):
            continue  # A failed attempt is never a page.
        require(isinstance(p.get("records"), list) and not p.get("state")
                and p.get("files") and known(p.get("request_id")), "no_success_receipt")
        for artifact in p["files"]:
            require(re.fullmatch(r"archive/[0-9a-f]{64}\.[a-z]+", artifact["path"]), "bad_archive")
            verify(relative_file(folder, artifact["path"]).read_bytes(), artifact)
        obs = p["observed"]
        adapter = obs.get("adapter", {})
        require(obs.get("http_status", 200) == 200 and obs.get("exit_code", 0) == 0, "failed_response")
        require(obs.get("route") == "host_import" or
                (adapter.get("browser") is True and adapter.get("access") == "read"
                 and obs.get("exit_code") == 0), "no_session_route")
        if "duplicates" in p:
            require(type(p["duplicates"]) is int and p["duplicates"] >= 0
                    and p["rows_returned"] == len(p["records"]) + p["duplicates"], "row_count_mismatch")
        pages.append(p)
    last = pages[-1]
    depth = task["max_pages"]
    require(type(depth) is int and type(state["completed_pages"]) is int
            and len({p["request_id"] for p in pages}) == len(pages)
            and state["observed_evidence"] == "receipts/" + attempts[-1]["name"]
            and len(pages) == state["completed_pages"] <= depth
            and not any(p["more"] is False for p in pages[:-1]), "page_mismatch")
    if state["state"] == "empty":
        require(len(pages) == 1 and not last["records"] and last["more"] is False
                and type(last.get("total")) is int and last["total"] == state["total"] == 0,
                "empty_unconfirmed")
    else:
        require(all(p["records"] and p.get("total") != 0 for p in pages), "empty_unconfirmed")
        require(last["more"] is False if state["state"] == "done"
                else len(pages) == depth and last["more"] is not False,
                "incomplete_depth")
    return pages


def visible_scope(task, pages, access):
    """A rendered search page records visibility. A sign-in prompt is never a result."""
    markers = [(p, r) for p in pages for r in p["records"]
               if r.get("content_kind") == "visible_search_page"]
    if not markers:
        return None
    require(len(markers) == len(pages) == 1 and task["command"] == "search"
            and access.get("verified_by") == "platform_ui", "invalid_visibility_sample")
    page, marker = markers[0]
    context = marker["query_context"]
    n = marker.get("metrics", {}).get("visible_count")
    require(page["observed"].get("route") == "host_import" and marker["content_scope"] == "metadata"
            and type(n) is int and n == len(page["records"]) - 1
            and known(marker.get("excerpt")) and known(context.get("capture"))
            and known(marker.get("citation_locator")), "invalid_visibility_sample")
    if n:
        require(context.get("surface_status") == "visible", "visibility_mismatch")
    else:
        require(context.get("surface_status") == "empty_with_login"
                and access.get("login") == "logged_out", "unverified_guest_view")
    for row in page["records"]:
        c = row["query_context"]
        require(c.get("capture") == context["capture"] and c.get("login") == access.get("login")
                and row.get("route") == marker.get("route"), "inconsistent_capture")
        if row is not marker:
            require(row.get("content_kind") in {"answer", "article", "post", "video", "note"}
                    and known(row.get("source_id")), "invalid_content_row")
    return context["capture"]


def summarize(folder, task, state, pages, access, capture):
    """Join by record_id within each run. Cross-run keys never use the run-specific ID."""
    expected = {}
    routes, times = set(), []
    for p in pages:
        obs = p["observed"]
        routes.add(pack([obs.get("route"), obs.get("adapter")]))
        for row in p["records"]:
            ctx = row["query_context"]
            rid = row["record_id"]
            require(known(rid) and rid not in expected and row["platform"] == task["platform"]
                    and ctx["task_id"] == task["id"] and ctx.get("page") == p["page"]
                    and pack(ctx.get("arguments")) == pack(task["args"]), "record_mismatch")
            for field in ("login", "environment", "sort", "time_window"):
                require(field not in ctx or ctx[field] == access.get(field), "context_conflict")
            expected[rid] = row
            times.append(timestamp(row["captured_at"]))
    require(len(routes) == 1 and len(expected) == state["records"], "receipt_mismatch")
    groups = {"sources": {}, "full_sources": {}, "bodies": {}}
    if capture and task["platform"] == "zhihu":
        groups["topics"] = {}
    scopes = Counter()
    origins = set()
    with relative_file(folder, "evidence.jsonl").open(encoding="utf-8-sig") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("query_context", {}).get("task_id") != task["id"]:
                continue
            receipt = expected.pop(row["record_id"], None)
            # The collector adds same_as links only when projecting evidence.jsonl.
            for data in (row, receipt):
                require(data is not None, "evidence_mismatch")
                data.pop("same_as", None)
            require(pack(row) == pack(receipt), "evidence_mismatch")
            safe_inputs(row["source_url"])
            source = source_key(row)
            scope, text = row["content_scope"], row.get("text", "")
            require(scope in SCOPE and row["collection_status"] == SCOPE[scope], "unverified_record")
            require(not row.get("content_hash") or digest(text.encode()) == row["content_hash"],
                    "text_changed")
            require(known(row["route"]) and row["route"] != "public_http", "unknown_route")
            origins.add(row["route"])
            scopes[scope] += 1
            if row.get("content_kind") == "visible_search_page":
                continue
            if "topics" in groups:
                source = (row["content_kind"], source)
                topic = zhihu_topic(row, source)
                if topic is None:
                    groups["topics"] = None  # Missing question ID makes the topic count unknown.
                elif groups["topics"] is not None:
                    groups["topics"].setdefault(topic, line_no)
            groups["sources"].setdefault(source, line_no)
            if scope == "full":
                require(text.strip() and known(row.get("citation_locator")), "unverified_body")
                groups["full_sources"].setdefault(source, line_no)
                groups["bodies"].setdefault(digest(" ".join(text.split()).encode()), line_no)
    require(not expected and len(origins) <= 1, "evidence_mismatch")
    counts = {key: len(rows) if rows is not None else None for key, rows in groups.items()}
    if capture:
        counts["page_observations"] = 1
    counts.update(records=sum(scopes.values()), scopes=dict(scopes),
                  duplicate_sources=state["records"] - counts.get("page_observations", 0) - counts["sources"],
                  duplicate_bodies=scopes["full"] - counts["bodies"],
                  adapter_duplicates=(sum(p["duplicates"] for p in pages)
                                      if all("duplicates" in p for p in pages) else None))
    return counts, groups, routes.pop(), origins, times or [timestamp(pages[-1]["captured_at"])]


def inspect(folder, ident, login):
    doc = load_json(relative_file(folder, "collection_state.json"))
    checkpoint = load_json(relative_file(folder, "checkpoint.json"))
    state, = (t for t in doc["tasks"] if t["id"] == ident)
    job = checkpoint["jobs"][ident]
    task = job["task"]
    status = state["state"] if state["state"] in STATES else "other"
    info = dict(state=status, login="unverified", counts=None)
    controls = dict(platform=task["platform"], command=task["command"], arguments=pack(task["args"]),
                    max_pages=task["max_pages"], runtime=checkpoint["runtime"], owner=job.get("owner"))
    problems = []
    if status not in SUCCESS:
        problems.append("blocked")
    if not job["attempts"]:
        problems.append("no_receipt")
    access = (load_json(relative_file(folder, "access.json"))["tasks"].get(ident, {})
              if (folder / "access.json").exists() else {})
    safe_inputs(access)
    if (access.get("login") != login or access.get("verified_by") not in {"platform_ui", "official_connector"}
            or not job["attempts"] or access.get("receipt_sha256") != job["attempts"][-1]["sha256"]):
        problems.append("login_unverified")
    for key in ("environment", "sort", "time_window", "verified_by"):
        if known(access.get(key)):
            controls[key] = access[key]
        elif key != "verified_by":
            problems.append(key + "_unknown")
    if task["command"] == "search" and not any(
            known(task["args"].get(k)) for k in ("query", "keyword", "keywords", "word", "kw", "q")):
        problems.append("keyword_unknown")
    if "sort" in task["args"] and str(task["args"]["sort"]) != access.get("sort"):
        problems.append("sort_conflict")
    if status not in SUCCESS or not job["attempts"]:
        return info, controls, problems, None
    try:
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}", ident)
                and all(task[k] == state[k] for k in ("id", "platform", "command"))
                and job["state"] == status and known(checkpoint["runtime"])
                and digest(pack({k: v for k, v in task.items() if k != "max_pages"})) == job["fingerprint"],
                "checkpoint_mismatch")
        pages = pages_for(folder, job, state)
        capture = visible_scope(task, pages, access)
        controls["capture"] = capture
        if capture:
            info["scope"] = "visible_content_only"
        counts, groups, route, origins, times = summarize(folder, task, state, pages, access, capture)
        controls.update(completed_pages=len(pages), route=route)
        if origins:
            controls["origin"] = origins.pop()
        info.update(completed_pages=len(pages))
        if not problems:
            info.update(login=login, counts=counts)
        return info, controls, problems, Sample(groups, times, {p["request_id"] for p in pages})
    except Unusable as exc:
        problems.append(str(exc))
    except INVALID:
        problems.append("invalid_or_missing_evidence")
    return info, controls, problems, None


def compare(before, after, task, after_task=None, *, repeat_login=False):
    left, a, errors_a, first = inspect(Path(before), task, "logged_in" if repeat_login else "logged_out")
    right, b, errors_b, second = inspect(Path(after), after_task or task, "logged_in")
    reasons = ["before." + e for e in errors_a] + ["after." + e for e in errors_b]
    reasons.extend(k + "_mismatch" for k in sorted(a.keys() & b.keys()) if a[k] != b[k])
    if Path(before).resolve() == Path(after).resolve():
        reasons.append("same_collection")
    if first and second:
        if first.requests & second.requests:
            reasons.append("reused_receipt")
        if max(first.times) >= min(second.times):
            reasons.append("time_order_unverified")
    result = dict(comparable=not reasons, reasons=reasons, before=left, after=right, delta=None)
    if repeat_login:
        result.update(mode="repeat_login", stability=None)
    if reasons:
        return result
    metrics = {}
    for key, old in first.groups.items():
        new = second.groups[key]
        if old is None or new is None:
            metrics[key] = None
            continue
        added, lost = new.keys() - old.keys(), old.keys() - new.keys()
        retained = len(old) - len(lost)
        metrics[key] = dict(added=len(added), lost=len(lost), retained=retained,
                            net=len(new) - len(old), added_lines=sorted(new[k] for k in added),
                            lost_lines=sorted(old[k] for k in lost))
        if repeat_login:
            union = len(old) + len(added)
            metrics[key].update(union=union, jaccard=retained / union if union else None)
    result["stability" if repeat_login else "delta"] = metrics
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--task", required=True, help="前侧任务 ID，默认两侧同 ID")
    parser.add_argument("--after-task", help="后侧使用其他任务 ID 时指定")
    parser.add_argument("--repeat-login", action="store_true", help="仅比较两次已登录采样的稳定性")
    args = parser.parse_args(argv)
    try:
        report = compare(args.before, args.after, args.task, args.after_task, repeat_login=args.repeat_login)
    except INVALID:
        error = dict(comparable=False, reasons=["invalid_input"], delta=None)
        if args.repeat_login:
            error.update(mode="repeat_login", stability=None)
        print(json.dumps(error))
        return 2
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if report["comparable"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
