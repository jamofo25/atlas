import json, os, subprocess, sys, unittest, zipfile

import support

SCRIPT = os.path.join(support.SCRIPTS, "deliver.py")


def run(env, *args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, env=env)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


class Base(unittest.TestCase):
    def setUp(self):
        self.world = support.make_world()
        self.addCleanup(self.world[0].cleanup)
        self.home, self.ws, self.env = self.world[1], self.world[2], self.world[3]
        self.root = support.add_clients_root(self.world)
        self.work = os.path.join(os.path.dirname(self.ws), "work")
        os.makedirs(self.work)


class Find(Base):
    def find(self, client, *extra):
        p = run(self.env, "find", "--client", client, "--json", *extra)
        return p.returncode, (json.loads(p.stdout) if p.stdout.strip() else None)

    def test_exact_and_case_insensitive(self):
        rc, out = self.find("Globex")
        self.assertEqual((rc, out["client_folder"]), (0, "Globex"))
        rc, out = self.find("acme industries")
        self.assertEqual((rc, out["client_folder"]), (0, "Acme Industries"))

    def test_roster_alias_and_slug(self):
        self.assertEqual(self.find("Acme Corp")[1]["client_folder"], "Acme Industries")
        self.assertEqual(self.find("acme")[1]["client_folder"], "Acme Industries")
        self.assertEqual(self.find("GBX")[1]["client_folder"], "Globex")

    def test_word_overlap(self):
        self.assertEqual(self.find("Initech Holdings")[1]["client_folder"], "Initech")

    def test_candidates_with_query_words(self):
        rc, out = self.find("Acme Industries", "--query", "design phase")
        self.assertEqual(out["candidates"], [os.path.join("Acme Industries", "Phase One", "03 - Design")])
        rc, out = self.find("Acme Industries")
        self.assertEqual(out["candidates"], [os.path.join("Acme Industries", "Phase One"),
                                             os.path.join("Acme Industries", "Phase One", "03 - Design")])
        rc, out = self.find("Acme Industries", "--query", "nothing")
        self.assertEqual(out["candidates"], [])

    def test_depth_limit_and_cap(self):
        deep = os.path.join(self.root, "Initech", "a", "b", "c", "d", "e")
        os.makedirs(deep)
        rc, out = self.find("Initech")
        self.assertEqual(len(out["candidates"]), 4)
        self.assertFalse(any(c.endswith(os.path.join("d", "e")) for c in out["candidates"]))
        for i in range(30):
            os.makedirs(os.path.join(self.root, "Globex", "many", "n%02d" % i))
        self.assertEqual(len(self.find("Globex")[1]["candidates"]), 25)

    def test_plain_output(self):
        p = run(self.env, "find", "--client", "Globex", "--query", "portal")
        self.assertEqual(p.returncode, 0)
        self.assertIn("Client folder: Globex", p.stdout)
        self.assertIn(os.path.join("Globex", "Projects", "Portal"), p.stdout)

    def test_missing_client_exit_3_with_closest(self):
        rc, out = self.find("Zzzz Nonexistent")
        self.assertEqual(rc, 3)
        self.assertIsNone(out["client_folder"])
        self.assertTrue(1 <= len(out["closest"]) <= 5)
        p = run(self.env, "find", "--client", "Zzzz Nonexistent")
        self.assertEqual(p.returncode, 3)
        self.assertIn("Closest folder names", p.stdout)

    def test_no_clients_root_exit_5(self):
        write(os.path.join(self.home, "config.json"), json.dumps({"workspace": self.ws, "profile": "team/jane-doe.md"}))
        p = run(self.env, "find", "--client", "Globex")
        self.assertEqual(p.returncode, 5)
        self.assertIn("setup", p.stderr)


class Place(Base):
    def place(self, src, dest, *extra):
        return run(self.env, "place", "--src", src, "--dest-dir", dest, *extra)

    def src(self, name="SDD.md", text="# Design\nPlain text.\n"):
        return write(os.path.join(self.work, name), text)

    def test_copy_relative_dest(self):
        p = self.place(self.src(), os.path.join("Acme Industries", "Phase One"))
        self.assertEqual(p.returncode, 0, p.stderr)
        final = os.path.join(os.path.realpath(self.root), "Acme Industries", "Phase One", "SDD.md")
        self.assertEqual(p.stdout.strip(), final)
        self.assertTrue(os.path.isfile(final))

    def test_copy_absolute_dest_and_name(self):
        dest = os.path.join(self.root, "Globex")
        p = self.place(self.src(), dest, "--name", "Globex SDD.md")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(os.path.isfile(os.path.join(dest, "Globex SDD.md")))

    def files(self, d):
        return sorted(f for f in os.listdir(d) if os.path.isfile(os.path.join(d, f)))

    GOOD = "Zypheryon - Acme Industries - Order Sync SDD.md"

    def test_existing_name_stops_and_shows_comparison(self):
        dest = os.path.join(self.root, "Globex")
        write(os.path.join(dest, self.GOOD), "# Design\nShared line.\nSomeone else edited this.\n")
        p = self.place(self.src(text="# Design\nShared line.\nAtlas wrote this.\n"), dest, "--name", self.GOOD)
        self.assertEqual(p.returncode, 6, p.stderr)
        self.assertIn("already exists", p.stdout)
        self.assertIn("-Someone else edited this.", p.stdout)
        self.assertIn("+Atlas wrote this.", p.stdout)
        with open(os.path.join(dest, self.GOOD)) as f:
            self.assertIn("Someone else edited", f.read())
        self.assertEqual(self.files(dest), [self.GOOD])

    def test_replace_overwrites_without_version_suffix(self):
        dest = os.path.join(self.root, "Globex")
        write(os.path.join(dest, self.GOOD), "old")
        p = self.place(self.src(text="new text\n"), dest, "--name", self.GOOD, "--replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("replacing the existing file", p.stderr)
        self.assertEqual(self.files(dest), [self.GOOD])
        with open(os.path.join(dest, self.GOOD)) as f:
            self.assertEqual(f.read(), "new text\n")

    def test_identical_existing_file_writes_nothing(self):
        dest = os.path.join(self.root, "Globex")
        write(os.path.join(dest, self.GOOD), "same\n")
        p = self.place(self.src(text="same\n"), dest, "--name", self.GOOD)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("identical", p.stderr)
        self.assertEqual(self.files(dest), [self.GOOD])

    def test_binary_existing_file_reports_date_and_size_only(self):
        dest = os.path.join(self.root, "Globex")
        name = "Zypheryon - Acme Industries - Order Sync Flow.png"
        os.makedirs(dest, exist_ok=True)
        with open(os.path.join(dest, name), "wb") as f:
            f.write(b"\x89PNG-old")
        src = os.path.join(self.work, "f.png")
        with open(src, "wb") as f:
            f.write(b"\x89PNG-new-longer")
        p = self.place(src, dest, "--name", name)
        self.assertEqual(p.returncode, 6, p.stderr)
        self.assertIn("No text comparison", p.stdout)

    def test_name_standard_warnings(self):
        dest = os.path.join(self.root, "Globex")
        good = self.place(self.src(), dest, "--name", self.GOOD)
        self.assertNotIn("WARN name", good.stderr)
        for bad in ("order-sync-sdd-2026-11-30.md", "Zypheryon - Acme - order-sync SOW.md",
                    "Zypheryon - Acme Industries - Order Sync SDD v2.md", "Zypheryon - Acme Industries - Order Sync.md"):
            p = self.place(self.src(), dest, "--name", bad)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("WARN name", p.stderr, bad)

    def test_missing_dir_exit_3_and_create_dir(self):
        p = self.place(self.src(), os.path.join("Globex", "New Folder"))
        self.assertEqual(p.returncode, 3)
        self.assertFalse(os.path.exists(os.path.join(self.root, "Globex", "New Folder")))
        p = self.place(self.src(), os.path.join("Globex", "New Folder"), "--create-dir")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "Globex", "New Folder", "SDD.md")))

    def test_outside_root_exit_4(self):
        for dest in (self.work, os.path.join("..", "elsewhere"), os.path.join("Globex", "..", "..", "x")):
            p = self.place(self.src(), dest, "--create-dir")
            self.assertEqual(p.returncode, 4, dest)
        self.assertEqual(os.listdir(self.work), ["SDD.md"])
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.root), "elsewhere")))

    def test_symlink_escape_exit_4(self):
        os.symlink(self.work, os.path.join(self.root, "Globex", "link"))
        p = self.place(self.src(), os.path.join("Globex", "link"))
        self.assertEqual(p.returncode, 4)

    def test_name_with_path_rejected(self):
        p = self.place(self.src(), "Globex", "--name", "../evil.md")
        self.assertEqual(p.returncode, 4)

    def test_secret_blocks_md_and_no_dir_created(self):
        src = self.src("S.md", "token: " + "abcd1234efgh5678ijkl9012\n")
        p = self.place(src, os.path.join("Globex", "Fresh"), "--create-dir")
        self.assertEqual(p.returncode, 2)
        self.assertFalse(os.path.exists(os.path.join(self.root, "Globex", "Fresh")))
        p = self.place(src, "Globex")
        self.assertEqual(p.returncode, 2)
        self.assertFalse(os.path.exists(os.path.join(self.root, "Globex", "S.md")))
        self.assertNotIn("abcd1234efgh5678ijkl9012", p.stdout + p.stderr)

    def test_voice_warns_but_copies(self):
        p = self.place(self.src("V.md", "Hello \u2014 there.\n"), "Globex")
        self.assertEqual(p.returncode, 0)
        self.assertIn("WARN", p.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "Globex", "V.md")))

    def test_internal_overlap_warns_but_copies(self):
        text = "The sponsor privately told us the budget is capped at forty hours this quarter and no more.\n"
        p = self.place(self.src("I.md", text), "Acme Industries", "--slug", "acme")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("INTERNAL OVERLAP", p.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "Acme Industries", "I.md")))
        p = self.place(self.src("I2.md", text), "Acme Industries")
        self.assertNotIn("INTERNAL OVERLAP", p.stderr)

    def test_docx_is_linted(self):
        path = os.path.join(self.work, "D.docx")
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>Bad \u2014 dash</w:t></w:r></w:p></w:body></w:document>")
        p = self.place(path, "Globex")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("EM DASH", p.stderr)
        path2 = os.path.join(self.work, "E.docx")
        with zipfile.ZipFile(path2, "w") as z:
            z.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>password: " + "abcd1234efgh5678ijkl9012" + "</w:t></w:r></w:p></w:body></w:document>")
        self.assertEqual(self.place(path2, "Globex").returncode, 2)

    def test_unreadable_docx_blocks(self):
        bad = self.src("Broken.docx", "not a zip")
        p = self.place(bad, os.path.join("Acme Industries", "Phase One"))
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.root, "Acme Industries", "Phase One", "Broken.docx")))

    def test_abbreviated_create_flag_rejected(self):
        p = self.place(self.src(), os.path.join("Acme Industries", "New"), "--create")
        self.assertNotEqual(p.returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(self.root, "Acme Industries", "New")))

    def test_binary_not_linted(self):
        path = os.path.join(self.work, "flow.png")
        with open(path, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n")
        p = self.place(path, "Globex")
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_no_config_exit_5(self):
        write(os.path.join(self.home, "config.json"), json.dumps({"workspace": self.ws}))
        p = self.place(self.src(), "Globex")
        self.assertEqual(p.returncode, 5)
        self.assertIn("setup", p.stderr)

    def test_missing_src_exit_1(self):
        self.assertEqual(self.place(os.path.join(self.work, "nope.md"), "Globex").returncode, 1)


if __name__ == "__main__":
    unittest.main()
