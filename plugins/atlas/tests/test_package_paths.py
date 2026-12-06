import os, re, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# claude.ai's Upload plugin rejects zips whose paths contain other characters (for example "@" or spaces).
SAFE = re.compile(r"^[A-Za-z0-9._/-]+$")
SKIP_DIRS = {".git", "__pycache__", "out"}


class PackagePaths(unittest.TestCase):
    def test_every_path_is_upload_safe(self):
        bad = []
        for dirpath, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for name in files + dirs:
                if name == ".DS_Store" or name.startswith("~$"):
                    continue
                rel = os.path.relpath(os.path.join(dirpath, name), ROOT)
                if not SAFE.match(rel):
                    bad.append(rel)
        self.assertEqual(bad, [], "Rename these; Upload plugin rejects them")

    def test_manifest_at_root(self):
        self.assertTrue(os.path.isfile(os.path.join(ROOT, ".claude-plugin", "plugin.json")))


if __name__ == "__main__":
    unittest.main()
