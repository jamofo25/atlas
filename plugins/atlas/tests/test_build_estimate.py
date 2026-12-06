import json, os, shutil, subprocess, sys, tempfile, unittest, warnings

import support

ROOT = os.path.dirname(support.SCRIPTS)
sys.path.insert(0, os.path.join(support.SCRIPTS, "vendor"))
warnings.filterwarnings("ignore", message=".*Data Validation extension.*")
import openpyxl  # noqa: E402

SCRIPT = os.path.join(support.SCRIPTS, "build_estimate.py")
TEMPLATE = os.path.join(ROOT, "templates", "estimation-template.xlsx")
PLACEHOLDERS = ("Placeholder", "Bundle Install", "WMS System Rules")
TABS = ("Functional", "Technical NetSuite", "Integration")


def func_row(n, **kw):
    r = {"task": "Func task %d" % n, "design": 1, "configuration": 2, "uat": 0.5, "training": 0, "cutover": 0.5, "support": 1}
    r.update(kw)
    return r


def tech_row(n, **kw):
    r = {"task": "Tech task %d" % n, "type": "Client", "design": 2, "development": 8, "uat": 2, "training": 1, "cutover": 0.5, "support": 2}
    r.update(kw)
    return r


def sample(**kw):
    d = {"client": "ACME", "project": "Widget", "oversight": 0.15, "rate": None, "discount": None,
         "functional": [func_row(1), func_row(2, configuration=3)],
         "technical": [tech_row(1), tech_row(2, type="Map/Reduce"), tech_row(3, type="Suitelet", development=4.5)],
         "integration": []}
    d.update(kw)
    return d


def run(*args, env=None, flags=("-I",)):
    e = dict(os.environ if env is None else env)
    return subprocess.run([sys.executable, *flags, SCRIPT, *args], capture_output=True, text=True, env=e)


class BuildBase(unittest.TestCase):
    def setUp(self):
        warnings.filterwarnings("ignore", message=".*Data Validation extension.*")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.realpath(self.tmp.name)
        self.out = os.path.join(self.dir, "out", "Estimate.xlsx")

    def build(self, data, *extra):
        path = os.path.join(self.dir, "data.json")
        with open(path, "w") as f:
            json.dump(data, f)
        p = run("build", "--data", path, "--out", self.out, *extra)
        return p

    def ok(self, data, *extra):
        p = self.build(data, *extra)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def wb(self, path=None):
        return openpyxl.load_workbook(path or self.out)


class Build(BuildBase):
    def test_rows_ids_values_and_totals(self):
        self.ok(sample())
        wb = self.wb()
        f, t, i = wb["Functional"], wb["Technical NetSuite"], wb["Integration"]
        self.assertEqual([f.cell(r, 1).value for r in (2, 3, 4)], ["MRD.001", "MRD.002", "Total"])
        self.assertEqual([f.cell(r, 2).value for r in (2, 3)], ["Func task 1", "Func task 2"])
        self.assertEqual([f.cell(2, c).value for c in range(3, 9)], [1, 2, 0.5, 0, 0.5, 1])
        self.assertEqual(f["D3"].value, 3)
        self.assertEqual(f["I2"].value, "=SUM(C2:H2)")
        self.assertEqual([f.cell(4, c).value for c in range(3, 10)],
                         ["=SUM(%s2:%s3)" % (L, L) for L in "CDEFGHI"])
        self.assertEqual([t.cell(r, 1).value for r in (2, 3, 4, 5)], ["MRD.001", "MRD.002", "MRD.003", "Total"])
        self.assertEqual([t.cell(r, 3).value for r in (2, 3, 4)], ["Client", "Map/Reduce", "Suitelet"])
        self.assertEqual(t["E4"].value, 4.5)
        self.assertEqual(t["J3"].value, "=SUM(D3:I3)")
        self.assertEqual([t.cell(5, c).value for c in range(4, 11)],
                         ["=SUM(%s2:%s4)" % (L, L) for L in "DEFGHIJ"])
        # empty tab: one "None" row of zeros, then Total
        self.assertEqual((i["A2"].value, i["B2"].value), ("MRD.001", "None"))
        self.assertEqual([i.cell(2, c).value for c in range(9, 15)], [0] * 6)
        self.assertEqual(i["A3"].value, "Total")
        self.assertEqual(i["I3"].value, "=SUM(I2:I2)")
        self.assertIsNone(i.cell(4, 1).value)

    def test_detailed_summary_points_to_new_totals(self):
        self.ok(sample())
        ds = self.wb()["Detailed Summary"]
        func = {5: "C", 6: "D", 8: "E", 9: "F", 10: "G", 11: "H"}
        tech = {5: "D", 7: "E", 8: "F", 9: "G", 10: "H", 11: "I"}
        integ = {5: "I", 7: "J", 8: "K", 9: "L", 10: "M", 11: "N"}
        for r, c in func.items():
            self.assertEqual(ds["C%d" % r].value, "=Functional!%s4" % c)
        for r, c in tech.items():
            self.assertEqual(ds["D%d" % r].value, "='Technical NetSuite'!%s5" % c)
        for r, c in integ.items():
            self.assertEqual(ds["E%d" % r].value, "=Integration!%s3" % c)
        self.assertEqual((ds["C7"].value, ds["D6"].value, ds["E6"].value), ("-", "-", "-"))

    def test_no_pricing_leaves_blank_and_notes(self):
        self.ok(sample())
        wb = self.wb()
        ds = wb["Detailed Summary"]
        self.assertEqual(ds["B17"].value, 0.15)
        self.assertIsNone(ds["B20"].value)
        self.assertIsNone(ds["B23"].value)
        self.assertIn("B20", ds["B34"].value)
        self.assertTrue(wb.calculation.fullCalcOnLoad)

    def test_pricing_sets_cells_and_skips_note(self):
        self.ok(sample(rate=250, discount=0.1, oversight=0.2))
        ds = self.wb()["Detailed Summary"]
        self.assertEqual((ds["B20"].value, ds["B23"].value, ds["B17"].value), (250, 0.1, 0.2))
        self.assertIsNone(ds["B34"].value)

    def test_no_template_placeholders_remain(self):
        for data in (sample(), sample(technical=[tech_row(1)], functional=[func_row(1)] * 12)):
            self.ok(data)
            wb = self.wb()
            for name in TABS:
                for row in wb[name].iter_rows():
                    for c in row:
                        if isinstance(c.value, str):
                            for bad in PLACEHOLDERS:
                                self.assertNotIn(bad, c.value, "%s!%s" % (name, c.coordinate))

    def test_other_tabs_unchanged(self):
        self.ok(sample())
        new, old = self.wb(), openpyxl.load_workbook(TEMPLATE)
        self.assertEqual(new.sheetnames, old.sheetnames)
        for name in ("Instructions", "SOW Summary", "List Options"):
            a = [[c.value for c in r] for r in new[name].iter_rows()]
            b = [[c.value for c in r] for r in old[name].iter_rows()]
            self.assertEqual(a, b, name)

    def test_row_styles_copied_from_template(self):
        self.ok(sample(functional=[func_row(n) for n in range(1, 13)]))
        new, old = self.wb(), openpyxl.load_workbook(TEMPLATE)
        f, tf = new["Functional"], old["Functional"]
        for r in (2, 8, 13):          # data rows, including ones past the template's 9
            for c in range(1, 10):
                a, b = f.cell(r, c), tf.cell(2, c)
                self.assertEqual((a.font.b, a.border.top.style, a.number_format, a.alignment.horizontal),
                                 (b.font.b, b.border.top.style, b.number_format, b.alignment.horizontal))
        for c in range(1, 10):
            a, b = f.cell(14, c), tf.cell(11, c)
            self.assertEqual((a.font.b, a.fill.fgColor.rgb, a.border.top.style), (b.font.b, b.fill.fgColor.rgb, b.border.top.style))
        self.assertIn("A14:B14", [str(m) for m in f.merged_cells.ranges])

    def test_more_rows_than_template(self):
        s = self.ok(sample(functional=[func_row(n) for n in range(1, 13)]))
        f = self.wb()["Functional"]
        self.assertEqual(f["A13"].value, "MRD.012")
        self.assertEqual(f["A14"].value, "Total")
        self.assertEqual(f["C14"].value, "=SUM(C2:C13)")
        self.assertIsNone(f["A15"].value)
        self.assertEqual(self.wb()["Detailed Summary"]["C5"].value, "=Functional!C14")
        self.assertEqual(s["rows"]["functional"], 12)
        self.assertEqual(s["areas"]["functional"]["design"], 12)

    def test_fewer_rows_clear_leftover_template_rows(self):
        self.ok(sample(functional=[func_row(1)]))
        f = self.wb()["Functional"]
        self.assertEqual(f["A3"].value, "Total")
        for r in range(4, 13):
            for c in range(1, 10):
                self.assertIsNone(f.cell(r, c).value, f.cell(r, c).coordinate)
                self.assertIsNone(f.cell(r, c).border.top.style)

    def test_text_starting_with_equals_stays_text(self):
        self.ok(sample(functional=[func_row(1, task="=1+1")]))
        c = self.wb()["Functional"]["B2"]
        self.assertEqual(c.data_type, "s")

    def test_integration_text_columns(self):
        row = {"flow": "Orders to NS", "method": "REST API", "frequency": "Scheduled", "source_system": "Shopify",
               "source_record": "Order", "target_system": "NetSuite", "target_record": "Sales Order",
               "design": 2, "development": 10, "uat": 3, "training": 0, "cutover": 1, "support": 2}
        s = self.ok(sample(integration=[row]))
        i = self.wb()["Integration"]
        self.assertEqual([i.cell(2, c).value for c in range(1, 9)],
                         ["MRD.001", "Orders to NS", "REST API", "Scheduled", "Shopify", "Order", "NetSuite", "Sales Order"])
        self.assertEqual([i.cell(2, c).value for c in range(9, 15)], [2, 10, 3, 0, 1, 2])
        self.assertEqual(i["O2"].value, "=SUM(I2:N2)")
        self.assertEqual(s["rows"]["integration"], 1)
        self.assertEqual(s["areas"]["integration"]["development"], 10)

    def test_dropdowns_restored(self):
        self.ok(sample())
        wb = self.wb()
        for tab, formula in (("Technical NetSuite", "'List Options'!$A$2:$A$9"), ("Integration", "'List Options'!$B$2:$B$7")):
            dvs = wb[tab].data_validations.dataValidation
            self.assertEqual(len(dvs), 1, tab)
            self.assertEqual((dvs[0].type, dvs[0].formula1, dvs[0].allow_blank), ("list", formula, True), tab)
        self.assertEqual(str(wb["Technical NetSuite"].data_validations.dataValidation[0].sqref), "C2:C4")
        self.assertEqual(str(wb["Integration"].data_validations.dataValidation[0].sqref), "C2")
        self.assertEqual(len(wb["Functional"].data_validations.dataValidation), 0)

    def test_creates_output_folder_and_custom_template(self):
        tpl = os.path.join(self.dir, "copy.xlsx")
        shutil.copy(TEMPLATE, tpl)
        self.ok(sample(), "--template", tpl)
        self.assertTrue(os.path.isfile(self.out))


class SummaryMath(BuildBase):
    def test_summary_numbers(self):
        s = self.ok(sample())
        self.assertEqual(s["areas"]["functional"], {"design": 2, "configuration": 5, "uat": 1, "training": 0, "cutover": 1, "support": 2})
        self.assertEqual(s["areas"]["technical"], {"design": 6, "development": 20.5, "uat": 6, "training": 3, "cutover": 1.5, "support": 6})
        self.assertEqual(s["areas"]["integration"], {p: 0 for p in ("design", "development", "uat", "training", "cutover", "support")})
        self.assertEqual(s["phases"], {"design": 8, "configuration": 5, "development": 20.5, "uat": 7, "training": 3,
                                       "cutover": 2.5, "support": 8})
        self.assertEqual(s["oversight_pct"], 0.15)
        # functional 11 * .15 = 1.65 ; technical 43 * .15 = 6.45
        self.assertEqual(s["oversight_by_area"], {"functional": 1.65, "technical": 6.45, "integration": 0})
        self.assertEqual(s["oversight_hours"], 8.1)
        # ROUND per area, then sum: round(12.65) + round(49.45) = 13 + 49
        self.assertEqual(s["hourly_by_area"], {"functional": 13, "technical": 49, "integration": 0})
        self.assertEqual(s["hourly_total"], 62)
        self.assertEqual(s["rows"], {"functional": 2, "technical": 3, "integration": 0})

    def test_round_per_area_differs_from_round_of_sum(self):
        # 2.5 hours each in functional and technical, 0% oversight: ROUND(2.5)=3 each (half up) -> 6, not round(5)=5 on a sum of 5.0
        d = sample(oversight=0, functional=[func_row(1, design=2.5, configuration=0, uat=0, cutover=0, support=0)],
                   technical=[tech_row(1, design=2.5, development=0, uat=0, training=0, cutover=0, support=0)])
        s = self.ok(d)
        self.assertEqual(s["hourly_by_area"]["functional"], 3)
        self.assertEqual(s["hourly_by_area"]["technical"], 3)
        self.assertEqual(s["hourly_total"], 6)

    def test_matches_sheet_formula_math(self):
        # The sheet formulas (C12 = SUM(C5:C11)*B17, C13 = ROUND(SUM(C5:C12),0), F13 = SUM(C13:E13)) recomputed here
        d = sample(oversight=0.1)
        s = self.ok(d)
        func = sum(s["areas"]["functional"].values())
        tech = sum(s["areas"]["technical"].values())
        self.assertEqual(s["hourly_total"], int(func * 1.1 + 0.5) + int(tech * 1.1 + 0.5))

    def test_read_matches_build(self):
        built = self.ok(sample(integration=[{"flow": "F", "method": "SFTP", "design": 1, "development": 2}]))
        p = run("read", "--file", self.out)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), built)

    def test_read_matches_build_with_empty_tabs(self):
        built = self.ok(sample(functional=[], technical=[]))
        p = run("read", "--file", self.out)
        self.assertEqual(json.loads(p.stdout), built)
        self.assertEqual(built["rows"], {"functional": 0, "technical": 0, "integration": 0})
        self.assertEqual(built["hourly_total"], 0)

    def test_read_template_itself(self):
        p = run("read", "--file", TEMPLATE)
        self.assertEqual(p.returncode, 0, p.stderr)
        s = json.loads(p.stdout)
        # column sums of the template placeholder rows, checked by hand
        self.assertEqual(s["areas"]["functional"]["design"], 12)
        self.assertEqual(s["areas"]["functional"]["configuration"], 27)
        self.assertEqual(s["oversight_pct"], 0.15)

    def test_read_ignores_cached_values(self):
        self.ok(sample())
        wb = self.wb()
        wb["Functional"]["C2"] = 5          # change an input; cached formula values elsewhere are stale or absent
        wb.save(self.out)
        s = json.loads(run("read", "--file", self.out).stdout)
        self.assertEqual(s["areas"]["functional"]["design"], 6)


class Errors(BuildBase):
    def assert_invalid(self, data):
        p = self.build(data)
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertEqual(p.stdout, "")
        self.assertFalse(os.path.exists(self.out))

    def test_missing_task_name(self):
        self.assert_invalid(sample(functional=[func_row(1, task="  ")]))
        self.assert_invalid(sample(technical=[{"type": "Client", "design": 1}]))
        self.assert_invalid(sample(integration=[{"method": "REST API"}]))

    def test_negative_or_bad_hours(self):
        self.assert_invalid(sample(functional=[func_row(1, design=-1)]))
        self.assert_invalid(sample(technical=[tech_row(1, development="ten")]))
        self.assert_invalid(sample(technical=[tech_row(1, uat=True)]))

    def test_hours_on_the_wrong_tab(self):
        self.assert_invalid(sample(functional=[func_row(1, development=4)]))
        self.assert_invalid(sample(technical=[tech_row(1, configuration=4)]))

    def test_oversight_range(self):
        self.assert_invalid(sample(oversight=0.6))
        self.assert_invalid(sample(oversight=-0.1))
        self.assert_invalid(sample(oversight="15%"))

    def test_rate_and_discount_range(self):
        self.assert_invalid(sample(rate=-5))
        self.assert_invalid(sample(rate=200, discount=1.5))

    def test_not_json_and_wrong_shape(self):
        path = os.path.join(self.dir, "bad.json")
        with open(path, "w") as f:
            f.write("{not json")
        self.assertEqual(run("build", "--data", path, "--out", self.out).returncode, 2)
        self.assert_invalid(["a list"])
        self.assert_invalid(sample(functional="nope"))

    def test_missing_template_is_exit_3(self):
        p = self.build(sample(), "--template", os.path.join(self.dir, "nope.xlsx"))
        self.assertEqual(p.returncode, 3)
        self.assertFalse(os.path.exists(self.out))

    def test_missing_data_file_is_exit_3(self):
        self.assertEqual(run("build", "--data", os.path.join(self.dir, "nope.json"), "--out", self.out).returncode, 3)

    def test_read_missing_or_unreadable_file_is_exit_3(self):
        self.assertEqual(run("read", "--file", os.path.join(self.dir, "nope.xlsx")).returncode, 3)
        junk = os.path.join(self.dir, "junk.xlsx")
        with open(junk, "w") as f:
            f.write("not a workbook")
        self.assertEqual(run("read", "--file", junk).returncode, 3)

    def test_read_bad_oversight_is_exit_2(self):
        self.ok(sample())
        wb = self.wb()
        wb["Detailed Summary"]["B17"] = None
        wb.save(self.out)
        self.assertEqual(run("read", "--file", self.out).returncode, 2)


class Vendored(BuildBase):
    def test_works_without_user_site_packages(self):
        env = dict(os.environ, PYTHONNOUSERSITE="1")
        env.pop("PYTHONPATH", None)
        path = os.path.join(self.dir, "data.json")
        with open(path, "w") as f:
            json.dump(sample(), f)
        # -S skips site entirely, so no site-packages openpyxl can be found; only scripts/vendor can satisfy the import
        p = run("build", "--data", path, "--out", self.out, env=env, flags=("-I", "-S"))
        self.assertEqual(p.returncode, 0, p.stderr)
        p = run("read", "--file", self.out, env=env, flags=("-I", "-S"))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["hourly_total"], 62)

    def test_vendored_copy_is_the_one_imported(self):
        code = ("import sys, os; sys.path.insert(0, %r); import build_estimate, openpyxl; "
                "print(os.path.realpath(openpyxl.__file__))" % support.SCRIPTS)
        p = subprocess.run([sys.executable, "-I", "-S", "-c", code], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(p.stdout.strip().startswith(os.path.realpath(os.path.join(support.SCRIPTS, "vendor"))), p.stdout)

    def test_licenses_shipped(self):
        d = os.path.join(support.SCRIPTS, "vendor", "LICENSES")
        for f in ("openpyxl-LICENCE.rst", "et_xmlfile-LICENCE.rst"):
            self.assertTrue(os.path.isfile(os.path.join(d, f)), f)

    def test_doctor_row(self):
        world = support.make_world()
        self.addCleanup(world[0].cleanup)
        env = dict(world[3])
        doctor = os.path.join(support.SCRIPTS, "doctor.py")
        rows = json.loads(subprocess.run([sys.executable, doctor, "--json"], capture_output=True, text=True, env=env).stdout)
        self.assertEqual(next(r["result"] for r in rows if r["check"] == "openpyxl (vendored)"), "PASS")
        # a plugin copy with no scripts/vendor must FAIL
        fake = os.path.join(self.dir, "plugin")
        os.makedirs(os.path.join(fake, "scripts"))
        shutil.copy(doctor, os.path.join(fake, "scripts", "doctor.py"))
        shutil.copy(os.path.join(support.SCRIPTS, "atlas_config.py"), os.path.join(fake, "scripts", "atlas_config.py"))
        env["CLAUDE_PLUGIN_ROOT"] = fake
        rows = json.loads(subprocess.run([sys.executable, os.path.join(fake, "scripts", "doctor.py"), "--json"],
                                         capture_output=True, text=True, env=env).stdout)
        row = next(r for r in rows if r["check"] == "openpyxl (vendored)")
        self.assertEqual(row["result"], "FAIL")
        self.assertIn("scripts/vendor", row["fix"])


if __name__ == "__main__":
    unittest.main()
