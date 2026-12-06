"""Tests for scripts/meridian-selfcheck.pl and selfcheck-rules.tsv.

Every shipped skeleton must stay clean, and every rule added from real PR review
comments must fire on a small bad fixture. A bad edit to the rules file fails here.
"""
import os, shutil, subprocess, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "meridian-selfcheck.pl")
CODE = os.path.join(ROOT, "templates", "code")
UE = os.path.join(CODE, "mrd_ue_xyz_order_default.js")
CS = os.path.join(CODE, "mrd_cs_xyz_item_default.js")
HAVE_PERL = shutil.which("perl") is not None


def run(path):
    p = subprocess.run(["perl", SCRIPT, path], capture_output=True, text=True)
    rows = [l.split("\t") for l in p.stdout.splitlines() if "\t" in l]
    return p.returncode, {r[1]: r[2] for r in rows}, p.stdout


def with_extra(base, extra, name=None):
    """Copy a skeleton into a temp dir with extra code appended; return the new path."""
    d = tempfile.mkdtemp()
    self_name = name or os.path.basename(base)
    dest = os.path.join(d, self_name)
    with open(base, encoding="utf-8") as f:
        text = f.read()
    with open(dest, "w", encoding="utf-8") as f:
        f.write(text + "\n" + extra + "\n")
    return dest


@unittest.skipUnless(HAVE_PERL, "perl not available")
class Skeletons(unittest.TestCase):
    def test_every_skeleton_is_clean(self):
        code, found, out = run(CODE)
        self.assertEqual(code, 0, out)
        self.assertIn("E=0 W=0", out)


@unittest.skipUnless(HAVE_PERL, "perl not available")
class NewRules(unittest.TestCase):
    def test_search_create_is_an_error(self):
        _, found, _ = run(with_extra(UE, "const s = search.create({ type: 'item' });"))
        self.assertEqual(found.get("S01"), "E")

    def test_alert_in_client_script_is_an_error(self):
        _, found, _ = run(with_extra(CS, "const warn = () => { alert('stop'); };"))
        self.assertEqual(found.get("K01"), "E")

    def test_numeric_id_constant_is_an_error(self):
        _, found, _ = run(with_extra(UE, "const MTO_CATEGORY_ID = 1;"))
        self.assertEqual(found.get("C09"), "E")

    def test_location_literal_is_flagged(self):
        _, found, _ = run(with_extra(UE, "const o = { location: 12 };"))
        self.assertIn("C04", found)

    def test_empty_catch_is_an_error(self):
        code, found, _ = run(with_extra(UE, "const x = () => { try { y(); } catch (e) { } };"))
        self.assertEqual(found.get("L09"), "E")
        self.assertEqual(code, 1)

    def test_catch_that_only_logs_debug_is_an_error(self):
        _, found, _ = run(with_extra(UE, "const x = () => { try { y(); } catch (e) { log.debug('x', e); } };"))
        self.assertEqual(found.get("L09"), "E")

    def test_catch_with_log_error_passes_l09(self):
        _, found, _ = run(with_extra(UE, "const x = () => { try { y(); } catch (e) { log.error('x', e); } };"))
        self.assertNotIn("L09", found)

    def test_catch_that_rethrows_passes_l09(self):
        _, found, _ = run(with_extra(UE, "const x = () => { try { y(); } catch (e) { throw e; } };"))
        self.assertNotIn("L09", found)

    def test_record_load_in_loop_is_flagged(self):
        _, found, _ = run(with_extra(UE, "ids.forEach((id) => { record.load({ type: 'salesorder', id }); });"))
        self.assertIn("R10", found)

    def test_unescaped_innerhtml_in_browser_js_is_flagged(self):
        path = with_extra(UE, "", name="mrd_sl_xyz_page.browser.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write("const draw = (row) => { el.innerHTML = `<td>${row.name}</td>`; };\n")
        code, found, _ = run(path)
        self.assertEqual(found.get("DOM1"), "W")
        self.assertNotIn("H01", found)  # browser JS has no @NApiVersion header

    def test_escaped_innerhtml_passes(self):
        path = with_extra(UE, "", name="mrd_sl_xyz_page.browser.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write("const draw = (row) => { el.innerHTML = `<td>${esc(row.name)}</td>`; };\n")
        _, found, _ = run(path)
        self.assertNotIn("DOM1", found)

    def test_html_file_is_scanned_for_innerhtml(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "page.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write("<script>el.innerHTML = `${x}`;</script>\n")
        _, found, _ = run(path)
        self.assertIn("DOM1", found)

    def test_ui_page_without_loader_is_flagged(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "page.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write('<div class="mrd-app"><main>Hello</main></div>\n')
        _, found, _ = run(path)
        self.assertEqual(found.get("UI1"), "W")

    def test_ui_page_with_loader_passes(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "page.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write('<div class="mrd-app"><div class="mrd-loader" id="mrd-loader"></div></div>\n')
        _, found, _ = run(path)
        self.assertNotIn("UI1", found)

    def test_ui_sample_page_includes_loader(self):
        sample = os.path.join(ROOT, "templates", "ui", "mrd_ui_sample.html")
        _, found, _ = run(sample)
        self.assertNotIn("UI1", found)


if __name__ == "__main__":
    unittest.main()
