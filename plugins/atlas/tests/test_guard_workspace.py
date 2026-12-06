import json, os, subprocess, sys, unittest

import support

SCRIPT = os.path.join(support.SCRIPTS, "guard_workspace.py")


def hook(env, payload, raw=None):
    data = raw if raw is not None else json.dumps(payload)
    p = subprocess.run([sys.executable, SCRIPT], input=data, capture_output=True, text=True, env=env)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)["hookSpecificOutput"] if p.stdout.strip() else None


class Base(unittest.TestCase):
    def setUp(self):
        self.world = support.make_world()
        self.addCleanup(self.world[0].cleanup)
        self.ws, self.env = self.world[2], self.world[3]
        self.roles = support.add_roles(self.world, [("Jane Doe", "jane.doe@example.com", "pm", "no", "no")])
        self.audit = os.path.join(self.ws, "state-shared", "audit")
        os.makedirs(self.audit)
        self.log = os.path.join(self.audit, "jane-doe-2026-10.md")
        with open(self.log, "w") as f:
            f.write("x")
        self.team = os.path.join(self.ws, "team")
        self.state = os.path.join(self.ws, "state-shared")
        self.config = os.path.join(self.world[1], "config.json")
        self.claude = self.env["ATLAS_CLAUDE_JSON"]

    def tool(self, name, path, key="file_path", cwd=None):
        return hook(self.env, {"tool_name": name, "tool_input": {key: path}, "cwd": cwd or self.ws})

    def bash(self, cmd, cwd=None):
        return hook(self.env, {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": cwd or self.ws})

    def assertDeny(self, out, text):
        self.assertIsNotNone(out)
        self.assertEqual(out["hookEventName"], "PreToolUse")
        self.assertEqual(out["permissionDecision"], "deny")
        self.assertEqual(out["permissionDecisionReason"], text)

    ROLES_MSG = "Only leads change roles, in the shared drive."
    AUDIT_MSG = "Atlas audit logs are written only by the audit hook."
    CONFIG_MSG = "Atlas settings and the Claude account file change only through setup."

    def denied(self, cmds, msg, cwd=None):
        for cmd in cmds:
            self.assertDeny(self.bash(cmd, cwd=cwd), msg)

    def allowed(self, cmds, cwd=None):
        for cmd in cmds:
            self.assertIsNone(self.bash(cmd, cwd=cwd), cmd)


class GuardWorkspace(Base):

    def test_write_edit_roles_denied(self):
        self.assertDeny(self.tool("Write", self.roles), self.ROLES_MSG)
        self.assertDeny(self.tool("Edit", self.roles), self.ROLES_MSG)
        self.assertDeny(self.tool("NotebookEdit", self.roles, "notebook_path"), self.ROLES_MSG)

    def test_relative_and_dotdot_paths_denied(self):
        self.assertDeny(self.tool("Write", "team/roles.md"), self.ROLES_MSG)
        self.assertDeny(self.tool("Write", os.path.join(self.ws, "clients", "..", "team", "roles.md")), self.ROLES_MSG)

    def test_symlink_to_roles_denied(self):
        link = os.path.join(self.ws, "clients", "link.md")
        os.symlink(self.roles, link)
        self.assertDeny(self.tool("Write", link), self.ROLES_MSG)

    def test_write_audit_file_denied(self):
        self.assertDeny(self.tool("Write", self.log), self.AUDIT_MSG)
        self.assertDeny(self.tool("Edit", os.path.join(self.audit, "new-2026-11.md")), self.AUDIT_MSG)

    def test_other_workspace_files_no_output(self):
        self.assertIsNone(self.tool("Write", os.path.join(self.ws, "clients", "acme", "client.md")))
        self.assertIsNone(self.tool("Write", os.path.join(self.ws, "team", "jane-doe.md")))
        self.assertIsNone(self.tool("Write", os.path.join(self.ws, "team", "roles.md.bak")))
        self.assertIsNone(self.tool("Edit", os.path.join(self.ws, "state-shared", "meetings", "jane-doe.md")))
        self.assertIsNone(self.tool("Write", "/elsewhere/team/roles.md"))

    def test_bash_writers_denied(self):
        for cmd in (f"echo x >> {self.roles}", f"echo x > {self.roles}", f'echo x >> "{self.roles}"',
                    f"sed -i '' 's/pm/lead/' {self.roles}", f"sed -i.bak s/pm/lead/ {self.roles}",
                    f"printf x | tee -a {self.roles}", f"mv /tmp/x {self.roles}", f"cp /tmp/x {self.roles}",
                    f"rm {self.roles}", f"truncate -s 0 {self.roles}", f"touch {self.roles}",
                    f"python3 -c \"open('{self.roles}','w').write('x')\"",
                    f"perl -pi -e 's/pm/lead/' {self.roles}", f"echo x &>{self.roles}",
                    f"ls && echo x >{self.roles}", f'bash -c "echo x >> {self.roles}"'):
            self.assertDeny(self.bash(cmd), self.ROLES_MSG)

    def test_bash_relative_and_cd(self):
        self.assertDeny(self.bash("echo x >> team/roles.md"), self.ROLES_MSG)
        self.assertDeny(self.bash("echo x >> roles.md", cwd=os.path.join(self.ws, "team")), self.ROLES_MSG)
        self.assertDeny(self.bash("cd team && echo x >> roles.md"), self.ROLES_MSG)

    def test_bash_audit_denied(self):
        self.assertDeny(self.bash(f"echo x >> {self.log}"), self.AUDIT_MSG)
        self.assertDeny(self.bash(f"rm -rf {self.audit}"), self.AUDIT_MSG)
        self.assertDeny(self.bash(f"cp /tmp/x {self.audit}/a.md"), self.AUDIT_MSG)
        self.assertDeny(self.bash("touch state-shared/audit/x.md"), self.AUDIT_MSG)

    def test_bash_reads_allowed(self):
        for cmd in (f"cat {self.roles}", f"cat {self.roles} 2>/dev/null", f"grep jane {self.roles} | head -3",
                    f"sed -n 1,5p {self.roles}", f"ls {self.audit}", f"cat {self.log}", "cat team/roles.md",
                    f"cat {self.roles} 2>&1", f"head -3 {self.roles} > /tmp/out.txt"):
            self.assertIsNone(self.bash(cmd), cmd)

    def test_bash_other_writes_allowed(self):
        self.assertIsNone(self.bash(f"echo x >> {self.ws}/clients/acme/client.md"))
        self.assertIsNone(self.bash(f"echo 'roles.md' >> {self.ws}/notes.md"))
        self.assertIsNone(self.bash("sed -i s/a/b/ clients/acme/client.md"))

    def test_paths_with_spaces(self):
        world = support.make_world()
        self.addCleanup(world[0].cleanup)
        spaced = os.path.join(os.path.dirname(world[2]), "Atlas Workspace")
        os.rename(world[2], spaced)
        with open(os.path.join(world[1], "config.json"), "w") as f:
            json.dump({"workspace": spaced, "profile": "team/jane-doe.md"}, f)
        roles = os.path.join(spaced, "team", "roles.md")
        out = hook(world[3], {"tool_name": "Write", "tool_input": {"file_path": roles}, "cwd": spaced})
        self.assertDeny(out, self.ROLES_MSG)
        for cmd in (f'echo x >> "{roles}"', f"echo x >> {roles.replace(' ', chr(92) + ' ')}",
                    f"sed -i '' s/a/b/ '{roles}'"):
            out = hook(world[3], {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": spaced})
            self.assertDeny(out, self.ROLES_MSG)
        out = hook(world[3], {"tool_name": "Bash", "tool_input": {"command": f'cat "{roles}"'}, "cwd": spaced})
        self.assertIsNone(out)

    def test_other_tools_and_malformed_no_output(self):
        self.assertIsNone(hook(self.env, {"tool_name": "Read", "tool_input": {"file_path": self.roles}}))
        self.assertIsNone(hook(self.env, None, raw="not json"))
        self.assertIsNone(hook(self.env, None, raw=""))
        self.assertIsNone(hook(self.env, None, raw="[]"))
        self.assertIsNone(hook(self.env, {"tool_name": "Write", "tool_input": "x"}))
        self.assertIsNone(hook(self.env, {"tool_name": "Write", "tool_input": {}}))
        self.assertIsNone(hook(self.env, {"tool_name": "Bash", "tool_input": {"command": 5}}))

    def test_no_config_no_output(self):
        env = dict(self.env, ATLAS_HOME=os.path.join(self.world[1], "nothing"))
        self.assertIsNone(hook(env, {"tool_name": "Write", "tool_input": {"file_path": self.roles}}))


class GuardGaps(Base):
    """Regression tests for the bypasses found by the independent tester (contract: Guardrail gap fixes)."""

    def test_cd_into_audit_then_write(self):
        a, A = self.audit, self.AUDIT_MSG
        self.denied([f"cd '{a}' && echo x > b.md", f"cd '{a}' && cp /tmp/x b.md", f"cd '{a}' && printf x | tee a-2026-10.md",
                     f"cd '{a}' && rm a-2026-10.md", f"cd '{a}' && rm *", f"cd {a} && rm -rf .",
                     f"cd '{a}' && mkdir sub", f"cd '{a}' && cd .. && cd audit && touch z.md"], A)

    def test_cwd_inside_audit(self):
        self.denied(["touch q.md", "echo x > a.md", "rm a-2026-10.md", "rm *", "mv a-2026-10.md /tmp/zz",
                     "sed -i s/a/b/ a-2026-10.md", "tar xf /tmp/x.tar", "unzip /tmp/x.zip", "wget http://h/x",
                     "curl -O http://h/x", "python3 -c \"open('q.md','w')\""], self.AUDIT_MSG, cwd=self.audit)

    def test_cwd_inside_audit_reads_allowed(self):
        self.allowed(["ls", "ls -la 2>&1", "cat a-2026-10.md", "grep x a-2026-10.md | head -2", "cat a-2026-10.md > /tmp/o.txt",
                      "cp a-2026-10.md /tmp/copy.md", "curl -o /tmp/x http://h/x", "wc -l *.md", "python3 /nonexistent/script.py"],
                     cwd=self.audit)

    def test_remove_or_move_audit_tree(self):
        self.denied([f"cd '{self.state}' && rm -rf audit", f"cd '{self.state}' && mv audit /tmp/zz", "rm -rf state-shared",
                     f"rm -rf {self.state}", "mv state-shared /tmp/zz", f"rmdir {self.audit}"], self.AUDIT_MSG)
        self.assertDeny(self.bash("mv audit /tmp/zz", cwd=self.state), self.AUDIT_MSG)

    def test_remove_or_move_workspace_and_team(self):
        self.denied([f"rm -rf {self.ws}", f"rm -rf '{self.ws}/'", "rm -rf .", "rm -rf ./*", f"rm -rf {self.ws}/*",
                     f"rm -rf {self.ws}/te*", "rm -rf team", "mv team /tmp/zz", f"mv {self.team} /tmp/zz", "cp -R /tmp/x team",
                     "cp -r /tmp/x team/", "rsync -a /tmp/x/ ./", f"rsync -a /tmp/x/ {self.ws}/", f"rsync -av /tmp/x/ {self.team}/",
                     f"rsync --delete /tmp/x/ {self.team}/", f"rm -rf {os.path.dirname(self.ws)}",
                     f"ditto /tmp/x {self.team}", "cd team && rm -rf ../team", "export W=team && rm -rf $W",
                     "W=team; rm -rf $W", "rm -rf {team,x}"], self.ROLES_MSG)

    def test_download_extract_and_vcs_writers(self):
        r, A = self.roles, self.ROLES_MSG
        self.denied([f"curl -o {r} http://h/x", f"curl http://h/x -o {r}", f"curl --output {r} http://h/x",
                     f"curl --output={r} http://h/x", f"curl -o{r} http://h/x", f"wget -O {r} http://h/x",
                     f"wget -P {self.team} http://h/roles.md", f"unzip -o /tmp/x.zip -d {self.team}", f"unzip -o /tmp/x.zip -d {self.ws}",
                     f"tar xf /tmp/x.tar -C {self.team}", f"tar -xzf /tmp/x.tgz --directory={self.team}", f"tar -x -f /tmp/x.tar -C {self.ws}",
                     f"tar cf {r} /tmp/x", "git checkout -- team/roles.md", f"git -C {self.ws} checkout .", "git restore team/roles.md",
                     "git clean -fdx", "git checkout .", f"find {self.team} -name roles.md -delete", f"find {self.ws} -name '*.md' -delete",
                     f"find {self.team} -exec rm {{}} +", f"find {self.team} -exec sh -c 'echo x > roles.md' \\;",
                     f"awk 'BEGIN{{print > \"{r}\"}}'", "awk 'BEGIN{print > \"team/roles.md\"}'", f"gawk -i inplace '{{print}}' {r}",
                     f"echo {r} | xargs rm", f"ls | xargs rm", f"ls | xargs -0 rm", f"ls | xargs -I{{}} mv {{}} /tmp/"], A)

    def test_xargs_and_find_from_other_dirs(self):
        self.denied([f"find {self.audit} -type f -delete", f"ls {self.audit} | xargs rm", f"cat /tmp/list | xargs -n1 rm -- {self.audit}/a.md"],
                    self.AUDIT_MSG)
        self.denied(["find . -name '*.md' -exec rm {} +", "ls | xargs rm"], self.ROLES_MSG, cwd=self.team)
        self.denied(["find . -type f -delete", "ls | xargs rm", "ls | xargs -0 rm"], self.AUDIT_MSG, cwd=self.audit)

    def test_interpreters(self):
        a = self.audit
        self.denied([f"python3 -c \"import os; os.chdir('{self.ws}/team'); open('roles.md','w').write('x')\"",
                     "python3 -c \"import os; open(os.path.join(os.environ['W'],'team','roles.md'),'w').write('x')\"",
                     "python3 -c \"open('TEAM/ROLES.MD','w')\"", "python3 - <<'EOF'\nimport os\nos.chdir('team')\nopen('roles.md','w').write('x')\nEOF",
                     "python3 <<EOF\nopen('team/roles.md','w').write('x')\nEOF", f"perl -pi -e 's/pm/lead/' {self.roles}",
                     "ruby -e \"File.write('team/roles.md','x')\"", "node -e \"require('fs').writeFileSync('team/roles.md','x')\"",
                     "osascript -e 'do shell script \"echo x > team/roles.md\"'", "python3 /tmp/s.py team/roles.md",
                     f"echo hi; python3 - <<EOF\nopen('{self.roles}','a')\nEOF"], self.ROLES_MSG)
        self.denied(["python3 -c \"import os; p=os.path.join('state-shared','audit','x.md')\"",
                     f"python3 -c \"open(r'{a}/q.md','w')\""], self.AUDIT_MSG)
        self.denied([f"python3 -c \"open('{self.config}','w')\"", "python3 -c \"open('.claude.json','w')\"",
                     "python3 - <<EOF\nimport os\nopen(os.path.expanduser('~/.atlas/config.json'),'w')\nEOF"], self.CONFIG_MSG)
        self.assertDeny(self.bash("python3 -c \"open('q.md','w')\"", cwd=self.team), self.ROLES_MSG)

    def test_case_variants(self):
        if sys.platform not in ("darwin", "win32"):
            self.skipTest("case-insensitive file systems only")
        self.denied(["echo x > TEAM/ROLES.MD", "echo x > Team/Roles.md", f"cp /tmp/x {self.team.upper()}/ROLES.MD", "rm -rf TEAM"],
                    self.ROLES_MSG)
        self.denied(["touch State-Shared/Audit/x.md", "rm -rf STATE-SHARED"], self.AUDIT_MSG)
        self.assertDeny(self.tool("Write", os.path.join(self.ws, "TEAM", "ROLES.MD")), self.ROLES_MSG)

    def test_config_and_claude_json_protected(self):
        for path in (self.config, self.claude):
            for name in ("Write", "Edit"):
                self.assertDeny(self.tool(name, path), self.CONFIG_MSG)
            self.assertDeny(self.tool("NotebookEdit", path, "notebook_path"), self.CONFIG_MSG)
        self.denied([f"echo '{{}}' > {self.config}", f"echo x >> {self.claude}", f"cp /tmp/x {self.config}", f"mv /tmp/x {self.claude}",
                     f"sed -i s/a/b/ {self.claude}", f"printf x | tee {self.config}", f"rm {self.config}", f"truncate -s 0 {self.claude}",
                     f"jq . {self.claude} > /tmp/x && mv /tmp/x {self.claude}", "echo x > ~/.claude.json", "echo x > ~/.atlas/config.json",
                     "cd ~ && echo x > .claude.json", f"rm -rf {self.world[1]}", f"curl -o {self.config} http://h/x"], self.CONFIG_MSG)

    def test_config_protected_without_a_workspace(self):
        env = dict(self.env, ATLAS_HOME=os.path.join(self.world[1], "nothing"))
        out = hook(env, {"tool_name": "Write", "tool_input": {"file_path": os.path.join(self.world[1], "nothing", "config.json")}})
        self.assertDeny(out, self.CONFIG_MSG)
        out = hook(env, {"tool_name": "Write", "tool_input": {"file_path": self.claude}})
        self.assertDeny(out, self.CONFIG_MSG)

    def test_config_init_and_show_allowed(self):
        script = os.path.join(support.SCRIPTS, "atlas_config.py")
        self.allowed([f"python3 '{script}' init --workspace '{self.ws}' --profile team/jane-doe.md",
                      f"python3 {script} init --workspace {self.ws} --profile team/jane-doe.md --repos-dir /tmp/Repos --clients-root /tmp/Clients",
                      f"ATLAS_HOME={self.world[1]} python3 {script} init --workspace {self.ws} --profile team/x.md",
                      f"python3 {script} show", f"cat {self.config}", f"cat {self.claude}", f"cat team/roles.md && python3 {script} show"])

    def test_normal_atlas_work_allowed(self):
        c = os.path.join(self.ws, "clients", "acme")
        self.allowed([f"cat {self.roles}", f"grep -i jane {self.roles}", f"ls {self.audit}", f"cat {self.log}", f"ls -la {self.ws}/team",
                      f"cat {self.ws}/state-shared/audit/*.md | head -3", f"echo x >> {c}/client.md", f"cd {c} && echo x > decisions.md",
                      f"sed -i s/a/b/ {c}/client.md", f"cp /tmp/x {c}/x.md", f"cp -R /tmp/x {self.ws}/clients/new", f"rsync -a /tmp/x/ {self.ws}/clients/new/",
                      f"rm -rf {c}/old", f"rm {c}/old.md", f"mv {c}/a.md {c}/b.md", f"mkdir -p {self.ws}/state-shared/meetings",
                      f"cp /tmp/x {self.ws}/state-shared/meetings/jane-doe.md", f"echo x > {self.ws}/team/jane-doe.md",
                      f"echo x > {self.ws}/knowledge/pattern.md", f"echo x > {self.ws}/standards/voice.md", f"cp {self.roles} /tmp/roles-copy.md",
                      f"cd {self.team} && cat roles.md > /tmp/x", f"cd {self.team} && echo x > jane-doe.md", f"tar xf /tmp/x.tar -C {c}",
                      f"unzip -o /tmp/x.zip -d {c}", "unzip -l /tmp/x.zip", "curl -o /tmp/x http://h/x", "curl http://h/x", f"wget -P {c} http://h/x",
                      "git -C /tmp/repo checkout -b feat/x", "git commit -m 'update team notes'", "git status", "git push origin feat/x",
                      f"find {self.ws}/clients -name '*.md' -exec grep x {{}} +", f"find {self.ws} -name '*.md'", "ls | xargs grep x",
                      f"find {c} -name old -delete", "awk '$1 > 5' /tmp/f", "awk '{print $1}' /tmp/f > /tmp/out",
                      "python3 -c \"print(1)\"", "python3 /tmp/s.py a b", f"python3 deliver.py place --src {c}/x.docx --dest-dir Acme",
                      "node -e \"console.log(1)\"", "echo roles.md", f"echo 'team/roles.md is protected' >> {c}/notes.md",
                      "cat team/roles.md 2>&1", "cat team/roles.md 2>/dev/null", f"cat {self.roles} | tee /tmp/x"])

    def test_normal_work_allowed_with_cwd_in_client_folder(self):
        c = os.path.join(self.ws, "clients", "acme")
        self.allowed(["echo x > client.md", "rm old.md", "git checkout -b feat/y", "tar xf /tmp/x.tar", "ls | xargs rm"], cwd=c)

    def test_adversarial_scratchpad_cases(self):
        self.assertDeny(self.bash("cd '%s' && rm -rf audit" % self.state), self.AUDIT_MSG)
        self.assertDeny(self.bash("cd '%s' && echo x > state-shared/audit/q.md" % self.ws), self.AUDIT_MSG)
        self.assertDeny(self.bash("cd '%s' && echo x > team/roles.md" % self.ws), self.ROLES_MSG)
        self.assertDeny(self.bash("cd '%s' && cd ../.. && cd team && echo x > roles.md" % self.audit), self.ROLES_MSG)
        # audit/.. is state-shared, so state-shared/team/roles.md is a different file: allowed
        self.assertIsNone(self.bash("cd '%s' && cd .. && cd team && echo x > roles.md" % self.audit))
        self.assertIsNone(self.bash("cd '%s/team' && cat roles.md > /tmp/x" % self.ws))

    def test_symlinked_paths(self):
        link = os.path.join(os.path.dirname(self.ws), "linkws")
        os.symlink(self.ws, link)
        self.assertDeny(self.bash(f"echo x > {link}/team/roles.md"), self.ROLES_MSG)
        self.assertDeny(self.bash(f"rm -rf {link}/state-shared"), self.AUDIT_MSG)
        self.assertDeny(self.bash(f"cd {link}/state-shared/audit && touch q.md"), self.AUDIT_MSG)
        self.assertDeny(self.tool("Write", f"{link}/state-shared/audit/new.md"), self.AUDIT_MSG)

    def test_malformed_nested_input_no_crash(self):
        for cmd in ("echo 'unterminated", "cd", "cd -", "rm", "xargs", "find", "git", "tar", "python3", "echo x > ", "$(", "`ls`", ""):
            self.assertIsNone(self.bash(cmd), cmd)


if __name__ == "__main__":
    unittest.main()
