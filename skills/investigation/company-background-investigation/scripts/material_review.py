"""Offline intake. Keep source bytes and reading aids separate from reviewed claims."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import parse_qsl, urlsplit

from validate_dossier import image_type, load_json

INDEX = "material-index.json"
PROTECTED = re.compile(
    r"^(?:cookie|set_cookie|authorization|proxy_authorization|password|passwd|passphrase|"
    r"(?:x_)?api_key|apikey|secret|client_secret|credentials?|session_?id|"
    r"(?:access_|refresh_|xsec_|auth_|id_)?token|signature|x_amz_signature|"
    r"x_oss_signature|x_goog_signature|sig|private_key)$", re.I)
UNREADABLE = {"empty_shell", "summary_only", "partial", "metadata_only", "blocked", "empty"}
NULLS = {"", "-", "--", "—", "–", "n/a", "null", "none", "未披露", "暂无", "未知"}


def safe_inputs(value):
    """Check only supplied data, never look up an account, credential store or profile."""
    if isinstance(value, dict):
        for key, child in value.items():
            if PROTECTED.fullmatch(key.replace("-", "_")):
                raise ValueError("移除凭据字段，官方授权只在宿主连接或浏览器内完成")
            safe_inputs(child)
    elif isinstance(value, list):
        for child in value:
            safe_inputs(child)
    elif isinstance(value, str) and not value.startswith("data:image/"):
        if re.search(r"(?im)^\s*(?:authorization|cookie|set-cookie)\s*:|\bbearer\s+[a-z0-9._~-]{12,}", value):
            raise ValueError("移除请求头和会话值，只保留公开资料")
        for url in re.findall(r'https?://[^\s<>"\']+', value, re.I):
            parsed = urlsplit(url)
            if (parsed.username is not None or parsed.password is not None or
                    any(PROTECTED.fullmatch(k.replace("-", "_")) for part in (parsed.query, parsed.fragment)
                        for k, _ in parse_qsl(part, keep_blank_values=True))):
                raise ValueError("来源地址含身份或临时授权字段，请换为可公开的原始地址")


def save(path, data):
    payload = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False).encode() + b"\n"
    write_bytes(path, payload)


def write_bytes(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def relative_file(root, name):
    if (not isinstance(name, str) or not name or Path(name).is_absolute()
            or re.match(r"^(?:[a-z]+:|[\\/])", name, re.I)):
        raise ValueError("材料路径应相对所在目录")
    root = Path(root).resolve()
    path = (root / name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("材料缺失或不在指定目录内")
    return path


def verify(raw, row):
    if not raw or type(row.get("bytes")) is not int or row["bytes"] != len(raw) or row.get("sha256") != digest(raw):
        raise ValueError("材料字节数或 SHA-256 与清单不符，请复核原始收据")


def missing(value):
    return value is None or isinstance(value, str) and value.strip().lower() in NULLS


def field_checks(rows):
    """Keep codes and decimals as text. Conversion is only for declared same-basis amounts."""
    if not isinstance(rows, list):
        raise ValueError("字段对照文件应为数组")
    out = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("name"), str) or not row["name"].strip():
            raise ValueError("每个字段对照请填写 name")
        raw = row.get("raw")
        state = "absent" if "raw" not in row else "empty" if missing(raw) else "present"
        item = dict(row, raw_state=state, normalized=None if missing(raw) else raw)
        if "projected" in row:
            item["projection_changed"] = (type(row["projected"]) is not type(raw) or row["projected"] != raw)
        if "reported" in row or "scale" in row:
            item["amount_check"] = "unknown"
            if not missing(raw) and not missing(row.get("reported")):
                values = (raw, row["reported"], row.get("scale", "1"))
                if not all(isinstance(v, str) and re.fullmatch(r"[+-]?\d{1,60}(?:\.\d{1,30})?", v) for v in values):
                    raise ValueError("精确金额 raw、披露值 reported 和单位倍数 scale 须用十进制字符串")
                exact, shown, scale = map(Decimal, values)
                if scale <= 0:
                    raise ValueError("scale 必须大于 0")
                with localcontext() as context:
                    context.prec = 220
                    try:
                        difference = exact - shown * scale
                        rounded = (exact / scale).quantize(Decimal(1).scaleb(shown.as_tuple().exponent),
                                                           rounding=ROUND_HALF_UP)
                    except InvalidOperation as exc:
                        raise ValueError("金额精度超出范围") from exc
                    item.update(difference_raw_unit=str(difference), rounded=str(rounded),
                                amount_check="equal" if not difference else "rounding" if rounded == shown else "different")
        out.append(item)
    return out


class Body(HTMLParser):
    """Read a likely article block without scripts, menus, styles, or network requests."""
    SKIP = {"script", "style", "head", "nav", "footer", "aside", "noscript", "template", "form", "svg"}
    VOID = set("area base br col embed hr img input link meta param source track wbr".split())

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.parts = {0: []}

    def handle_starttag(self, tag, attrs):
        if tag in self.VOID:
            return
        fields = dict(attrs)
        ident = (fields.get("id") or "").casefold()
        classes = (fields.get("class") or "").casefold().split()
        ignore = (tag in self.SKIP or "hidden" in fields or fields.get("aria-hidden") == "true"
                  or self.stack and self.stack[-1][1] < 0)
        rank = (3 if ident in {"notice_content", "js_content", "article-content", "article_content", "zoom"}
                or any(c in {"article-content", "article-body", "rich_media_content"} for c in classes)
                else 2 if tag == "article" else 1 if tag == "main" or fields.get("role") == "main" else 0)
        rank = -1 if ignore else max(rank, self.stack[-1][1] if self.stack else 0)
        self.stack.append((tag, rank))
        if rank >= 0:
            self.parts.setdefault(rank, [])

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        rank = self.stack[-1][1] if self.stack else 0
        if rank >= 0 and data.strip():
            self.parts[rank].append(data.strip())

    def body(self):
        return "\n".join(self.parts[max(self.parts)])


def split_pages(text):
    pages = text.split("\f")
    if pages and pages[-1] == "":
        pages.pop()
    return pages


def shell(text):
    short = "".join(text.split()).lower()
    return (not re.search(r"\w", short) or short in NULLS or
            len(short) < 350 and re.search(
                r"(请先登录|登录后查看|访问受限|安全验证|验证码|加载中|请开启javascript|enablejavascript|accessdenied|justamoment)",
                short) is not None)


def classify(raw, extension):
    if not raw:
        return "empty", "", None
    if raw[:1024].lstrip().startswith(b"%PDF-"):
        return "pdf", ".pdf", None
    if extension in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".avif"} or raw.startswith(
            (b"\x89PNG", b"\xff\xd8", b"GIF8", b"BM", b"RIFF")):
        kind = image_type(raw)
        if kind and kind != "image/svg+xml":
            return "image", "." + kind.split("/")[1], None
    if extension in {".docx", ".xlsx", ".pptx", ".xls", ".doc", ".ods", ".odt", ".tif", ".tiff"}:
        return "document", extension, None
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = raw.decode("gb18030")
        except UnicodeDecodeError:
            return "document", ".bin", None
    if "\x00" in text:
        return "document", ".bin", None
    if extension in {".html", ".htm"} or re.search(r"<(?:!doctype html|html|article|body|main|div|script)\b", text[:2048], re.I):
        parser = Body()
        parser.feed(text)
        parser.close()
        return "html", ".html", parser.body()
    if extension in {".json", ".jsonl", ".csv", ".tsv"} or text.lstrip().startswith(("{", "[")):
        return "structured", extension if extension in {".jsonl", ".csv", ".tsv"} else ".json", text
    return "text", ".txt", text


def poppler(tool, args):
    try:
        result = subprocess.run([tool, *args], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=90, check=False)
        return result.stdout if not result.returncode else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def inspect(raw, extension, archive, *, pages=()):
    kind, suffix, text = classify(raw, extension)
    key = digest(raw)
    item = {"id": "M-" + key[:20], "kind": kind, "sha256": key, "bytes": len(raw),
            "origins": [], "derived": [], "route": "read"}
    if not raw:
        raise ValueError("文件没有字节，请保留传输收据并查找原件")
    archive.mkdir(parents=True, exist_ok=True)
    if archive.resolve() != archive:
        raise ValueError("材料目录须为任务中的独立本地目录")

    def persist(data, ext):
        path = archive / (digest(data) + ext)
        info = {"path": path.relative_to(archive.parent).as_posix(), "bytes": len(data), "sha256": digest(data)}
        if path.is_symlink():
            raise ValueError("材料文件不得使用符号链接")
        if path.exists():
            verify(path.read_bytes(), info)
        else:
            write_bytes(path, data)
        return info

    item.update(persist(raw, suffix))
    source = str(archive.parent / item["path"])
    if kind == "pdf":
        output = poppler("pdftotext", ["-layout", "-enc", "UTF-8", source, "-"]) if shutil.which("pdftotext") else None
        if output is None:
            item.update(route="vision", text_layer="unavailable")
        else:
            text = output.decode(errors="replace")
            page_text = split_pages(text)
            blanks = [i for i, block in enumerate(page_text, 1)
                      if not re.search(r"[^\W\d_]", block.replace("\ufffd", ""))]
            item.update(pages=len(page_text), vision_pages=blanks)
            if not page_text or len(blanks) == len(page_text):
                item.update(route="vision", text_layer="empty")
            elif blanks:
                item.update(route="read_and_vision", text_layer="mixed")
            else:
                item.update(text_layer="present")
    elif kind == "image":
        item.update(route="vision")
    elif kind in {"structured", "document"}:
        item.update(route="inspect_fields" if kind == "structured" else "open_original")
    elif shell(text):
        item.update(route="empty_shell")
    if text is not None:
        item["characters"] = len(text.strip())
        if text.strip() and kind in {"html", "pdf"}:
            item["derived"].append(dict(persist(text.encode(), ".txt"), representation="extracted_text"))
    if pages and kind != "pdf":
        raise ValueError("--page 只适用于 PDF")
    for page in sorted(set(pages)):
        if page < 1 or item.get("pages") and page > item["pages"]:
            raise ValueError("PDF 页码越界，使用从 1 开始的物理页序")
        png = poppler("pdftoppm", ["-f", str(page), "-l", str(page), "-singlefile", "-scale-to", "2000",
                                   "-png", source])
        if not png or not png.startswith(b"\x89PNG"):
            raise ValueError("无法生成页图，请用宿主 PDF 阅读器检查该页或安装 Poppler")
        item["derived"].append(dict(persist(png, ".png"), representation="screenshot", page=page))
    return item


def origin_route(origin, kind, route):
    scope = origin.get("content_scope")
    if route == "empty_shell" or origin.get("collection_status") == "JS_REQUIRED":
        return "empty_shell"
    # public-http deliberately treats an archived attachment as partial until the
    # investigator inspects it. Route by its bytes without upgrading the receipt.
    if origin.get("representation") == "original_file" and kind in {"pdf", "image"}:
        return route
    if (origin.get("representation") == "original_file" and kind in {"html", "text"}
            and origin.get("collection_status") == "OK_PARTIAL" and origin.get("content_kind") == "visible_text"):
        return route
    if (origin.get("content_kind") == "announcement_body" and
            origin.get("representation") in {"api_response", "cli_stdout"}):
        return "partial"
    if scope == "snippet" or origin.get("content_kind") in {"summary", "snippet", "abstract"}:
        return "summary_only"
    if scope == "metadata" or origin.get("content_kind") in {"index", "search", "search_result"}:
        return "metadata_only"
    if scope == "partial":
        return "partial"
    if scope == "ocr":
        return "vision"
    if scope and not str(origin.get("collection_status", "")).upper().startswith(("OK", "FULL", "AVAILABLE")):
        return "blocked"
    if kind == "structured" and scope == "full" and origin.get("representation") == "cli_stdout":
        return "inspect_fields"
    return route


def collection_files(folder):
    folder = folder.resolve()
    records = {}
    evidence_path = relative_file(folder, "evidence.jsonl")
    with evidence_path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            rid = row.get("record_id")
            if not isinstance(rid, str) or not rid or rid in records:
                raise ValueError("采集记录缺 ID 或 ID 重复")
            if row.get("content_scope") not in {"metadata", "snippet", "partial", "full", "ocr", "transcript"}:
                raise ValueError("采集记录缺明确读取范围")
            if row.get("content_hash") and row.get("text") and digest(row["text"].encode()) != row["content_hash"]:
                raise ValueError("采集文本与 content_hash 不符")
            records[rid] = row
    materials = load_json(relative_file(folder, "materials.json"))
    if not isinstance(materials, list):
        raise ValueError("materials.json 应为材料数组")
    for material in materials:
        row = records.get(material.get("record_id"))
        if row is None:
            raise ValueError("该材料无法回溯到采集记录")
        raw = relative_file(folder, material.get("path")).read_bytes()
        verify(raw, material)
        if (material["representation"] == "extracted_text" and row.get("content_hash")
                and material["sha256"] != row["content_hash"]):
            raise ValueError("正文提取件与采集证据哈希不一致")
        origin = {k: row[k] for k in ("record_id", "platform", "source_id", "source_url", "content_scope",
                  "content_kind", "collection_status", "citation_locator", "published_at", "title",
                  "parent_id", "same_as") if k in row}
        origin.update(representation=material["representation"], captured_at=material["captured_at"],
                      origin_url=material["origin_url"], page=material.get("page"))
        safe_inputs(origin)
        yield raw, Path(material["path"]).suffix.lower(), origin


def index_materials(work, files, pages=()):
    """Idempotent by digest. Multiple transports of the same file stay in one record."""
    path = work / INDEX
    items = load_json(path)["items"] if path.exists() else {}
    touched = {}
    for raw, ext, origin in files:
        mid = "M-" + digest(raw)[:20]
        old = items.get(mid)
        if old and not pages and not (old.get("text_layer") == "unavailable" and shutil.which("pdftotext")):
            item = old
            verify(relative_file(work, item["path"]).read_bytes(), item)
            if item["sha256"] != digest(raw):
                raise ValueError("材料 ID 冲突")
        else:
            item = inspect(raw, ext, work / "materials", pages=pages)
            if old:
                item["origins"] = old["origins"]
                item["derived"].extend(row for row in old["derived"] if row not in item["derived"])
        origin = dict(origin, route=origin_route(origin, item["kind"], item["route"]))
        if not any({k: v for k, v in prior.items() if k != "captured_at"} ==
                   {k: v for k, v in origin.items() if k != "captured_at"} for prior in item["origins"]):
            item["origins"].append(origin)
        items[mid] = touched[mid] = item
    save(path, {"version": 1, "items": items})
    return [{"id": row["id"], "path": row["path"], "routes": sorted({o["route"] for o in row["origins"]}),
             "origins": len(row["origins"]), "derived": [d["path"] for d in row["derived"]]} for row in touched.values()]


def local_files(paths, scope, url):
    if url:
        safe_inputs(url)
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("--url 使用可公开的 HTTPS 原始地址")
    for path in paths:
        if not path.is_file():
            raise ValueError("--file 需要明确指定实际文件")
        origin = {"captured_at": datetime.now(timezone.utc).isoformat(), "content_scope": scope,
                  "collection_status": "OK_LOCAL", "filename": path.name}
        if url:
            origin["source_url"] = url
        yield path.read_bytes(), path.suffix.lower(), origin


def check_readings(work, data, ledger, previous=None):
    """Verify references to actual readings. Semantic support remains a researcher's decision."""
    path = work / INDEX
    items = load_json(path)["items"] if path.exists() else {}
    sources = {row["id"]: row for row in data["sources"]}
    read = set()
    issues = []
    reserved = {}
    stored = {}
    linked = {}
    origin_by_url = {}
    families = {}

    def error(code, key, message):
        issues.append({"code": code, "path": key, "message": message})

    def original(sid):
        seen = set()
        while sid in sources and sid not in seen and sources[sid].get("origin_id"):
            seen.add(sid)
            sid = sources[sid]["origin_id"]
        return sid

    for mid, item in items.items():
        for origin in item["origins"]:
            if origin.get("source_url"):
                origin_by_url.setdefault(origin["source_url"], set()).add(mid)
        linked[item["sha256"]] = mid
    for row in data.get("evidence_manifest", []):
        if row.get("status") != "stored":
            continue
        fingerprint, sid = row["sha256"].lower(), row["source_id"]
        if fingerprint in linked:
            stored.setdefault(sid, set()).add(linked[fingerprint])
        if row["representation"] in {"original_file", "web_snapshot"}:
            if reserved.setdefault(fingerprint, original(sid)) != original(sid):
                error("mirror_source", row["id"], "同字节原件请合并来源，或用 origin_id 标记镜像")

    for attempt in ledger["attempts"]:
        if attempt["reading"] not in {"original", "reproduction"}:
            continue
        sid = attempt["source_id"]
        source = sources[sid]
        key = "attempts." + attempt["id"]
        if source.get("status") in UNREADABLE | {"excerpt_only", "unavailable", "snippet", "JS_REQUIRED"}:
            error("source_unread", key, "来源记录仍为节选、空页或受限状态")
        mid = attempt.get("material_id")
        known = stored.get(sid, set()) | origin_by_url.get(source["url"], set())
        host_read = attempt.get("read_method") in {"host", "browser", "connector"}
        if mid is None and host_read and sid not in stored:
            # A host can have read a newly rendered page whose downloaded shell
            # had the same public URL. Keep its reading separate from the shell.
            known = set()
        if mid is None and len(known) == 1:
            mid = next(iter(known))
        if mid is None:
            if known:
                error("ambiguous_material", key, "同一来源有多份材料，请用 material_id 标明实际核读的文件")
            elif items and not host_read:
                error("reading_route", key, "请填写本地 material_id，或标明在 host、browser、connector 实读")
        elif not isinstance(mid, str) or mid not in items:
            error("missing_material", key, "material_id 不在本案原件索引中")
        else:
            material = items[mid]
            verify(relative_file(work, material["path"]).read_bytes(), material)
            origins = material["origins"]
            if attempt.get("record_id"):
                origins = [o for o in origins if o.get("record_id") == attempt["record_id"]]
            routes = {o["route"] for o in origins}
            if not routes or not routes - UNREADABLE:
                error("not_body", key, "索引、摘要、空页和未齐分段只能用于发现线索，须回读原件")
            if "vision" in routes or "read_and_vision" in routes:
                pages = attempt.get("pages")
                if material["kind"] == "pdf":
                    if (not isinstance(pages, list) or not pages or
                            any(type(p) is not int or p < 1 or p > (material.get("pages") or p) for p in pages)):
                        error("vision_pages", key, "扫描或混排 PDF 须给出核读的物理页码 pages")
                cited = {p for p in pages if type(p) is int} if isinstance(pages, list) else set()
                vision = "vision" in routes or cited.intersection(material.get("vision_pages", []))
                if vision and attempt.get("read_method") != "vision":
                    error("vision_reading", key, "请看原页图核对，记录 read_method=vision 及原文位置")
            if families.setdefault(mid, original(sid)) != original(sid):
                error("mirror_source", key, "同一份原始材料不能拆成独立来源")
        read.add(sid)
    old = {row["id"]: row for row in (previous or {}).get("claims", [])}
    for claim in data.get("claims", []):
        if claim == old.get(claim["id"]):
            continue
        for sid in set(claim["source_ids"]) - read:
            error("claim_unread", "claims." + claim["id"], f"来源 {sid} 缺少读过原文的日志和定位")
    if not data.get("claims") or not read:
        error("no_reviewed_claims", "claims", "至少需要一条实读原文并有定位的主张")
    return issues
