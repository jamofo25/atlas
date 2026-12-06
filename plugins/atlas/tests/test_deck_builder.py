"""Deck builder (lib/pptx): fixtures build and pass check.js; capacity errors name the slide; check.js catches
off-palette colors, wrong fonts, overflow, and em dashes; notes only when requested. Shells out to node; temp dir only."""
import json, os, re, subprocess, tempfile, unittest, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PPTX = os.path.join(ROOT, "lib", "pptx")
FIXTURES = os.path.join(PPTX, "fixtures")
with open(os.path.join(PPTX, "tokens.json")) as _f:
    TOKENS = json.load(_f)


def run(*args):
    return subprocess.run(["node", *args], capture_output=True, text=True, cwd=PPTX)


def rewrite(src, dst, fn):
    """Copy a pptx, passing each slide XML through fn."""
    with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
        for item in zi.infolist():
            data = zi.read(item.filename)
            if re.match(r"ppt/slides/slide\d+\.xml$", item.filename):
                data = fn(item.filename, data.decode("utf8")).encode("utf8")
            zo.writestr(item, data)


class DeckBuilder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = os.path.join(cls.tmp.name, "all-types.pptx")
        r = run("cli.js", os.path.join(FIXTURES, "all-types.json"), cls.out)
        assert r.returncode == 0, r.stderr

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def deck(self, slides, **kw):
        path = os.path.join(self.tmp.name, f"d{abs(hash(json.dumps(slides)))}.json")
        with open(path, "w") as fh:
            json.dump({"slides": slides, **kw}, fh)
        out = path.replace(".json", ".pptx")
        return run("cli.js", path, out), out

    def test_every_fixture_builds_and_checks_clean(self):
        for f in sorted(os.listdir(FIXTURES)):
            if not f.endswith(".json"):
                continue
            out = os.path.join(self.tmp.name, f.replace(".json", ".pptx"))
            r = run("cli.js", os.path.join(FIXTURES, f), out)
            self.assertEqual(r.returncode, 0, f + r.stderr)
            c = run("check.js", out)
            self.assertEqual(c.returncode, 0, f + c.stdout)
            self.assertNotIn("ERROR", c.stdout)

    def test_fixture_covers_every_type(self):
        with open(os.path.join(FIXTURES, "all-types.json")) as fh:
            types = {s["type"] for s in json.load(fh)["slides"]}
        js = "console.log(JSON.stringify(require('./build').TYPES))"
        all_types = set(json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=PPTX, check=True).stdout))
        self.assertEqual(all_types - types, set())

    def test_only_token_font_and_colors_and_theme(self):
        allowed = {c.upper() for c in list(TOKENS["colors"].values()) + TOKENS["chartColors"]}
        with zipfile.ZipFile(self.out) as z:
            for n in z.namelist():
                if re.match(r"ppt/(slides/slide|charts/chart|slideMasters/slideMaster)\d+\.xml$", n):
                    x = z.read(n).decode("utf8")
                    self.assertLessEqual({c.upper() for c in re.findall(r'srgbClr val="(\w{6})"', x)}, allowed, n)
                    faces = set(re.findall(r'<a:latin typeface="([^"+][^"]*)"', x))
                    self.assertLessEqual(faces, {TOKENS["font"]}, n)
            theme = z.read("ppt/theme/theme1.xml").decode("utf8")
        self.assertIn('<a:accent1><a:srgbClr val="4A7BE8"/>', theme)
        self.assertRegex(theme, r'<a:minorFont>\s*<a:latin typeface="Calibri"')

    def test_capacity_error_names_the_slide(self):
        r, _ = self.deck([{"type": "cover", "headline": "Hi"}, {"type": "cards", "title": "X" * 80, "items": [{"title": "a"}]}])
        self.assertEqual(r.returncode, 1)
        self.assertIn("Slide 2 (cards)", r.stderr)
        r, _ = self.deck([{"type": "cards", "title": "Too much", "items": [{"title": "a", "text": "word " * 1500}]}])
        self.assertEqual(r.returncode, 1)
        self.assertIn("too much text", r.stderr)
        r, _ = self.deck([{"type": "nope", "title": "x"}])
        self.assertIn('unknown type "nope"', r.stderr)
        r, _ = self.deck([{"type": "table", "title": "Rows", "columns": ["A", "B"], "rows": [["1", "2"]] * 30}])
        self.assertIn("table is too tall", r.stderr)

    def test_check_catches_tampering(self):
        bad = os.path.join(self.tmp.name, "bad.pptx")

        def tamper(name, x):
            if name.endswith("slide3.xml"):
                x = x.replace('val="4A7BE8"', 'val="FF0000"', 1).replace('typeface="Calibri"', 'typeface="Archivo"', 1)
                x = x.replace("<a:t>WHO WE ARE</a:t>", "<a:t>WHO WE ARE \u2014 REALLY</a:t>")
                x = re.sub(r"(<a:t>)(ERP implementation specialists)", r"\1" + "much longer text " * 60 + r"\2", x, count=1)
            return x

        rewrite(self.out, bad, tamper)
        c = run("check.js", bad)
        self.assertEqual(c.returncode, 1)
        self.assertIn("FF0000", c.stdout)
        self.assertIn("Archivo", c.stdout)
        self.assertIn("overflows", c.stdout)
        self.assertIn("em dash", c.stdout)

    def test_money_is_a_warning(self):
        r, out = self.deck([{"type": "stats", "title": "Scale", "stats": [{"value": "$3B+", "text": "Revenue"}, {"value": "40+", "text": "Years"}]}])
        self.assertEqual(r.returncode, 0, r.stderr)
        c = run("check.js", out)
        self.assertEqual(c.returncode, 0)
        self.assertIn("WARN", c.stdout)
        self.assertIn("$3B+", c.stdout)

    def test_notes_only_when_requested(self):
        slides = [{"type": "cover", "headline": "Hello", "notes": "Say hello."}]
        r, out = self.deck(slides)
        self.assertIn("notes ignored", r.stderr)
        self.assertIn("speaker notes on 0", run("check.js", out).stdout)
        r, out = self.deck(slides, speakerNotes=True)
        self.assertIn("speaker notes on 1", run("check.js", out).stdout)

    def test_filled_text_skips_tagline(self):
        t = run("filled-text.js", self.out).stdout
        self.assertIn("WHO WE ARE", t)
        self.assertNotIn(TOKENS["brand"]["tagline"], t)


if __name__ == "__main__":
    unittest.main()
