import json, os, subprocess, sys, unittest

import support

SCRIPT = os.path.join(support.SCRIPTS, "atlas_config.py")
sys.path.insert(0, support.SCRIPTS)
import atlas_config as jc  # noqa: E402


def cli(env, *args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, env=env)


class Config(unittest.TestCase):
    def setUp(self):
        self.world = support.make_world(repos_dir="/somewhere/Repos")
        self.addCleanup(self.world[0].cleanup)
        self.home, self.ws, self.env = self.world[1], self.world[2], self.world[3]

    def test_show_parses_profile(self):
        p = cli(self.env, "show")
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        prof = out["profile"]
        self.assertEqual(prof["name"], "Jane Doe")
        self.assertEqual(prof["role"], "consultant")
        self.assertIs(prof["technical"], False)
        self.assertEqual(out["role_source"], jc.DEFAULT_ROLE_SOURCE)
        self.assertIs(prof["devpartner"], False)
        self.assertEqual(prof["clients"], ["acme", "globex"])
        self.assertEqual(prof["bookings_url"], "https://example.com/book")
        self.assertEqual(out["missing"], [])
        self.assertEqual(out["config"]["repos_dir"], "/somewhere/Repos")

    def test_missing_fields_reported(self):
        with open(os.path.join(self.ws, "team", "jane-doe.md"), "w") as f:
            f.write("---\nname: Jane Doe\nrole: pm\n---\n")
        out = json.loads(cli(self.env, "show").stdout)
        self.assertEqual(out["missing"], ["email", "clients"])

    def test_admin_needs_no_clients(self):
        with open(os.path.join(self.ws, "team", "jane-doe.md"), "w") as f:
            f.write("---\nname: Jane Doe\nemail: jane.doe@example.com\nclients:\n---\n")
        support.add_roles(self.world, [("Jane Doe", "jane.doe@example.com", "consultant", "no", "no")])
        self.assertEqual(json.loads(cli(self.env, "show").stdout)["missing"], ["clients"])
        support.add_roles(self.world, [("Jane Doe", "jane.doe@example.com", "admin", "no", "no")])
        out = json.loads(cli(self.env, "show").stdout)
        self.assertEqual((out["profile"]["role"], out["missing"]), ("admin", []))

    def test_admin_still_needs_name_and_email(self):
        with open(os.path.join(self.ws, "team", "jane-doe.md"), "w") as f:
            f.write("---\nname: Jane Doe\nclients:\n---\n")
        support.add_roles(self.world, [("Jane Doe", "jane.doe@example.com", "admin", "no", "no")])
        self.assertEqual(json.loads(cli(self.env, "show").stdout)["missing"], ["email"])

    def test_no_config(self):
        env = dict(self.env, ATLAS_HOME=os.path.join(self.home, "nothing"))
        out = json.loads(cli(env, "show").stdout)
        self.assertIsNone(out["config"])
        self.assertEqual(out["profile"], {})
        self.assertEqual(len(out["missing"]), 3)

    def test_init_writes_and_keeps_other_keys(self):
        home = os.path.join(self.home, "fresh")
        env = dict(self.env, ATLAS_HOME=home)
        p = cli(env, "init", "--workspace", self.ws, "--profile", "team/jane-doe.md", "--repos-dir", "/r")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(os.path.isdir(os.path.join(home, "state")))
        with open(os.path.join(home, "config.json")) as fh:
            cfg = json.load(fh)
        self.assertEqual(cfg, {"workspace": self.ws, "profile": "team/jane-doe.md", "repos_dir": "/r"})
        cfg["extra"] = 1
        with open(os.path.join(home, "config.json"), "w") as fh:
            json.dump(cfg, fh)
        cli(env, "init", "--workspace", self.ws, "--profile", "team/other.md")
        with open(os.path.join(home, "config.json")) as fh:
            cfg = json.load(fh)
        self.assertEqual((cfg["extra"], cfg["profile"], cfg["repos_dir"]), (1, "team/other.md", "/r"))

    def test_functions(self):
        old = os.environ.get("ATLAS_HOME"), os.environ.get("CLAUDE_PROJECT_DIR")
        try:
            os.environ["ATLAS_HOME"] = self.home
            self.assertEqual(jc.config_path(), os.path.join(self.home, "config.json"))
            self.assertEqual(jc.state_dir(), os.path.join(self.home, "state"))
            self.assertEqual(jc.workspace(), self.ws)
            self.assertEqual(jc.repos_dir(), "/somewhere/Repos")
            os.makedirs(os.path.join(self.home, "x"))
            os.environ["ATLAS_HOME"] = os.path.join(self.home, "x")
            os.environ["CLAUDE_PROJECT_DIR"] = "/env/ws"
            self.assertIsNone(jc.load_config())
            self.assertEqual(jc.workspace(), "/env/ws")
            self.assertEqual(jc.repos_dir(), os.path.expanduser("~/Repos"))
        finally:
            for k, v in zip(("ATLAS_HOME", "CLAUDE_PROJECT_DIR"), old):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_frontmatter_parsing_details(self):
        d = jc.parse_frontmatter("---\na: yes  # why\nb: [x, y]   # list\nc: https://h/p#frag\nd:\ne: No\n---\nbody: z\n")
        self.assertEqual(d, {"a": True, "b": ["x", "y"], "c": "https://h/p#frag", "d": "", "e": False})
        self.assertEqual(jc.parse_frontmatter("no frontmatter"), {})

    def test_clients_root_unset_and_set(self):
        self.assertIsNone(json.loads(cli(self.env, "show").stdout)["clients_root"])
        home = os.path.join(self.home, "fresh2")
        env = dict(self.env, ATLAS_HOME=home)
        p = cli(env, "init", "--workspace", self.ws, "--profile", "team/jane-doe.md", "--clients-root", "/c/Clients")
        self.assertEqual(p.returncode, 0, p.stderr)
        with open(os.path.join(home, "config.json")) as fh:
            self.assertEqual(json.load(fh)["clients_root"], "/c/Clients")
        self.assertEqual(json.loads(cli(env, "show").stdout)["clients_root"], "/c/Clients")
        cli(env, "init", "--workspace", self.ws, "--profile", "team/other.md")
        with open(os.path.join(home, "config.json")) as fh:
            self.assertEqual(json.load(fh)["clients_root"], "/c/Clients")

    def test_clients_root_function(self):
        old = os.environ.get("ATLAS_HOME")
        try:
            os.environ["ATLAS_HOME"] = self.home
            self.assertIsNone(jc.clients_root())
            with open(os.path.join(self.home, "config.json"), "w") as fh:
                json.dump({"clients_root": "~/Some Clients"}, fh)
            self.assertEqual(jc.clients_root(), os.path.expanduser("~/Some Clients"))
            with open(os.path.join(self.home, "config.json"), "w") as fh:
                json.dump({"clients_root": "  "}, fh)
            self.assertIsNone(jc.clients_root())
        finally:
            if old is None:
                os.environ.pop("ATLAS_HOME", None)
            else:
                os.environ["ATLAS_HOME"] = old


ROLES_TEXT = """# Roles

Only leads edit this file.

| Name | Email | Role | Technical | Architect |
|---|---|---|---|---|
| Jane Doe | Jane.Doe@Example.com | pm | yes | no |
|   John   Smith  |  john@example.com  |  LEAD  |  Yes  |  YES  |
| Dev One | dev@example.com | developer | y | true |
| Intern | intern@example.com | intern | no | NO |
| Blank Flags | blank@example.com | consultant | | |
"""


class Roles(unittest.TestCase):
    def setUp(self):
        self.world = support.make_world()
        self.addCleanup(self.world[0].cleanup)
        self.home, self.ws, self.env = self.world[1], self.world[2], self.world[3]
        self.roles_path = os.path.join(self.ws, "team", "roles.md")
        self.old = {k: os.environ.get(k) for k in ("ATLAS_HOME", "ATLAS_CLAUDE_JSON")}
        os.environ["ATLAS_HOME"] = self.home
        os.environ["ATLAS_CLAUDE_JSON"] = self.env["ATLAS_CLAUDE_JSON"]
        self.addCleanup(self.restore)

    def restore(self):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def set_account(self, email):
        support.write_claude_json(self.world, email)

    def write_roles(self, text):
        with open(self.roles_path, "w") as f:
            f.write(text)

    def test_parse_normal_and_variants(self):
        self.write_roles(ROLES_TEXT)
        rows = jc.load_roles(self.ws)
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0], {"name": "Jane Doe", "email": "Jane.Doe@Example.com", "role": "pm",
                                   "technical": True, "architect": False})
        self.assertEqual(rows[1]["name"], "John   Smith")
        self.assertEqual((rows[1]["email"], rows[1]["role"], rows[1]["technical"], rows[1]["architect"]),
                         ("john@example.com", "lead", True, True))
        self.assertEqual((rows[2]["technical"], rows[2]["architect"]), (True, True))
        self.assertEqual((rows[3]["technical"], rows[3]["architect"]), (False, False))
        self.assertEqual((rows[4]["technical"], rows[4]["architect"]), (False, False))

    def test_extra_and_reordered_columns(self):
        self.write_roles("| Notes | Email | Name | Architect | Role | Technical | Since |\n|---|---|---|---|---|---|---|\n"
                         "| x | a@example.com | Ann | yes | pm | no | 2026 |\n")
        rows = jc.load_roles(self.ws)
        self.assertEqual(rows, [{"name": "Ann", "email": "a@example.com", "role": "pm", "technical": False,
                                 "architect": True}])

    def test_missing_file_and_no_table(self):
        self.assertEqual(jc.load_roles(self.ws), [])
        self.write_roles("# Roles\nnothing here\n")
        self.assertEqual(jc.load_roles(self.ws), [])

    def test_default_when_unmatched(self):
        self.write_roles(ROLES_TEXT.replace("Jane Doe | Jane.Doe@Example.com", "Nobody | nobody@example.com"))
        eff = jc.effective_profile()
        self.assertEqual((eff["role"], eff["technical"], eff["architect"]), ("consultant", False, False))
        self.assertEqual(eff["role_source"], "default: signed-in account not in team/roles.md")
        self.assertEqual(eff["name"], "Jane Doe")

    def test_default_when_no_roles_file(self):
        eff = jc.effective_profile()
        self.assertEqual(eff["role"], "consultant")
        self.assertEqual(eff["role_source"], jc.DEFAULT_ROLE_SOURCE)

    def test_email_match_case_insensitive(self):
        self.write_roles(ROLES_TEXT.replace("Jane Doe | Jane.Doe@Example.com", "Someone Else | JANE.DOE@example.COM"))
        eff = jc.effective_profile()
        self.assertEqual((eff["role"], eff["technical"], eff["architect"]), ("pm", True, False))
        self.assertEqual(eff["role_source"], "team/roles.md (signed-in account)")

    def test_name_match_only_for_blank_email_rows(self):
        self.write_roles(ROLES_TEXT.replace("Jane.Doe@Example.com", "other@example.com").replace("Jane Doe", "jane DOE"))
        eff = jc.effective_profile()
        self.assertEqual((eff["role"], eff["technical"]), ("consultant", False))
        self.assertEqual(eff["role_source"], jc.DEFAULT_ROLE_SOURCE)
        self.write_roles(ROLES_TEXT.replace("Jane.Doe@Example.com", "").replace("Jane Doe", "jane DOE"))
        eff = jc.effective_profile()
        self.assertEqual((eff["role"], eff["technical"]), ("pm", True))
        self.assertEqual(eff["role_source"], "team/roles.md (name; no email on file)")

    def test_email_wins_over_name(self):
        self.write_roles("| Name | Email | Role | Technical | Architect |\n|---|---|---|---|---|\n"
                         "| Jane Doe | other@example.com | intern | no | no |\n"
                         "| Someone | jane.doe@example.com | lead | yes | yes |\n")
        eff = jc.effective_profile()
        self.assertEqual((eff["role"], eff["architect"]), ("lead", True))

    def test_profile_values_ignored(self):
        prof = support.PROFILE.replace("role: consultant", "role: lead").replace("technical: no", "technical: yes")
        with open(os.path.join(self.ws, "team", "jane-doe.md"), "w") as f:
            f.write(prof + "")
        self.assertEqual(jc.load_profile()["role"], "lead")
        eff = jc.effective_profile()
        self.assertEqual((eff["role"], eff["technical"], eff["architect"]), ("consultant", False, False))
        self.write_roles(ROLES_TEXT.replace("| pm | yes | no |", "| intern | no | no |"))
        eff = jc.effective_profile()
        self.assertEqual((eff["role"], eff["technical"]), ("intern", False))

    def test_no_profile_gives_empty(self):
        os.remove(os.path.join(self.ws, "team", "jane-doe.md"))
        self.assertEqual(jc.effective_profile(), {})

    def test_show_outputs_effective_profile(self):
        self.write_roles(ROLES_TEXT)
        out = json.loads(cli(self.env, "show").stdout)
        self.assertEqual(out["profile"]["role"], "pm")
        self.assertIs(out["profile"]["technical"], True)
        self.assertEqual(out["role_source"], "team/roles.md (signed-in account)")
        self.assertEqual(out["profile"]["role_source"], "team/roles.md (signed-in account)")
        self.assertEqual(out["account_email"], "jane.doe@example.com")
        self.assertIsNone(out["identity_warning"])
        self.assertEqual(out["missing"], [])
        self.assertIn("config", out)

    def test_account_email_reads_claude_json(self):
        self.assertEqual(jc.account_email(), "jane.doe@example.com")
        self.set_account("Jane.DOE@Example.com")
        self.assertEqual(jc.account_email(), "jane.doe@example.com")
        self.set_account(None)
        self.assertIsNone(jc.account_email())
        os.remove(self.env["ATLAS_CLAUDE_JSON"])
        self.assertIsNone(jc.account_email())
        with open(self.env["ATLAS_CLAUDE_JSON"], "w") as f:
            f.write("not json")
        self.assertIsNone(jc.account_email())
        with open(self.env["ATLAS_CLAUDE_JSON"], "w") as f:
            json.dump({"oauthAccount": {"emailAddress": "nope"}}, f)
        self.assertIsNone(jc.account_email())

    def test_claude_json_default_path(self):
        os.environ.pop("ATLAS_CLAUDE_JSON")
        self.assertEqual(jc.claude_json_path(), os.path.expanduser("~/.claude.json"))

    def test_profile_email_spoofing_a_lead_stays_consultant(self):
        self.write_roles("| Name | Email | Role | Technical | Architect |\n|---|---|---|---|---|\n"
                         "| Lee Lead | lee@example.com | lead | yes | yes |\n")
        with open(os.path.join(self.ws, "team", "jane-doe.md"), "w") as f:
            f.write(support.PROFILE.replace("jane.doe@example.com", "lee@example.com"))
        eff = jc.effective_profile()
        self.assertEqual((eff["role"], eff["technical"], eff["architect"]), ("consultant", False, False))
        self.assertEqual(eff["role_source"], jc.DEFAULT_ROLE_SOURCE)
        self.assertEqual(eff["identity_warning"],
                         "profile email lee@example.com doesn't match the signed-in account jane.doe@example.com")
        out = json.loads(cli(self.env, "show").stdout)
        self.assertEqual(out["profile"]["role"], "consultant")
        self.assertIn("doesn't match", out["identity_warning"])
        self.assertEqual(out["account_email"], "jane.doe@example.com")

    def test_spoofed_name_does_not_match_a_row_with_an_email(self):
        self.write_roles("| Name | Email | Role | Technical | Architect |\n|---|---|---|---|---|\n"
                         "| Jane Doe | real.jane@example.com | lead | yes | yes |\n")
        eff = jc.effective_profile()
        self.assertEqual((eff["role"], eff["technical"]), ("consultant", False))

    def test_role_follows_account_not_profile(self):
        self.write_roles(ROLES_TEXT)
        self.set_account("john@example.com")
        eff = jc.effective_profile()
        self.assertEqual((eff["role"], eff["technical"], eff["architect"]), ("lead", True, True))
        self.assertEqual(eff["identity_warning"],
                         "profile email jane.doe@example.com doesn't match the signed-in account john@example.com")

    def test_unknown_account_is_capped(self):
        self.write_roles(ROLES_TEXT.replace("| pm | yes | no |", "| lead | yes | yes |"))
        self.set_account(None)
        eff = jc.effective_profile()
        self.assertEqual((eff["role"], eff["technical"], eff["architect"]), ("consultant", False, False))
        self.assertEqual(eff["role_source"], "capped: signed-in account unknown")
        self.assertNotIn("identity_warning", eff)
        self.write_roles(ROLES_TEXT.replace("| pm | yes | no |", "| intern | no | no |"))
        self.assertEqual(jc.effective_profile()["role"], "intern")
        out = json.loads(cli(self.env, "show").stdout)
        self.assertIsNone(out["account_email"])
        self.assertEqual(out["role_source"], "capped: signed-in account unknown")

    def test_legend_table_is_ignored(self):
        self.write_roles("# Roles\n\n| Role | Can |\n|---|---|\n| lead | Highest permissions |\n| consultant | Everyone else |\n\n"
                         "| Name | Email | Role | Technical | Architect |\n|---|---|---|---|---|\n"
                         "| Jane Doe | jane.doe@example.com | pm | yes | no |\n\n"
                         "| Term | Meaning |\n|---|---|\n| Technical | the technical team |\n")
        rows = jc.load_roles(self.ws)
        self.assertEqual([r["name"] for r in rows], ["Jane Doe"])
        self.write_roles("| Role | Can |\n|---|---|\n| lead | Highest |\n")
        self.assertEqual(jc.load_roles(self.ws), [])

    def test_workspace_template_roles_file_parses_empty(self):
        tpl = os.path.join(os.path.dirname(support.SCRIPTS), "workspace-template", "team", "roles.md")
        with open(tpl) as f:
            self.write_roles(f.read())
        self.assertEqual(jc.load_roles(self.ws), [])

    def test_missing_required_fields(self):
        self.assertEqual(jc.REQUIRED_FIELDS, ("name", "email", "clients"))


if __name__ == "__main__":
    unittest.main()
