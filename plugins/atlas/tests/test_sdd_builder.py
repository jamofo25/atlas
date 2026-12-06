"""SDD builder: fitCols engine helper and the four optional 4.4 script tables. Shells out to node; temp dir only."""
import json, os, re, subprocess, tempfile, unittest, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCX = os.path.join(ROOT, "lib", "docx")
LABELS = ["Deployments:", "Field Mappings:", "Errors, Volume, and Governance:"]

FITCOLS_JS = r"""
const X = require(process.argv[1] + '/engine');
const C = require(process.argv[1] + '/common');
(async () => {
  const pkg = await X.Package.open(C.templatePath('template-sdd.docx'));
  const src = X.tablesIn(pkg.body).find((t) => /Component/.test(X.paraText(X.rowsOf(t)[0])));
  const sum = (t) => X.kids(X.child(t, 'tblGrid'), 'gridCol').reduce((a, g) => a + +g.getAttribute('w:w'), 0);
  const orig = sum(src);
  const res = [];
  for (const n of [2, 4, 5]) {
    const t = X.clone(src);
    X.fitCols(t, n, n === 5 ? [16, 10, 27, 27, 20] : undefined);
    res.push({ n, cols: X.kids(X.child(t, 'tblGrid'), 'gridCol').length, sum: sum(t), orig,
      cells: X.rowsOf(t).map((r) => X.cellsOf(r).length) });
  }
  console.log(JSON.stringify(res));
})();
"""


def node(*args):
    return subprocess.run(["node", *args], capture_output=True, text=True, cwd=DOCX, check=True).stdout


class SddBuilder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = os.path.join(cls.tmp.name, "sdd.docx")
        node("cli.js", "sdd", "fixtures/sdd.json", out)
        with zipfile.ZipFile(out) as z:
            cls.xml = z.read("word/document.xml").decode("utf8")
        node("check.js", "sdd", out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_fitcols(self):
        for r in json.loads(node("-e", FITCOLS_JS, DOCX)):
            self.assertEqual(r["cols"], r["n"])
            self.assertEqual(r["sum"], r["orig"])
            self.assertTrue(all(c == r["n"] for c in r["cells"]), r)

    def _scripts(self):
        i1 = self.xml.index("MRD - Return Validation")
        i2 = self.xml.index("MRD - Return Status Sync")
        end = self.xml.index("5.1 New Custom Records", i2)
        return self.xml[i1:i2], self.xml[i2:end]

    def test_detailed_script_has_each_label_once(self):
        a, _ = self._scripts()
        for lab in LABELS:
            self.assertEqual(a.count(lab), 1, lab)
        self.assertEqual(a.count("Script Parameters:"), 1)
        self.assertIn("salesorder.custbody_mrd_xyz_flag", a)
        self.assertNotIn("TBD</w:t>", a.split("Errors, Volume, and Governance:")[1])

    def test_minimal_script_only_operations(self):
        _, b = self._scripts()
        self.assertEqual(b.count("Errors, Volume, and Governance:"), 1)
        for lab in LABELS[:2]:
            self.assertNotIn(lab, b)
        ops = b.split("Errors, Volume, and Governance:")[1]
        for item in ["Expected volume", "Governance estimate", "Error handling", "Logging", "Idempotency key", "Turn off (kill switch)"]:
            self.assertIn(item, ops)
        self.assertEqual(len(re.findall(r">TBD<", ops)), 6)

    def test_outline_field_order(self):
        a, _ = self._scripts()
        i, s1, o = a.index("Input:"), a.index("Load the purchase order"), a.index("Output:")
        s4 = a.index("Set the open returns")
        self.assertTrue(i < s1 < s4 < o)
        self.assertIn("IF the return quantity", a)
        # steps are bullets, never typed numbers
        self.assertNotRegex(a, r">\s*\d+[.)] (Load|Map|Set|Block|IF)")
        # nested branch sits one level deeper than its parent step
        self.assertRegex(a, r'<w:ilvl w:val="1"/>.{0,400}?IF the return quantity.{0,900}?<w:ilvl w:val="2"/>.{0,400}?Block the save')
        self.assertIn("the field mappings below", a)
        # bold label run precedes each label
        self.assertRegex(a, r"<w:b/>.{0,200}?Input:")
        self.assertRegex(a, r"<w:b/>.{0,200}?Output:")

    def test_payload_table_only_when_given(self):
        a, b = self._scripts()
        self.assertEqual(a.count("Payload (post):"), 1)
        self.assertNotIn("Payload (", b)
        self.assertEqual(a.count("Payload ("), 1)
        self.assertIn(">Request<", a)
        self.assertIn(">Response<", a)
        self.assertIn("&quot;returnAuthId&quot;", a.replace('"', "&quot;"))

    def test_mappings_sit_under_their_function(self):
        a, _ = self._scripts()
        # tagged script-level rows (beforeSubmit) and per-function rows (afterSubmit) render under that function
        bs, asub, post = a.index("beforeSubmit(context)"), a.index("afterSubmit(context)"), a.index("post(requestBody)")
        self.assertTrue(bs < a.index("Field mappings (beforeSubmit):") < asub)
        self.assertTrue(asub < a.index("Field mappings (afterSubmit):") < post)
        self.assertNotIn("Field mappings (post):", a)
        seg = a[a.index("Field mappings (beforeSubmit):"):asub]
        head = seg[seg.index("<w:tr"):seg.index("</w:tr>")]
        for h in ["Action", "Source", "Target", "Rule"]:
            self.assertIn(">" + h + "<", head)
        self.assertNotIn(">Function<", head)
        self.assertIn("salesorder.custbody_mrd_xyz_flag", seg)
        self.assertIn("task.assigned", a[a.index("Field mappings (afterSubmit):"):post])

    def test_untagged_legacy_rows_keep_script_table(self):
        a, _ = self._scripts()
        seg = a[a.index("Field Mappings:"):a.index("Script Outline:")]
        rows = re.findall(r"<w:tr[ >].*?</w:tr>", seg, re.S)
        self.assertEqual(len(rows), 2)
        self.assertIn(">After save<", rows[1])
        self.assertNotIn("beforeSubmit", seg)

    def test_44_table_body_is_10pt_under_11pt_header(self):
        a, _ = self._scripts()
        seg = a[a.index("Deployments:"):a.index("Script Parameters:")]
        rows = re.findall(r"<w:tr[ >].*?</w:tr>", seg, re.S)
        self.assertEqual(set(re.findall(r'<w:sz w:val="(\d+)"', rows[0])), {"22"})
        for r in rows[1:]:
            sizes = set(re.findall(r'<w:sz w:val="(\d+)"', r))
            self.assertEqual(sizes, {"20"}, r[:200])

    def test_no_searches_table(self):
        self.assertNotIn("Searches and Queries:", self.xml)
        a, _ = self._scripts()
        self.assertIn("open PO lines search (script parameter", a)

    def test_no_backticks(self):
        self.assertNotIn("`", self.xml)


if __name__ == "__main__":
    unittest.main()
