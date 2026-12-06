import os, shutil, subprocess, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "zypheryon-repo.sh")
HAVE = shutil.which("bash") is not None and shutil.which("git") is not None


def git(repo, *a):
    return subprocess.run(["git", "-C", repo, "-c", "user.name=T", "-c", "user.email=t@x.test", *a], capture_output=True, text=True, check=True).stdout


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write(text)


@unittest.skipUnless(HAVE, "bash and git required")
class RepoReadme(unittest.TestCase):
    def setUp(self):
        base = tempfile.mkdtemp()
        origin, self.repo, self.pkg = (os.path.join(base, n) for n in ("origin.git", "repo", "pkg"))
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", origin], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", self.repo], check=True)
        write(os.path.join(self.repo, "proj", "suitecloud.config.js"), "module.exports = {};\n")
        write(os.path.join(self.repo, "proj", "src", "manifest.xml"), "<manifest/>")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "init")
        git(self.repo, "remote", "add", "origin", origin)
        git(self.repo, "push", "-q", "-u", "origin", "main")
        git(self.repo, "remote", "set-head", "origin", "main")
        sdf = os.path.join(self.pkg, "sdf-project", "src")
        write(os.path.join(sdf, "FileCabinet", "SuiteScripts", "Zypheryon", "Demo", "a.js"), "x")
        write(os.path.join(sdf, "Objects", "o.xml"), "<o/>")
        write(os.path.join(self.pkg, "solution-readme", "Demo", "README.md"), "# Demo\n")

    def run_sh(self, *args):
        return subprocess.run(["bash", SCRIPT, *args], capture_output=True, text=True)

    def test_plan_lists_readme_and_stage_copies_it_once(self):
        r = self.run_sh("plan", self.repo, "proj", self.pkg)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("README: committed to GitHub, never deployed", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.repo, "proj", "src", "FileCabinet")))
        r = self.run_sh("stage", self.repo, "feature/ZY-0001", "proj", self.pkg)
        self.assertEqual(r.returncode, 0, r.stderr)
        dest = os.path.join(self.repo, "proj", "src", "FileCabinet", "SuiteScripts", "Zypheryon", "Demo", "README.md")
        self.assertEqual(open(dest).read(), "# Demo\n")
        self.assertIn("readmes=1", r.stdout)

    def test_existing_readme_is_never_overwritten(self):
        dest = os.path.join(self.repo, "proj", "src", "FileCabinet", "SuiteScripts", "Zypheryon", "Demo", "README.md")
        write(dest, "# Confirmed by the developer\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "readme")
        git(self.repo, "push", "-q", "origin", "main")
        r = self.run_sh("stage", self.repo, "feature/ZY-0002", "proj", self.pkg)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("not overwritten", r.stdout)
        self.assertEqual(open(dest).read(), "# Confirmed by the developer\n")

    def test_readme_is_not_part_of_the_sdf_project_copy(self):
        self.assertFalse(os.path.exists(os.path.join(self.pkg, "sdf-project", "src", "FileCabinet", "SuiteScripts", "Zypheryon", "Demo", "README.md")))


if __name__ == "__main__":
    unittest.main()
