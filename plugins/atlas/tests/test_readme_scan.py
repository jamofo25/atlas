import json, os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "meridian_readme_scan.py")
TEMPLATE = os.path.join(ROOT, "templates", "docs", "solution-readme.md")

JS = """/**
 * @NApiVersion 2.1
 * @NScriptType UserEventScript
 */

/**
 * MRD | Demo UE
 *
 * Purpose
 * -------
 * Copies a value.
 */
define(['N/record', 'SuiteScripts/Meridian/CommonFunctions/mrd_common_functions'], (record, common) => {
    const F = 'custbody_mrd_demo_flag';
    const R = 'custrecord_mrd_demo_log_note';
    const P = 'custscript_mrd_demo_mode';
    return {};
});
"""
SCRIPT_XML = """<usereventscript scriptid="customscript_mrd_ue_demo">
  <description>Demo script.</description>
  <name>MRD | Demo UE</name>
  <scriptfile>[/SuiteScripts/Meridian/Demo/mrd_ue_demo.js]</scriptfile>
  <scriptdeployments>
    <scriptdeployment scriptid="customdeploy_mrd_ue_demo">
      <isdeployed>T</isdeployed><loglevel>AUDIT</loglevel><recordtype>SALESORDER</recordtype><status>RELEASED</status>
    </scriptdeployment>
  </scriptdeployments>
</usereventscript>"""
FIELD_XML = "<transactionbodycustomfield scriptid=\"custbody_mrd_demo_flag\"><label>Demo Flag</label><description>Flag.</description></transactionbodycustomfield>"
RECORD_XML = ("<customrecordtype scriptid=\"customrecord_mrd_demo_log\"><recordname>Demo Log</recordname><description>Log.</description>"
              "<customrecordcustomfields><customrecordcustomfield scriptid=\"custrecord_mrd_demo_log_note\"><label>Note</label></customrecordcustomfield></customrecordcustomfields></customrecordtype>")


def run(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)


def make_repo(tmp):
    src = os.path.join(tmp, "client", "src")
    sol = os.path.join(src, "FileCabinet", "SuiteScripts", "Meridian", "Demo")
    os.makedirs(sol)
    os.makedirs(os.path.join(src, "Objects"))
    os.makedirs(os.path.join(src, "FileCabinet", "SuiteScripts", "Meridian", "CommonFunctions"))
    open(os.path.join(src, "manifest.xml"), "w").write("<manifest projecttype=\"ACCOUNTCUSTOMIZATION\"><projectname>Demo</projectname></manifest>")
    open(os.path.join(src, "deploy.xml"), "w").write("<deploy><files><path>~/FileCabinet/*</path></files></deploy>")
    open(os.path.join(sol, "mrd_ue_demo.js"), "w").write(JS)
    open(os.path.join(src, "FileCabinet", "SuiteScripts", "Meridian", "CommonFunctions", "mrd_common_functions.js"), "w").write("define([], () => ({}));")
    for name, body in (("customscript_mrd_ue_demo.xml", SCRIPT_XML), ("custbody_mrd_demo_flag.xml", FIELD_XML), ("customrecord_mrd_demo_log.xml", RECORD_XML)):
        open(os.path.join(src, "Objects", name), "w").write(body)
    subprocess.run(["git", "init", "-q", tmp], check=True)
    subprocess.run(["git", "-C", tmp, "add", "-A"], check=True)
    subprocess.run(["git", "-C", tmp, "-c", "user.name=Dev One", "-c", "user.email=d@x.test", "commit", "-q", "-m", "MRD-0123: add demo"], check=True)
    return tmp, sol


def fill_template(text):
    out = text
    for old, new in (("[Solution name]", "Demo"), ("[client]", "Demo Client"),
                     ("[Confirmed by NAME on YYYY-MM-DD | Inferred from code, unverified]", "Inferred from code, unverified"),
                     ("[primary owner]", "Dev One"), ("[backup owner]", "Dev Two"),
                     ("[YYYY-MM-DD by NAME]", "2026-12-01 by Dev One"), ("[MRD-#### list, or None found]", "MRD-0123")):
        out = out.replace(old, new)
    out = out.replace("SuiteScripts/Meridian/[Solution folder]/[file].js", "SuiteScripts/Meridian/Demo/mrd_ue_demo.js").replace("[customscript_mrd_example]", "customscript_mrd_ue_demo\n  - custbody_mrd_demo_flag\n  - customrecord_mrd_demo_log")
    return out


class ReadmeScan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.repo, self.sol = make_repo(self.tmp)

    def test_list_reports_missing_readme(self):
        d = json.loads(run("list", self.repo).stdout)
        names = {s["name"]: s for s in d["solutions"]}
        self.assertEqual(names["Demo"]["readme"], "missing")
        self.assertEqual(names["Demo"]["scripts"], 1)

    def test_scan_collects_objects_and_nested_fields(self):
        d = json.loads(run("scan", self.repo, "Demo").stdout)
        self.assertEqual(d["script_objects"][0]["id"], "customscript_mrd_ue_demo")
        self.assertEqual(d["script_objects"][0]["deployments"][0]["record"], "SALESORDER")
        ids = {o["id"] for o in d["data_objects"]}
        self.assertEqual(ids, {"custbody_mrd_demo_flag", "customrecord_mrd_demo_log"})
        self.assertEqual(d["referenced_ids_not_in_project"], [])
        self.assertEqual(d["scripts"][0]["params"], ["custscript_mrd_demo_mode"])
        self.assertTrue(d["scripts"][0]["has_purpose"])
        self.assertEqual(d["other_solution_dependencies"], ["CommonFunctions"])
        self.assertEqual(d["git"]["first_author"], "Dev One")
        self.assertEqual(d["git"]["tickets"], ["MRD-0123"])
        self.assertTrue(d["deploy_xml_includes_whole_cabinet"])
        self.assertIn("customscript_mrd_ue_demo", d["deploy_list"]["objects"])

    def test_scan_unknown_solution(self):
        self.assertIn("error", json.loads(run("scan", self.repo, "Nope").stdout))

    def test_check_blank_template_fails(self):
        r = run("check", TEMPLATE)
        self.assertEqual(r.returncode, 1)
        self.assertTrue(any("unfilled field" in e for e in json.loads(r.stdout)["errors"]))

    def test_check_filled_readme_passes_and_catches_bad_refs(self):
        path = os.path.join(self.sol, "README.md")
        text = fill_template(open(TEMPLATE).read())
        open(path, "w").write(text)
        r = run("check", path, "--repo", self.repo)
        self.assertEqual(r.returncode, 0, r.stdout)
        open(path, "w").write(text.replace("customscript_mrd_ue_demo", "customscript_missing"))
        r = run("check", path, "--repo", self.repo)
        self.assertEqual(r.returncode, 1)
        self.assertIn("object not found", r.stdout)

    def test_check_flags_incomplete_deploy_list(self):
        path = os.path.join(self.sol, "README.md")
        text = fill_template(open(TEMPLATE).read()).replace("\n  - custbody_mrd_demo_flag", "")
        open(path, "w").write(text)
        out = json.loads(run("check", path, "--repo", self.repo).stdout)
        self.assertIn("deploy-objects is missing object: custbody_mrd_demo_flag", out["errors"])

    def test_check_flags_em_dash_and_status(self):
        path = os.path.join(self.sol, "README.md")
        text = fill_template(open(TEMPLATE).read()).replace("Inferred from code, unverified", "Maybe")
        open(path, "w").write(text + "\nBad — dash\n")
        out = json.loads(run("check", path).stdout)
        self.assertTrue(any("Status must start" in e for e in out["errors"]))
        self.assertTrue(any("EM DASH" in e for e in out["errors"]))

    def test_readme_status_current_then_stale(self):
        path = os.path.join(self.sol, "README.md")
        open(path, "w").write(fill_template(open(TEMPLATE).read()))
        git = lambda *a: subprocess.run(["git", "-C", self.repo, "-c", "user.name=Dev One", "-c", "user.email=d@x.test", *a], check=True, capture_output=True)
        git("add", "-A")
        subprocess.run(["git", "-C", self.repo, "-c", "user.name=Dev One", "-c", "user.email=d@x.test", "commit", "-q", "-m", "MRD-0124: readme"], check=True, env={**os.environ, "GIT_COMMITTER_DATE": "2030-01-01T00:00:00", "GIT_AUTHOR_DATE": "2030-01-01T00:00:00"})
        d = json.loads(run("list", self.repo).stdout)
        self.assertEqual({s["name"]: s["readme"] for s in d["solutions"]}["Demo"], "current")
        open(os.path.join(self.sol, "mrd_ue_demo.js"), "a").write("\n// change\n")
        git("add", "-A")
        subprocess.run(["git", "-C", self.repo, "-c", "user.name=Dev One", "-c", "user.email=d@x.test", "commit", "-q", "-m", "MRD-0125: change"], check=True, env={**os.environ, "GIT_COMMITTER_DATE": "2031-01-01T00:00:00", "GIT_AUTHOR_DATE": "2031-01-01T00:00:00"})
        d = json.loads(run("list", self.repo).stdout)
        self.assertEqual({s["name"]: s["readme"] for s in d["solutions"]}["Demo"], "stale")


if __name__ == "__main__":
    unittest.main()
