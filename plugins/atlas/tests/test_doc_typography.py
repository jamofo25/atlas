"""Zypheryon type rule on every generated Word document: Calibri 11pt text and shaded (header or label) table cells, 10pt other table cells.
Exempt: the one-pager banner and the SOW/CO signature block. Heading sizes stay as the template ships them. Temp dir only."""
import os, re, subprocess, tempfile, unittest, zipfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCX = os.path.join(ROOT, "lib", "docx")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
FIXTURES = [("sdd", "sdd", "sdd.json"), ("sow", "sow-ff", "sow-ff.json"), ("sow", "sow-tm", "sow-tm.json"),
            ("sow", "co-ff", "co-ff.json"), ("sow", "co-tm", "co-tm.json"), ("onepager", "onepager", "onepager.json")]


def attr(el, name):
    return None if el is None else el.get(W + name)


class Doc:
    def __init__(self, path):
        with zipfile.ZipFile(path) as z:
            self.doc = ET.fromstring(z.read("word/document.xml"))
            self.styles = ET.fromstring(z.read("word/styles.xml"))
        self.style = {s.get(W + "styleId"): s for s in self.styles.iter(W + "style")}
        self.dflt = self.styles.find(f"{W}docDefaults/{W}rPrDefault/{W}rPr")

    def style_prop(self, sid, tag):
        while sid in self.style:
            rpr = self.style[sid].find(W + "rPr")
            el = None if rpr is None else rpr.find(W + tag)
            if el is not None:
                return el
            based = self.style[sid].find(W + "basedOn")
            sid = attr(based, "val")
        return None

    def run_size(self, run, para):
        rpr = run.find(W + "rPr")
        el = None if rpr is None else rpr.find(W + "sz")
        if el is None:
            ppr = para.find(W + "pPr")
            ps = attr(None if ppr is None else ppr.find(W + "pStyle"), "val") or "Normal"
            el = self.style_prop(ps, "sz")
        if el is None:
            el = self.dflt.find(W + "sz")
        return int(attr(el, "val"))

    def text_runs(self, node):
        for p in node.iter(W + "p"):
            for r in p.iter(W + "r"):
                if "".join(t.text or "" for t in r.iter(W + "t")).strip():
                    yield r, p


def top_tables(doc):
    body = doc.doc.find(W + "body")
    return [t for t in body if t.tag == W + "tbl"]


def is_header(tr_index, tc, header_rows=0):
    shd = tc.find(f"{W}tcPr/{W}shd")
    fill = (attr(shd, "fill") or "").upper()
    return tr_index < header_rows or fill not in ("", "AUTO", "FFFFFF")


class TypographyBase:
    exempt = ()

    def check_defaults(self):
        d = self.d
        f = d.dflt.find(W + "rFonts")
        self.assertEqual(attr(f, "ascii"), "Calibri")
        self.assertEqual(attr(d.dflt.find(W + "sz"), "val"), "22")

    def check_tables(self):
        tables = top_tables(self.d)
        skip = [tables[i] for i in self.exempt]
        checked = 0
        for t in tables:
            if t in skip:
                continue
            for i, tr in enumerate(t.findall(W + "tr")):
                for tc in tr.findall(W + "tc"):
                    want = 22 if is_header(i, tc) else 20
                    for r, p in self.d.text_runs(tc):
                        checked += 1
                        self.assertEqual(self.d.run_size(r, p), want, "".join(x.text or "" for x in r.iter(W + "t")))
        self.assertGreater(checked, 10)

    def check_toc_styles(self):
        for sid in ("TOC1", "TOC2"):
            if sid in self.d.style:
                rpr = self.d.style[sid].find(W + "rPr")
                self.assertEqual(attr(rpr.find(W + "rFonts"), "ascii"), "Calibri", sid)
                self.assertNotEqual(attr(rpr.find(W + "rFonts"), "asciiTheme"), "minorHAnsi", sid)
                sz = rpr.find(W + "sz")
                self.assertIn(attr(sz, "val"), (None, "22"), sid)


class Builders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.docs = {}
        for kind, key, fx in FIXTURES:
            out = os.path.join(cls.tmp.name, key + ".docx")
            subprocess.run(["node", "cli.js", kind, "fixtures/" + fx, out], cwd=DOCX, check=True, capture_output=True)
            cls.docs[key] = Doc(out)
        out = os.path.join(cls.tmp.name, "pkg.docx")
        spec = os.path.join(ROOT, "templates", "docs", "deployment-package.spec.md")
        subprocess.run(["perl", os.path.join(ROOT, "scripts", "zypheryon-docx-build.pl"), spec, out], check=True, capture_output=True)
        cls.docs["package"] = Doc(out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def each(self):
        for key, d in self.docs.items():
            exempt = {"onepager": (0,), "sow-ff": (-1,), "sow-tm": (-1,), "co-ff": (-1,), "co-tm": (-1,)}.get(key, ())
            b = type("B", (TypographyBase, unittest.TestCase), {"exempt": exempt, "runTest": lambda s: None})()
            b.d = d
            yield key, b

    def test_default_font_and_size(self):
        for key, b in self.each():
            with self.subTest(key):
                b.check_defaults()

    def test_table_header_11_body_10(self):
        for key, b in self.each():
            with self.subTest(key):
                b.check_tables()

    def test_toc_styles_calibri(self):
        for key, b in self.each():
            with self.subTest(key):
                b.check_toc_styles()

    def test_exempt_tables_untouched(self):
        banner = top_tables(self.docs["onepager"])[0]
        sizes = {attr(s, "val") for s in banner.iter(W + "sz")}
        self.assertTrue(sizes <= {"18", "19", "36"}, sizes)
        for key in ("sow-ff", "sow-tm", "co-ff", "co-tm"):
            sig = top_tables(self.docs[key])[-1]
            self.assertNotIn("20", {attr(s, "val") for s in sig.iter(W + "sz")}, key)

    def test_heading_sizes_unchanged(self):
        for key in ("sdd", "package"):
            d = self.docs[key]
            self.assertEqual(attr(d.style_prop("Heading1", "sz"), "val"), "32")
            self.assertEqual(attr(d.style_prop("Heading2", "sz"), "val"), "26")

    def test_sow_labels_not_12pt(self):
        for key in ("sow-ff", "sow-tm", "co-ff", "co-tm"):
            d = self.docs[key]
            body = d.doc.find(W + "body")
            for p in body.findall(W + "p"):
                for r in p.iter(W + "r"):
                    rpr = r.find(W + "rPr")
                    sz = None if rpr is None else rpr.find(W + "sz")
                    self.assertNotEqual(attr(sz, "val"), "24", key)


if __name__ == "__main__":
    unittest.main()
