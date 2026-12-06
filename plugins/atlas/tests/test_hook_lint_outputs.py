import json, os, subprocess, sys, tempfile, unittest, zipfile

import support

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "hook_lint_outputs.py")
KEY = "sk-ant-" + "api03-abcDEF123456"
DASH = "bad — dash"
SIG = ("<p><b>Jane Doe<br>214.555.0100 | <a href=\"mailto:jane.doe@example.com\">"
       "jane.doe@example.com</a><br>"
       "<a href=\"https://example.com/book\">Book time with Jane Doe</a></b></p>")
M365 = "mcp__00000000-fake-uuid-0000-000000000000__"


ENV = {}


def run(payload, env=None):
    return subprocess.run([sys.executable, SCRIPT], input=json.dumps(payload), capture_output=True, text=True,
                          env=env or ENV)


def post(path, tool="Write"):
    return run({"hook_event_name": "PostToolUse", "tool_name": tool, "tool_input": {"file_path": path}})


def pre(tool, body):
    return run({"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {"body": body}})


def make_docx(path, text):
    xml = "<w:document><w:body><w:p><w:r><w:t>%s</w:t></w:r></w:p></w:body></w:document>" % text
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)


class Hook(unittest.TestCase):
    def setUp(self):
        self.world = support.make_world()
        self.addCleanup(self.world[0].cleanup)
        ENV.clear()
        ENV.update(self.world[3])
        self.d = self.world[2]
        self.out = os.path.join(self.d, "clients", "acme", "projects", "p1", "outputs")
        self.out2 = os.path.join(self.d, "clients", "acme", "outputs")
        os.makedirs(self.out)
        os.makedirs(self.out2)

    def w(self, folder, name, text):
        p = os.path.join(folder, name)
        if name.endswith(".docx"):
            make_docx(p, text)
        else:
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
        return p

    def test_md_warn(self):
        p = post(self.w(self.out, "a.md", DASH))
        self.assertEqual(p.returncode, 0)
        j = json.loads(p.stdout)["hookSpecificOutput"]
        self.assertEqual(j["hookEventName"], "PostToolUse")
        self.assertIn("LINT WARNINGS", j["additionalContext"])

    def test_client_level_outputs_and_edit(self):
        p = post(self.w(self.out2, "a.txt", DASH), "Edit")
        self.assertIn("LINT WARNINGS", p.stdout)

    def test_md_clean(self):
        p = post(self.w(self.out, "a.md", "All good here."))
        self.assertEqual((p.returncode, p.stdout), (0, ""))

    def test_md_secret_blocks(self):
        p = post(self.w(self.out, "a.md", "key " + KEY))
        self.assertEqual(p.returncode, 2)
        self.assertIn("Remove the secret now", p.stderr)
        self.assertNotIn("abcDEF123456", p.stderr)

    def test_docx(self):
        self.assertIn("LINT WARNINGS", post(self.w(self.out, "a.docx", DASH)).stdout)
        self.assertEqual(post(self.w(self.out, "b.docx", "token = " + "Zx9Qw8Er7Ty6Ui5")).returncode, 2)
        self.assertEqual(post(self.w(self.out, "c.docx", "Fine text")).stdout, "")

    def test_other_path_ignored(self):
        p = post(self.w(self.d, "a.md", DASH + KEY))
        self.assertEqual((p.returncode, p.stdout), (0, ""))
        self.assertEqual(post(os.path.join(self.out, "missing.md")).returncode, 0)

    def test_draft_warn_block_clean(self):
        for t in ("outlook_create_draft", "outlook_create_reply_draft", "outlook_create_reply_all_draft"):
            p = pre(M365 + t, "<p>Hi, " + DASH + "</p>" + SIG)
            self.assertEqual(p.returncode, 0)
            j = json.loads(p.stdout)["hookSpecificOutput"]
            self.assertEqual(j["hookEventName"], "PreToolUse")
            self.assertEqual(pre(M365 + t, "<p>Use " + KEY + "</p>").returncode, 2)
            self.assertEqual(pre(M365 + t, "<p>Hi Sam.</p>" + SIG).stdout, "")

    def test_send_mail_is_not_a_draft_tool(self):
        self.assertEqual(pre(M365 + "outlook_send_mail", "<p>Use " + KEY + "</p>").returncode, 0)

    def test_any_server_prefix(self):
        self.assertEqual(pre("mcp__m365__outlook_create_draft", "<p>Use " + KEY + "</p>").returncode, 2)

    def test_signature_comes_from_profile(self):
        # A signature for a different person is not skipped, so its banned phrase is flagged.
        other = SIG.replace("Jane Doe", "Sam Roe")
        bad = other.replace("Book time with Sam Roe", "Book time with Sam Roe, hope this helps")
        self.assertIn("LINT WARNINGS", pre(M365 + "outlook_create_draft", "<p>Hi.</p>" + bad).stdout)
        good = SIG.replace("Book time with Jane Doe", "Book time with Jane Doe, hope this helps")
        self.assertEqual(pre(M365 + "outlook_create_draft", "<p>Hi.</p>" + good).stdout, "")

    def test_no_profile_skips_no_lines(self):
        home = os.path.join(self.d, "emptyhome")
        os.makedirs(home)
        env = dict(self.world[3], ATLAS_HOME=home)
        bad = SIG.replace("Book time with Jane Doe", "Book time with Jane Doe, hope this helps")
        p = run({"hook_event_name": "PreToolUse", "tool_name": M365 + "outlook_create_draft",
                 "tool_input": {"body": "<p>Hi.</p>" + bad}}, env)
        self.assertIn("LINT WARNINGS", p.stdout)

    def test_internal_overlap_in_output_file(self):
        out = self.out2
        leak = "The sponsor privately told us the budget is capped at forty hours this quarter and no more."
        p = post(self.w(out, "recap.md", "Recap.\n" + leak))
        self.assertEqual(p.returncode, 0)
        self.assertIn("INTERNAL OVERLAP", p.stdout)
        clean = post(self.w(out, "ok.md", "Recap of the call with new dates."))
        self.assertEqual(clean.stdout, "")

    def test_internal_overlap_in_draft_names_client(self):
        leak = "the sponsor privately told us the budget is capped at forty hours this quarter"
        p = pre(M365 + "outlook_create_draft", "<p>Hi Acme team, " + leak + ".</p>" + SIG)
        self.assertEqual(p.returncode, 0)
        self.assertIn("INTERNAL OVERLAP", p.stdout)
        p = pre(M365 + "outlook_create_draft", "<p>Hi team, " + leak + ".</p>" + SIG)
        self.assertEqual(p.stdout, "")

    def test_other_tool_and_bad_input(self):
        self.assertEqual(pre(M365 + "outlook_email_search", DASH + KEY).returncode, 0)
        p = subprocess.run([sys.executable, SCRIPT], input="not json", capture_output=True, text=True, env=ENV)
        self.assertEqual(p.returncode, 0)


if __name__ == "__main__":
    unittest.main()
