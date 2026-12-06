import datetime, json, os, re, stat, subprocess, sys, unittest

import support

SCRIPT = os.path.join(support.SCRIPTS, "audit_log.py")
HEADER = "# Atlas audit: Jane Doe\n\n| Time | Action | Target | Detail |\n|---|---|---|---|\n"
ROW = re.compile(r"^\| \d{4}-\d{2}-\d{2} (?:[1-9]|1[0-2]):[0-5]\d (?:AM|PM) \| (.*) \| (.*) \| (.*) \|$")


def run(env, payload, raw=None):
    data = raw if raw is not None else json.dumps(payload)
    p = subprocess.run([sys.executable, SCRIPT], input=data, capture_output=True, text=True, env=env)
    return p


class Audit(unittest.TestCase):
    def setUp(self):
        self.world = support.make_world()
        self.addCleanup(self.world[0].cleanup)
        self.ws, self.env = self.world[2], self.world[3]
        self.dir = os.path.join(self.ws, "state-shared", "audit")
        self.month = datetime.datetime.now().strftime("%Y-%m")
        self.path = os.path.join(self.dir, "jane-doe-%s.md" % self.month)

    def fire(self, tool, tool_input, response=None, cwd=None):
        p = run(self.env, {"tool_name": tool, "tool_input": tool_input, "tool_response": response, "cwd": cwd or self.ws})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout, "")
        self.assertEqual(p.stderr, "")

    def rows(self):
        if not os.path.exists(self.path):
            return []
        with open(self.path) as f:
            lines = f.read().splitlines()
        out = []
        for ln in lines[4:]:
            m = ROW.match(ln)
            self.assertIsNotNone(m, ln)
            out.append(m.groups())
        return out

    def test_smartsheet_write(self):
        self.fire("mcp__claude_ai_Smartsheet__add_rows", {"sheet_id": 12345, "rows": [{"cells": [1]}, {"cells": [2]}]})
        self.fire("mcp__x__update_column", {"sheetId": "99"})
        self.fire("mcp__x__execute_sql_write", {"sheet_id": "7"})
        self.assertEqual(self.rows(), [("Smartsheet add_rows", "12345", "2 rows"),
                                       ("Smartsheet update_column", "99", ""),
                                       ("Smartsheet execute_sql_write", "7", "")])
        with open(self.path) as f:
            self.assertTrue(f.read().startswith(HEADER))
        self.fire("mcp__x__get_sheet", {"sheet_id": 1})
        self.fire("mcp__x__delete_rows", {"sheet_id": 1})
        self.assertEqual(len(self.rows()), 3)

    def test_outlook_draft_never_logs_body(self):
        self.fire("mcp__o__outlook_create_draft", {"subject": "Status", "body": "SECRET BODY TEXT",
                                                  "to": ["a@example.com", {"emailAddress": {"address": "b@example.com", "name": "Bee"}}],
                                                  "cc": "c@example.com, a@example.com"})
        self.fire("mcp__o__outlook_create_reply_draft", {"comment": "SECRET", "to": []})
        self.fire("mcp__o__outlook_create_reply_all_draft", {"subject": "Re"})
        self.assertEqual(self.rows(), [("Outlook draft", "Status", "a@example.com, b@example.com, c@example.com"),
                                       ("Outlook draft", "", ""), ("Outlook draft", "Re", "")])
        with open(self.path) as f:
            self.assertNotIn("SECRET", f.read())

    def test_lucid(self):
        self.fire("mcp__l__lucid_create_diagram_from_specification", {"title": "Order flow", "spec": "..."})
        self.fire("mcp__l__lucid_update_document", {"document_id": "abc-123"})
        self.fire("mcp__l__lucid_get_document", {"document_id": "abc-123"})
        self.assertEqual(self.rows(), [("Lucid lucid_create_diagram_from_specification", "Order flow", ""),
                                       ("Lucid lucid_update_document", "abc-123", "")])

    def test_deliverable_saved_logs_stdout_path(self):
        cmd = 'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deliver.py" place --src x.docx --dest-dir "Acme/Phase One"'
        self.fire("Bash", {"command": cmd}, {"stdout": "warning: voice\n/c/Clients/Acme/Phase One/SDD.docx\n", "stderr": ""})
        self.fire("Bash", {"command": cmd}, "/c/Clients/Acme/Other.docx\n")
        self.fire("Bash", {"command": cmd}, {"output": "/c/Clients/Acme/Third.docx"})
        self.fire("Bash", {"command": cmd}, {"stdout": ""})
        self.fire("Bash", {"command": "python3 deliver.py find --client Acme"}, {"stdout": "/c/Clients/Acme\n"})
        self.assertEqual(self.rows(), [("Deliverable saved", "/c/Clients/Acme/Phase One/SDD.docx", ""),
                                       ("Deliverable saved", "/c/Clients/Acme/Other.docx", ""),
                                       ("Deliverable saved", "/c/Clients/Acme/Third.docx", "")])

    def test_git_commit_and_push(self):
        repo = os.path.join(self.ws, "my-repo")
        self.fire("Bash", {"command": 'git commit -m "feat: add thing | piped"'}, {"stdout": "ok"}, cwd=repo)
        self.fire("Bash", {"command": 'git add -A && git commit -am "second"'}, {"stdout": "ok"}, cwd=repo)
        self.fire("Bash", {"command": "git push -u origin feature/x"}, {"stdout": ""}, cwd=repo)
        self.fire("Bash", {"command": 'git -C /somewhere/other-repo commit --message="third"'}, None, cwd=repo)
        self.fire("Bash", {"command": "git status"}, {"stdout": ""}, cwd=repo)
        self.fire("Bash", {"command": 'echo "git commit -m nope"'}, {"stdout": ""}, cwd=repo)
        self.assertEqual(self.rows(), [("Git commit", "my-repo", "feat: add thing   piped"),
                                       ("Git commit", "my-repo", "second"),
                                       ("Git push", "my-repo", "-u origin feature/x"),
                                       ("Git commit", "other-repo", "third")])

    def test_github_review_rows(self):
        repo = os.path.join(self.ws, "my-repo")
        self.fire("Bash", {"command": "python3 ${CLAUDE_PLUGIN_ROOT}/scripts/pr_review.py submit acme/app 12 --event APPROVE --pick 1,3,5"}, {"stdout": ""}, cwd=repo)
        self.fire("Bash", {"command": "python3 pr_review.py submit acme/app 13 --event comment --pick 2 --dry-run"}, {"stdout": ""}, cwd=repo)
        self.fire("Bash", {"command": "python3 pr_review.py fetch acme/app 13"}, {"stdout": ""}, cwd=repo)
        self.fire("Bash", {"command": 'gh pr review 7 --request-changes -b "SECRET BODY"'}, {"stdout": ""}, cwd=repo)
        self.fire("Bash", {"command": 'gh pr review 8 --approve -R acme/other'}, {"stdout": ""}, cwd=repo)
        self.fire("Bash", {"command": 'gh -R acme/other pr comment 9 --body "SECRET BODY"'}, {"stdout": ""}, cwd=repo)
        self.fire("Bash", {"command": 'gh pr comment 10 -b "SECRET BODY"'}, {"stdout": ""}, cwd=repo)
        self.fire("Bash", {"command": "gh pr view 7"}, {"stdout": ""}, cwd=repo)
        self.assertEqual(self.rows(), [("GitHub review", "acme/app#12", "APPROVE, 3 picked"),
                                       ("GitHub review", "my-repo#7", "--request-changes"),
                                       ("GitHub review", "acme/other#8", "--approve"),
                                       ("GitHub comment", "acme/other#9", ""),
                                       ("GitHub comment", "my-repo#10", "")])
        with open(self.path) as f:
            self.assertNotIn("SECRET", f.read())

    def test_dev_package(self):
        self.fire("Bash", {"command": 'perl "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-zip.pl" create "/pkg dir" "/dl/My Pkg.zip" --require a.docx'}, {"stdout": ""})
        self.fire("Bash", {"command": "perl zypheryon-zip.pl list /dl/x.zip"}, {"stdout": ""})
        self.assertEqual(self.rows(), [("Dev package", "/dl/My Pkg.zip", "")])

    def test_workspace_context_write(self):
        for tool, rel in (("Write", "clients/acme/decisions.md"), ("Edit", "knowledge/pattern.md"),
                          ("Write", "standards/voice.md"), ("Edit", "team/jane-doe.md"), ("Write", "internal/meetings.md")):
            self.fire(tool, {"file_path": os.path.join(self.ws, rel)})
        self.fire("Write", {"file_path": os.path.join(self.ws, "notes.md")})
        self.fire("Write", {"file_path": os.path.join(self.ws, "state-shared", "meetings", "jane-doe.md")})
        self.fire("Write", {"file_path": "/elsewhere/clients/acme/x.md"})
        self.fire("Edit", {"file_path": "clients/acme/client.md"}, cwd=self.ws)
        self.assertEqual(self.rows(), [("Workspace write", "clients/acme/decisions.md", "Write"),
                                       ("Workspace write", "knowledge/pattern.md", "Edit"),
                                       ("Workspace write", "standards/voice.md", "Write"),
                                       ("Workspace write", "team/jane-doe.md", "Edit"),
                                       ("Workspace write", "internal/meetings.md", "Write"),
                                       ("Workspace write", "clients/acme/client.md", "Edit")])

    def test_non_events_write_nothing(self):
        self.fire("Bash", {"command": "ls -la"}, {"stdout": "x"})
        self.fire("Read", {"file_path": os.path.join(self.ws, "clients", "acme", "client.md")})
        self.fire("mcp__x__get_sheet", {"sheet_id": 1})
        self.assertFalse(os.path.exists(self.dir))

    def test_sanitize_and_cap(self):
        self.fire("mcp__o__outlook_create_draft", {"subject": "line1\nline2 | pipe\r\n" + "x" * 300})
        (action, target, detail), = self.rows()
        self.assertTrue(target.startswith("line1 line2   pipe"))
        self.assertEqual(len(target), 200)
        self.assertNotIn("|", target)
        with open(self.path) as f:
            lines = f.read().splitlines()
        self.assertEqual(len(lines), 5)

    def test_header_once_and_month_file_name(self):
        for _ in range(3):
            self.fire("mcp__x__add_rows", {"sheet_id": 1, "rows": []})
        with open(self.path) as f:
            text = f.read()
        self.assertEqual(text.count("# Atlas audit"), 1)
        self.assertEqual(text.count("| Time | Action"), 1)
        self.assertEqual(len(text.splitlines()), 7)
        self.assertEqual(os.listdir(self.dir), ["jane-doe-%s.md" % self.month])
        self.assertRegex(os.path.basename(self.path), r"^jane-doe-\d{4}-\d{2}\.md$")

    def test_slug_from_profile_file_name(self):
        with open(os.path.join(self.world[1], "config.json"), "w") as f:
            json.dump({"workspace": self.ws, "profile": "team/other-person.md"}, f)
        self.fire("mcp__x__add_rows", {"sheet_id": 1})
        self.assertEqual(os.listdir(self.dir), ["other-person-%s.md" % self.month])

    def test_failures_exit_zero_silent(self):
        for raw in ("", "not json", "[]", "null", json.dumps({"tool_name": "Bash"}),
                    json.dumps({"tool_name": "Bash", "tool_input": {"command": 5}}),
                    json.dumps({"tool_name": 5, "tool_input": {}}),
                    json.dumps({"tool_name": "mcp__x__add_rows", "tool_input": []})):
            p = run(self.env, None, raw=raw)
            self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""), raw)
        env = dict(self.env, ATLAS_HOME=os.path.join(self.world[1], "nothing"))
        p = run(env, {"tool_name": "mcp__x__add_rows", "tool_input": {"sheet_id": 1}})
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))

    def test_unwritable_dir_exit_zero_silent(self):
        os.makedirs(self.dir)
        os.chmod(self.dir, stat.S_IRUSR | stat.S_IXUSR)
        self.addCleanup(os.chmod, self.dir, stat.S_IRWXU)
        p = run(self.env, {"tool_name": "mcp__x__add_rows", "tool_input": {"sheet_id": 1}})
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))
        self.assertEqual(os.listdir(self.dir), [])

    def test_workspace_is_a_file_exit_zero_silent(self):
        with open(os.path.join(self.ws, "state-shared"), "w") as f:
            f.write("a file where a folder should be")
        p = run(self.env, {"tool_name": "mcp__x__add_rows", "tool_input": {"sheet_id": 1}})
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))


if __name__ == "__main__":
    unittest.main()
