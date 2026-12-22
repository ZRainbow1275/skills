"""Case-bound volume checks. Never count a search hit or infer reading from a download."""
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, urlencode
import hashlib
import json
import re
import unicodedata

REGISTER = "reading-register.jsonl"
LIMITS = {"works": (3000, 5000), "citations": (300, 500), "subjects": (150, 300),
          "organizations": (60, 150), "people": (30, 60), "relations": (250, 600)}
LABELS = dict(zip(LIMITS, ("全文实读", "正式引证", "有效主体", "企业及机构", "关键人物", "有据关系")))
KINDS = {"article", "filing", "report", "judgment", "interview", "study", "notice", "transcript"}
METHODS = {"host", "browser", "connector", "text", "vision"}


def clean(s):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", str(s)).casefold())


def canonical(url):
    try:
        u = urlsplit(url)
        if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password:
            return ""
        args = [(k, v) for k, v in parse_qsl(u.query)
                if not k.lower().startswith(("utm_", "spm", "fbclid", "gclid"))
                and k.lower() not in {"from", "source", "ref"}]
        return re.sub("^www[.]", "", u.hostname) + u.path.rstrip("/") + "?" + urlencode(sorted(args))
    except (ValueError, TypeError):
        return ""


def fingerprint(work):
    path = Path(work) / REGISTER
    return hashlib.sha256(path.read_bytes() if path.is_file() else b"").hexdigest()


def used_sources(obj):
    if isinstance(obj, dict):
        for key, val in obj.items():
            if key in ("sources", "source_ids") and isinstance(val, list):
                yield from (v for v in val if isinstance(v, str))
            elif key == "source_id" and isinstance(val, str):
                yield val
            else:
                yield from used_sources(val)
    elif isinstance(obj, list):
        for part in obj:
            yield from used_sources(part)


def read_register(work, name, questions, as_of, sources):
    path = Path(work) / REGISTER
    counts, rows = Counter(), []
    if not path.is_file():
        return rows, counts
    required = ("work_id", "title", "publisher", "url", "locator", "reviewer", "read_at",
                "finding", "review_note", "question_id")
    with path.open(encoding="utf-8-sig") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                a = json.loads(line)
                if not isinstance(a, dict):
                    raise ValueError
                if not name or a.get("case_name") != name:
                    counts["foreign_case"] += 1
                    continue
                if (a.get("scope") != "full" or a.get("decision") != "accepted"
                        or a.get("kind") not in KINDS or a.get("method") not in METHODS):
                    counts["not_full"] += 1
                    continue
                if any(not isinstance(a.get(k), str) or not clean(a[k]) for k in required):
                    raise ValueError
                if (a["question_id"] not in questions or not canonical(a["url"])
                        or clean(a["finding"]) in {clean(a["title"]), clean(a["review_note"])}
                        or date.fromisoformat(a["read_at"]) > date.fromisoformat(as_of)):
                    raise ValueError
                if a.get("published_at") and date.fromisoformat(a["published_at"]) > date.fromisoformat(a["read_at"]):
                    raise ValueError
                sid = a.get("source_id")
                if sid and (sid not in sources or canonical(sources[sid].get("url", "")) != canonical(a["url"])):
                    raise ValueError
                if a.get("method") in ("text", "vision") or a.get("body_sha256") or a.get("body_path"):
                    body = (Path(work) / a["body_path"]).resolve()
                    if (Path(work).resolve() not in body.parents or not body.is_file() or not body.stat().st_size
                            or hashlib.sha256(body.read_bytes()).hexdigest() != a["body_sha256"]):
                        raise ValueError
                rows.append(a)
            except (TypeError, KeyError, OSError, ValueError):
                counts["invalid"] += 1
    return rows, counts


def groups(rows):
    parents, known = list(range(len(rows))), {}

    def find(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for i, a in enumerate(rows):
        keys = [("work", clean(a["work_id"])), ("url", canonical(a["url"])),
                ("title", clean(a["publisher"]), clean(a["title"])),
                ("review", clean(a["finding"]), clean(a["review_note"]))]
        if a.get("body_sha256"):
            keys.append(("sha", a["body_sha256"]))
        for k in keys:
            parents[find(i)] = find(known.setdefault(k, i))
    out = defaultdict(list)
    for i, a in enumerate(rows):
        out[find(i)].append(a)
    return list(out.values())


def coverage(work, data, ledger):
    root = data["meta"]["root_id"]
    entities = {e["id"]: e for e in data["entities"]}
    name = entities.get(root, {}).get("name", "")
    sources = {s["id"]: s for s in data["sources"]}
    rows, rejected = read_register(work, name, {q["id"] for q in data.get("questions", [])},
                                   data["meta"].get("as_of"), sources)
    unique = groups(rows)
    rejected["duplicate"] = len(rows) - len(unique)
    # A located passage may support a fact. Only a fully read work can meet the citation quota.
    seen = {a["source_id"] for a in ledger["attempts"] if a.get("source_id") in sources
            and a.get("reading") in ("original", "reproduction", "excerpt") and a.get("locator")
            and a.get("result") and a.get("read_method") in METHODS}
    used = set(used_sources([data.get(k) for k in ("sections", "claims", "trends", "questions",
                                                    "entities", "relationships", "timeline", "findings")]))
    active = seen & used
    refs = {a["source_id"] for a in ledger["attempts"] if a.get("source_id") in active
            and a.get("reading") == "original" and not sources[a["source_id"]].get("origin_id")}
    citations = sum(any(a.get("source_id") in refs for a in group) for group in unique)
    names = {i: clean(e["name"]) for i, e in entities.items()
             if e.get("status") != "candidate" and e.get("summary") and set(e.get("sources", [])) & seen}
    edges, adj = set(), defaultdict(set)
    for r in data["relationships"]:
        u, v = r["from"], r["to"]
        if (u in names and v in names and names[u] != names[v] and r.get("detail")
                and r.get("status", "current") in ("current", "historical")
                and set(r.get("sources", [])) & seen):
            adj[u].add(v)
            adj[v].add(u)
            edges.add((u, v, clean(r["label"]), clean(r["detail"])))
    connected, todo = set(), [root] if adj[root] else []
    while todo:
        u = todo.pop()
        if u not in connected:
            connected.add(u)
            todo.extend(adj[u] - connected)
    def count(types):
        return len({names[k] for k in connected if entities[k]["type"] in types})
    values = {"works": len(unique), "citations": citations, "subjects": len({names[k] for k in connected}),
              "organizations": count({"company", "institution"}), "people": count({"person"}),
              "relations": len({(names[u], names[v], l, d) for u, v, l, d in edges if u in connected})}
    metrics = {k: dict(label=LABELS[k], actual=values[k], minimum=m, target=t,
                       gap=max(m-values[k], 0), to_target=max(t-values[k], 0))
               for k, (m, t) in LIMITS.items()}
    return {"company": name, "metrics": metrics, "excluded": dict(rejected),
            "meets_minimum": all(x["gap"] == 0 for x in metrics.values()),
            "meets_target": all(x["to_target"] == 0 for x in metrics.values())}


def blockers(result):
    return [{"code": "coverage_" + k, "path": REGISTER, "message":
             f"{r['label']} {r['actual']}/{r['minimum']}，还差 {r['gap']}，目标 {r['target']}"}
            for k, r in result["metrics"].items() if r["gap"]]
