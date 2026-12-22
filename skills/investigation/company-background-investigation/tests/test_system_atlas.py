"""Synthetic graph fixtures and contract tests. No company data or network dependency."""
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from atlas_model import atlas_model
from build_workbench import build_workbench, render_workbench
from validate_dossier import validate_dossier


def small():
    entities = [
        {"id": k, "name": name, "short_name": short, "type": typ, "aliases": [k + "-alias"],
         "summary": "合成示例 " + short, "sources": ["doc:1"]}
        for k, name, short, typ in (
            ("root", "蓝屿建筑事务所", "蓝屿", "company"),
            ("staff", "安澄", "安澄", "person"),
            ("works", "微光展览联合制作中心", "微光", "company"),
            ("show", "长桥展览", "长桥展", "product"),
            ("only", "独立设计协会", "独协", "institution"),
        )
    ]
    sources = [
        {"id": k, "title": "测试资料 " + k, "kind": "official",
         "url": "https://example.invalid/" + k, "observed_at": "2008-11-14",
         "published_at": day, "locator": "附表第3行"}
        for k, day in [("doc:1", "2007-01-02"), ("mirror", "2007-01-03"), ("late", "2008-07-31")]
    ]
    sources[1]["origin_id"] = "doc:1"
    edges = [
        {"id": rid, "from": a, "to": b, "type": typ, "label": label, "sources": [sid]}
        for rid, a, b, typ, label, sid in (
            ("r:one", "root", "works", "investment", "参股", "doc:1"),
            ("r:reverse", "works", "root", "client", "委托", "mirror"),
            ("r:two", "works", "show", "creation", "布展", "doc:1"),
            ("r:three", "staff", "root", "employment", "设计师", "doc:1"),
            ("r:four", "staff", "show", "curating", "策展", "mirror"),
            ("r:candidate", "root", "show", "candidate", "授权", "late"),
            ("r:plan", "works", "show", "payment", "支付", "late"),
        )
    ]
    edges[-1].update(stage="拟支付", amount=0, currency="CNY", unit="万元")
    edges[0].update(percent=12.5, claim_ids=["c1"], sources=["doc:1", "late"])
    claim = {
        "id": "c1", "kind": "fact", "text": "合同载明出资比例。", "entity_ids": ["root", "works"],
        "source_ids": ["doc:1", "late"], "locator": "出资条款", "published_at": "2007-01-02",
        "effective_at": None, "as_of": None, "accessed_at": "2008-11-14",
        "evidence": [{"source_id": sid, "locator": loc, "published_at": day, "accessed_at": "2008-11-14"}
                     for sid, loc, day in [("doc:1", "第2页", "2007-01-02"), ("doc:1", "第3页", "2007-01-02"),
                                           ("late", "附录", "2008-07-31")]],
    }
    return {
        "schema_version": 1, "meta": {"title": "展览合作", "root_id": "root", "as_of": "2008-11-14",
                                     "atlas": {"target_id": "show", "type_labels": {"curating": "策展"}}},
        "entities": entities, "sources": sources, "claims": [claim], "relationships": edges,
    }


def dense():
    """126 subjects, 488 records and 4**31 distinct shortest paths."""
    d = small()
    layers = [["root"]] + [[f"N{i}-{j}" for j in range(4)] for i in range(31)] + [["show"]]
    d["entities"] = [{"id": k, "name": "样本" + k, "type": ["company", "institution", "brand", "person", "investor", "product"][i % 6],
                      "summary": "层 " + str(i), "sources": ["doc:1"]} for i, band in enumerate(layers) for k in band]
    pairs = [(a, b) for x, y in zip(layers, layers[1:]) for a in x for b in y]
    d["relationships"] = [
        {"id": f"D:{i:03d}", "from": a, "to": b, "type": "partnership", "label": "合作",
         "sources": ["doc:1"]} for i, (a, b) in enumerate(pairs)
    ]
    d["meta"]["atlas"].pop("type_labels")
    d["claims"] = []
    return d


class AtlasTests(unittest.TestCase):
    def test_projection(self):
        dossier = small()
        self.assertTrue(validate_dossier(dossier)["ok"])
        model = atlas_model(dossier)
        rows = model["relationships"]
        self.assertEqual([(x["id"], x["from"], x["to"]) for x in rows],
                         [(x["id"], x["from"], x["to"]) for x in dossier["relationships"]])
        self.assertEqual(len(model["meta"]["types"]), 7)
        self.assertEqual(model["sources"][1]["family"], "doc:1")
        self.assertEqual([r["locator"] for r in rows[0]["evidence"]], ["第2页", "第3页", "附录"])
        self.assertEqual(rows[0]["evidence"][2]["known"], "2008-07-31")
        self.assertTrue(rows[-2]["blocked"])
        self.assertTrue(rows[-1]["planned"])
        self.assertIn("拟", rows[-1]["value"])
        self.assertEqual(rows[-1]["amount"], "0")

    def test_time_and_support(self):
        d = small()
        d["relationships"][0].update(valid_from="2006", valid_to="2008-02")
        d["relationships"][1].update(context_claim_ids=["c1"])
        m = atlas_model(d)["relationships"]
        self.assertEqual((m[0]["lo"], m[0]["hi"]), ("2006-01-01", "2008-02-29"))
        self.assertEqual(m[1]["known"], "2007-01-03")
        self.assertEqual(sum(v["context"] for v in m[1]["evidence"]), 3)
        d["claims"][0]["kind"] = "analysis"
        self.assertTrue(atlas_model(d)["relationships"][0]["blocked"])

    def test_inline_and_private_fields(self):
        d = small()
        text = '</script><img src=x onerror="alert(1)">__ATLAS_JS__&\u2028'
        d["meta"]["title"] = d["entities"][0]["name"] = text
        d["sources"][0]["web_ref"] = "secret-reference"
        html = render_workbench(d, standalone=True, views="trace")
        self.assertNotIn("secret-reference", html)
        self.assertNotIn("<img ", html)
        self.assertEqual(html.count("</script>"), 2)
        model = json.loads(re.search('id="ix-data-54k">(.+?)</script>', html).group(1))
        self.assertEqual(model["meta"]["title"], text)
        self.assertEqual(model["views"], ["trace"])
        self.assertEqual(model["view"], "trace")
        d["research_ledger"] = {}
        with self.assertRaises(ValueError):
            render_workbench(d)

    def test_invalid_requests(self):
        for url in ("javascript:alert(1)", "https://name:password@example.invalid/", "https://host\nname/"):
            d = small()
            d["sources"][0]["url"] = url
            with self.assertRaises(ValueError):
                render_workbench(d)
        for args in ({"views": []}, {"views": ["board", "board"]}, {"views": "net", "view": "trace"},
                     {"views": "unknown"}):
            with self.assertRaises(ValueError):
                render_workbench(small(), **args)
        for key, value in [("context_claim_ids", ["missing"]), ("disclosed_at", "2008-02-30"), ("to", "root")]:
            d = small()
            d["relationships"][0][key] = value
            with self.assertRaises(ValueError):
                render_workbench(d)

    def test_file_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dest = Path(tmp) / "input.json", Path(tmp) / "atlas.html"
            src.write_text(json.dumps(dense()), encoding="utf-8")
            with self.assertRaises(ValueError):
                build_workbench(src, src)
            build_workbench(src, dest, views=["net", "slice", "board"])
            html = dest.read_text(encoding="utf-8")
            model = json.loads(re.search('id="ix-data-54k">(.+?)</script>', html).group(1))
            self.assertEqual((len(model["entities"]), len(model["relationships"])), (126, 488))
            self.assertEqual(model["view"], "net")


if __name__ == "__main__":
    unittest.main()
