"""A single navigational shell must survive all optional evidence layers."""

import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_report import build_report
from company_page import render_company, validate_presentation
from validate_dossier import validate_dossier


class CompanyPageTest(unittest.TestCase):
    def setUp(self):
        self.d = json.loads((ROOT / "assets" / "example-data.json").read_text(encoding="utf-8"))
        self.m = self.d["meta"]
        self.s = self.d["sources"][0]["id"]
        self.root = next(e for e in self.d["entities"] if e["id"] == self.m["root_id"])
        self.edge = self.d["relationships"][0]
        self.view = dict(story={"chapters": []}, n=0, calc=[], open=[])

    def home(self):
        return render_company(self.d, self.view, "已核范围")

    def test_independent_of_javascript(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "review.html"
            build_report(ROOT / "assets" / "example-data.json", path, quiet=True)
            html = path.read_text(encoding="utf-8")
        body = html.split('<body class="paper">', 1)[1].split('<section class="section" id="network"', 1)[0]
        self.assertEqual(body.count("data-nav="), len(self.m["navigation"]))
        self.assertIn(self.root["name"], body)
        self.assertIn('id="companyMap"', body)
        self.assertIn("资料预览 · 未验收", body)
        self.assertNotIn("with-series", html)
        self.assertNotIn("onpointerover", html)
        self.assertNotIn("location.replace(", html)
        self.assertNotIn("body.classList.add('fo')", html)
        self.assertIn("自由布局网络", html)
        self.assertIn("readerData", html)

    def test_supplement_cannot_become_title(self):
        self.d["trends"] = [dict(title="二期销量", unit="件", scope="单体", note="虚构",
                                 style="bar", points=[dict(label=str(i), value=v, sources=[self.s])
                                                     for i, v in enumerate((1, 3))])]
        panel = dict(title="销量", headline="销量增长", trend=0, axis_title="二期销售",
                     caption="单项演示", sources=[self.s], check="跟进订单")
        self.m["spotlight"] = dict(label="示例", sector="演示", deck=[panel])
        self.m["title"] = "销量增长"
        self.assertTrue(validate_dossier(self.d, ROOT / "assets")["ok"])
        h = self.home()
        self.assertIn(self.root["short_name"], re.search(r"<h1.*?</h1>", h)[0])
        self.assertNotIn("销量增长", re.search(r"<h1.*?</h1>", h)[0])
        self.assertIn('data-scene="0" aria-pressed="false"', h)
        self.assertIn('class="mapSwitch" aria-pressed="true"', h)
        self.assertEqual(h.count('data-point="'), 2)
        self.assertIn('id="operatingTrends"', h)

    def profile(self):
        self.m["company"] = dict(headline="示例业务", profile="归属与营收", summary="能力与影响",
                                 sources=[self.s], links=[{"edge": self.edge["id"]}])

    def test_unverified_links_stay_in_full_graph_only(self):
        self.profile()
        validate_presentation(self.d)
        for key, value in (("status", "historical"), ("status", "candidate"),
                           ("disputed", True), ("label", "拟收购股权")):
            with self.subTest(key=key, value=value):
                old = self.edge.get(key)
                self.edge[key] = value
                with self.assertRaises(ValueError):
                    validate_presentation(self.d)
                self.edge[key] = old

    def test_dangling_reference(self):
        self.profile()
        self.m["company"]["sources"] = ["missing"]
        self.assertFalse(validate_dossier(self.d, ROOT / "assets")["ok"])

    def test_chapter_markup_and_table(self):
        chapter = dict(title="第一章", intro="核查主体", parts=[dict(text="</script><x>", refs=[self.s])],
                       table=dict(headers=["字段"], rows=[["值"]], refs=[self.s]))
        story = dict(lead="导读", headline="全景", chapters=[chapter], refs=[self.s])
        self.d["presentation"] = {"story": story}
        self.view["story"] = story
        self.assertTrue(validate_dossier(self.d, ROOT / "assets")["ok"])
        self.assertIn("&lt;/script&gt;&lt;x&gt;", self.home())
        self.assertIn('<td>值</td>', self.home())
        chapter["table"]["rows"][0].append("多余")
        with self.assertRaises(ValueError):
            validate_presentation(self.d)

    def test_reject_local_traversal_and_non_web_bank(self):
        for fields in ({"local": {self.s: "原件/../内部.txt"}},
                       {"bank": {self.s: {"url": "javascript:void(0)"}}},
                       {"pool": {self.s: {"note": "伪造"}}}):
            self.d["presentation"] = fields
            self.assertFalse(validate_dossier(self.d, ROOT / "assets")["ok"])

    def test_legacy_timeline_in_default_sidebar(self):
        self.m.pop("navigation", None)
        self.assertIn('data-nav="timeline"', self.home())
        self.assertIn('data-nav="sources"', self.home())


if __name__ == "__main__":
    unittest.main()
