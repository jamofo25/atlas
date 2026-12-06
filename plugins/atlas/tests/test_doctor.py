import json, os, socket, subprocess, sys, unittest

import support

SCRIPT = os.path.join(support.SCRIPTS, "doctor.py")
KEYVAR = "ANTHROPIC_" + "API_KEY"


def doctor(env, *args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, env=env)


def rows(env):
    p = doctor(env, "--json")
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def result(rs, check):
    return next(r["result"] for r in rs if r["check"] == check)


class Doctor(unittest.TestCase):
    def setUp(self):
        self.world = support.make_world()
        self.addCleanup(self.world[0].cleanup)
        self.ws, self.env = self.world[2], self.world[3]

    def test_table_output_and_exit_zero(self):
        p = doctor(self.env)
        self.assertEqual(p.returncode, 0)
        self.assertTrue(p.stdout.startswith("| Check | Result | Fix |\n|---|---|---|"))

    def test_healthy_workspace(self):
        rs = rows(self.env)
        for c in ("Config file", "Workspace folder", "Workspace contents", "Profile file", "Profile fields",
                  "Profile client slugs", "hooks.json", "Sync conflict copies"):
            self.assertEqual(result(rs, c), "PASS", c)

    def test_planted_conflict_copies_fail(self):
        host = socket.gethostname().split(".")[0]
        names = ["client (1).md", "notes-%s.md" % host, "notes-%s-2.md" % host, "plan conflicted copy 2026.md"]
        for n in names:
            with open(os.path.join(self.ws, "clients", "acme", n), "w") as f:
                f.write("x")
        rs = rows(self.env)
        fails = [r for r in rs if r["check"].startswith("Conflict copy:")]
        self.assertEqual(len(fails), 4)
        for r in fails:
            self.assertEqual(r["result"], "FAIL")
            self.assertIn("compare with the original", r["fix"].lower())
        self.assertTrue(any("client (1).md" in r["check"] for r in fails))
        self.assertNotIn("Sync conflict copies", [r["check"] for r in rs])

    def test_other_machine_conflict_copy_warns(self):
        d = os.path.join(self.ws, "clients", "acme")
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "notes.md"), "w").close()
        open(os.path.join(d, "notes-Janes-MacBook-Pro.md"), "w").close()
        rs = rows(self.env)
        self.assertEqual(result(rs, "Possible conflict copy: clients/acme/notes-Janes-MacBook-Pro.md"), "WARN")
        self.assertFalse(any(r["check"] == "Sync conflict copies" for r in rs))

    def _prereq_env(self, word=False):
        import tempfile
        root = tempfile.mkdtemp()
        apps = os.path.join(root, "Applications")
        os.makedirs(apps)
        if word:
            os.makedirs(os.path.join(apps, "Microsoft Word.app"))
        return dict(self.env, ATLAS_APPS_DIR=apps)

    def _fake_bin(self, java_ok, with_cli):
        import tempfile, stat
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        def mk(name, body):
            f = os.path.join(d.name, name)
            with open(f, "w") as fh:
                fh.write("#!/bin/sh\n" + body + "\n")
            os.chmod(f, os.stat(f).st_mode | stat.S_IXUSR)
        mk("java", 'echo "openjdk version 21" >&2' if java_ok else "exit 1")
        if with_cli:
            mk("suitecloud", "echo 4.1.1")
        return d.name

    def test_suitecloud_present(self):
        env = dict(self.env, PATH=self._fake_bin(True, True) + os.pathsep + self.env.get("PATH", ""))
        rs = rows(env)
        self.assertEqual(result(rs, "SuiteCloud CLI"), "PASS")
        self.assertEqual(result(rs, "Java for SuiteCloud"), "PASS")

    def test_suitecloud_missing_warns_not_fails(self):
        # java stub exits nonzero (macOS no-JDK behavior); no suitecloud on the fake path
        env = dict(self.env, PATH=self._fake_bin(False, False) + os.pathsep + "/usr/bin:/bin")
        rs = rows(env)
        self.assertEqual(result(rs, "SuiteCloud CLI"), "WARN")
        self.assertEqual(result(rs, "Java for SuiteCloud"), "WARN")

    def test_prerequisites_word_processor(self):
        rs = rows(self._prereq_env(word=True))
        self.assertEqual(result(rs, "Word processor"), "PASS")

    def test_no_cloud_storage_checks(self):
        rs = rows(self._prereq_env())
        self.assertFalse(any("OneDrive" in r["check"] or "SharePoint" in r["check"] for r in rs))

    def test_admin_with_no_clients_passes(self):
        with open(os.path.join(self.ws, "team", "jane-doe.md"), "w") as f:
            f.write("---\nname: Jane Doe\nemail: jane.doe@example.com\nclients: []\n---\n")
        support.add_roles(self.world, [("Jane Doe", "jane.doe@example.com", "admin", "no", "no")])
        rs = rows(self.env)
        self.assertEqual(result(rs, "Profile fields"), "PASS")
        self.assertEqual(result(rs, "Profile client slugs"), "PASS")

    def test_admin_with_ghost_slug_still_fails(self):
        with open(os.path.join(self.ws, "team", "jane-doe.md"), "w") as f:
            f.write("---\nname: Jane Doe\nemail: jane.doe@example.com\nclients: [ghost]\n---\n")
        support.add_roles(self.world, [("Jane Doe", "jane.doe@example.com", "admin", "no", "no")])
        self.assertEqual(result(rows(self.env), "Profile client slugs"), "FAIL")

    def test_missing_config_and_profile_fields(self):
        with open(os.path.join(self.ws, "team", "jane-doe.md"), "w") as f:
            f.write("---\nname: Jane Doe\nclients: [acme, ghost]\n---\n")
        rs = rows(self.env)
        self.assertEqual(result(rs, "Profile fields"), "FAIL")
        self.assertEqual(result(rs, "Profile client slugs"), "FAIL")
        env = dict(self.env, ATLAS_HOME=os.path.join(self.ws, "nohome"))
        self.assertEqual(result(rows(env), "Config file"), "FAIL")

    def test_roles_md_present_row(self):
        rs = rows(self.env)
        self.assertEqual(result(rs, "roles.md present"), "FAIL")
        support.add_roles(self.world, [("Someone", "someone@example.com", "lead", "yes", "no")])
        self.assertEqual(result(rows(self.env), "roles.md present"), "PASS")

    def test_identity_row(self):
        support.add_roles(self.world, [("Jane Doe", "jane.doe@example.com", "pm", "yes", "no")])
        self.assertEqual(result(rows(self.env), "Identity"), "PASS")
        support.write_claude_json(self.world, "someone.else@example.com")
        rs = rows(self.env)
        self.assertEqual(result(rs, "Identity"), "WARN")
        self.assertEqual(result(rs, "Role"), "WARN")
        fix = next(r["fix"] for r in rs if r["check"] == "Identity")
        self.assertIn("someone.else@example.com", fix)

    def test_identity_warns_when_profile_email_differs(self):
        support.add_roles(self.world, [("Lee Lead", "lee@example.com", "lead", "yes", "yes")])
        support.write_claude_json(self.world, "lee@example.com")
        rs = rows(self.env)
        self.assertEqual(result(rs, "Identity"), "WARN")
        self.assertIn("doesn't match the signed-in account lee@example.com", next(r["fix"] for r in rs if r["check"] == "Identity"))
        self.assertEqual(result(rs, "Role"), "PASS")

    def test_identity_fails_when_account_unreadable(self):
        support.add_roles(self.world, [("Jane Doe", "jane.doe@example.com", "lead", "yes", "no")])
        support.write_claude_json(self.world, None)
        rs = rows(self.env)
        self.assertEqual(result(rs, "Identity"), "FAIL")
        self.assertEqual(result(rs, "Role"), "WARN")

    def test_role_row_not_listed_warns(self):
        support.add_roles(self.world, [("Someone", "someone@example.com", "lead", "yes", "no")])
        rs = rows(self.env)
        self.assertEqual(result(rs, "Role"), "WARN")
        fix = next(r["fix"] for r in rs if r["check"] == "Role")
        self.assertEqual(fix, "Not in team/roles.md; ask a lead to add you (Atlas treats you as a consultant)")

    def test_role_row_listed_passes(self):
        support.add_roles(self.world, [("Jane Doe", "JANE.DOE@example.com", "pm", "yes", "no")])
        rs = rows(self.env)
        self.assertEqual(result(rs, "Role"), "PASS")
        self.assertEqual(next(r["fix"] for r in rs if r["check"] == "Role"), "pm (from team/roles.md)")

    def test_profile_role_is_ignored_by_doctor(self):
        with open(os.path.join(self.ws, "team", "jane-doe.md"), "w") as f:
            f.write(support.PROFILE.replace("role: consultant", "role: lead"))
        rs = rows(self.env)
        self.assertEqual(result(rs, "Role"), "WARN")
        self.assertEqual(result(rs, "Profile fields"), "PASS")

    def test_api_key_blank_never_prints_value(self):
        env = dict(self.env)
        env[KEYVAR] = "supersecretvalue"
        p = doctor(env, "--json")
        self.assertNotIn("supersecretvalue", p.stdout + p.stderr)
        self.assertEqual(result(json.loads(p.stdout), KEYVAR + " blank"), "FAIL")
        self.assertEqual(result(rows(self.env), KEYVAR + " blank"), "PASS")

    def test_repos_dir_warn(self):
        with open(os.path.join(self.world[1], "config.json"), "w") as f:
            json.dump({"workspace": self.ws, "profile": "team/jane-doe.md", "repos_dir": "/no/such/dir"}, f)
        self.assertEqual(result(rows(self.env), "Repos folder"), "WARN")

    def test_clients_folder_rows(self):
        self.assertEqual(result(rows(self.env), "Clients folder"), "WARN")
        root = support.add_clients_root(self.world)
        self.assertEqual(result(rows(self.env), "Clients folder"), "PASS")
        import shutil
        shutil.rmtree(os.path.dirname(root))
        rs = rows(self.env)
        self.assertEqual(result(rs, "Clients folder"), "FAIL")
        self.assertIn("rerun setup", next(r["fix"] for r in rs if r["check"] == "Clients folder"))


class SuiteCloudPlugin(unittest.TestCase):
    def setUp(self):
        self.world = support.make_world()
        self.addCleanup(self.world[0].cleanup)
        self.root = os.path.join(self.world[1], "plugins")

    def install(self, rel, name):
        d = os.path.join(self.root, rel, ".claude-plugin")
        os.makedirs(d)
        with open(os.path.join(d, "plugin.json"), "w") as f:
            json.dump({"name": name}, f)

    def env(self, *patterns):
        return dict(self.world[3], ATLAS_PLUGIN_DIRS=os.pathsep.join(os.path.join(self.root, p) for p in patterns))

    def test_found_in_desktop_rpm_layout(self):
        self.install("sess/acct/rpm/plugin_01", "netsuite-suitecloud")
        self.assertEqual(result(rows(self.env("*/*/rpm/*/.claude-plugin/plugin.json")), "NetSuite SuiteCloud plugin"), "PASS")

    def test_found_in_cli_cache_layout(self):
        self.install("claude-plugins-official/netsuite-suitecloud/1.0.0", "netsuite-suitecloud")
        self.assertEqual(result(rows(self.env("*/*/*/.claude-plugin/plugin.json")), "NetSuite SuiteCloud plugin"), "PASS")

    def test_missing_is_fail_with_fix(self):
        self.install("sess/acct/rpm/plugin_02", "atlas")
        rs = rows(self.env("*/*/rpm/*/.claude-plugin/plugin.json"))
        self.assertEqual(result(rs, "NetSuite SuiteCloud plugin"), "FAIL")
        fix = next(r["fix"] for r in rs if r["check"] == "NetSuite SuiteCloud plugin")
        self.assertIn("Customize > Plugins", fix)

    def test_bad_manifest_ignored(self):
        d = os.path.join(self.root, "x", ".claude-plugin")
        os.makedirs(d)
        with open(os.path.join(d, "plugin.json"), "w") as f:
            f.write("not json")
        self.assertEqual(result(rows(self.env("*/.claude-plugin/plugin.json")), "NetSuite SuiteCloud plugin"), "FAIL")


class Bounded(unittest.TestCase):
    def test_slow_probe_gives_up(self):
        import time
        sys.path.insert(0, support.SCRIPTS)
        import doctor as d
        t0 = time.time()
        self.assertEqual(d.bounded(time.sleep, 30, seconds=0.2), (False, None))
        self.assertLess(time.time() - t0, 5)
        self.assertEqual(d.bounded(lambda: 7), (True, 7))
        self.assertEqual(d.bounded(lambda: 1 / 0), (True, None))


if __name__ == "__main__":
    unittest.main()
