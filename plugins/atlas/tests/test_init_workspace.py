import os, subprocess, sys, tempfile, unittest

import support

SCRIPT = os.path.join(support.SCRIPTS, "init_workspace.py")


class InitWorkspace(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.template = os.path.join(self.tmp.name, "plugin", "workspace-template")
        os.makedirs(os.path.join(self.template, "standards"))
        os.makedirs(os.path.join(self.template, "clients", "_template", "projects"))
        for rel in ("CLAUDE.md", "standards/voice.md", "clients/_template/client.md"):
            with open(os.path.join(self.template, rel), "w") as f:
                f.write("template " + rel)
        self.ws = os.path.join(self.tmp.name, "ws")
        self.env = dict(os.environ, CLAUDE_PLUGIN_ROOT=os.path.join(self.tmp.name, "plugin"))

    def run_init(self):
        return subprocess.run([sys.executable, SCRIPT, "--workspace", self.ws], capture_output=True, text=True, env=self.env)

    def test_copies_then_never_overwrites(self):
        p = self.run_init()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("Copied (3)", p.stdout)
        self.assertTrue(os.path.isdir(os.path.join(self.ws, "clients", "_template", "projects")))
        edited = os.path.join(self.ws, "standards", "voice.md")
        with open(edited, "w") as f:
            f.write("my edits")
        os.remove(os.path.join(self.ws, "CLAUDE.md"))
        p = self.run_init()
        self.assertIn("Copied (1)", p.stdout)
        self.assertIn("Skipped, already present (2)", p.stdout)
        with open(edited) as f:
            self.assertEqual(f.read(), "my edits")
        with open(os.path.join(self.ws, "CLAUDE.md")) as f:
            self.assertEqual(f.read(), "template CLAUDE.md")

    def test_real_template_seeds(self):
        env = dict(os.environ)
        env.pop("CLAUDE_PLUGIN_ROOT", None)
        p = subprocess.run([sys.executable, SCRIPT, "--workspace", self.ws], capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(os.path.isdir(os.path.join(self.ws, "standards")))


if __name__ == "__main__":
    unittest.main()
