"""Project the public graph and its evidence. No second research database."""

from calendar import monthrange
import datetime as dt
import re
from urllib.parse import urlsplit

# The palette repeats. Filtering and traversal always use the full set of kinds.
LABELS = {
    "ownership": "持股", "investment": "投资", "control": "控股",
    "employment": "任职", "partnership": "合作", "creation": "开发",
    "operation": "运营", "publishing": "发行", "client": "客户", "domain": "域名",
    "historical": "历史", "candidate": "待核", "distribution": "渠道",
    "proposed_acquisition": "拟购", "proposed_payment": "拟付",
    "regulatory_question": "问询", "regulatory_reply": "回复", "valuation": "评估",
    "licensing": "授权", "payment": "付款", "acquisition": "收购",
    "cap": "持股", "job": "任职", "dev": "开发", "pub": "发行", "biz": "运营",
    "dist": "渠道", "reg": "问答",
}
SOURCE_KINDS = {
    "official": "官方", "registry": "登记", "first_party": "当事方",
    "store": "商店", "court": "司法", "media": "媒体", "forum": "社区",
    "user": "用户提供", "archive": "存档", "analysis": "分析",
}
GROUPS = {"person": 0, "investor": 1, "company": 2, "product": 3, "brand": 3, "institution": 4}
STAGES = re.compile(r"(?<!虚)(?<!模)拟|待批|待审|待生效|计划|意向|提议|预计|预测|预案|尚未|尚需|有条件|"
                    r"propos|plan(?:ned)?\b|pending|conditional|forecast|intent\b|preliminary", re.I)


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(field + " 须为非空文本")
    return value


def _day(value, *, last=False):
    """Choose an inclusive date bound for filtering, preserving original precision separately."""
    if value is None:
        return None
    try:
        if re.fullmatch(r"[0-9]{4}", value):
            return dt.date(int(value), 12 if last else 1, 31 if last else 1).isoformat()
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}", value):
            year, month = map(int, value.split("-"))
            return dt.date(year, month, monthrange(year, month)[1] if last else 1).isoformat()
        if "T" in value:
            return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).date().isoformat()
        return dt.date.fromisoformat(value).isoformat()
    except (TypeError, ValueError) as exc:
        raise ValueError(f"日期格式无效 {value!r}") from exc


def _safe_url(url):
    if (not isinstance(url, str) or re.search(r'[\x00-\x20\x7f\\<>"\u2028\u2029]', url)):
        raise ValueError("来源地址含无效字符，请先完成 URL 编码")
    if url.startswith("#source-") and len(url) > 8:
        return url
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username is not None
            or "%" in parts.hostname or parts.port == 0):
        raise ValueError("来源地址须为不含用户信息的 HTTPS 地址或 #source- 锚点")
    return url


def _source_index(rows):
    by_id = {r["id"]: r for r in rows}
    result = {}
    for s in rows:
        sid, root = s["id"], s["id"]
        seen = set()
        while by_id[root].get("origin_id"):
            if root in seen or by_id[root]["origin_id"] not in by_id:
                raise ValueError("原始来源循环或缺失 " + sid)
            seen.add(root)
            root = by_id[root]["origin_id"]
        result[sid] = {
            "id": sid, "title": s["title"], "kind": SOURCE_KINDS.get(s["kind"], s["kind"]),
            "url": _safe_url(s["url"]), "family": root, "publisher": s.get("publisher"),
            "issued": s.get("published_at"), "observed": s["observed_at"],
            "locator": s.get("locator"), "excerpt": s.get("excerpt"), "status": s.get("status"),
        }
    return result


def _references(edge, claims, sources):
    """Keep one row per evidence item, including repeated source/locator pairs."""
    refs, backed = [], set()

    def add(sid, claim, item, context):
        if sid not in sources:
            raise ValueError(f"{edge['id']} 引用未知来源 {sid}")
        src = sources[sid]
        issued = item.get("published_at") or src["issued"]
        if not issued and len(claim.get("source_ids", [])) == 1:
            issued = claim.get("published_at")
        observed = item.get("accessed_at") or claim.get("accessed_at") or src["observed"]
        # The public day of a source is a lower bound, even for an earlier event.
        dates = [_day(d, last=True) for d in (issued, src["issued"]) if d]
        if dates and len(issued) < 10 and len(src["issued"] or "") < 10:
            dates = [min(max(dates), _day(observed))]
        locator = item.get("locator") or claim.get("locator") or src["locator"]
        if isinstance(locator, dict):
            locator = locator.get(sid)
        excerpt = item.get("summary") or item.get("excerpt") or claim.get("text") or src["excerpt"]
        refs.append({
            "source": sid, "locator": locator, "excerpt": excerpt, "context": context,
            "claim": claim.get("id"), "kind": claim.get("kind"), "stage": claim.get("stage"),
            "snapshot": item.get("snapshot_id"), "issued": issued, "observed": observed,
            "known": max(dates) if dates else _day(observed),
            "asOf": claim.get("as_of"), "effective": claim.get("effective_at"),
            "uncertainty": claim.get("uncertainty"), "reasoning": claim.get("reasoning"),
            "scope": claim.get("scope"), "statement": claim.get("text"), "status": claim.get("status"),
        })
        if not context:
            backed.add(sid)

    for context, key in enumerate(("claim_ids", "context_claim_ids")):
        ids = edge.get(key, [])
        if not isinstance(ids, list) or any(not isinstance(cid, str) or cid not in claims for cid in ids):
            raise ValueError(f"{edge['id']} 的 {key} 须指向已收录的主张")
        for cid in ids:
            c = claims[cid]
            covered = set()
            for ev in c.get("evidence", []):
                add(ev["source_id"], c, ev, bool(context))
                covered.add(ev["source_id"])
            for sid in c["source_ids"]:
                if sid not in covered:
                    add(sid, c, {}, bool(context))
    for sid in edge["sources"]:
        if sid not in backed:
            add(sid, {}, {}, False)
    return refs


def _interval(edge, direct):
    """Only explicit periods, effective dates or actual snapshots enter validity queries."""
    starts = {c.get("valid_from") or c.get("effective_at") for c in direct}
    ends = {c.get("valid_to") for c in direct}
    start = edge.get("valid_from") or (starts.pop() if len(starts) == 1 else None)
    end = edge.get("valid_to") or (ends.pop() if len(ends) == 1 else None)
    if not start:
        dates = {c.get("as_of") for c in direct}
        point = edge.get("date") or (dates.pop() if len(dates) == 1 else None)
        if point:
            start, end = point, end or point
    if start and end and _day(start) > _day(end, last=True):
        raise ValueError(edge["id"] + " 的有效区间倒置")
    return start, end


def _relation(edge, claims, sources, entities, events, kind):
    rid, a, b = edge["id"], edge["from"], edge["to"]
    if a == b:
        raise ValueError(f"{rid} 两端是同一主体，工作台不支持自环，请核对关系端点")
    if edge.get("event_id") is not None and edge["event_id"] not in events:
        raise ValueError(rid + " 引用未知事件")
    refs = _references(edge, claims, sources)
    direct = [claims[cid] for cid in edge.get("claim_ids", [])]
    stage = edge.get("stage") or events.get(edge.get("event_id"), {}).get("stage")
    status = edge.get("status")
    flags = {status, edge["type"], *(c.get("status") for c in direct)}
    flags.update(entities[x].get("status") for x in (a, b) if entities[x].get("status") == "candidate")
    if "disputed" in flags or edge.get("disputed"):
        status = "disputed"
    elif "candidate" in flags:
        status = "candidate"
    elif "historical" in flags:
        status = "historical"
    basis = {c["kind"] for c in direct}
    if not direct:
        basis = {sources[s]["kind"] for s in edge["sources"]}
    attributed = ("分析" if "analysis" in basis or basis == {"分析"} else
                  "用户转述" if "user_report" in basis or basis == {"用户提供"} else
                  "公司自述" if "company_statement" in basis else "")
    plan = any(STAGES.search(str(s or "")) for s in
               (edge["type"], stage, edge["label"], edge.get("short_label"),
                *(c.get("stage") for c in direct), *(c.get("text") for c in direct)))
    badge = {"candidate": "待核", "disputed": "争议", "historical": "历史"}.get(status, "")
    short = edge.get("short_label") or edge["label"]
    if edge["type"] == "ownership" and edge.get("percent") is not None and not edge.get("short_label"):
        short = str(edge["percent"]) + "%"
    _text(short, rid + ".short_label")
    if plan and not STAGES.search(short):
        short = "拟议 · " + short
    if badge and badge not in short:
        short = badge + " · " + short
    if attributed and attributed not in short:
        short = attributed + " · " + short
    start, end = _interval(edge, direct)
    public = _day(edge.get("disclosed_at"), last=True)
    if public:
        for ref in refs:
            if not ref["context"] and not ref["issued"]:
                ref["known"] = public
    date = min(v["known"] for v in refs if not v["context"])
    return {
        "id": rid, "from": a, "to": b, "kind": kind, "type": edge["type"],
        "label": edge["label"], "value": short, "detail": edge.get("detail"),
        "nature": edge.get("nature"), "status": status, "stage": stage,
        "attribution": attributed, "planned": plan, "evidence": refs,
        "blocked": status in ("candidate", "disputed") or attributed in ("分析", "用户转述"),
        "date": edge.get("date"), "validFrom": start, "validTo": end,
        "lo": _day(start), "hi": _day(end, last=True), "disclosed": edge.get("disclosed_at"),
        "known": max(public, date) if public else date, "percent": edge.get("percent"),
        "amount": str(edge["amount"]) if edge.get("amount") is not None else None,
        "unit": edge.get("unit"), "currency": edge.get("currency"), "event": edge.get("event_id"),
    }


def _nodes(rows):
    # Use the original layer names when authors have supplied business groups.
    clustered = all(isinstance(n.get("cluster"), str) and n["cluster"].strip() for n in rows)
    names = list(dict.fromkeys(n.get("cluster") for n in rows)) if clustered else []
    clustered = clustered and not all(k in {*GROUPS, "people", "capital", "business", "candidate"} for k in names)
    if not clustered:
        names = ["人物", "资本", "企业", "产品与品牌", "机构"]
    icons, nodes = list(range(5)) if not clustered else [], []
    for row in rows:
        icon = GROUPS[row["type"]]
        layer = names.index(row["cluster"]) if clustered else icon
        if layer >= len(icons):
            icons.append(icon)
        aliases = row.get("aliases", [])
        if not isinstance(aliases, list) or any(not isinstance(a, str) for a in aliases):
            raise ValueError(row["id"] + " aliases 须为文本数组")
        nodes.append({
            "id": row["id"], "name": _text(row.get("short_name") or row["name"], "short_name"),
            "full": row["name"], "alias": " · ".join(aliases), "layer": layer,
            "type": row["type"], "status": row.get("status"), "role": row.get("role"),
            "cluster": row.get("cluster"), "summary": row.get("summary"), "sources": row["sources"],
        })
    return names, icons, nodes


def atlas_model(dossier):
    """Convert a validated v1 dossier into the four views' shared, allowlisted payload."""
    meta = dossier["meta"]
    config = meta.get("atlas", {})
    if not isinstance(config, dict) or set(config) - {"target_id", "date_mode", "type_labels", "path_titles"}:
        raise ValueError("meta.atlas 仅支持 target_id、date_mode、type_labels 和 path_titles")
    sources = _source_index(dossier["sources"])
    claims = {c["id"]: c for c in dossier.get("claims", [])}
    events = {ev["id"]: ev for ev in dossier.get("events", [])}
    entities = {n["id"]: n for n in dossier["entities"]}
    layers, icons, nodes = _nodes(dossier["entities"])
    labels, titles = config.get("type_labels", {}), config.get("path_titles", {})
    if not isinstance(labels, dict) or not isinstance(titles, dict) or set(titles) - entities.keys():
        raise ValueError("meta.atlas.type_labels 和 path_titles 须为映射，路径名用已有主体 ID 作键")
    for v in titles.values():
        _text(v, "meta.atlas.path_titles")
    types, edges = {}, []
    for row in dossier["relationships"]:
        key = _text(row.get("display_kind", row["type"]), "display_kind")
        if key not in types:
            label = labels.get(key, LABELS.get(key, LABELS.get(row["type"], key)))
            types[key] = _text(label, "meta.atlas.type_labels")
        edges.append(_relation(row, claims, sources, entities, events, "k" + str(list(types).index(key))))
    if set(labels) - types.keys():
        raise ValueError("meta.atlas.type_labels 含未使用的关系类别")
    root = meta["root_id"]
    default_target = next((e["to"] for e in edges if e["type"] == "proposed_acquisition"
                           and e["to"] != root and not e["blocked"]), None)
    target = config.get("target_id", meta.get("target_id", default_target))
    if target is not None and (not isinstance(target, str) or target not in entities or target == root):
        raise ValueError("工作台终点须为不同于起点的主体 ID")
    valid = edges and all(e["lo"] and not e["date"] and not e["planned"] and not e["disclosed"]
                          and not e["blocked"] and (e["status"] != "historical" or e["hi"]) for e in edges)
    mode = config.get("date_mode", "valid" if valid else "disclosed_at")
    if mode not in ("valid", "disclosed_at"):
        raise ValueError("meta.atlas.date_mode 须为 valid 或 disclosed_at")
    return {
        "meta": {
            "title": meta["title"], "root_id": root, "target_id": target, "as_of": _day(meta["as_of"]),
            "date_mode": mode, "layers": layers, "icons": icons, "path_titles": titles,
            "types": [{"key": key, "label": label} for key, label in types.items()],
            "core_ids": meta.get("core_ids", []), "is_example": bool(meta.get("is_example")),
        },
        "entities": nodes, "relationships": edges, "sources": list(sources.values()),
    }
