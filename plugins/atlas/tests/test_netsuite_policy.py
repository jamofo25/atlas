"""Tests for the lead-only NetSuite policy (netsuite_policy, guard_tools, guard_git, audit_log)."""
import json, os, subprocess, sys, unittest

import support

sys.path.insert(0, support.SCRIPTS)

S = support.SCRIPTS
SC = "suite" + "cloud"
ROWS_LEAD = [("Jane Doe", "jane.doe@example.com", "lead", "yes", "yes")]
ROWS_CONSULTANT = [("Jane Doe", "jane.doe@example.com", "consultant", "no", "no")]
ROWS_DEV = [("Jane Doe", "jane.doe@example.com", "consultant", "yes", "no")]


def hook(script, env, payload, cwd=None):
    p = subprocess.run([sys.executable, os.path.join(S, script)], input=json.dumps(payload),
                       capture_output=True, text=True, env=env, cwd=cwd)
    out = None
    if p.stdout.strip():
        out = json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"]
    return p.returncode, out, p.stderr


class Policy(unittest.TestCase):
    def world(self, rows):
        w = support.make_world()
        self.addCleanup(w[0].cleanup)
        support.add_roles(w, rows)
        return w

    def mcp(self, w, name):
        rc, out, _ = hook("guard_tools.py", w[3], {"tool_name": name, "tool_input": {}})
        self.assertEqual(rc, 0)
        return out

    def bash(self, w, command, cwd=None):
        return hook("guard_git.py", w[3], {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd or w[2]})

    def test_account_classifier(self):
        import netsuite_policy as n
        for name, want in (("netsuite_zypheryon", "zypheryon"), ("ns-1234567", "zypheryon"), ("1234567_SB1", "sandbox"),
                           ("clientco-sandbox", "sandbox"), ("clientco_SB", "sandbox"), ("netsuite_clientco", None),
                           ("netsuite_webster", None), ("netsuite_SBX", None), ("claude_ai_NetSuite", None),
                           ("clientco-prod", "client-prod"), ("clientco_production", "client-prod"), ("clientco-prd", "client-prod"),
                           ("clientco-sb-prod", None), ("zypheryon-prod", "zypheryon"), ("1234567-production", "zypheryon"),
                           ("clientco-product", None), ("clientco-reproduce", None)):
            self.assertEqual(n.classify_account(name), want, name)

    def test_tool_kind(self):
        import netsuite_policy as n
        for t, want in (("getRecord", "read"), ("ns_runCustomSuiteQL", "read"), ("list_scripts", "read"),
                        ("createRecord", "write"), ("update_field", "write"), ("deploy_project", "write"),
                        ("execute_script", "write"), ("deleteRecord", "delete"), ("mystery", "unknown")):
            self.assertEqual(n.tool_kind(t), want, t)

    def test_non_lead_denied_everything(self):
        w = self.world(ROWS_CONSULTANT)
        self.assertEqual(self.mcp(w, "mcp__netsuite_zypheryon__getRecord"), "deny")
        self.assertEqual(self.bash(w, SC + " project:validate --authid zypheryon")[0], 2)

    def test_no_roles_denied(self):
        w = support.make_world()
        self.addCleanup(w[0].cleanup)
        self.assertEqual(self.mcp(w, "mcp__netsuite_zypheryon__getRecord"), "deny")

    def test_lead_connector(self):
        w = self.world(ROWS_LEAD)
        self.assertIsNone(self.mcp(w, "mcp__netsuite_zypheryon__getRecord"))
        self.assertEqual(self.mcp(w, "mcp__netsuite_zypheryon__createRecord"), "ask")
        self.assertEqual(self.mcp(w, "mcp__netsuite_1234567_SB1__update_field"), "ask")
        self.assertEqual(self.mcp(w, "mcp__netsuite_clientco_sandbox__mystery"), "ask")
        self.assertEqual(self.mcp(w, "mcp__netsuite_zypheryon__deleteRecord"), "deny")
        self.assertEqual(self.mcp(w, "mcp__netsuite_clientco__getRecord"), "deny")
        self.assertEqual(self.mcp(w, "mcp__00000000-uuid__netsuite_run_query"), "deny")

    def test_dev_sandbox_only_connector(self):
        w = self.world(ROWS_DEV)
        self.assertIsNone(self.mcp(w, "mcp__netsuite_clientco_sandbox__getRecord"))
        self.assertEqual(self.mcp(w, "mcp__netsuite_1234567_SB1__update_field"), "ask")
        self.assertEqual(self.mcp(w, "mcp__netsuite_clientco_sandbox__deleteRecord"), "deny")
        self.assertEqual(self.mcp(w, "mcp__netsuite_zypheryon__getRecord"), "deny")
        self.assertEqual(self.mcp(w, "mcp__netsuite_1234567__createRecord"), "deny")
        self.assertEqual(self.mcp(w, "mcp__netsuite_clientco__getRecord"), "deny")

    def test_dev_sandbox_only_cli(self):
        w = self.world(ROWS_DEV)
        self.assertEqual(self.bash(w, SC + " project:deploy --authid clientco-sb")[1], "ask")
        self.assertEqual(self.bash(w, SC + " project:validate --authid 1234567_SB1")[:2], (0, None))
        self.assertEqual(self.bash(w, SC + " project:package")[:2], (0, None))
        rc, _, err = self.bash(w, SC + " project:deploy --authid zypheryon")
        self.assertEqual(rc, 2)
        self.assertIn("leads only", err)
        self.assertEqual(self.bash(w, SC + " project:deploy --authid clientco")[0], 2)

    def test_dev_capped_when_account_unknown(self):
        w = support.make_world(account_email=None)
        self.addCleanup(w[0].cleanup)
        support.add_roles(w, ROWS_DEV)
        self.assertEqual(self.mcp(w, "mcp__netsuite_clientco_sandbox__getRecord"), "deny")

    def test_signed_in_account_decides_the_role(self):
        w = support.make_world(account_email="someone.else@example.com")
        self.addCleanup(w[0].cleanup)
        support.add_roles(w, ROWS_LEAD)
        self.assertEqual(self.mcp(w, "mcp__netsuite_zypheryon__getRecord"), "deny")

    def test_lead_cli(self):
        w = self.world(ROWS_LEAD)
        self.assertEqual(self.bash(w, SC + " project:deploy --authid clientco-sb")[1], "ask")
        self.assertEqual(self.bash(w, SC + " project:deploy --authid=zypheryon")[1], "ask")
        self.assertEqual(self.bash(w, SC + " project:validate --authid clientco-sb")[:2], (0, None))
        self.assertEqual(self.bash(w, SC + " project:package")[:2], (0, None))
        self.assertEqual(self.bash(w, SC + " account:setup")[1], "ask")
        rc, out, err = self.bash(w, SC + " project:deploy --authid clientco")
        self.assertEqual(rc, 2)
        self.assertIn("can't tell which NetSuite account", err)
        self.assertEqual(self.bash(w, SC + " project:deploy")[0], 2)

    def test_whole_project_deploy_blocked_when_readmes_in_file_cabinet(self):
        w = self.world(ROWS_LEAD)
        proj = os.path.join(w[2], "..", "readme-proj")
        sol = os.path.join(proj, "src", "FileCabinet", "SuiteScripts", "Zypheryon", "Demo")
        os.makedirs(sol)
        open(os.path.join(sol, "a.js"), "w").write("x")
        self.assertEqual(self.bash(w, SC + " project:deploy --authid clientco-sb", cwd=proj)[1], "ask")  # no README yet
        open(os.path.join(sol, "README.md"), "w").write("# Demo\n")
        rc, out, err = self.bash(w, SC + " project:deploy --authid clientco-sb", cwd=proj)
        self.assertEqual(rc, 2)
        self.assertIn("scratch project", err)
        self.assertEqual(self.bash(w, SC + " project:validate --authid clientco-sb", cwd=proj)[:2], (0, None))  # reads stay allowed
        scratch = os.path.join(w[2], "..", "scratch-proj")
        os.makedirs(os.path.join(scratch, "src", "FileCabinet", "SuiteScripts", "Zypheryon", "Demo"))
        open(os.path.join(scratch, "src", "FileCabinet", "SuiteScripts", "Zypheryon", "Demo", "a.js"), "w").write("x")
        self.assertEqual(self.bash(w, SC + " project:deploy --authid clientco-sb", cwd=scratch)[1], "ask")

    def test_cli_default_authid_from_project_json(self):
        w = self.world(ROWS_LEAD)
        proj = os.path.join(w[2], "..", "proj")
        os.makedirs(proj)
        with open(os.path.join(proj, "project.json"), "w") as f:
            json.dump({"defaultAuthId": "clientco-sb"}, f)
        self.assertEqual(self.bash(w, SC + " project:deploy", cwd=proj)[1], "ask")
        with open(os.path.join(proj, "project.json"), "w") as f:
            json.dump({"defaultAuthId": "clientco-prod"}, f)
        self.assertEqual(self.bash(w, SC + " project:deploy", cwd=proj)[0], 2)

    def test_client_prod_reads_only(self):
        for rows in (ROWS_LEAD, ROWS_DEV):
            w = self.world(rows)
            for sub in ("object:import", "file:import", "object:list", "file:list", "project:validate"):
                self.assertEqual(self.bash(w, f"{SC} {sub} --authid clientco-prod")[:2], (0, None), sub)
            for sub in ("project:deploy", "file:upload", "object:update", "file:delete", "mystery:cmd"):
                rc, _, err = self.bash(w, f"{SC} {sub} --authid clientco-prod")
                self.assertEqual(rc, 2, sub)
                self.assertIn("Only reads are allowed", err)
            self.assertEqual(self.bash(w, SC + " project:package")[:2], (0, None))
            self.assertEqual(self.mcp(w, "mcp__netsuite_clientco_prod__getRecord"), "deny")
            self.assertEqual(self.bash(w, SC + " object:import --authid clientco-sb-prod")[0], 2)
            self.assertEqual(self.bash(w, SC + " object:import --authid clientco")[0], 2)

    def test_client_prod_read_via_project_json(self):
        w = self.world(ROWS_DEV)
        proj = os.path.join(w[2], "..", "proj")
        os.makedirs(proj)
        with open(os.path.join(proj, "project.json"), "w") as f:
            json.dump({"defaultAuthId": "clientco-prod"}, f)
        self.assertEqual(self.bash(w, SC + " file:import --paths x", cwd=proj)[:2], (0, None))
        self.assertEqual(self.bash(w, SC + " project:deploy", cwd=proj)[0], 2)

    def test_no_role_can_read_client_prod_only(self):
        w = self.world(ROWS_CONSULTANT)
        for sub in ("object:import", "file:import", "object:list", "file:list", "project:validate"):
            self.assertEqual(self.bash(w, f"{SC} {sub} --authid clientco-prod")[:2], (0, None), sub)
        for cmd in ("project:deploy --authid clientco-prod", "file:upload --authid clientco-prod",
                    "object:import --authid clientco-sb", "object:import --authid zypheryon", "object:import --authid clientco",
                    "object:import --authid clientco-sb-prod", "project:package", "account:setup"):
            self.assertEqual(self.bash(w, f"{SC} {cmd}")[0], 2, cmd)
        self.assertEqual(self.mcp(w, "mcp__netsuite_clientco_prod__getRecord"), "deny")

    def test_no_role_client_prod_read_via_project_json(self):
        w = self.world(ROWS_CONSULTANT)
        proj = os.path.join(w[2], "..", "proj")
        os.makedirs(proj)
        with open(os.path.join(proj, "project.json"), "w") as f:
            json.dump({"defaultAuthId": "clientco-prod"}, f)
        self.assertEqual(self.bash(w, SC + " file:import --paths x", cwd=proj)[:2], (0, None))
        self.assertEqual(self.bash(w, SC + " project:deploy", cwd=proj)[0], 2)

    def test_missing_config_can_still_read_client_prod(self):
        w = support.make_world()
        self.addCleanup(w[0].cleanup)
        self.assertEqual(self.bash(w, SC + " object:import --authid clientco-prod")[:2], (0, None))
        self.assertEqual(self.bash(w, SC + " project:deploy --authid clientco-prod")[0], 2)

    def test_audit_rows(self):
        w = self.world(ROWS_LEAD)
        for payload in ({"tool_name": "mcp__netsuite_zypheryon__createRecord", "tool_input": {}, "cwd": w[2]},
                        {"tool_name": "Bash", "tool_input": {"command": SC + " project:deploy --authid clientco-sb"},
                         "tool_response": {"stdout": ""}, "cwd": w[2]},
                        {"tool_name": "Bash", "tool_input": {"command": SC + " object:import --authid clientco-prod"},
                         "tool_response": {"stdout": ""}, "cwd": w[2]},
                        {"tool_name": "Bash", "tool_input": {"command": SC + " object:import --authid clientco-sb"},
                         "tool_response": {"stdout": ""}, "cwd": w[2]},
                        {"tool_name": "mcp__netsuite_zypheryon__getRecord", "tool_input": {}, "cwd": w[2]}):
            p = subprocess.run([sys.executable, os.path.join(S, "audit_log.py")], input=json.dumps(payload),
                               capture_output=True, text=True, env=w[3])
            self.assertEqual(p.returncode, 0)
        d = os.path.join(w[2], "state-shared", "audit")
        text = open(os.path.join(d, os.listdir(d)[0])).read()
        self.assertIn("| NetSuite createRecord | zypheryon |", text)
        self.assertIn("| SuiteCloud project:deploy | clientco-sb |", text)
        self.assertIn("| SuiteCloud object:import | clientco-prod |", text)
        self.assertNotIn("clientco-sb |", text.replace("| SuiteCloud project:deploy | clientco-sb |", ""))
        self.assertNotIn("getRecord", text)


if __name__ == "__main__":
    sys.path.insert(0, S)
    unittest.main()
