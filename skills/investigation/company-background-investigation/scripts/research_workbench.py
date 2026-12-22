#!/usr/bin/env python3
"""Track and audit the public investigation that produced a company dossier."""
import argparse
from calendar import monthrange
from collections import Counter, defaultdict, deque
from datetime import date
import json
from pathlib import Path
import sys

from validate_dossier import load_json

DIRECTIONS = ("identity", "capital", "people", "related_entities", "products",
              "business_finance", "team", "public_records")
FACETS = {
    "company": ("identity_governance", "owners_officers", "related_entities", "business_counterparties"),
    "person": ("root_role", "other_holdings_offices", "coactors", "work_history"),
    "product": ("identifier_history", "original_creator", "developer_maker", "rights_holder",
                "operator", "publisher_channel", "payer_payee", "root_work"),
    "capital": ("payer_recipient", "vehicle_governance", "instrument_stage", "amount_basis", "root_effect"),
    "issue": (),
}
OPEN = {"queued", "active", "blocked"}
TERMINAL = {"resolved", "public_gap", "not_applicable", "context", "excluded"}
READ = {"original", "reproduction", "excerpt", "no_hit", "unavailable"}
ROUTES = {"registry", "regulator", "filing", "court", "counterparty", "author", "employer",
          "legal_terms", "store", "procurement", "technical", "archive", "reporting", "feedback",
          "public_index", "company", "user"}
SURFACES = {"overview", "profiles", "network", "questions", "timeline", "search_export"}
MANUAL = ["核对原文逐项列出的重要人物、法人、产品、金额与角色是否已处置。",
          "核对同名身份、原文指代、来源家族、独立性和反证的实际支持范围。",
          "沿每条重要路径阅读直接关系、时期及经营含义，检查调查终点是否成立。"]


def text_value(value):
    return isinstance(value, str) and bool(value.strip())


def list_value(value):
    return value if isinstance(value, list) else []


def object_value(value):
    return value if isinstance(value, dict) else {}


def strings(value):
    return [v for v in list_value(value) if text_value(v)]


def records(data, key):
    return {row["id"]: row for row in list_value(data.get(key)) if isinstance(row, dict) and text_value(row.get("id"))}


def confirmed(edge):
    return (edge.get("type") != "candidate" and edge.get("status") not in ("candidate", "disputed")
            and edge.get("disputed") is not True and bool(strings(edge.get("sources"))))


def historical_record(row, snapshot):
    """Recognize intervals that have ended by the report date, preserving source precision."""
    end = row.get("valid_to")
    if text_value(end) and text_value(snapshot):
        try:
            if len(end) == 4:
                last_day = date(int(end), 12, 31)
            elif len(end) == 7:
                year, month = map(int, end.split("-"))
                last_day = date(year, month, monthrange(year, month)[1])
            else:
                last_day = date.fromisoformat(end[:10])
            return row.get("status") != "current" and last_day <= date.fromisoformat(snapshot[:10])
        except (ValueError, OverflowError):
            pass
    return row.get("status") == "historical"


def root_paths(root, edges):
    adjacency = defaultdict(list)
    for edge_id, edge in edges.items():
        a, b = edge.get("from"), edge.get("to")
        if confirmed(edge) and text_value(a) and text_value(b):
            adjacency[a].append((b, edge_id))
            adjacency[b].append((a, edge_id))
    paths = {root: []}
    queue = deque([root])
    while queue:
        current = queue.popleft()
        for end, edge_id in adjacency[current]:
            if end not in paths:
                paths[end] = paths[current] + [edge_id]
                queue.append(end)
    return paths


def material_neighbors(dossier):
    """Observable review obligations. Semantic omissions still need a reading of the source."""
    meta = object_value(dossier.get("meta"))
    root = meta.get("root_id")
    if not text_value(root):
        return set()
    obligations = set(strings(meta.get("core_ids")))
    for edge in records(dossier, "relationships").values():
        a, b = edge.get("from"), edge.get("to")
        if confirmed(edge) and root in (a, b) and edge.get("type") in (
                "ownership", "control", "employment", "management", "founder", "fund_manager"):
            other = b if a == root else a
            if text_value(other):
                obligations.add(other)
    obligations.discard(root)
    return obligations


def branch_template(branch_id, root, *, entity=None, path=(), parent=None, source_ids=()):
    entity = entity or {"id": root, "type": "company", "name": root}
    kind = entity.get("type") if text_value(entity.get("type")) else "issue"
    kind = kind if kind in FACETS else {"investor": "capital", "institution": "company", "brand": "issue"}.get(kind, "issue")
    return {"id": branch_id, "parent_id": parent, "subject_id": entity["id"], "anchor_id": entity["id"], "path": list(path),
            "subject": entity.get("name") or entity["id"], "kind": kind, "priority": "P1" if parent else "P0",
            "priority_reason": "对目标判断有直接影响" if parent else "确定目标公司与实际经营主体",
            "question": "该主体通过什么具体事实影响目标公司？" if parent else "目标法律主体及其实际经营角色是什么？",
            "question_ids": [], "trigger_source_ids": list(source_ids), "status": "queued",
            "attempt_ids": [], "claim_ids": [], "facets": {key: {"status": "queued"} for key in FACETS[kind]}}


def init_ledger(dossier=None, *, root_id=None, mode="full"):
    if mode not in ("full", "update"):
        raise ValueError("mode 须为 full 或 update")
    if dossier is not None and not isinstance(dossier, dict):
        raise ValueError("dossier 顶层须为对象")
    dossier = dossier or {}
    source_root = object_value(dossier.get("meta")).get("root_id")
    if root_id and source_root and root_id != source_root:
        raise ValueError("root_id 与 dossier.meta.root_id 不一致")
    root = root_id or source_root
    if not text_value(root):
        raise ValueError("需要 --root-id 或具有 meta.root_id 的 --dossier")
    entities, edges = records(dossier, "entities"), records(dossier, "relationships")
    paths = root_paths(root, edges)
    branches = [branch_template("B0", root, entity=entities.get(root))]
    if mode == "full":
        for target in sorted(material_neighbors(dossier) & entities.keys() & paths.keys()):
            path = paths[target]
            branches.append(branch_template(f"B{len(branches)}", root, entity=entities[target], path=path,
                                            parent="B0", source_ids=strings(edges[path[-1]].get("sources"))))
    ledger = {"ledger_version": 1, "mode": mode, "root_id": root, "scope": "", "required_entity_ids": [],
            "question_ids": list(records(dossier, "questions")) if mode == "full" else [],
            "directions": {key: {"status": "queued", "branch_ids": []} for key in DIRECTIONS},
            "branches": branches, "attempts": [], "rounds": [], "corrections": []}
    if mode == "update":
        meta = object_value(dossier.get("meta"))
        ledger["baseline"] = {"reference": meta.get("title") or "", "as_of": meta.get("as_of") or ""}
    return ledger


def find_embedded_ledgers(dossier):
    """Return locations of private ledger payloads in public JSON, independent of a sidecar."""
    locations = []
    def visit(value, path):
        if isinstance(value, list):
            for i, child in enumerate(value):
                visit(child, f"{path}[{i}]")
        if isinstance(value, dict):
            if ("ledger_version" in value and ("branches" in value or "attempts" in value)
                    or {"directions", "branches", "attempts", "rounds"} <= value.keys()):
                locations.append(path)
                return
            for key, child in value.items():
                child_path = f"{path}.{key}"
                if str(key).lower().replace("-", "").replace("_", "") in (
                        "researchledger", "researchworkbench", "materialindex", "collectionstate",
                        "investigationstate", "credentialrefs", "loggedinplatforms", "opencliprofileref"):
                    locations.append(child_path)
                else:
                    visit(child, child_path)
        if isinstance(value, str) and value.lstrip().startswith("{") and '"ledger_version"' in value and '"branches"' in value:
            try:
                encoded = json.loads(value)
            except ValueError:
                return
            if isinstance(encoded, dict) and "ledger_version" in encoded and "branches" in encoded:
                locations.append(path)
    visit(dossier, "$")
    return locations


class Audit:
    def __init__(self, dossier, ledger):
        self.d = dossier
        self.l = ledger
        self.errors = []
        self.pending = []
        self.sources = records(dossier, "sources")
        self.claims = records(dossier, "claims")
        self.entities = records(dossier, "entities")
        self.edges = records(dossier, "relationships")
        self.questions = records(dossier, "questions")
        self.branches = self.index("branches")
        self.attempts = self.index("attempts")
        self.root = ledger.get("root_id")
        self.mode = ledger.get("mode")
        self.disposed_entities = set()
        self.branch_subjects = set()
        self.family_by_origin = {}
        self.read_sources = {a["source_id"] for a in self.attempts.values() if text_value(a.get("source_id"))
                             and a.get("reading") in ("original", "reproduction")}

    def issue(self, code, path, message, *, pending=False):
        (self.pending if pending else self.errors).append({"code": code, "path": path, "message": message})

    def index(self, key):
        result = {}
        for i, row in enumerate(self.rows(self.l.get(key), key)):
            ident = row.get("id")
            if not text_value(ident) or ident in result:
                self.issue("record_id", f"{key}[{i}]", "记录需要唯一非空 ID")
            else:
                result[ident] = row
        return result

    def rows(self, value, path):
        if not isinstance(value, list):
            self.issue("array", path, "须为数组")
            return []
        for i, row in enumerate(value):
            if not isinstance(row, dict):
                self.issue("object", f"{path}[{i}]", "记录须为对象")
        return [row for row in value if isinstance(row, dict)]

    def required_text(self, row, keys, path):
        for key in keys:
            if not text_value(row.get(key)):
                self.issue("required_text", f"{path}.{key}", "需要具体非空内容")

    def references(self, values, index, path):
        if not isinstance(values, list):
            self.issue("references", path, "须为 ID 数组")
            return []
        valid = []
        for ident in values:
            if not text_value(ident) or ident not in index or ident in valid:
                self.issue("reference", path, f"引用丢失、重复或格式错误：{ident}")
            else:
                valid.append(ident)
        return valid

    def origin(self, ident):
        visited = set()
        while text_value(ident) and ident in self.sources and ident not in visited:
            visited.add(ident)
            parent = self.sources[ident].get("origin_id")
            if not parent:
                return ident
            ident = parent
        return None

    def visit_attempts(self):
        for aid, row in self.attempts.items():
            path = f"attempts.{aid}"
            self.required_text(row, ("route", "origin_family", "query", "target", "date", "reading", "result"), path)
            if row.get("route") not in tuple(ROUTES) or row.get("reading") not in tuple(READ):
                self.issue("attempt_type", path, "核验路径或阅读状态无效")
            try:
                if date.fromisoformat(row.get("date")).isoformat() != row["date"]:
                    raise ValueError()
            except (TypeError, ValueError):
                self.issue("attempt_date", path, "日期须为实际查询日 YYYY-MM-DD")
            sid = row.get("source_id")
            read = row.get("reading") in ("original", "reproduction", "excerpt")
            if read or sid is not None:
                if not text_value(sid) or sid not in self.sources:
                    self.issue("attempt_source", path, "读到的材料须指向公开 dossier.sources 或用户内部来源")
                else:
                    origin = self.origin(sid)
                    family = row["origin_family"].strip().casefold() if text_value(row.get("origin_family")) else ""
                    if origin is None:
                        self.issue("source_origin", path, "来源祖先缺失或循环")
                    elif text_value(family) and self.family_by_origin.setdefault(origin, family) != family:
                        self.issue("origin_family", path, "同一原稿及其转载须使用同一来源家族")
                    source = self.sources[sid]
                    if row.get("reading") == "original" and (source.get("origin_id")
                            or source.get("status") in ("excerpt_only", "unavailable", "metadata_only")):
                        self.issue("source_reading", path, "来源记录与已读原文标记冲突")
                    if row.get("reading") == "reproduction" and not source.get("origin_id"):
                        self.issue("reproduction_origin", path, "转载须在来源中连接到原稿 origin_id")
            if read:
                self.required_text(row, ("locator",), path)
                for j, item in enumerate(self.rows(row.get("discoveries"), path + ".discoveries")):
                    here = f"{path}.discoveries[{j}]"
                    self.required_text(item, ("subject", "role"), here)
                    entity = item.get("entity_id")
                    if entity is not None and (not text_value(entity) or entity not in self.entities):
                        self.issue("discovery_entity", here, "已知主体须指向 dossier.entities")
                    action = item.get("disposition")
                    if action == "branch":
                        bid = item.get("branch_id")
                        if not text_value(bid) or bid not in self.branches:
                            self.issue("unrouted_discovery", here, "影响判断的新对象或角色缺少分支")
                        elif sid not in strings(self.branches[bid].get("trigger_source_ids")):
                            self.issue("discovery_trigger", here, "下游分支须保存触发它的来源")
                    elif action in ("context", "excluded"):
                        self.required_text(item, ("reason",), here)
                    else:
                        self.issue("unrouted_discovery", here, "每项须入分支或说明作为背景/排除的理由")
                    if action == "branch" and text_value(entity) and text_value(item.get("branch_id")):
                        branch = self.branches.get(item["branch_id"], {})
                        if branch.get("subject_id", branch.get("anchor_id")) != entity:
                            self.issue("discovery_subject", here, "已识别的具名主体应路由到该主体的分支")
                    if text_value(entity) and action in ("branch", "context", "excluded"):
                        self.disposed_entities.add(entity)

    def two_public_routes(self, aids):
        choices = []
        for aid in aids:
            row = self.attempts[aid]
            sid = row.get("source_id")
            origin = self.origin(sid)
            source = self.sources.get(origin, {})
            route = row.get("route")
            family = row["origin_family"].strip().casefold() if text_value(row.get("origin_family")) else ""
            if (route not in tuple(ROUTES - {"user"}) or source.get("kind") in ("user", "analysis")
                    or row.get("reading") == "excerpt" or not text_value(family)):
                continue
            target = str(row.get("target", "")).strip().lower().rstrip("/")
            raw_url = source.get("url")
            address = str(raw_url or "").split("#", 1)[0].strip().lower().rstrip("/") or target
            if not address or not target:
                continue
            for prev in choices:
                if (prev[0] != route and prev[1] != family and (not origin or origin != prev[2])
                        and prev[3] != address and prev[4] != target):
                    return True
            choices.append((route, family, origin, address, target))
        return False

    def check_claims(self, cids, aids, path):
        read_sources = {row.get("source_id") for aid in aids for row in [self.attempts[aid]]
                        if row.get("reading") in ("original", "reproduction") and text_value(row.get("source_id"))}
        for cid in cids:
            claim = self.claims[cid]
            sources = self.references(claim.get("source_ids"), self.sources, f"claims.{cid}.source_ids")
            if not text_value(claim.get("text")) or not text_value(claim.get("locator")):
                self.issue("claim_locator", path, f"主张 {cid} 需要正文及原文定位")
            if not read_sources.intersection(sources):
                self.issue("claim_unread", path, f"主张 {cid} 缺少与其来源对应的已读材料")

    def disposition(self, row, path, *, aids, cids, important, facet=False):
        status = row.get("status")
        allowed = OPEN | ({"resolved", "public_gap", "not_applicable"} if facet else TERMINAL)
        if self.mode == "update" and status == "unchanged":
            self.required_text(row, ("reason",), path)
            return
        if status not in tuple(allowed):
            self.issue("status", path, "处置状态无效")
        elif status in OPEN:
            if important:
                self.issue("open_facet" if facet else "open_priority", path, "仍有重要分支或必查面向待处理", pending=True)
        elif status == "resolved":
            if not cids:
                self.issue("resolution_claim", path, "已解决的事实需要可定位的主张")
            self.check_claims(cids, aids, path)
        elif status == "public_gap":
            self.required_text(row, ("reason",), path)
            if not self.two_public_routes(aids):
                self.issue("gap_routes", path, "公开缺口需要两条不同且独立的实际公开核查路线")
        else:
            self.required_text(row, ("reason",), path)

    def check_path(self, row, path):
        route = self.references(row.get("path"), self.edges, path + ".path")
        current = self.root
        walked = {current} if text_value(current) else set()
        for rid in route:
            edge = self.edges[rid]
            left, right = edge.get("from"), edge.get("to")
            if not confirmed(edge) or current not in (left, right) or not text_value(left) or not text_value(right):
                self.issue("branch_path", path, "从根出发的路径须由连续、有出处的确认边构成")
                return
            self.references(edge.get("sources"), self.sources, f"relationships.{rid}.sources")
            current = right if current == left else left
            if current in walked or current not in self.entities:
                self.issue("branch_path", path, "路径存在回环或主体缺失")
                return
            walked.add(current)
        anchor = row.get("anchor_id")
        if not text_value(anchor) or anchor not in self.entities or anchor != current:
            self.issue("branch_path", path, "路径须到达声明的最近已核实锚点")
        return anchor

    def visit_branches(self):
        root_branches = []
        touched_questions = set()
        for bid, row in self.branches.items():
            path = f"branches.{bid}"
            self.required_text(row, ("subject", "question", "priority_reason"), path)
            anchor = self.check_path(row, path)
            subject = row.get("subject_id", anchor)
            if subject is not None:
                if not text_value(subject) or subject not in self.entities:
                    self.issue("branch_subject", path, "已知调查对象应指向 dossier.entities")
                else:
                    self.branch_subjects.add(subject)
            parent = row.get("parent_id")
            if parent is None:
                root_branches.append(bid)
                if anchor != self.root or row.get("kind") != "company" or row.get("priority") != "P0":
                    self.issue("root_branch", path, "起始分支须为根公司的 P0 调查")
            elif not text_value(parent) or parent not in self.branches:
                self.issue("branch_parent", path, "父分支不存在")
            claims = self.references(row.get("claim_ids"), self.claims, path + ".claim_ids")
            aids = self.references(row.get("attempt_ids"), self.attempts, path + ".attempt_ids")
            triggers = self.references(row.get("trigger_source_ids"), self.sources, path + ".trigger_source_ids")
            if parent is not None and not triggers:
                self.issue("branch_trigger", path, "子分支需要触发它的原始材料或用户来源")
            qids = self.references(row.get("question_ids"), self.questions, path + ".question_ids")
            touched_questions.update(qids)
            priority, kind, status = row.get("priority"), row.get("kind"), row.get("status")
            if priority not in ("P0", "P1", "P2", "P3") or kind not in tuple(FACETS):
                self.issue("branch_type", path, "卡型或优先级无效")
                continue
            important = priority in ("P0", "P1")
            if status in tuple(TERMINAL):
                self.required_text(row, ("reopen_when",), path)
                if not qids and important:
                    self.issue("branch_question", path, "关键分支须接回一个具体核心问题")
                if parent is None and status != "resolved":
                    self.issue("root_outcome", path, "确认根公司的身份及经营范围后方可收口")
                if status == "resolved":
                    self.required_text(row, ("result",), path)
                if status == "resolved" and subject and subject != anchor:
                    self.issue("branch_path", path, "已解决主体的确认路径应到达该主体")
                if important and status in ("context", "excluded", "not_applicable"):
                    if status == "context" or not any(self.attempts[a].get("reading") in ("original", "reproduction") for a in aids):
                        self.issue("priority_disposition", path, "关键分支须实际查证；排除或不适用时记录所读原文")
                if important and self.mode == "full":
                    for rid in strings(row.get("path")):
                        if rid in self.edges and not self.read_sources.intersection(strings(self.edges[rid].get("sources"))):
                            self.issue("path_unread", path, f"确认路径中尚无实际已读出处：{rid}", pending=True)
            elif not important and status in tuple(OPEN):
                self.required_text(row, ("later_reason", "reopen_when"), path)
            elif self.mode == "update" and status == "unchanged":
                self.required_text(row, ("reopen_when",), path)
            self.disposition(row, path, aids=aids, cids=claims, important=important)
            complete_facets = (important or status in ("resolved", "public_gap")) and status not in ("context", "excluded", "not_applicable", "unchanged")
            facets = object_value(row.get("facets"))
            if complete_facets:
                for key in FACETS[kind]:
                    item = facets.get(key)
                    here = f"{path}.facets.{key}"
                    if not isinstance(item, dict):
                        self.issue("missing_facet", here, "必查面向尚未登记", pending=True)
                        continue
                    if item.get("status") == "public_gap" and "attempt_ids" not in item:
                        self.issue("field_gap", here, "逐项列出针对该具体缺口的实际查询")
                    fa = self.references(item["attempt_ids"], self.attempts, here + ".attempt_ids") if "attempt_ids" in item else aids
                    fc = self.references(item["claim_ids"], self.claims, here + ".claim_ids") if "claim_ids" in item else claims
                    if set(fa) - set(aids):
                        self.issue("facet_attempt", here, "面向引用的查询须列入所属分支")
                    self.disposition(item, here, aids=fa, cids=fc, important=True, facet=True)
        if len(root_branches) != 1:
            self.issue("root_branch", "branches", "须有唯一一个根分支")
        for bid in self.branches:
            seen, ident = set(), bid
            while text_value(ident) and ident in self.branches:
                if ident in seen:
                    self.issue("branch_cycle", f"branches.{bid}", "分支父链存在循环")
                    break
                seen.add(ident)
                ident = self.branches[ident].get("parent_id")
        return touched_questions

    def visit_directions(self):
        matrix = object_value(self.l.get("directions"))
        if self.mode == "update" and not any(object_value(matrix.get(k)).get("status") in ("covered", "public_gap") for k in DIRECTIONS):
            self.issue("update_scope", "directions", "应指出本次实际复核的调查方向", pending=True)
        for key in DIRECTIONS:
            path = f"directions.{key}"
            row = object_value(matrix.get(key))
            status = row.get("status")
            bids = self.references(row.get("branch_ids", []), self.branches, path + ".branch_ids")
            if status in ("covered", "public_gap"):
                outcomes = {str(self.branches[bid].get("status")) for bid in bids}
                required = "resolved" if status == "covered" else "public_gap"
                if required not in outcomes and not (status == "public_gap" and any(
                        object_value(f).get("status") == "public_gap" for bid in bids
                        for f in object_value(self.branches[bid].get("facets")).values())):
                    self.issue("direction_outcome", path, "覆盖结论应能回到相应的已解分支或具体公开缺口")
            elif status == "not_applicable" or status == "unchanged" and self.mode == "update":
                self.required_text(row, ("reason",), path)
            elif status in tuple(OPEN) or status is None:
                self.issue("open_direction", path, "调查方向尚未处理", pending=True)
            else:
                self.issue("direction_status", path, "覆盖状态与调查模式不匹配")
            if self.mode == "full" and key == "identity" and status not in ("covered", *OPEN, None):
                self.issue("identity_direction", path, "完整调查须覆盖根主体身份")

    def visit_rounds(self):
        seen_phases, used = [], set()
        for i, row in enumerate(self.rows(self.l.get("rounds"), "rounds")):
            path = f"rounds[{i}]"
            phase = row.get("phase")
            if phase not in ("discovery", "expansion", "countercheck"):
                self.issue("round_phase", path, "未知调查轮次")
                continue
            bids = self.references(row.get("branch_ids"), self.branches, path + ".branch_ids")
            aids = self.references(row.get("attempt_ids"), self.attempts, path + ".attempt_ids")
            self.required_text(row, ("result",), path)
            if phase == "countercheck":
                self.required_text(row, ("alternative",), path)
            signatures = {tuple(str(self.attempts[a].get(k, "")).strip().casefold() for k in
                          ("route", "query", "target", "locator", "date")) for a in aids}
            if not bids or not signatures - used:
                self.issue("round_work", path, "每轮需要相关分支及本轮实际增加的查询或阅读")
            assigned = {aid for bid in bids for aid in strings(self.branches[bid].get("attempt_ids"))}
            if set(aids) - assigned:
                self.issue("round_assignment", path, "本轮查询须归入所列的研究分支")
            seen_phases.append(phase)
            used.update(signatures)
        required = ("expansion", "countercheck") if self.mode == "update" else ("discovery", "expansion", "countercheck")
        cursor = 0
        for phase in seen_phases:
            if cursor < len(required) and phase == required[cursor]:
                cursor += 1
        if cursor < len(required):
            self.issue("missing_round", "rounds", "须完成依序的" + "、".join(required) + "，各轮可反复执行", pending=True)

    def visit_questions(self, touched):
        ids = set(self.references(self.l.get("question_ids"), self.questions, "question_ids"))
        if self.mode == "full":
            if "question_structure_override" in self.l:
                path = "question_structure_override"
                override = object_value(self.l[path])
                count = override.get("count")
                if (type(count) is not int or count < 1 or not text_value(override.get("user_instruction"))
                        or not text_value(override.get("reason"))):
                    self.issue("question_override", path, "须记录用户明确的结构指令、采用理由和正整数题数")
                elif len(self.questions) != count:
                    self.issue("question_scope", path, "实际题数须与用户明确指定的结构一致", pending=True)
            elif len(self.questions) < 8:
                self.issue("question_scope", "question_ids", "完整调查默认至少覆盖八个核心问题", pending=True)
            if ids != self.questions.keys():
                self.issue("question_scope", "question_ids", "完整调查须覆盖报告实际设定的每一道问题", pending=True)
        if not ids or not touched <= ids:
            self.issue("question_scope", "question_ids", "将本次涉及的问题纳入复核范围", pending=True)
        used_answers = set()
        for qid in sorted(ids):
            q = self.questions[qid]
            path = f"questions.{qid}"
            answer = q.get("answer")
            norm = "".join(answer.split()).strip("。.").lower() if isinstance(answer, str) else ""
            if not norm or norm in ("待查", "待补", "见目录", "详见附件", "tbd", "todo", "seeappendix") or norm in used_answers:
                self.issue("question_answer", path, "具体回答为空、仍为占位或与另一题完全重复", pending=True)
            used_answers.add(norm)
            boxes = [q] + [e for e in list_value(q.get("evidence")) if isinstance(e, dict)]
            cids = set()
            for box in boxes:
                cids.update(self.references(box.get("claim_ids", []), self.claims, path + ".claim_ids"))
            if not cids:
                self.issue("question_claims", path, "核心回答缺少定位主张", pending=True)
            aids = {aid for row in self.branches.values() if qid in strings(row.get("question_ids"))
                    for aid in strings(row.get("attempt_ids")) if aid in self.attempts}
            if not aids:
                self.issue("question_branch", path, "问题未连接到本次有实际阅读的分支", pending=True)
            else:
                self.check_claims(cids, aids, path)

    def visit_corrections(self):
        visible = self.d.keys() - {"sources", "evidence_manifest", "revision"}
        snapshot = object_value(self.d.get("meta")).get("as_of")
        def public_strings(value, historical_ok):
            if isinstance(value, dict):
                if historical_ok and historical_record(value, snapshot):
                    return
                for key, item in value.items():
                    if key not in ("sources", "source_ids", "locator", "excerpt", "revision", "data_uri", "path", "sha256"):
                        yield from public_strings(item, historical_ok)
            elif isinstance(value, list):
                for item in value:
                    yield from public_strings(item, historical_ok)
            elif isinstance(value, str):
                yield value
        for i, row in enumerate(self.rows(self.l.get("corrections"), "corrections")):
            path = f"corrections[{i}]"
            self.required_text(row, ("id", "result"), path)
            kind = row.get("kind")
            if kind not in ("addition", "change", "error"):
                self.issue("correction_kind", path, "更正须区分补充、历史变化与纠错")
            sids = self.references([row.get("source_id")], self.sources, path + ".source_id")
            bids = self.references([row.get("branch_id")], self.branches, path + ".branch_id")
            cids = self.references(row.get("claim_ids"), self.claims, path + ".claim_ids")
            if not cids or not bids or not sids or not any(
                    sid in strings(self.branches[bids[0]].get("trigger_source_ids")) for sid in sids):
                self.issue("correction_trace", path, "更正须保存触发出处、分支及替代主张")
            if cids and bids:
                self.check_claims(cids, [a for a in strings(self.branches[bids[0]].get("attempt_ids")) if a in self.attempts], path)
            if not SURFACES <= set(strings(row.get("reviewed"))):
                self.issue("correction_surfaces", path, "更正还需检查首页、人物、图谱、问答、时间线及搜索导出", pending=True)
            old = strings(row.get("obsolete_claim_ids")) + strings(row.get("obsolete_relationship_ids"))
            phrases = strings(row.get("stale_phrases"))
            if kind != "addition" and not (old or phrases):
                self.issue("correction_residual", path, "列出需检查的旧事实/关系 ID 或具体过时断言")
            for key, table in (("obsolete_claim_ids", self.claims), ("obsolete_relationship_ids", self.edges)):
                for ident in strings(row.get(key)):
                    entry = table.get(ident)
                    if entry and not (kind == "change" and historical_record(entry, snapshot)):
                        self.issue("stale_correction", path, f"被更正的事实仍在资料中：{ident}")
            if phrases:
                for key in sorted(visible):
                    if any(p in value for value in public_strings(self.d.get(key), kind == "change") for p in phrases):
                        self.issue("stale_correction", f"{path}/{key}", "读者可见字段仍含记录为过时的具体断言")

    def run(self, strict):
        if type(self.l.get("ledger_version")) is not int or self.l.get("ledger_version") != 1 or self.mode not in ("full", "update"):
            self.issue("ledger_format", "$", "需要 ledger_version=1 及 full/update 模式")
        if not text_value(self.root) or self.root != object_value(self.d.get("meta")).get("root_id") or self.root not in self.entities:
            self.issue("root_mismatch", "root_id", "日志根须对应公开 dossier 的根主体")
        if not text_value(self.l.get("scope")):
            self.issue("scope", "scope", "填写决策目的、调查对象和本次复核范围", pending=True)
        if self.mode == "update":
            baseline = object_value(self.l.get("baseline"))
            if not text_value(baseline.get("reference")) or not text_value(baseline.get("as_of")):
                self.issue("baseline", "baseline", "记录实际旧稿的可识别版本及原资料截至日", pending=True)
        for path in find_embedded_ledgers(self.d):
            self.issue("embedded_ledger", path, "请把内部研究日志移至独立文件，公开报告会嵌入 dossier 内容")
        self.visit_attempts()
        touched = self.visit_branches()
        required = set(self.references(self.l.get("required_entity_ids"), self.entities, "required_entity_ids"))
        for ident in sorted(required - self.branch_subjects):
            self.issue("missing_required_branch", "required_entity_ids", f"用户指定或关键主体尚无独立研究分支：{ident}", pending=True)
        if self.mode == "full":
            for ident in sorted(material_neighbors(self.d) - self.branch_subjects - self.disposed_entities):
                self.issue("missing_material_branch", "branches", f"核心节点或直接治理主体缺少后续处置：{ident}", pending=True)
        self.visit_directions()
        self.visit_rounds()
        self.visit_questions(touched)
        self.visit_corrections()
        ready = not self.errors and not self.pending
        return {"ok": not self.errors and (ready or not strict), "ready_for_completion": ready,
                "errors": self.errors, "open_items": self.pending,
                "diagnostics": {"branches": len(self.branches), "attempts": len(self.attempts),
                                "source_families": len({r.get("origin_family") for r in self.attempts.values() if text_value(r.get("origin_family"))}),
                                "branch_status": dict(Counter(str(r.get("status")) for r in self.branches.values()))},
                "manual_review": MANUAL}


def audit_research(dossier, ledger, *, strict=False):
    """Validate process records. In strict mode unfinished material work also prevents success."""
    if not isinstance(dossier, dict) or not isinstance(ledger, dict):
        return {"ok": False, "ready_for_completion": False, "errors": [
            {"code": "object", "path": "$", "message": "dossier 与独立 ledger 均须为 JSON 对象"}],
                "open_items": [], "diagnostics": {}, "manual_review": MANUAL}
    return Audit(dossier, ledger).run(strict)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("init", help="从根 ID 或已有档案生成未完成的研究台账")
    create.add_argument("--dossier", type=Path)
    create.add_argument("--root-id")
    create.add_argument("--mode", choices=("full", "update"), default="full")
    create.add_argument("--ledger", "--out", type=Path)
    check = commands.add_parser("audit", help="核对公开档案和独立研究台账")
    check.add_argument("--dossier", type=Path, required=True)
    check.add_argument("--ledger", type=Path, required=True)
    check.add_argument("--strict", action="store_true", help="重要未决项也导致非零退出")
    check.add_argument("--json", action="store_true")
    options = parser.parse_args(argv)
    try:
        dossier = load_json(options.dossier) if options.dossier else None
        if options.command == "init":
            ledger = init_ledger(dossier, root_id=options.root_id, mode=options.mode)
            output = options.ledger or (options.dossier.parent if options.dossier else Path.cwd()) / "research-ledger.json"
            payload = json.dumps(ledger, ensure_ascii=False, indent=2) + "\n"
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("x", encoding="utf-8") as stream:
                stream.write(payload)
            print(f"已创建独立研究日志：{output}")
            return 0
        if options.dossier.resolve() == options.ledger.resolve():
            raise ValueError("公开 dossier 与内部 ledger 须为两个文件")
        result = audit_research(dossier, load_json(options.ledger), strict=options.strict)
        if options.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print("研究记录已就绪，仍需逐项复核原文。" if result["ready_for_completion"] else "研究过程尚有待处理事项。")
            for item in result["errors"] + result["open_items"]:
                print(f'{item["code"]} {item["path"]}  {item["message"]}')
        return 0 if result["ok"] else 1
    except (OSError, ValueError, RecursionError) as exc:
        if options.command == "audit" and options.json:
            print(json.dumps({"ok": False, "ready_for_completion": False, "errors": [
                {"code": "input", "path": "$", "message": str(exc)}], "open_items": [],
                "diagnostics": {}, "manual_review": MANUAL}, ensure_ascii=False))
        else:
            print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
