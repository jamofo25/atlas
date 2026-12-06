import json, os, subprocess, sys, unittest

import support

SCRIPT = os.path.join(support.SCRIPTS, "guard_clients.py")


def hook(env, payload, raw=None):
    data = raw if raw is not None else json.dumps(payload)
    p = subprocess.run([sys.executable, SCRIPT], input=data, capture_output=True, text=True, env=env)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)["hookSpecificOutput"] if p.stdout.strip() else None


class Guard(unittest.TestCase):
    def setUp(self):
        self.world = support.make_world()
        self.addCleanup(self.world[0].cleanup)
        self.env = self.world[3]
        self.root = support.add_clients_root(self.world, folders=("Acme Industries/Phase One", "Globex/Sub Folder (old)"))
        self.existing = os.path.join(self.root, "Acme Industries", "Phase One", "SDD.docx")
        with open(self.existing, "w") as f:
            f.write("x")
        self.outside = os.path.join(os.path.dirname(self.world[2]), "elsewhere", "a.md")

    def tool(self, name, path, key="file_path"):
        return hook(self.env, {"tool_name": name, "tool_input": {key: path}, "cwd": self.world[2]})

    def bash(self, cmd, cwd=None):
        return hook(self.env, {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": cwd or self.world[2]})

    def assertKind(self, out, kind, text=None):
        self.assertIsNotNone(out)
        self.assertEqual(out["hookEventName"], "PreToolUse")
        self.assertEqual(out["permissionDecision"], kind)
        if text:
            self.assertIn(text, out["permissionDecisionReason"])

    def test_write_new_file_existing_dir(self):
        self.assertIsNone(self.tool("Write", os.path.join(self.root, "Acme Industries", "Phase One", "New.docx")))

    def test_write_missing_dir_asks(self):
        out = self.tool("Write", os.path.join(self.root, "Acme Industries", "Brand New", "Deep", "x.md"))
        self.assertKind(out, "ask", "creates a new folder")
        self.assertIn(os.path.join("Acme Industries", "Brand New"), out["permissionDecisionReason"])

    def test_write_over_existing_asks(self):
        self.assertKind(self.tool("Write", self.existing), "ask", "overwrites")

    def test_edit_existing_asks(self):
        self.assertKind(self.tool("Edit", self.existing), "ask", "edits")
        self.assertKind(self.tool("NotebookEdit", self.existing, "notebook_path"), "ask")

    def test_edit_missing_file_no_output(self):
        self.assertIsNone(self.tool("Edit", os.path.join(self.root, "Globex", "nope.md")))

    def test_outside_root_no_output(self):
        self.assertIsNone(self.tool("Write", self.outside))
        self.assertIsNone(self.tool("Edit", self.outside))

    def test_relative_path_uses_cwd(self):
        out = hook(self.env, {"tool_name": "Write", "tool_input": {"file_path": "SDD.docx"},
                              "cwd": os.path.dirname(self.existing)})
        self.assertKind(out, "ask")

    def test_symlink_into_root_is_caught(self):
        link = os.path.join(os.path.dirname(self.world[2]), "link")
        os.symlink(os.path.dirname(self.existing), link)
        self.assertKind(self.tool("Write", os.path.join(link, "SDD.docx")), "ask")

    def test_spaces_and_parens(self):
        p = os.path.join(self.root, "Globex", "Sub Folder (old)", "a b.md")
        self.assertIsNone(self.tool("Write", p))
        self.assertKind(self.tool("Write", os.path.join(self.root, "Globex", "Sub Folder (new)", "a b.md")), "ask")

    def test_bash_delete_denied(self):
        q = '"%s"' % os.path.join(self.root, "Acme Industries", "Phase One", "SDD.docx")
        for cmd in ("rm " + q, "rm -rf " + q, "rmdir " + q, "unlink " + q, "trash " + q,
                    "ls && rm -f " + q, "sudo rm " + q, "find %s -name x -delete" % q,
                    "find %s -exec rm {} ;" % q, "bash -c 'rm %s'" % q, "FOO=1 rm " + q):
            self.assertKind(self.bash(cmd), "deny", "never deletes")

    def test_bash_delete_with_escaped_spaces_and_cloudstorage(self):
        cmd = "rm ~/Library/CloudStorage/sync client-Org/General\\ -\\ Org/Clients/Acme/x.docx"
        self.assertKind(self.bash(cmd), "deny")

    def test_bash_ask_commands(self):
        base = os.path.join(self.root, "Acme Industries")
        for cmd in ('mkdir "%s/New Folder"' % base, "mkdir -p '%s/A/B'" % base, 'mv "%s/a" "%s/b"' % (base, base),
                    'cp /tmp/a.docx "%s/Phase One/"' % base, "ditto src '%s'" % base, 'rsync -a src/ "%s/"' % base):
            self.assertKind(self.bash(cmd), "ask")
        self.assertIn("New Folder", self.bash('mkdir "%s/New Folder"' % base)["permissionDecisionReason"])

    def test_bash_deliver(self):
        d = "python3 /plugin/scripts/deliver.py"
        self.assertIsNone(self.bash(d + ' place --src /tmp/a.docx --dest-dir "Acme Industries/Phase One"'))
        self.assertIsNone(self.bash(d + ' place --src /tmp/a.docx --dest-dir "%s/Acme Industries"' % self.root))
        self.assertIsNone(self.bash(d + ' find --client Acme'))
        out = self.bash(d + ' place --src /tmp/a.docx --dest-dir "Acme Industries/New" --create-dir')
        self.assertKind(out, "ask", "creates a new folder")
        self.assertIn("Acme Industries/New", out["permissionDecisionReason"])
        self.assertKind(self.bash("python3 -I deliver.py place --src a --dest-dir 'X Y' --create-dir"), "ask")

    def test_deliver_replace_asks(self):
        d = "python3 /plugin/scripts/deliver.py"
        out = self.bash(d + ' place --src /tmp/a.docx --dest-dir "Acme Industries/Phase One" --replace')
        self.assertKind(out, "ask", "replaces an existing file")
        self.assertIsNone(self.bash(d + ' place --src /tmp/a.docx --dest-dir "Acme Industries/Phase One"'))

    def test_bash_not_touching_root(self):
        self.assertIsNone(self.bash("rm -rf /tmp/some/dir"))
        self.assertIsNone(self.bash("mkdir /tmp/x && cp a b"))
        self.assertIsNone(self.bash("git status"))

    def test_bash_reading_root_is_fine(self):
        self.assertIsNone(self.bash('ls "%s"' % self.root))
        self.assertIsNone(self.bash('cat "%s"' % self.existing))
        self.assertIsNone(self.bash('echo rm "%s"' % self.root))

    def test_bash_cwd_inside_root(self):
        self.assertKind(self.bash("rm SDD.docx", cwd=os.path.dirname(self.existing)), "deny")
        self.assertIsNone(self.bash("ls", cwd=os.path.dirname(self.existing)))

    def test_bash_realpath_named(self):
        link = os.path.join(os.path.dirname(self.world[2]), "rootlink")
        os.symlink(self.root, link)
        real = os.path.realpath(self.root)
        self.assertKind(self.bash("rm %s/x" % real.replace(" ", "\\ ")), "deny")

    def test_create_dir_with_shell_metacharacters_in_quoted_dest(self):
        for dest in ("A&E Conveyor Systems/Phase One/Design", "X/Design (old)/new", "X/a;b/new", "X/a|b/new"):
            cmd = f'python3 "/p/scripts/deliver.py" place --src a.docx --dest-dir "{dest}" --create-dir'
            self.assertKind(self.bash(cmd), "ask", "creates a new folder")

    def test_create_dir_abbreviation_asks(self):
        self.assertKind(self.bash('python3 /p/scripts/deliver.py place --src a.docx --dest-dir "X/new" --create'), "ask")

    def test_quoted_separator_does_not_hide_rm(self):
        self.assertKind(self.bash(f'rm "{self.root}/A&E Conveyor Systems/f.docx"'), "deny")
        self.assertKind(self.bash(f'echo ok && rm -f "{self.root}/Globex/Sub Folder (old)/x.md"'), "deny")

    def test_shell_writes_into_root_ask(self):
        target = f'"{self.existing}"'
        for cmd in (f"echo hi > {target}", f"echo hi >> {target}", f"echo hi | tee {target}",
                    f"sed -i '' s/a/b/ {target}", f"truncate -s 0 {target}", f"touch {target}",
                    f"curl -o {target} https://example.invalid", f"python3 -c \"open({target!r})\" {target}",
                    f"cat <<EOF > {target}\nx\nEOF"):
            self.assertKind(self.bash(cmd), "ask", None)

    def test_newline_separated_commands(self):
        self.assertKind(self.bash(f'ls\nrm "{self.existing}"'), "deny")

    def test_plain_place_still_allowed(self):
        self.assertIsNone(self.bash('python3 /p/scripts/deliver.py place --src a.docx --dest-dir "A&E Conveyor Systems/Phase One"'))

    def test_malformed_input(self):
        for raw in ("", "not json", "[]", '{"tool_name": "Write"}', '{"tool_name": "Write", "tool_input": []}',
                    '{"tool_name": "Bash", "tool_input": {"command": 5}}'):
            self.assertIsNone(hook(self.env, None, raw=raw), raw)

    def test_other_tools_ignored(self):
        self.assertIsNone(hook(self.env, {"tool_name": "Read", "tool_input": {"file_path": self.existing}}))

    def test_root_unset_no_output(self):
        env = dict(self.env)
        with open(os.path.join(self.world[1], "config.json"), "w") as f:
            json.dump({"workspace": self.world[2]}, f)
        self.assertIsNone(hook(env, {"tool_name": "Write", "tool_input": {"file_path": self.existing}}))
        self.assertIsNone(hook(env, {"tool_name": "Bash", "tool_input": {"command": "rm %s" % self.existing}}))
        self.assertIsNone(hook(env, {"tool_name": "Bash", "tool_input": {"command": "python3 deliver.py place --create-dir"}}))


class HooksJson(unittest.TestCase):
    def test_registered(self):
        path = os.path.join(os.path.dirname(support.SCRIPTS), "hooks", "hooks.json")
        with open(path) as f:
            cfg = json.load(f)
        entries = [e for e in cfg["hooks"]["PreToolUse"] if "guard_clients.py" in json.dumps(e)]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["matcher"], "Write|Edit|NotebookEdit|Bash")
        self.assertEqual(entries[0]["hooks"][0]["timeout"], 15)
        self.assertTrue(os.path.isfile(os.path.join(support.SCRIPTS, "guard_clients.py")))


if __name__ == "__main__":
    unittest.main()
