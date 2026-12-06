import json, os, stat, subprocess, sys, unittest
from datetime import datetime, timedelta, timezone

import support

SCRIPT = os.path.join(support.SCRIPTS, "pr_review.py")

FAKE_GH = """#!%s
import json, os, sys
argv = sys.argv[1:]
data = json.load(open(os.environ["FAKE_GH_DATA"]))
entry = {"argv": argv}
if "--input" in argv:
    entry["input"] = open(argv[argv.index("--input") + 1]).read()
with open(os.environ["FAKE_GH_LOG"], "a") as f:
    f.write(json.dumps(entry) + "\\n")
def fj(v):
    print(json.dumps(v))
if argv[:2] == ["search", "prs"]:
    fj(data["search"])
elif argv[:2] == ["pr", "view"]:
    n = argv[2]
    repo = argv[argv.index("--repo") + 1]
    fields = argv[argv.index("--json") + 1]
    if fields == "headRefOid":
        fj({"headRefOid": data["head_now"]})
    elif fields.startswith("additions,deletions"):
        fj(data["ci"][repo.split("/")[1] + "#" + n])
    else:
        fj(data["meta"])
elif argv[:2] == ["pr", "diff"]:
    sys.stdout.write(data["diff"])
elif argv[0] == "api" and "/compare/" in argv[1]:
    sys.stdout.write(data["compare"])
elif argv[0] == "api" and argv[1].endswith("/reviews"):
    fj({"html_url": "https://github.com/o/r/pull/7#pullrequestreview-1"})
else:
    sys.stderr.write("unexpected gh call")
    sys.exit(1)
""" % sys.executable


def block(path, plus=1, minus=0, binary=False):
    head = f"diff --git a/{path} b/{path}\nindex 111..222 100644\n"
    if binary:
        return head + f"Binary files a/{path} and b/{path} differ\n"
    body = f"--- a/{path}\n+++ b/{path}\n@@ -1,{minus} +1,{plus} @@\n"
    return head + body + "".join(f"-old {i}\n" for i in range(minus)) + "".join(f"+new {i}\n" for i in range(plus))


def iso(days):
    return (datetime.now(timezone.utc) - timedelta(days=days, hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")


class Base(unittest.TestCase):
    def setUp(self):
        self.world = support.make_world()
        self.addCleanup(self.world[0].cleanup)
        self.home, self.env = self.world[1], dict(self.world[3])
        root = os.path.dirname(self.home)
        self.bin = os.path.join(root, "bin")
        os.makedirs(self.bin)
        gh = os.path.join(self.bin, "gh")
        with open(gh, "w") as f:
            f.write(FAKE_GH)
        os.chmod(gh, os.stat(gh).st_mode | stat.S_IXUSR)
        self.data_path = os.path.join(root, "ghdata.json")
        self.log_path = os.path.join(root, "ghlog.jsonl")
        self.env["PATH"] = self.bin + os.pathsep + self.env.get("PATH", "")
        self.env["FAKE_GH_DATA"], self.env["FAKE_GH_LOG"] = self.data_path, self.log_path
        self.env["ATLAS_CLAUDE_SETTINGS"] = os.path.join(root, "settings.json")
        self.env.pop("CLAUDE_PLUGIN_ROOT", None)
        self.data = {"head_now": "bbb", "meta": self.meta("bbb"), "diff": "", "compare": "", "search": [], "ci": {}}
        self.wd = os.path.join(self.home, "work", "pr", "myrepo-7")

    def meta(self, head, title="MRD-444 fix thing", branch="feature/MRD_555-x"):
        return {"number": 7, "title": title, "body": "ticket mrd 1234", "author": {"login": "dev"},
                "headRefName": branch, "headRefOid": head, "baseRefName": "main",
                "createdAt": iso(2), "url": "https://github.com/o/myrepo/pull/7",
                "additions": 1, "deletions": 0, "files": []}

    def run_cmd(self, *args):
        with open(self.data_path, "w") as f:
            json.dump(self.data, f)
        return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, env=self.env)

    def calls(self):
        if not os.path.exists(self.log_path):
            return []
        with open(self.log_path) as f:
            return [json.loads(l) for l in f if l.strip()]

    def write_wd(self, name, text):
        os.makedirs(self.wd, exist_ok=True)
        with open(os.path.join(self.wd, name), "w") as f:
            f.write(text)


class Queue(Base):
    def setUp(self):
        super().setUp()
        def pr(repo, n, title, days, login):
            return {"repository": {"nameWithOwner": "meridian-consulting/" + repo, "name": repo},
                    "number": n, "title": title, "author": {"login": login}, "createdAt": iso(days),
                    "url": f"https://github.com/meridian-consulting/{repo}/pull/{n}"}
        self.data["search"] = [pr("new", 2, "MRD-012 newer", 3, "ann"), pr("old", 9, "older thing", 40, "bob")]
        self.data["ci"] = {
            "new#2": {"additions": 10, "deletions": 2, "changedFiles": 3, "headRefName": "feature/MRD-0777",
                      "statusCheckRollup": [{"conclusion": "SUCCESS"}, {"conclusion": "FAILURE"}]},
            "old#9": {"additions": 1, "deletions": 1, "changedFiles": 1, "headRefName": "x", "statusCheckRollup": []},
        }

    def test_sorted_oldest_first_with_fields(self):
        p = self.run_cmd("queue", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        rows = json.loads(p.stdout)
        self.assertEqual([r["pr"] for r in rows], ["old#9", "new#2"])
        self.assertEqual(rows[0]["age_days"], 40)
        self.assertTrue(rows[0]["stale"])
        self.assertFalse(rows[1]["stale"])
        self.assertEqual(rows[0]["ci"], "none")
        self.assertEqual(rows[1]["ci"], "FAILURE")
        self.assertEqual(rows[1]["mrd"], ["MRD-0012", "MRD-0777"])
        self.assertEqual((rows[1]["files"], rows[1]["additions"], rows[1]["deletions"]), (3, 10, 2))

    def test_ci_pending_and_success(self):
        self.data["ci"]["new#2"]["statusCheckRollup"] = [{"conclusion": "SUCCESS"}, {"status": "IN_PROGRESS", "conclusion": ""}]
        self.data["ci"]["old#9"]["statusCheckRollup"] = [{"conclusion": "SUCCESS"}, {"state": "SUCCESS"}]
        rows = json.loads(self.run_cmd("queue", "--json").stdout)
        self.assertEqual([r["ci"] for r in rows], ["SUCCESS", "PENDING"])

    def test_table_and_count(self):
        p = self.run_cmd("queue")
        self.assertIn("| old#9 |", p.stdout)
        self.assertLess(p.stdout.index("old#9"), p.stdout.index("new#2"))
        p = self.run_cmd("queue", "--count")
        self.assertEqual(p.stdout.strip(), "Reviews: 2 waiting, oldest old#9 (40 days)")
        self.data["search"] = []
        self.assertEqual(self.run_cmd("queue", "--count").stdout.strip(), "Reviews: none waiting")

    def test_search_args(self):
        self.run_cmd("queue", "--owner", "Acme")
        first = self.calls()[0]["argv"]
        self.assertEqual(first[:2], ["search", "prs"])
        self.assertIn("--review-requested=@me", first)
        self.assertEqual(first[first.index("--owner") + 1], "Acme")


class Fetch(Base):
    def fetch(self, *extra):
        p = self.run_cmd("fetch", "myrepo", "7", *extra)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_skips_and_counts(self):
        self.data["diff"] = "".join([
            block("src/a.js", plus=3, minus=1), block("vendor/lib.js", plus=50), block("node_modules/x/i.js"),
            block("dist/o.js"), block("app.min.js"), block("a.map"), block("package-lock.json", plus=99),
            block("yarn.lock"), block("logo.png", binary=True), block("doc.pdf"), block("data.bin", binary=True),
            block("src/b.ts", plus=2)])
        out = self.fetch()
        self.assertEqual(out["files_kept"], ["src/a.js", "src/b.ts"])
        self.assertEqual(len(out["files_skipped"]), 10)
        self.assertEqual(out["changed_lines"], 6)
        self.assertEqual(out["chunks"], [])
        self.assertEqual(out["head_sha"], "bbb")
        self.assertIsNone(out["incremental_from"])
        self.assertEqual(out["mrd"], ["MRD-0444", "MRD-0555", "MRD-1234"])
        self.assertEqual(out["work_dir"], self.wd)
        with open(os.path.join(self.wd, "diff.patch")) as f:
            patch = f.read()
        self.assertIn("src/a.js", patch)
        self.assertNotIn("vendor/", patch)
        self.assertTrue(os.path.exists(os.path.join(self.wd, "meta.json")))
        self.assertEqual(self.calls()[1]["argv"][:2], ["pr", "diff"])

    def test_chunking(self):
        self.data["diff"] = "".join(block(f"src/f{i}.js", plus=400) for i in range(7))
        out = self.fetch()
        self.assertEqual(out["changed_lines"], 2800)
        self.assertEqual(len(out["chunks"]), 2)
        total = 0
        for c in out["chunks"]:
            with open(c) as f:
                total += f.read().count("diff --git")
        self.assertEqual(total, 7)
        self.data["diff"] = "".join(block(f"src/f{i}.js", plus=400) for i in range(20))
        out = self.fetch()
        self.assertEqual(len(out["chunks"]), 3)
        self.assertEqual(sorted(os.path.basename(c) for c in out["chunks"]), ["chunk-1.patch", "chunk-2.patch", "chunk-3.patch"])

    def test_small_diff_clears_old_chunks(self):
        self.write_wd("chunk-1.patch", "stale")
        self.data["diff"] = block("src/a.js")
        self.fetch()
        self.assertFalse(os.path.exists(os.path.join(self.wd, "chunk-1.patch")))

    def test_over_5000_keeps_logic_only(self):
        self.data["diff"] = (block("src/big.js", plus=3000) + block("src/Objects/customrecord_x.xml", plus=1500)
                             + block("docs/readme.md", plus=800) + block("config/other.json", plus=900)
                             + block("src/Objects/o.json", plus=10))
        out = self.fetch()
        self.assertEqual(out["files_kept"], ["src/big.js", "src/Objects/customrecord_x.xml", "src/Objects/o.json"])
        self.assertEqual(out["not_reviewed"], ["docs/readme.md", "config/other.json"])
        self.assertEqual(out["changed_lines"], 4510)
        self.assertEqual(len(out["chunks"]), 3)

    def test_incremental_compare(self):
        self.write_wd("findings.json", json.dumps({"head_sha": "aaa", "reviewed_sha": "aaa", "findings": []}))
        self.data["compare"] = block("src/new.js", plus=4)
        self.data["diff"] = block("src/full.js", plus=9)
        out = self.fetch()
        self.assertEqual(out["incremental_from"], "aaa")
        self.assertEqual(out["files_kept"], ["src/new.js"])
        api = [c["argv"] for c in self.calls() if c["argv"][0] == "api"]
        self.assertEqual(api[0][1], "repos/meridian-consulting/myrepo/compare/aaa...bbb")
        self.assertIn("Accept: application/vnd.github.v3.diff", api[0])

    def test_same_sha_uses_full_diff(self):
        self.write_wd("findings.json", json.dumps({"reviewed_sha": "bbb", "findings": []}))
        self.data["diff"] = block("src/full.js")
        self.assertIsNone(self.fetch()["incremental_from"])

    def test_url_and_owner_forms(self):
        self.data["diff"] = block("src/a.js")
        p = self.run_cmd("fetch", "https://github.com/Foo/myrepo/pull/7")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.calls()[0]["argv"][self.calls()[0]["argv"].index("--repo") + 1], "Foo/myrepo")
        self.assertEqual(self.run_cmd("fetch", "myrepo", "x").returncode, 2)
        self.assertEqual(self.run_cmd("fetch", "../evil", "7").returncode, 2)

    def test_gh_missing(self):
        self.env["PATH"] = os.path.dirname(sys.executable) if os.path.dirname(sys.executable) != self.bin else ""
        os.remove(os.path.join(self.bin, "gh"))
        p = self.run_cmd("fetch", "myrepo", "7")
        self.assertEqual(p.returncode, 3)


class Mrd(Base):
    def test_normalize_and_dedupe(self):
        p = self.run_cmd("mrd", "Fix mrd-444, MRD_0444 and MRD 12345 plus Mrd.99 mrd777")
        self.assertEqual(p.stdout.split(), ["MRD-0444", "MRD-12345", "MRD-0777"])

    def test_none(self):
        self.assertEqual(self.run_cmd("mrd", "nothing here").stdout, "")


class Slice(Base):
    CONV = """# Conventions

## 0. Rules
zero text

## 2. Naming
two text

## 3. Types
three text

### 3.1 Sub
three one

## 4. Searches
four text

## 5. Records
five text

## 6. Errors
six text

## 8. Integrations
eight text

## 9. Client
nine text

## 10. Quality
ten intro

### 10.3 VC
ten three

### 10.4 Checklist
ten four

### 10.5 Other
ten five

## 11. Hard rules
eleven text
"""

    def setUp(self):
        super().setUp()
        self.conv = os.path.join(os.path.dirname(self.home), "conv.md")
        with open(self.conv, "w") as f:
            f.write(self.CONV)

    def slice(self, diff):
        self.write_wd("diff.patch", diff)
        p = self.run_cmd("slice", "myrepo", "7", "--conventions", self.conv)
        self.assertEqual(p.returncode, 0, p.stderr)
        lines = p.stdout.splitlines()
        with open(lines[0]) as f:
            return lines, f.read()

    def test_always_sections(self):
        lines, text = self.slice("+const x = 1;\n")
        self.assertEqual(lines[0], os.path.join(self.wd, "conventions-slice.md"))
        self.assertIn("sections: 3, 6, 10.4, 11", lines[2])
        for want in ("three text", "three one", "six text", "ten four", "eleven text"):
            self.assertIn(want, text)
        for no in ("zero text", "two text", "four text", "five text", "eight text", "nine text", "ten three", "ten five", "ten intro"):
            self.assertNotIn(no, text)
        self.assertEqual(lines[1], f"bytes: {len(text.encode())}")

    def test_conditional_sections(self):
        lines, text = self.slice("new file mode 100644\n+search.create({})\n+record.load()\n+import N/https\n+pageInit\n")
        self.assertIn("sections: 2, 3, 4, 5, 6, 8, 9, 10.4, 11", lines[2])
        self.assertLess(text.index("two text"), text.index("three text"))
        self.assertLess(text.index("eight text"), text.index("ten four"))

    def test_each_trigger_alone(self):
        for needle, sec in (("runSuiteQL", "4"), ("record.submitFields", "5"), ("RESTlet", "8"), ("fieldChanged", "9")):
            lines, _ = self.slice(f"+{needle}\n")
            order = ["3", "4", "5", "6", "8", "9", "10.4", "11"]
            want = [x for x in order if x in {"3", "6", "10.4", "11", sec}]
            self.assertEqual(lines[2], "sections: " + ", ".join(want))

    def test_missing_conventions_exit_4(self):
        self.write_wd("diff.patch", "x")
        p = self.run_cmd("slice", "myrepo", "7", "--conventions", "/nonexistent/conv.md")
        self.assertEqual(p.returncode, 4)

    def test_default_conventions_path_is_plugin_file(self):
        self.write_wd("diff.patch", "+x\n")
        p = self.run_cmd("slice", "myrepo", "7")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("sections:", p.stdout)


class SpecPath(Base):
    def test_hit_and_miss(self):
        doc = os.path.join(os.path.dirname(self.home), "spec.docx")
        with open(doc, "w") as f:
            f.write("x")
        os.utime(doc, (1700000000, 1700000000))
        p = self.run_cmd("spec-path", "mrd 444", doc)
        want = os.path.join(self.home, "work", "spec", "MRD-0444-1700000000.md")
        self.assertEqual(p.stdout.splitlines(), [want, "miss"])
        os.makedirs(os.path.dirname(want), exist_ok=True)
        with open(want, "w") as f:
            f.write("cached")
        self.assertEqual(self.run_cmd("spec-path", "MRD-0444", doc).stdout.splitlines(), [want, "hit"])

    def test_missing_doc(self):
        self.assertEqual(self.run_cmd("spec-path", "MRD-0444", "/nonexistent/x.docx").returncode, 4)


class Submit(Base):
    def setUp(self):
        super().setUp()
        self.write_wd("meta.json", json.dumps(self.meta("bbb")))
        self.findings = {"head_sha": "bbb", "reviewed_sha": None, "findings": [
            {"id": 1, "path": "src/x.js", "line": 42, "severity": "Fix", "source": "6.2", "comment": "Log it", "suggestion": None},
            {"id": 3, "path": "src/y.js", "line": 7, "severity": "Nit", "source": "1.2", "comment": "Rename", "suggestion": "const a = 1;"},
            {"id": 6, "path": "src/z.js", "line": 9, "lens": "Gaps", "severity": "Must fix", "source": "6.4", "comment": "No retry path", "suggestion": None},
            {"id": 5, "path": None, "line": None, "severity": "Question", "source": "3.1", "comment": "Why a scheduled script?", "suggestion": None},
        ]}
        self.write_wd("findings.json", json.dumps(self.findings))

    def submit(self, *extra, event="REQUEST_CHANGES"):
        return self.run_cmd("submit", "myrepo", "7", "--event", event, *extra)

    def posted(self):
        return [c for c in self.calls() if c["argv"][0] == "api" and "--input" in c["argv"]]

    def test_payload(self):
        body = os.path.join(os.path.dirname(self.home), "body.md")
        with open(body, "w") as f:
            f.write("Overall notes.\n")
        edits = os.path.join(os.path.dirname(self.home), "edits.json")
        with open(edits, "w") as f:
            json.dump({"3": "Rename it please"}, f)
        p = self.submit("--pick", "1,3,5", "--body-file", body, "--edits-file", edits)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.strip(), "https://github.com/o/r/pull/7#pullrequestreview-1")
        posts = self.posted()
        self.assertEqual(len(posts), 1)
        argv = posts[0]["argv"]
        self.assertEqual(argv[1], "repos/meridian-consulting/myrepo/pulls/7/reviews")
        self.assertEqual(argv[argv.index("--method") + 1], "POST")
        payload = json.loads(posts[0]["input"])
        self.assertEqual((payload["commit_id"], payload["event"]), ("bbb", "REQUEST_CHANGES"))
        self.assertEqual(payload["comments"][0], {"path": "src/x.js", "line": 42, "side": "RIGHT", "body": "**Fix** (6.2): Log it"})
        self.assertEqual(payload["comments"][1]["body"], "**Nit** (1.2): Rename it please\n\n```suggestion\nconst a = 1;\n```")
        self.assertEqual(len(payload["comments"]), 2)
        p2 = self.submit("--pick", "6", "--dry-run")
        self.assertEqual(json.loads(p2.stdout)["comments"][0]["body"], "**Gaps: Must fix**: No retry path")
        self.assertEqual(payload["body"], "Overall notes.\n\n- **Question** (3.1): Why a scheduled script?")
        with open(os.path.join(self.wd, "findings.json")) as f:
            self.assertEqual(json.load(f)["reviewed_sha"], "bbb")

    def test_dry_run_posts_nothing(self):
        p = self.submit("--pick", "1", "--dry-run", event="comment")
        self.assertEqual(p.returncode, 0, p.stderr)
        payload = json.loads(p.stdout)
        self.assertEqual(payload["event"], "COMMENT")
        self.assertEqual(payload["body"], "")
        self.assertEqual(self.posted(), [])
        with open(os.path.join(self.wd, "findings.json")) as f:
            self.assertIsNone(json.load(f)["reviewed_sha"])

    def test_invalid_event(self):
        for ev in ("MERGE", "merge", "DISMISS", "PENDING"):
            self.assertEqual(self.submit("--pick", "1", event=ev).returncode, 2, ev)
        self.assertEqual(self.calls(), [])

    def test_unknown_pick(self):
        p = self.submit("--pick", "1,99")
        self.assertEqual(p.returncode, 2)
        self.assertEqual(self.posted(), [])

    def test_head_moved(self):
        self.data["head_now"] = "ccc"
        p = self.submit("--pick", "1")
        self.assertEqual(p.returncode, 5)
        self.assertIn("fetch", p.stderr)
        self.assertEqual(self.posted(), [])

    def test_approve_without_picks(self):
        p = self.submit(event="APPROVE")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(self.posted()[0]["input"])["event"], "APPROVE")

    def test_missing_work_files(self):
        os.remove(os.path.join(self.wd, "findings.json"))
        self.assertEqual(self.submit("--pick", "1").returncode, 4)

    def test_no_gh_call_ever_merges(self):
        self.submit("--pick", "1,3,5")
        self.data["head_now"] = "zzz"
        self.submit("--pick", "1")
        self.data["diff"] = block("src/a.js")
        self.run_cmd("fetch", "myrepo", "7")
        self.run_cmd("queue", "--json")
        self.assertTrue(self.calls())
        for c in self.calls():
            self.assertFalse(any("merge" in a.lower() for a in c["argv"]), c)
        with open(SCRIPT) as f:
            src = f.read().lower()
        self.assertNotIn("/merge", src)
        self.assertNotIn('"merge"', src)


if __name__ == "__main__":
    unittest.main()
