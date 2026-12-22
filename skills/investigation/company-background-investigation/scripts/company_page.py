"""Render the stable company overview and long-form reader before any script runs."""
from html import escape
from urllib.parse import urlsplit
from pathlib import PurePosixPath


def es(value):
    return escape(str(value), quote=True)


def eligible_edges(d):
    """Apply the full graph's evidence and status rules to the company's current neighbors."""
    from atlas_model import atlas_model
    root = d["meta"]["root_id"]
    model = atlas_model(d)
    return {e["id"] for e in model["relationships"]
            if (e["from"] == root) != (e["to"] == root)
            and e["status"] in (None, "current") and not e["planned"] and not e["blocked"]}


def validate_presentation(d):
    """Validate the public projection separately from private research records."""
    m = d.get("meta", {})
    root = m.get("root_id")
    ids = {s["id"] for s in d["sources"]}
    edges = {r["id"]: r for r in d.get("relationships", []) if r.get("id")}
    company = m.get("company", {})
    story_fields = d.get("presentation", {})

    def check(ok, msg):
        if not ok:
            raise ValueError(msg)

    def strings(row, keys):
        check(isinstance(row, dict) and all(isinstance(row.get(k), str)
                                           and row[k].strip() for k in keys), "缺少文字字段 " + ", ".join(keys))

    def references(row, key="refs", required=True):
        values = row.get(key, [])
        check(isinstance(values, list) and (values or not required)
              and all(isinstance(i, str) and i in ids for i in values), "出处必须引用本案真实来源编号 " + key)

    check(isinstance(company, dict) and isinstance(story_fields, dict), "公司画像与阅读材料须分别为对象")
    if company:
        strings(company, ("headline", "profile", "summary"))
        references(company, "sources")
    pins = company.get("links", [])
    check(isinstance(pins, list) and len(pins) <= 4, "概览精选至多四条直接关系")
    allowed = eligible_edges(d) if pins else set()
    used = set()
    for p in pins:
        strings(p, ("edge",))
        for k in ("name", "label"):
            if k in p:
                strings(p, (k,))
        r = edges.get(p["edge"], {})
        check(p["edge"] in allowed and p["edge"] not in used and r.get("sources") and r.get("status", "current") == "current"
              and (r.get("from") == root) != (r.get("to") == root), "公司概览只接受有出处的当期直接关系，且不能重复")
        used.add(p["edge"])
    check(set(story_fields) <= {"story", "calc", "open", "local", "bank"}, "阅读区只接受公开的主报告、复算、未决及原件定位")
    story = story_fields.get("story", {})
    check(isinstance(story, dict) and isinstance(story.get("chapters", []), list), "主报告须按章节组织")
    if story:
        strings(story, ("headline", "lead"))
        references(story)
        check(story.get("chapters"), "主报告缺少章节")
    for c in story.get("chapters", []):
        strings(c, ("title", "intro"))
        check(isinstance(c.get("parts"), list) and c["parts"], "每节至少有一个带出处的段落")
        for p in c["parts"]:
            strings(p, ("text",))
            references(p)
        if "table" in c:
            t = c["table"]
            check(isinstance(t, dict) and isinstance(t.get("headers"), list) and t["headers"]
                  and isinstance(t.get("rows"), list) and t["rows"]
                  and all(isinstance(r, list) and len(r) == len(t["headers"]) for r in t["rows"]), "表格行列不一致")
            references(t)
    for key, fields in (("calc", ("name", "unit", "calculation", "scope")), ("open", ("id", "area", "name", "q"))):
        rows = story_fields.get(key, [])
        check(isinstance(rows, list), key + " 须为数组")
        for row in rows:
            strings(row, fields)
            if key == "calc":
                check(row.get("value") is not None, "复算缺少结果")
                references(row, "source_ids")
            else:
                references(row, required=False)
    for key in ("local", "bank"):
        rows = story_fields.get(key, {})
        check(isinstance(rows, dict) and set(rows) <= ids, "原件定位须引用来源编号")
        for v in rows.values():
            if key == "local":
                check(isinstance(v, str) and all(p and not PurePosixPath(p).is_absolute() and
                      ".." not in PurePosixPath(p).parts and ":" not in p and "\\" not in p
                      for p in v.split("、")), "包内定位须为相对路径")
            else:
                strings(v, ("url",))
                u = urlsplit(v["url"])
                check(u.scheme in ("http", "https") and u.hostname and u.username is None, "原件须为公开网址")


def cite(refs, text="出处", cls="roCite"):
    values = list(dict.fromkeys(refs))
    if not values:
        return ""
    return f'<button class="{cls}" data-quick="{es(" ".join(values))}">{es(text)} {len(values)} ↗</button>'


def chapters(story, name):
    parts = story["chapters"]
    if not parts:
        return ""
    tabs, options, pages = [], [], []
    for i, chapter in enumerate(parts):
        label = es(chapter["title"])
        options.append(f'<option value="{i}">{i+1:02}　{label}</option>')
        tabs.append(f'<button data-chap="{i}" aria-pressed="{str(i==0).lower()}"><i>{i+1:02}</i><span>{label}</span></button>')
        prose = [f'<p class="roP">{es(p["text"])}{cite(p["refs"])}</p>' for p in chapter["parts"]]
        t = chapter.get("table")
        if t:
            th = "".join(f'<th scope="col">{es(v)}</th>' for v in t["headers"])
            rows = "".join("<tr>" + "".join(f"<td>{es(v)}</td>" for v in r) + "</tr>" for r in t["rows"])
            prose.insert(1, f'<div class="roTable" tabindex="0" role="region" aria-label="{label}">'
                         f'<table><thead><tr>{th}</tr></thead><tbody>{rows}</tbody></table></div>'
                         f'<div class="roTableNote"><span hidden>横向滑动查看全表</span>{cite(t["refs"], "表格来源")}</div>')
        if chapter.get("watch"):
            prose.append(f'<div class="roWatch"><b>后续观察</b>{es(chapter["watch"])}</div>')
        pages.append(f'''<article class="roPage" id="roPage{i}" {"" if not i else "hidden"}>
          <h3>{label}</h3><p class="roIntro">{es(chapter["intro"])}</p>{"".join(prose)}
          <div class="roEnd"><button data-chap="{i-1}" {"" if i else "disabled"}>← 上一节</button>
          <span>{i+1:02} / {len(parts):02}</span><button data-chap="{i+1}">{"下一节 →" if i+1<len(parts) else "继续阅读 ↓"}</button></div></article>''')
    return f'''<section id="synth" aria-label="主报告">
      <div class="roEyebrow">主报告　/　{name}</div><h2>{es(story["headline"])}</h2>
      <div class="roLead">{es(story["lead"])}{cite(story["refs"], "依据")}</div>
      <div class="roMobile"><select aria-label="选择报告章节">{"".join(options)}</select></div>
      <div class="roGrid"><div class="roRail" role="group" aria-label="切换报告章节">{"".join(tabs)}</div>
      <div class="roPages">{"".join(pages)}</div></div></section>'''


def company_map(d, root, name):
    """Each visual edge references the original directed fact, including its date and evidence."""
    entities = {e["id"]: e for e in d["entities"]}
    allowed = eligible_edges(d)
    choices = [r for r in d.get("relationships", []) if r.get("sources") and r.get("id") in allowed]
    by_id = {r["id"]: r for r in choices}
    pins = d["meta"].get("company", {}).get("links", [])
    if not pins:
        peers = set()
        pins = []
        for r in sorted(choices, key=lambda x: x["type"] not in ("ownership", "control")):
            peer = r["to"] if r["from"] == root else r["from"]
            if peer not in peers:
                pins.append({"edge": r["id"]})
                peers.add(peer)
            if len(pins) == 4:
                break
    content = []
    for i, pin in enumerate(pins):
        r = by_id[pin["edge"]]
        outward = r["from"] == root
        peer = entities[r["to"] if outward else r["from"]]
        arrow = "↑" if outward == (i < 2) else "↓"
        caption = f'{entities[r["from"]]["name"]} → {entities[r["to"]]["name"]}　{r["label"]}'
        label = pin.get("label") or r["label"]
        title = pin.get("name") or peer.get("short_name") or peer["name"]
        content.append(f'''<button class="peer {"above" if i<2 else "below"}" data-edge="{es(r["id"])}"
          title="{es(caption)}" aria-label="{es(caption)}"><b>{es(title)}</b>
          <span><i aria-hidden="true">{arrow}</i>{es(label)}</span></button>''')
    if not pins:
        content.append(f'<div class="noPins">{es(entities[root].get("role") or entities[root]["name"])}</div>')
    return f'''<div id="companyMap" role="group" aria-label="公司直接关系">
      <div class="mapGrid count{len(pins)}">
      <button class="mapRoot" data-open-entity="{es(root)}">{name} ↗</button>{"".join(content)}</div>
      <div class="mapFoot"><span>{"点选关系查看日期和出处" if pins else "主体档案"}</span><a href="#network">完整图谱 ↗</a></div></div>'''


def nav_rows(d):
    if d["meta"].get("navigation"):
        return d["meta"]["navigation"]
    rows = [("overview", "公司全景"), ("network", "关系网络")]
    rows.extend((s["id"], s["title"]) for s in d.get("sections", []))
    if d.get("questions"):
        rows.append(("questions", "核心问题"))
    rows.append(("archives", "完整档案"))
    if d.get("timeline"):
        rows.append(("timeline", "时间线"))
    rows.append(("sources", "资料来源"))
    return [dict(target=i, label=t) for i, t in rows]



def graph(t, i):
    """Keep every period selectable. Give dense or long labels more room."""
    ps = t["points"]
    n = len(ps)
    vs = [p["value"] for p in ps]
    line = t["style"] == "line"
    left = {2: 105, 3: 65}.get(n, 43 if n < 6 else 34)
    lo, hi = min(0, min(vs)), max(0, max(vs))
    if line and min(vs) < max(vs):
        lo = min(vs) - (max(vs) - min(vs)) * .25

    def y(value):
        return 120 - 90 * (value - lo) / (hi - lo or 1)

    def x(index):
        return left + (440 - left * 2) * index / (n-1) if n > 1 else 220

    parts=[f'<svg viewBox="0 0 440 158" role="group" aria-label="{es(t["title"])}">',f'<defs><linearGradient id="fade{i}" x2="0%" y2="100%"><stop offset="0%" stop-color="var(--teal)" stop-opacity=".15"/><stop offset="100%" stop-color="var(--teal)" stop-opacity=".012"/></linearGradient></defs>']
    for yy in [30,60,90,120]:
        parts.append(f'<path d="M10 {yy}H430" stroke="#d8e1d9" stroke-dasharray="3 5"/>')
    if line:
        path='M'+' L'.join(f'{x(j):.1f} {y(v):.2f}'for j,v in enumerate(vs))
        parts+=[f'<path d="{path} V121H{left}Z" fill="url(#fade{i})"/>',f'<path d="{path}" fill="none" stroke="var(--teal)" stroke-width="2.3" stroke-linejoin="round"/>']
    else:parts.append(f'<path d="M10 {y(0)}H430" stroke="#b1c4b8"/>')
    for j,p in enumerate(ps):
        v = vs[j]
        xx, yy = x(j), y(v)
        dis = f'{v:,.{t.get("decimals",1)}f}'
        tag = es(p["label"])
        label = tag
        parts.append(f'<g role="button" data-point="{j}" tabindex="0" aria-pressed="{str(j==n-1).lower()}" aria-label="{tag} {dis}{es(t["unit"])}"><title>{tag}　{dis}{es(t["unit"])}　{es(p.get("basis",""))}</title>')
        if line:parts.append(f'<circle cx="{xx}" cy="{yy}" r="4.3"/>')
        else:parts.append(f'<rect x="{xx-16}" y="{min(y(0),yy)}" rx="3" width="32" height="{abs(yy-y(0))}"/>')
        step = min(65, x(1) - left - 1) if n > 1 else 64
        # Preserve full labels for keyboard, touch, tooltip and the data table.
        def fit(text, weight):
            approx = sum(1 if ord(ch) > 127 else .59 for ch in str(text)) * weight
            limit = min(x(1) - left, 2*left) - 3 if n > 1 else 400
            return f' textLength="{limit:.1f}" lengthAdjust="spacingAndGlyphs"' if approx > limit else ""

        parts.append(f'<text x="{xx}" y="{yy-11 if v>=0 else yy+16}" class="sv-num"{fit(dis,16)}>{dis}</text><text x="{xx}" y="153" class="sv-period"{fit(p["label"],14)}>{label}</text><rect x="{xx-step/2}" y="0" width="{step}" height="158" fill="transparent" class="hit"/></g>')
    parts.append("</svg>")
    return ''.join(parts)

def render_company(D, reader, note, *, limited=False):
    m = D["meta"]
    c = m.get("company", {})
    focus = m.get("spotlight", {})
    who = next(x for x in D["entities"] if x["id"] == m["root_id"])
    name = es(who.get("short_name") or who["name"])
    date = es(m["as_of"].replace("-", "."))
    sector = es(focus.get("sector") or "人物、资本与业务")
    descriptor = f'<span>{es(c["headline"])}</span>' if c else ""
    sub = c.get("profile") or who.get("summary") or who.get("role") or m.get("subtitle", "")
    intro = c.get("summary") or m.get("summary", "")
    if intro == sub:
        sub = who.get("role") or m.get("subtitle", "")
    refs = list(dict.fromkeys((c.get("sources") or m.get("sources", []) + who.get("sources", []))))
    nav = "".join(f'<a href="#{es(z["target"])}" data-nav="{es(z["target"])}"'
                  + (' class="active" aria-current="location"' if i == 0 else "")
                  + f'><span>{i+1:02}</span>{es(z["label"])}</a>' for i, z in enumerate(nav_rows(D)))
    metrics = ""
    for met in D.get("metrics", []):
        proof = cite(met.get("sources", []), "出处", "mxRef")
        claims = met.get("claim_ids", [])
        if claims:
            proof += f'<button class="claim-link" data-claims="{es(",".join(claims))}">核查依据 ↗</button>'
        metrics += (f'<article class="business-metric"><span>{es(met["label"])}</span>'
                    f'<strong>{es(met["value"])}</strong><small>{es(met.get("detail", ""))}</small>{proof}</article>')
    tabs, plots = "", ""
    trends = D.get("trends", [])
    for i, z in enumerate(focus.get("deck", [])):
        tabs += f'<button data-scene="{i}" aria-pressed="false">{es(z["title"])}</button>'
        plots += f'<div class="subPlot" data-sub="{i}" hidden>{graph(trends[z["trend"]], i)}</div>'
    story = chapters(reader["story"], name)
    destination, cta = ("synth", "阅读主报告") if story else ("questions", "查阅核心问题") if D.get("questions") else ("archives", "查阅档案")
    tools = ""
    if reader["n"]:
        tools += '<button id="foRead" data-open-ro="refs">核读清单 ↗</button>'
    for key, title in (("calc", "复算"), ("open", "未决")):
        if reader[key]:
            tools += f'<button data-open-ro="{key}">{title} {len(reader[key])}</button>'
    if reader["n"]:
        tools += '<button id="foExport">导出清单 ↓</button>'
    compare = '<article id="foCompare"></article>' if focus.get("contrast") else ""
    series = '<div id="operatingTrends" class="evidence-plots"></div>' if trends else ""
    counts = "　·　".join(t for t in (f'{reader["n"]:,} 篇去重全文' if reader["n"] else "",
                                    f"{len(trends)} 组趋势" if trends else "") if t)
    info = f'<details class="scopeDetails"><summary>核查范围</summary>{note}</details>' if tools and limited else note
    if limited and tools:
        counts = "限定核查　·　" + counts
    heading = es(m.get("subtitle", "")) if m.get("is_example") else ""
    if heading and counts:
        heading += "　·　"
    summary = m.get("summary", "")
    supplement = ""
    if summary and summary not in (intro, sub, reader["story"].get("lead")):
        supplement = (f'<details class="operatingNote"><summary>经营观察</summary><p>{es(summary)}</p>'
                      f'{cite(m.get("sources", []))}</details>')
    return f'''<body class="paper">
  <a class="skip" href="#overview">跳到正文</a>
  <header class="mobilebar"><a href="#overview" id="mobileTitle">{name}</a><button id="foSearch" aria-label="搜索全案">搜索</button><button id="menuToggle" aria-expanded="false" aria-controls="sidebar">目录 ☰</button></header>
  <aside class="sidebar" id="sidebar">
    <a class="brand" href="#overview"><span class="brand-mark" aria-hidden="true"><svg viewBox="0 0 32 32" width="27" height="27" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 11 16 4l13 7-13 7z M3 16l13 7 13-7 M3 21l13 7 13-7"/></svg></span><span id="brandTitle">{name}<small>人物 · 资本 · 业务</small></span></a>
    <div class="nav-caption">阅读目录</div><nav id="reportNav" aria-label="报告目录">{nav}</nav>
    <div class="nav-footer"><span class="live-dot"></span><span id="sidebarDate">{date}</span><small id="sidebarCounts">{len(D['entities']):,} 个主体 · {len(D['sources']):,} 条来源</small></div>
  </aside>
  <main id="main">
    <div class="topbar"><span>公司背景调查　 /　 {sector}</span><div class="topbar-actions"><button class="quiet" id="openSearch" aria-haspopup="dialog" aria-controls="searchDialog">搜索档案 <kbd>/</kbd></button><button class="quiet" id="printReport">打印 / 保存 PDF ↗</button><button class="quiet" id="foFocus" aria-pressed="false" aria-label="专注阅读" title="专注阅读"><svg width="16" height="16" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.7" fill="none"><path d="M3 9V3h6M15 3h6v6m0 6v6h-6M9 21H3v-6"/><circle cx="12" cy="12" r="3"/></svg></button></div></div>
    <section class="section hero" id="overview" aria-labelledby="reportTitle">
    <div class="hero-grid"><div class="ident">
      <div class="eyebrow">公司画像与关键判断 <span id="reportDate">截至 {date}</span></div>
      <h1 id="reportTitle">{name}{descriptor}</h1>
      <button class="who" data-open-entity="{es(m['root_id'])}">{es(who['name'])} ↗</button>
      <p class="hero-subtitle" id="reportSubtitle">{es(sub)}</p>
      <div class="hero-actions"><a class="primary" id="roCall" href="#{destination}">{cta} <span>↓</span></a><a class="secondary" href="#network">展开关系图谱 ↗</a></div></div>
      <div id="heroMedia"><div class="switchRow" role="group" aria-label="公司关系与经营指标">
        <button class="mapSwitch" aria-pressed="true">公司关系</button><div id="foTabs">{tabs}</div></div>
        <div class="switchBody">{company_map(D, m["root_id"], name)}
        <div id="foChart" hidden><div class="reviewHeader"><strong id="chartName"></strong><small id="chartUnit"></small></div>
          <div id="foGraph">{plots}</div><div class="plotFooter"><div aria-live="polite" id="foMarker"><span></span> <b></b></div>
          <button id="foProof">查看依据 ↗</button></div></div></div></div></div>
      <article class="judgment" id="judgment" {"" if intro else "hidden"}><div class="judgeTop">
        <span class="eyebrow">公司判断</span>{cite(refs,"核对出处","judgeProof")}</div><p>{es(intro)}</p></article>
      <div class="business-metrics" id="businessMetrics" {"" if metrics else "hidden"}>{metrics}</div>
      <div class="report-scope" id="scopeBox"><span class="scopeSummary">{heading}{counts}</span>{tools}{info}</div>
{supplement}{story}{compare}{series}'''.rstrip()
