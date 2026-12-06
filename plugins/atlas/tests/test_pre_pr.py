"""Tests for scripts/pre_pr.py (the deterministic half of the pre-PR gate). Uses a throwaway git repo."""
import json, os, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "pre_pr.py")
SKELETON = os.path.join(ROOT, "templates", "code", "mrd_ue_xyz_order_default.js")
HAVE = shutil.which("perl") is not None and shutil.which("git") is not None


def git(repo, *args):
    cfg = ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
    return subprocess.run(["git", "-C", repo, *cfg, *args], capture_output=True, text=True, check=True).stdout


def write(repo, rel, text):
    path = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def readme_text(files=("SuiteScripts/Meridian/X/mrd_ue_xyz_order_default.js",)):
    with open(os.path.join(ROOT, "templates", "docs", "solution-readme.md"), encoding="utf-8") as f:
        t = f.read()
    for old, new in (("[Solution name]", "X"), ("[client]", "Test"), ("[Confirmed by NAME on YYYY-MM-DD | Inferred from code, unverified]", "Inferred from code, unverified"),
                     ("[primary owner]", "Dev"), ("[backup owner]", "Not assigned"), ("[YYYY-MM-DD by NAME]", "2026-12-01 by Dev"),
                     ("[MRD-#### list, or None found]", "MRD-9999"), ("  - SuiteScripts/Meridian/[Solution folder]/[file].js", "\n".join("  - " + f for f in files)),
                     ("  - [customscript_mrd_example]", "  - customscript_mrd_x")):
        t = t.replace(old, new)
    return t


README_REL = "src/FileCabinet/SuiteScripts/Meridian/X/README.md"


def skeleton_text():
    with open(SKELETON, encoding="utf-8") as f:
        return f.read()


@unittest.skipUnless(HAVE, "perl and git required")
class PrePr(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.repo = tempfile.mkdtemp()
        git(self.repo, "init", "-b", "main")
        write(self.repo, "README.md", "client repo\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-m", "init")

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)
        shutil.rmtree(self.repo, ignore_errors=True)

    def run_cmd(self, cmd, *extra):
        env = dict(os.environ, ATLAS_HOME=self.home)
        return subprocess.run([sys.executable, SCRIPT, cmd, self.repo, *extra], capture_output=True, text=True, env=env)

    def branch(self, name="feature/MRD-9999"):
        git(self.repo, "checkout", "-b", name)

    def test_refuses_protected_branch(self):
        p = self.run_cmd("scan")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("protected branch", p.stderr + p.stdout)

    def test_new_bad_file_is_reported_and_blocks(self):
        self.branch()
        bad = skeleton_text() + "\nconst s = search.create({ type: 'item' });\nconst f = () => { try { g(); } catch (e) { } };\n"
        write(self.repo, "src/FileCabinet/SuiteScripts/Meridian/X/mrd_ue_xyz_order_default.js", bad)
        p = self.run_cmd("scan")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        rules = {f["rule"] for f in json.loads(p.stdout)["findings"]}
        self.assertTrue({"S01", "L09"} <= rules, rules)

    def test_legacy_problems_in_a_touched_file_are_not_new(self):
        legacy = skeleton_text() + "\nvar legacy = 1;\n"
        write(self.repo, "src/FileCabinet/SuiteScripts/Meridian/X/mrd_ue_xyz_order_default.js", legacy)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-m", "legacy")
        self.branch()
        write(self.repo, "src/FileCabinet/SuiteScripts/Meridian/X/mrd_ue_xyz_order_default.js", legacy + "// touched\n")
        p = self.run_cmd("scan")
        rules = {f["rule"] for f in json.loads(p.stdout)["findings"]}
        self.assertNotIn("H10", rules)  # var in legacy code existed at the base commit

    def test_record_and_verify_cycle(self):
        self.branch()
        write(self.repo, "src/FileCabinet/SuiteScripts/Meridian/X/mrd_ue_xyz_order_default.js", skeleton_text())
        write(self.repo, README_REL, readme_text())
        self.assertEqual(self.run_cmd("verify").returncode, 1)          # never run
        self.assertEqual(self.run_cmd("record").returncode, 0)
        self.assertEqual(self.run_cmd("verify").returncode, 0)          # passed on these exact changes
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-m", "MRD-9999: add script")
        self.assertEqual(self.run_cmd("verify").returncode, 0)          # committing does not invalidate it
        write(self.repo, "src/FileCabinet/SuiteScripts/Meridian/X/mrd_ue_xyz_order_default.js", skeleton_text() + "\n// edit\n")
        p = self.run_cmd("verify")
        self.assertEqual(p.returncode, 1)
        self.assertIn("changed after the gate", p.stdout)

    def test_missing_readme_blocks_the_gate(self):
        self.branch()
        write(self.repo, "src/FileCabinet/SuiteScripts/Meridian/X/mrd_ue_xyz_order_default.js", skeleton_text())
        p = self.run_cmd("scan")
        self.assertIn("README-MISSING", {f["rule"] for f in json.loads(p.stdout)["findings"]})
        self.assertEqual(self.run_cmd("record").returncode, 1)

    def test_changed_code_without_readme_change_is_stale_and_can_be_waived(self):
        write(self.repo, "src/FileCabinet/SuiteScripts/Meridian/X/mrd_ue_xyz_order_default.js", skeleton_text())
        write(self.repo, README_REL, readme_text())
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-m", "base with readme")
        self.branch()
        write(self.repo, "src/FileCabinet/SuiteScripts/Meridian/X/mrd_ue_xyz_order_default.js", skeleton_text() + "\n// tweak\n")
        p = self.run_cmd("scan")
        self.assertIn("README-STALE", {f["rule"] for f in json.loads(p.stdout)["findings"] if f["sev"] == "E"})
        self.assertEqual(self.run_cmd("record").returncode, 1)
        self.assertEqual(self.run_cmd("record", "--readme-ok", "X").returncode, 0)
        v = self.run_cmd("verify")
        self.assertEqual(v.returncode, 0, v.stdout)

    def test_bad_readme_content_is_an_error(self):
        self.branch()
        write(self.repo, "src/FileCabinet/SuiteScripts/Meridian/X/mrd_ue_xyz_order_default.js", skeleton_text())
        write(self.repo, README_REL, readme_text().replace("Inferred from code, unverified", "Maybe"))
        msgs = [f["msg"] for f in json.loads(self.run_cmd("scan").stdout)["findings"] if f["rule"] == "README-CHECK"]
        self.assertTrue(any("Status must start" in m for m in msgs), msgs)

    def test_open_reviewer_findings_fail_the_gate(self):
        self.branch()
        write(self.repo, "src/FileCabinet/SuiteScripts/Meridian/X/mrd_ue_xyz_order_default.js", skeleton_text())
        write(self.repo, README_REL, readme_text())
        self.assertEqual(self.run_cmd("record", "--reviewer-open", "2").returncode, 1)
        self.assertEqual(self.run_cmd("verify").returncode, 1)

    def test_as_is_import_lists_findings_without_blocking(self):
        self.branch()
        write(self.repo, "src/FileCabinet/SuiteScripts/Meridian/X/mrd_ue_xyz_order_default.js", skeleton_text() + "\nconst MTO_CATEGORY_ID = 1;\n")
        scan = self.run_cmd("scan", "--as-is")
        data = json.loads(scan.stdout)
        self.assertEqual(scan.returncode, 0)
        self.assertTrue(data["as_is"])
        self.assertEqual(data["counts"]["E"], 0)
        self.assertTrue(any(f["rule"] == "C09" for f in data["findings"]))  # still listed for information
        self.assertEqual(self.run_cmd("record", "--as-is").returncode, 0)
        v = self.run_cmd("verify")
        self.assertEqual(v.returncode, 0, v.stdout)
        self.assertIn("as_is=true", v.stdout)

    def test_as_is_is_not_the_default(self):
        self.branch()
        write(self.repo, "src/FileCabinet/SuiteScripts/Meridian/X/mrd_ue_xyz_order_default.js", skeleton_text() + "\nconst MTO_CATEGORY_ID = 1;\n")
        self.assertEqual(self.run_cmd("scan").returncode, 1)

    def test_errors_fail_record(self):
        self.branch()
        write(self.repo, "src/FileCabinet/SuiteScripts/Meridian/X/mrd_ue_xyz_order_default.js", skeleton_text() + "\nconst MTO_CATEGORY_ID = 1;\n")
        self.assertEqual(self.run_cmd("record").returncode, 1)


if __name__ == "__main__":
    unittest.main()
