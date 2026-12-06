import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_readme_scan as base  # noqa: E402

SCRIPT = os.path.join(base.ROOT, "scripts", "meridian_scratch_sdf.py")


def run(*args, env=None):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, env=env)


class Scratch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.repo, self.sol = base.make_repo(self.tmp)
        self.out = os.path.join(tempfile.mkdtemp(), "scratch")

    def readme(self, text=None):
        path = os.path.join(self.sol, "README.md")
        open(path, "w").write(text or base.fill_template(open(base.TEMPLATE).read()))

    def test_build_copies_only_listed_files_and_never_a_readme(self):
        self.readme()
        r = run("build", self.repo, "Demo", "--out", self.out, "--authid", "acme-sb")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        res = json.loads(r.stdout)
        self.assertEqual(res["deploy_list_source"], "README deploy-objects block")
        found = []
        for root, _, fs in os.walk(self.out):
            found += [os.path.relpath(os.path.join(root, f), self.out) for f in fs]
        self.assertFalse([f for f in found if f.lower().endswith(".md")])
        self.assertIn("src/FileCabinet/SuiteScripts/Meridian/Demo/mrd_ue_demo.js", found)
        self.assertIn("src/Objects/customscript_mrd_ue_demo.xml", found)
        self.assertIn("src/Objects/customrecord_mrd_demo_log.xml", found)
        self.assertNotIn("src/FileCabinet/SuiteScripts/Meridian/CommonFunctions/mrd_common_functions.js", found)
        self.assertIn("shared solution: CommonFunctions", res["prerequisites_must_exist_in_target_account"])
        self.assertEqual(json.load(open(os.path.join(self.out, "project.json"))), {"defaultAuthId": "acme-sb"})
        self.assertIn("<projectname>scratch-", open(os.path.join(self.out, "src", "manifest.xml")).read())

    def test_derives_list_from_code_when_readme_missing_and_warns(self):
        res = json.loads(run("build", self.repo, "Demo", "--out", self.out).stdout)
        self.assertIn("derived from the code", res["deploy_list_source"])
        self.assertTrue(res["warnings"])

    def test_incomplete_readme_list_warns(self):
        self.readme(base.fill_template(open(base.TEMPLATE).read()).replace("\n  - custbody_mrd_demo_flag", ""))
        res = json.loads(run("build", self.repo, "Demo", "--out", self.out).stdout)
        self.assertTrue(any("incomplete" in w for w in res["warnings"]), res["warnings"])

    def test_refuses_unknown_object_and_markdown_and_inside_repo(self):
        self.readme(base.fill_template(open(base.TEMPLATE).read()).replace("customscript_mrd_ue_demo", "customscript_nope"))
        self.assertEqual(run("build", self.repo, "Demo", "--out", self.out).returncode, 2)
        self.readme()
        self.assertEqual(run("build", self.repo, "Demo", "--out", os.path.join(self.repo, "scratch")).returncode, 2)
        self.readme(base.fill_template(open(base.TEMPLATE).read()).replace("mrd_ue_demo.js", "notes.md"))
        self.assertEqual(run("build", self.repo, "Demo", "--out", self.out).returncode, 2)

    def test_refuses_to_replace_a_folder_that_is_not_scratch(self):
        os.makedirs(self.out)
        open(os.path.join(self.out, "precious.txt"), "w").write("keep")
        self.assertEqual(run("build", self.repo, "Demo", "--out", self.out).returncode, 2)
        self.assertTrue(os.path.isfile(os.path.join(self.out, "precious.txt")))
        os.remove(os.path.join(self.out, "precious.txt"))
        os.rmdir(self.out)
        self.assertEqual(run("build", self.repo, "Demo", "--out", self.out).returncode, 0)
        self.assertEqual(run("build", self.repo, "Demo", "--out", self.out).returncode, 0)  # rebuild over a marked scratch folder

    def test_prod_needs_default_branch_clean_and_readme_list(self):
        self.readme()
        subprocess.run(["git", "-C", self.repo, "add", "-A"], check=True)
        subprocess.run(["git", "-C", self.repo, "-c", "user.name=D", "-c", "user.email=d@x.test", "commit", "-q", "-m", "MRD-0124: readme"], check=True)
        subprocess.run(["git", "-C", self.repo, "branch", "-M", "main"], check=True)
        ok = run("build", self.repo, "Demo", "--out", self.out, "--prod")
        self.assertEqual(ok.returncode, 0, ok.stdout)
        subprocess.run(["git", "-C", self.repo, "checkout", "-q", "-b", "feature/MRD-0200"], check=True)
        self.assertEqual(run("build", self.repo, "Demo", "--out", self.out, "--prod").returncode, 2)
        subprocess.run(["git", "-C", self.repo, "checkout", "-q", "main"], check=True)
        os.remove(os.path.join(self.sol, "README.md"))
        subprocess.run(["git", "-C", self.repo, "add", "-A"], check=True)
        subprocess.run(["git", "-C", self.repo, "-c", "user.name=D", "-c", "user.email=d@x.test", "commit", "-q", "-m", "drop"], check=True)
        r = run("build", self.repo, "Demo", "--out", self.out, "--prod")
        self.assertEqual(r.returncode, 2)
        self.assertIn("README", r.stdout)

    def test_verify_detects_drift_and_clean_state(self):
        self.readme()
        run("build", self.repo, "Demo", "--out", self.out)
        self.assertEqual(run("verify", self.out).returncode, 0)
        open(os.path.join(self.sol, "mrd_ue_demo.js"), "a").write("// edit\n")
        r = run("verify", self.out)
        self.assertEqual(r.returncode, 1)
        self.assertIn("repo file differs", r.stdout)
        run("build", self.repo, "Demo", "--out", self.out)
        open(os.path.join(self.out, "src", "FileCabinet", "SuiteScripts", "Meridian", "Demo", "README.md"), "w").write("x")
        self.assertIn("markdown file in scratch project", run("verify", self.out).stdout)


if __name__ == "__main__":
    unittest.main()
