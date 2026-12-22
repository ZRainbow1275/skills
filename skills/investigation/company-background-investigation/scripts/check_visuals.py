#!/usr/bin/env python3
"""离线验收 build_report.py 或 build_workbench.py 输出。仅本脚本需要 Python Playwright。

python3 scripts/check_visuals.py report.html [--chromium /path/to/chromium]
浏览器在断网环境内操作真实控件。打印只在内存中生成第一页，另查打印样式。
输出 JSON 列出实际覆盖项。验证失败或缺少依赖时退出码非零。
"""
import argparse
from collections import Counter
import csv
from datetime import date, timedelta
import io
import json
import os
from pathlib import Path
import sys


def require(ok, message):
    if not ok:
        raise ValueError(message)


def attr(key, value):
    return f'[{key}={json.dumps(value, ensure_ascii=False)}]'


def overflow(page, width):
    measured = page.evaluate("Math.max(innerWidth, document.documentElement.scrollWidth)")
    require(measured <= width + 1, f"{width}px 视口出现全页横向溢出，页面宽 {measured}px")


# Start before any inline code. Sampling only the final position would miss a jump back to top.
BOOT = """
window.__initial = {shift:0, scroll:0, hashes:0};
addEventListener('scroll', () => __initial.scroll = Math.max(__initial.scroll, Math.abs(scrollY)));
addEventListener('hashchange', () => __initial.hashes++);
new PerformanceObserver(list => {
  for (const e of list.getEntries()) if (!e.hadRecentInput) __initial.shift += e.value;
}).observe({type:'layout-shift', buffered:true});
"""

REPORT = """() => {
  const d = JSON.parse(document.querySelector('#dossierData').textContent);
  const r = document.querySelector('#readerData'), f = d.meta.spotlight || {};
  const pool = r && JSON.parse(r.textContent).pool;
  return {records:d.relationships.map(e=>[e.id,e.from,e.to]), root:d.meta.root_id, trends:d.trends||[],
    events:(d.timeline||[]).length, sources:d.sources.length,
    deck:f.deck||[], routes:f.routes||[], options:f.contrast?.options||[],
    reviewed:pool ? Object.keys(pool)
      : d.sources.filter(s=>s.reviewed===true).map(s=>s.id)};
}"""

# A nonzero SVG alone can be an empty frame. Check data marks, labels and dimensions.
PLOTS = """() => Array.from(document.querySelectorAll('#operatingTrends .eplot'), fig => {
   const s = fig.querySelector('.eplot-graph svg');
   if (!s || !s.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})) return null;
   const r = s.getBoundingClientRect();
   if (r.width < 100 || r.height < 30 || !s.getAttribute('aria-label')) return null;
   return [s.querySelectorAll('g rect,g circle').length,s.querySelectorAll('g text').length];
})"""


def check_overview(page, report, run):
    home = page.locator("#companyMap")
    if not home.count():
        return  # Legacy reports have no company map.
    require(home.is_visible(), "首页未显示公司关系")
    peers = home.locator(".peer[data-edge]")
    run["peers"] = peers.count()
    for peer in peers.all():
        key = peer.get_attribute("data-edge")
        a, b = next(((a, b) for k, a, b in report["records"] if k == key), (None, None))
        require(report["root"] in (a, b), "首页关系未连接根主体")
        up = (report["root"] == a) == ("above" in peer.get_attribute("class").split())
        require(peer.locator("i").inner_text() == ("↑" if up else "↓"), "首页关系箭头与原始事实相反")
        peer.click()
        peer_id = a if b == report["root"] else b
        require(page.locator("#foDialog[open] [data-source]").first.is_visible()
                and page.locator("#foDialog " + attr("data-atlas-locate", peer_id)).is_visible(),
                "首页关系未打开依据或定位目标有误")
        page.locator("#foDismiss").click()
    home.locator(".mapRoot").click()
    require(page.locator("#dossierDialog[open] " + attr("data-atlas-locate", report["root"])).is_visible(),
            "首页中心主体未打开正确档案")
    page.locator("#closeDossier").click()


def check_calendar(page, report, run):
    chart = page.locator("#chronology")
    if not chart.count():
        return
    require(chart.is_visible() and page.locator("#timelineList .timeline-item").count() == report["events"],
            "时间线事件数量与数据不符")
    years = chart.locator(".chrono-years button")
    if years.count():
        years.first.click()
        require(years.first.get_attribute("aria-pressed") == "true", "切换年份失败")
    month = chart.locator(".chrono-bars button").first
    if month.count():
        month.click()
        require(chart.locator(".chrono-link").count() == int(month.locator("b").inner_text()), "月份事件数错误")
    chart.locator(".chrono-link").first.click()
    page.locator(".chrono-current .chrono-back").click()
    require(chart.locator(".chrono-link[aria-current]:focus").count() == 1, "时间线返回时未恢复所选事件")
    run["calendar"] = report["events"]


def check_charts(page, report, run, width):
    trends = report["trends"]
    expected = [[sum(p["value"] is not None for p in t["points"]), 2 * len(t["points"])] for t in trends]
    require(page.evaluate(PLOTS) == expected, "经营图表数量、绘图区、标记或标注与数据不符")
    run["trends"] = len(trends)
    if width not in (1440, 390):
        return
    check_overview(page, report, run)
    tabs = page.locator("#foTabs [data-scene]")
    require(tabs.count() == len(report["deck"]), "首页图表切换入口不完整")
    for i, scene in enumerate(report["deck"]):
        tabs.nth(i).click()
        require(tabs.nth(i).get_attribute("aria-pressed") == "true", "首页切换失败")
        series = trends[scene["trend"]]
        points = page.locator("#foChart [data-point]:visible")
        require(points.count() == len(series["points"]), "首页绘图点数错误")
        points.first.click()
        expected_marker = page.evaluate("""t => [t.points[0].label,
          t.points[0].value.toLocaleString('zh-CN',{minimumFractionDigits:t.decimals??1,
            maximumFractionDigits:t.decimals??1}) + t.unit]""", series)
        marker = page.locator("#foMarker").inner_text()
        require(all(str(x) in marker for x in expected_marker), "首页点选后时期或数字未更新")
        page.locator("#foProof").click()
        require(page.locator("#foDialog[open] #foRows article").first.is_visible(), "首页图表缺少依据")
        page.locator("#foDismiss").click()
    run["scenes"] = tabs.count()
    if tabs.count() and page.locator(".mapSwitch").count():
        page.locator(".mapSwitch").click()
        require(page.locator("#companyMap").is_visible() and not page.locator("#foChart").is_visible(),
                "切换指标后未返回公司关系")
    elif tabs.count():
        tabs.first.click()
    check_calendar(page, report, run)
    if width != 1440:
        return
    for i, t in enumerate(trends):
        fig = page.locator(f"#trend-{i}")
        button = fig.locator("[data-show-values]")
        button.click()
        require(fig.locator(".eplot-table tbody tr:visible").count() == len(t["points"]), f"第 {i+1} 图原数表不完整")
        button.click()
        if t.get("style") == "waterfall":
            fig.locator(".step-tabs button").first.click()
            require(t["points"][0]["basis"] in fig.locator(".step-basis").inner_text(), "瀑布图分步依据未更新")
    for i, option in enumerate(report["options"]):
        b = page.locator("#foCompare [data-option]").nth(i)
        b.click()
        require(b.get_attribute("aria-pressed") == "true" and page.locator("#foResult").inner_text() == option[2]
                and page.locator("#foBars .fo-hbar:visible").count() == len(option[1]), "对照图切换失败")
    for i, route in enumerate(report["routes"]):
        page.locator("#foPaths [data-route]").nth(i).click()
        page.locator("#foRoad [data-node]").last.click()
        require(page.locator("#foDetail [data-atlas-locate]").get_attribute("data-atlas-locate") == route["nodes"][-1],
                "重点关系路径和主体定位不一致")
    run.update(options=len(report["options"]), routes=len(report["routes"]))
    for selector, key, count in [("[data-download-series]", "csvPoints", sum(len(t["points"]) for t in trends)),
                                 ("#foExport", "csvSources", len(report["reviewed"]))]:
        if not count:
            continue
        with page.expect_download() as event:
            page.locator(selector).click()
        rows = list(csv.reader(io.StringIO(event.value.path().read_text(encoding="utf-8-sig"))))[1:]
        require(len(rows) == count, f"{selector} 导出行数错误")
        if key == "csvSources":
            require({row[0] for row in rows} == set(report["reviewed"]), "核读 CSV 与本案来源编号不一致")
        run[key] = count


def check_print(page, run, report):
    # A4 excluding the report's 14 mm side margins. Let Chromium fire the actual print hooks.
    page.emulate_media(media="print")
    page.set_viewport_size({"width": 688, "height": 1002})
    page.evaluate("""() => addEventListener('beforeprint', () => {
      const shows = el => !!el && el.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})
        && el.getBoundingClientRect().width > 12 && el.getBoundingClientRect().height > 8;
      const count = sel => [...document.querySelectorAll(sel)].filter(shows).length;
      const title = document.querySelector('#reportTitle');
      window.__paper = {
        title:shows(title) && title.innerText.trim().length > 0 && parseFloat(getComputedStyle(title).fontSize) >= 14,
        text:count('#questionList summary, #archiveList summary, #timelineList h3, #overview p, .roPage p'),
        graph:count('#networkSvg .net-node, #ia-54k .ix-target, #ia-54k .ix-empty'),
        charts:count('.eplot-graph svg'), tables:count('.eplot-table table'),
        sources:count('#sourceList [data-source-card]'),
        controls:count('#sidebar, #menuToggle, #foTabs, .zoom-tools, .ix-nav'),
        overflow:Math.max(0,document.documentElement.scrollWidth-innerWidth)
      };
    }, {once:true})""")
    pdf = page.pdf(prefer_css_page_size=True, print_background=True, page_ranges="1")
    paper = run["print"] = page.evaluate("window.__paper")
    require(pdf.startswith(b"%PDF-") and len(pdf) > 1000 and paper, "Chromium 未生成打印首页")
    require(not paper["controls"], "打印仍显示导航或交互控件")
    require(paper["overflow"] <= 12, "A4 打印内容明显超出页面")
    require(paper["graph"], "打印未显示关系图或空状态")
    if report:
        require(paper["title"] and paper["text"], "打印缺少标题或正文")
        require(paper["charts"] == paper["tables"] == len(report["trends"]), "打印图表或原数表不完整")
        if "peers" in run:
            require(paper["sources"] == report["sources"], "打印未展开全部来源")
    else:
        run["print"] = {key: paper[key] for key in ("graph", "controls", "overflow")}


class Atlas:
    """All choices come from this document's public graph and the current visible graph page."""

    def __init__(self, page, run, data):
        self.page, self.run = page, run
        self.root = page.locator("#ia-54k")
        self.stage = self.root.locator(".ix-stage")
        self.meta, self.views = data["meta"], data["views"]
        self.nodes = {n["id"]: n for n in data["entities"]}
        self.sources = {s["id"]: s for s in data["sources"]}
        self.embedded = data["embedded"]
        self.day = self.meta["as_of"]
        self.edges = {}
        for e in data["relationships"]:
            e["evidence"] = [r for r in e["evidence"] if r["known"] <= self.day]
            if e["known"] <= self.day and any(not r["context"] for r in e["evidence"]):
                self.edges[e["id"]] = e
        self.base = next((v for v in ("board", "net", "slice") if v in self.views), "trace")
        tabs = self.root.locator(".ix-nav button").evaluate_all("bs => bs.map(b=>b.dataset.op.slice(5))")
        require(tabs == self.views and self.state("view") == data["view"], "图谱视图与配置不符")
        self.run["views"] = tabs
        self.reset()

    def op(self, name, scope=""):
        return self.root.locator(f"{scope} button" + attr("data-op", name)).first

    def hit(self, name, scope=""):
        self.op(name, scope).click()

    def state(self, name):
        return self.stage.get_attribute("data-" + name)

    def view(self, name):
        self.hit("view:" + name)
        require(self.state("view") == name and self.op("view:" + name).get_attribute("aria-pressed") == "true",
                f"{name} 视图未切换")
        require(self.stage.locator(".ix-scene:visible, .ix-empty:visible").count(), f"{name} 视图空白")

    def reset(self):
        self.hit("reset")
        # Effective-date defaults may legitimately exclude historical or planned records.
        if self.meta["date_mode"] != "disclosed_at":
            self.hit("date", ".ix-status")
            self.hit("mode:disclosed_at", ".ix-tray")
            self.hit("close", ".ix-tray")
        self.view(self.base)

    def wires(self):
        return self.stage.locator("g[data-rid]").evaluate_all(
            """gs => Object.fromEntries(gs.map(g=>[g.dataset.rid,Number(getComputedStyle(g).opacity)]))""")

    @staticmethod
    def relevant(e, who):
        return who in (e["from"], e["to"])

    def ledger(self, expected):
        self.hit("ledger", ".ix-status")
        seen = []
        while True:
            records = self.root.locator(".ix-pages .ix-record")
            rows = records.evaluate_all("bs => bs.map(b => b.dataset.op.slice(5))")
            seen.extend(rows)
            more = self.op("ledgernext")
            if not more.count() or more.is_disabled():
                break
            require(rows and len(seen) < len(expected), "关系明细翻页重复")
            more.press("Enter")
        require(Counter(seen) == Counter(iter(expected)), f"关系明细异常，显示 {len(seen)}，应为 {len(expected)}")
        self.hit("ledger-close")

    def query(self, key, value):
        if key.startswith("endpoint:"):
            self.hit("pick:" + key[-1], ".ix-pair")
        else:
            self.hit("search", ".ix-head")
        field = self.root.locator(".ix-find")
        field.fill(value)
        name = key + ":" + value
        target = self.op(name, ".ix-matches")
        pages = set()
        while not target.count():
            more = self.op("matchesnext")
            current = self.root.locator(".ix-matches").inner_text()
            require(current not in pages and more.count() and more.is_enabled(), f"搜索未找到 {name}")
            pages.add(current)
            more.click()
        if self.root.locator(".ix-matches .ix-option").first.get_attribute("data-op") == name:
            field.press("Enter")
        else:
            target.press("Enter")
        require(not self.root.locator(".ix-tray").is_visible(), "键盘选择后搜索框未关闭")

    def filters(self):
        self.ledger(self.edges)
        self.run["ledger"] = len(self.edges)
        self.hit("search", ".ix-head")
        field = self.root.locator(".ix-find")
        field.fill("__visual_check_empty_7f2a__")
        require(self.root.locator(".ix-nothing").is_visible(), "无匹配搜索缺少提示")
        field.press("Escape")
        require(not self.root.locator(".ix-tray").is_visible(), "Esc 未能关闭搜索")
        if self.edges:
            kinds = Counter(e["kind"] for e in self.edges.values())
            kind = kinds.most_common()[-1][0]
            if len(kinds) == 1:
                self.hit("kind:" + kind, ".ix-legend")
                expected = []
            else:
                self.hit("filter", ".ix-head")
                self.hit("only:" + kind, ".ix-tray")
                expected = [k for k, e in self.edges.items() if e["kind"] == kind]
            self.ledger(expected)
            self.run["filtered"] = len(expected)
            self.reset()
        earliest = min((e["known"] for e in self.edges.values()), default=self.day)
        earlier = (date.fromisoformat(earliest) - timedelta(days=1)).isoformat()
        self.hit("date", ".ix-status")
        self.root.locator(".ix-day").fill(earlier)
        self.hit("setday")
        require(earlier.replace("-", ".") in self.op("date", ".ix-status").inner_text(), "日期切换失败")
        require(not self.wires(), "日期筛选泄露后续关系")
        self.ledger([])
        self.run["dateFilter"] = True
        self.reset()
        label = self.stage.locator("g[data-stamp]").first
        if label.count():
            key = label.get_attribute("data-stamp")
            label.click()
            require(self.state("edge") == key and self.root.locator(".ix-evidence .ix-tag").inner_text() == key,
                    "点击图中关系标签未打开相应依据")
            self.run["labelClick"] = True
            self.reset()

    def selection(self, mobile):
        fold = self.stage.locator(".ix-fold").first
        if fold.count():
            count = self.stage.locator(".ix-target").count()
            fold.click()
            require(self.stage.locator(".ix-target").count() > count, "分区展开没有增加主体")
            fold.click()
            self.run["fold"] = True
        visible = self.stage.locator(".ix-target").evaluate_all("bs => bs.map(b=>b.dataset.node)")
        wires = self.wires()
        if not visible:
            require(self.base == "trace" and self.stage.locator(".ix-empty").is_visible(), "图页未显示主体")
            self.query("find", self.meta["root_id"])
            who = self.meta["root_id"]
        else:
            # Prefer a well-connected on-screen node. Dense graphs may be folded or paged.
            who = max(visible, key=lambda v: sum(self.relevant(self.edges[k], v) for k in wires))
            self.hit("node:" + who, ".ix-stage")
        for view in self.views:
            self.view(view)
            require(self.state("node") == who, f"{view} 切换后丢失主体")
            if view != "trace" or self.stage.locator(".ix-target").count():
                require(self.stage.locator(".ix-on" + attr("data-node", who)).first.is_visible(),
                        f"{view} 选中主体未突出")
            if view != "trace":
                for rid, alpha in self.wires().items():
                    require((alpha > .8) == self.relevant(self.edges[rid], who), f"{view} 高亮范围错误")
            overflow(self.page, self.page.viewport_size["width"])
        self.view(self.base)
        if mobile and visible:
            self.hit("node:" + who, ".ix-stage")
        else:
            self.hit("extract")
        require(self.state("view") == "flow" and self.state("node") == who, "主体抽离失败")
        direct = [e for e in self.edges.values() if self.relevant(e, who)]
        drawn = self.wires()
        require(bool(drawn) == bool(direct) and all(self.relevant(self.edges[k], who) for k in drawn),
                "抽离图中存在遗漏或无关关系")
        overflow(self.page, self.page.viewport_size["width"])
        if mobile:
            self.op("back").press("Escape")
        else:
            self.hit("back")
        require(self.state("node") == who and self.state("view") == self.base, "抽离返回丢失原状态")
        self.run["extract"] = len(drawn)
        self.reset()
        self.query("find", who)
        require(self.state("node") == who, "搜索未选中目标主体")
        return who

    def layers(self):
        if "slice" not in self.views:
            return
        self.reset()
        self.view("slice")
        height = self.stage.locator(".ix-canvas").bounding_box()["height"]
        self.hit("spacing:down")
        require(self.stage.locator(".ix-canvas").bounding_box()["height"] < height, "剖面层距未变化")
        self.hit("spacing:up")
        def layer(who):
            return self.nodes[who]["layer"]
        cross = next((self.edges[k] for k in self.wires()
                      if layer(self.edges[k]["from"]) != layer(self.edges[k]["to"])), None)
        self.run["crossLayer"] = bool(cross)
        if cross:
            zone = layer(cross["from"])
            self.hit(f"layer:{zone}")
            for k, alpha in self.wires().items():
                e = self.edges[k]
                require((alpha > .8) == (zone in (layer(e["from"]), layer(e["to"]))), "跨层连线高亮错误")
            require(self.stage.locator(".ix-target:not(.ix-dim)" + attr("data-node", cross["to"])).is_visible(),
                    "跨层关系的另一端被隐藏")
            self.hit("layer:all")

    def trace(self):
        if "trace" not in self.views:
            return
        self.reset()
        self.view("trace")
        pool = [e for e in self.edges.values() if not e["blocked"]]
        if not pool:
            self.run["steps"] = 0
            return
        # Use a directed two-step path without shortcuts, or one real edge for a tiny graph.
        pairs = {(e["from"], e["to"]) for e in pool}
        a, b = pool[0]["from"], pool[0]["to"]
        for e in pool:
            tail = next((f["to"] for f in pool if f["from"] == e["to"] and f["to"] != e["from"]
                         and (e["from"], f["to"]) not in pairs and (f["to"], e["from"]) not in pairs), None)
            if tail:
                a, b = e["from"], tail
                break
        if self.meta["target_id"]:
            self.hit("pick:b", ".ix-pair")
            self.hit("endpoint:b:", ".ix-tray")
        self.query("endpoint:a", a)
        self.query("endpoint:b", b)
        self.hit("direction", ".ix-pair")
        self.run["steps"] = self.verify_path(a, b, True)
        self.hit("extract-path")
        self.verify_path(a, b, True)
        self.hit("back")
        self.hit("direction", ".ix-pair")
        self.hit("swap", ".ix-pair")
        self.verify_path(b, a, False)
        first = self.stage.locator("button[data-step]").first
        rid = first.get_attribute("data-edge")
        first.click()
        require(self.state("edge") == rid and self.root.locator(".ix-evidence .ix-tag").inner_text() == rid,
                "轨迹选边未打开相应关系的依据")

    def verify_path(self, a, b, forward):
        nodes = self.stage.locator(".ix-target").evaluate_all("bs=>bs.map(b=>b.dataset.node)")
        steps = self.stage.locator(".ix-time-row").evaluate_all("bs=>bs.map(b=>b.dataset.edge)")
        require(len(nodes) == len(steps) + 1 and steps and (nodes[0], nodes[-1]) == (a, b), "路径与所选两端不符")
        # Measure the real arrow endpoint relative to both node centres, in CSS pixels.
        starts = self.stage.evaluate("""stage => {
          const ctr = Array.from(stage.querySelectorAll('.ix-target'), el => {
            const r=el.getBoundingClientRect(); return [r.x+r.width/2,r.y+r.height/2];
          });
          return Array.from(stage.querySelectorAll('g[data-rid]'), (g,i) => {
            const p=g.querySelector('.ix-wire'), length=p.getTotalLength();
            const near=d=>{
              const pt=p.getPointAtLength(d).matrixTransform(p.getScreenCTM());
              const delta=j=>Math.hypot(pt.x-ctr[j][0],pt.y-ctr[j][1]);
              return delta(i)<delta(i+1)?0:1;
            };
            return [g.dataset.rid,near(0),near(length),getComputedStyle(p).markerEnd!=='none'];
          });
        }""")
        require(len(starts) == len(steps), "路径图和时间条数量不一致")
        for i, k in enumerate(steps):
            edge = self.edges[k]
            left = int(edge["from"] != nodes[i])
            require(not edge["blocked"] and (not forward or left == 0) and edge["from"] == nodes[i + left]
                    and edge["to"] == nodes[i + 1 - left] and starts[i] == [k, left, 1 - left, True],
                    f"轨迹 {k} 方向、箭头或可用性错误")
            if left:
                self.run["reverseArrow"] = True
        return len(steps)

    def evidence(self):
        if not self.edges:
            return
        self.reset()
        # Select the richest available document, including distinct pages cited on the same edge.
        candidates = [(e, sid, n) for e in self.edges.values()
                      for sid, n in Counter(r["source"] for r in e["evidence"]).items()]
        e, sid, count = max(candidates, key=lambda row: row[2])
        self.query("edge", e["id"])
        self.hit("source:" + sid, ".ix-evidence .ix-docs")
        if "net" in self.views:
            self.view("net")
        require(self.state("edge") == e["id"] and self.state("source") == sid, "切换后关系或来源丢失")
        if self.state("view") != "trace":
            family = self.sources[sid]["family"]
            for k, alpha in self.wires().items():
                related = any(self.sources[r["source"]]["family"] == family for r in self.edges[k]["evidence"])
                require((alpha > .8) == related, "同源关系高亮错误")
        panel = self.root.locator(".ix-evidence")
        rows = panel.locator(".ix-excerpt .ix-mini").all_text_contents()
        require(len(rows) == count and panel.locator(".ix-source-title .ix-label").text_content()
                == self.sources[sid]["title"], "来源标题或逐页依据数量错误")
        for ref, text in zip((r for r in e["evidence"] if r["source"] == sid), rows):
            loc = ref["locator"]
            if isinstance(loc, (dict, list)):
                loc = json.dumps(loc, ensure_ascii=False, separators=(",", ":"))
            require(not loc or str(loc) in text, "关系依据的原文定位缺失")
        self.run["locators"] = count
        if self.embedded:
            panel.locator("button" + attr("data-source", sid)).click()
            card = self.page.locator(attr("data-source-card", sid))
            card.wait_for(state="visible")
            link = card.locator("[data-atlas-locate]" + attr("data-atlas-source", sid)
                                + attr("data-atlas-locate", e["from"])).first
            if link.count():
                if not link.is_visible():
                    card.locator("details.profile-action summary").click()
                link.click()
                k = self.state("edge")
                require(self.state("source") == sid and k in self.edges and self.relevant(self.edges[k], e["from"]),
                        "来源档案返回关系图时未定位到相关主体与来源")
                self.run["sourceReturn"] = True

    def dossier(self, who):
        if not self.embedded:
            return
        p = self.page
        button = self.root.locator(attr("data-open-entity", who))
        button.click()
        dialog = p.locator("#dossierDialog[open]")
        require(dialog.locator("#dossierTitle").is_visible(), "未能打开主体档案")
        dialog.locator(attr("data-atlas-locate", who)).click()
        require(not dialog.count() and self.state("node") == who, "主体档案返回图谱失败")
        button.click()
        dialog.locator(attr("data-locate", who)).click()
        svg = p.locator("#networkSvg")
        svg.wait_for(state="visible")
        selected = svg.locator(".net-node.active" + attr("data-node", who))
        require(selected.is_visible(), "主体档案定位到自由网络失败")
        def width():
            return svg.evaluate("s => s.viewBox.baseVal.width")
        p.locator("#fitGraph").click()
        w0 = width()
        p.locator("#zoomIn").click()
        require(0 < width() < w0, "自由网络放大失败")
        p.locator("#zoomOut").click()
        require(abs(width() - w0) < .1, "自由网络缩小失败")
        p.locator("#networkFull").click()
        require(p.locator("#networkPanel.expanded").is_visible(), "自由网络未进入全屏")
        if p.viewport_size["width"] == 1440:
            core = selected.locator("circle.core")
            core.hover()
            before = selected.get_attribute("transform")
            rect = core.bounding_box()
            p.mouse.down()
            p.mouse.move(rect["x"] + rect["width"] / 2 + 22, rect["y"] + rect["height"] / 2 + 12, steps=4)
            p.mouse.up()
            require(selected.get_attribute("transform") != before, "自由网络节点拖动未生效")
            self.run["drag"] = True
        p.keyboard.press("Escape")
        require(not p.locator("#networkPanel.expanded").count(), "Esc 未退出全屏")
        p.locator("#resetGraph").click()
        require(svg.locator(".net-node.active").get_attribute("data-node") == self.meta["root_id"], "重置未回到根主体")
        self.run["dossierZoom"] = True


def check_page(page, path, width, run):
    uri = path.as_uri()
    errors, visits = [], []
    page.on("pageerror", lambda error: errors.append(str(error)[:240]))
    page.on("framenavigated", lambda frame: visits.append(frame.url) if frame == page.main_frame else None)

    def local_only(route):
        if route.request.url == uri:
            route.continue_()
        else:
            errors.append("页面请求了单文件以外的资源")
            route.abort()

    page.context.route("**/*", local_only)
    page.set_default_timeout(6000)
    page.add_init_script(BOOT)
    page.goto(uri, timeout=60000)
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(550)  # Observe the first settled viewport before any simulated input.
    boot = page.evaluate("({...__initial, y:scrollY, hash:location.hash})")
    require(visits == [uri] and not any(boot[k] for k in ("y","scroll","hash","hashes")), "首屏自动滚动或导航")
    run["shift"] = round(boot["shift"], 4)
    run["scroll"] = boot["scroll"]
    overflow(page, width)
    require(not errors, str(errors[:3]))
    page.emulate_media(reduced_motion="reduce")
    require(page.locator("#ix-data-54k").count() == 1, "缺少图谱数据")
    data = json.loads(page.locator("#ix-data-54k").text_content())
    require(page.locator("#ia-54k .ix-nav").is_visible(), "图谱未显示")
    report = page.evaluate(REPORT) if data["embedded"] else None
    if report:
        require(report["records"] == [[e["id"], e["from"], e["to"]] for e in data["relationships"]],
                "报告与图谱内嵌的关系编号或方向不一致")
        require(page.evaluate("""() => [...document.querySelectorAll('#reportTitle, #foEssay h2')].some(h=>{
          const r=h.getBoundingClientRect();
          return h.innerText.trim() && h.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})
            && r.height >= 16 && r.top < innerHeight && r.bottom > 0;
        })"""), "首屏标题不可见")
        check_charts(page, report, run, width)
    if width in (1440, 390):
        atlas = Atlas(page, run, data)
        if width == 1440:
            atlas.filters()
        who = atlas.selection(width == 390)
        atlas.dossier(who)
        if width == 1440:
            atlas.layers()
            atlas.trace()
            atlas.evidence()
        overflow(page, width)
        if width == 1440:
            check_print(page, run, report)
    require(not errors, str(errors[:3]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", type=Path, help="本地离线 HTML 文件")
    ap.add_argument("--chromium", default=os.environ.get("CHROME"), help="Chromium 可执行文件，也可设置 CHROME")
    args = ap.parse_args()
    if not args.html.is_file():
        ap.error("找不到本地 HTML 文件")
    try:
        from playwright.sync_api import sync_playwright, Error
    except ImportError:
        ap.error("需要 Python Playwright 和 Chromium，仅运行浏览器验收时需要")
    result = {"file": args.html.name, "ok": False, "screens": {}}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=args.chromium, args=["--disable-dev-shm-usage", "--disable-gpu"])
            for width in (1440, 390, 320, 768):
                page = browser.new_page(viewport={"width": width, "height": 900 if width > 400 else 844},
                                        is_mobile=width <= 390, has_touch=width <= 390,
                                        offline=True, service_workers="block")
                run = result["screens"][width] = {}
                try:
                    check_page(page, args.html.resolve(), width, run)
                finally:
                    page.close()
            browser.close()
        shifted = [str(w) for w, info in result["screens"].items() if info["shift"] > .1]
        require(not shifted, "首屏布局偏移超过 0.1，视口宽度 " + ", ".join(shifted))
        result["ok"] = True
    except (Error, OSError, OverflowError, TypeError, KeyError, ValueError, IndexError, csv.Error) as exc:
        result["error"] = str(exc)[:1100]
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
