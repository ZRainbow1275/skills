"""Project this case's approved reading register into the offline report."""

from pathlib import Path
import re
from unicodedata import normalize

from coverage_gate import REGISTER, groups, read_register
from material_review import UNREADABLE, safe_inputs


_UNREAD = UNREADABLE | {"excerpt_only", "unavailable", "snippet", "JS_REQUIRED"}
_PRIVATE = {"private", "internal", "confidential", "restricted"}
_PRIVATE_NOTE = re.compile(
    r"内部(?:日志|备注|底稿|资料|专用|使用|核读记录)|^内部记录|仅供内部|不得公开|请勿公开|私人备注|隐私材料|"
    r"(?:研究|核读|采集|检索)日志|(?:核读人|复核人|联系方式|密码|令牌|密钥)\s*[:=]|"
    r"research[-_]ledger|reading[-_]register|material[-_]index|investigation[-_]state|"
    r"ledger_version|body_path|body_sha256|query_context|attempt_id|record_id|web_ref|turn\d+(?:search|view|open)\d+|"
    r"(?:reviewer|private|internal|password|token|secret|authorization|cookie|api[-_]?key)\s*[:=]|"
    r"file:|(?<![a-z])[a-z]:[\\/]|\\\\|(?:\.\.|materials|collection)[\\/]|/(?:home|mnt|tmp|Users|workspace|var|root)/|"
    r"@|(?<!\d)(?:1[3-9]\d[ -]?\d{4}[ -]?\d{4}|0\d{2,3}[ -]\d{7,8}|"
    r"[1-8]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dX])(?!\d)|"
    r"^data:|[<>\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]",
    re.I,
)


def _private(item):
    return (item.get("private") or item.get("internal") or item.get("public") is False
            or any(str(item.get(key, "")).strip().lower() in _PRIVATE for key in ("visibility", "status")))


def _public_note(row):
    # A withheld annotation does not invalidate an otherwise public reading.
    # Optional public wording is screened in the same way as the registered note.
    note = row.get("public_review_note", row["review_note"])
    if not isinstance(note, str):
        return ""
    note = note.strip()
    check = normalize("NFKC", note)
    if row.get("review_note_public") is False or _PRIVATE_NOTE.search(check):
        return ""
    try:
        safe_inputs(check)
    except ValueError:
        return ""
    return note


def prepare_register(work, embedded, totals=None) -> dict:
    """Reset flags in a validated dossier copy and return one public entry per work.

    The dossier root binds the register even for previews and limited reports,
    which have no full-investigation totals. Never import a research ledger.
    """
    sources = {}
    for source in embedded.get("sources", []):
        source.pop("reviewed", None)
        sources[source["id"]] = source

    meta = embedded.get("meta", {})
    name = next((e.get("name") for e in embedded.get("entities", [])
                 if e.get("id") == meta.get("root_id")), None)
    if not name or (totals and totals.get("company", name) != name):
        return {}
    if (Path(work) / REGISTER).is_symlink():
        return {}

    questions = {q["id"] for q in embedded.get("questions", [])}
    rows, _ = read_register(work, name, questions, meta.get("as_of"), sources)
    result = {}
    # Group first. Unlinked rows can still connect two copies of one original.
    for batch in groups(rows):
        for row in batch:
            sid = row.get("source_id")
            if not isinstance(sid, str) or sid not in sources:
                continue
            source = sources[sid]
            if (_private(source) or _private(row) or source.get("kind") == "user"
                    or str(source.get("status")) in _UNREAD):
                continue
            try:
                safe_inputs([source["url"], row["url"]])
            except ValueError:
                continue
            source["reviewed"] = True
            result[sid] = {"q": row["question_id"], "note": _public_note(row)}
            break
    return result
