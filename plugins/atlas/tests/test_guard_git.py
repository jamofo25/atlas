"""Tests for scripts/guard_git.py. Run: python3 tests/test_guard_git.py"""
import json, os, subprocess, sys, tempfile, unittest

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "guard_git.py")
NS_CLI = "suite" + "cloud project:deploy"


def git(repo, *args):
    subprocess.run(["git", "-C", repo] + list(args), check=True, capture_output=True)


def make_repo(path, branch):
    os.makedirs(path)
    git(path, "init", "-q")
    git(path, "symbolic-ref", "HEAD", "refs/heads/" + branch)
    git(path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "init")


class GuardGit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = os.path.realpath(cls.tmp.name)
        cls.ws = os.path.join(root, "workspace")
        cls.repos = os.path.join(root, "Repos")
        cls.other = os.path.join(root, "elsewhere")
        os.makedirs(cls.other)
        make_repo(cls.ws, "main")
        cls.home = os.path.join(root, "home")
        os.makedirs(cls.home)
        with open(os.path.join(cls.home, "config.json"), "w") as f:
            json.dump({"workspace": cls.ws, "profile": "team/x.md", "repos_dir": cls.repos}, f)
        cls.main_repo = os.path.join(cls.repos, "client-a")
        cls.feat_repo = os.path.join(cls.repos, "client-b")
        make_repo(cls.main_repo, "main")
        make_repo(cls.feat_repo, "feature/x")
        cls.out_main = os.path.join(cls.other, "client-c")
        cls.out_feat = os.path.join(cls.other, "client-d")
        make_repo(cls.out_main, "main")
        make_repo(cls.out_feat, "feature/y")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_hook(self, command, cwd=None):
        env = dict(os.environ, ATLAS_HOME=self.home)
        env.pop("CLAUDE_PROJECT_DIR", None)
        p = subprocess.run(
            [sys.executable, SCRIPT],
            input=json.dumps({"tool_input": {"command": command}, "cwd": cwd or self.other}),
            capture_output=True, text=True, env=env)
        return p.returncode

    def decide(self, command, cwd=None):
        """Return (returncode, permissionDecision or None) parsed from stdout JSON."""
        env = dict(os.environ, ATLAS_HOME=self.home)
        env.pop("CLAUDE_PROJECT_DIR", None)
        p = subprocess.run(
            [sys.executable, SCRIPT],
            input=json.dumps({"tool_input": {"command": command}, "cwd": cwd or self.other}),
            capture_output=True, text=True, env=env)
        decision, reason = None, ""
        if p.stdout.strip():
            out = json.loads(p.stdout)["hookSpecificOutput"]
            decision, reason = out["permissionDecision"], out["permissionDecisionReason"]
        self.last_reason = reason
        return p.returncode, decision

    def test_1_commit_main_under_repos(self):
        self.assertEqual(self.run_hook("git commit -m x", cwd=self.main_repo), 2)

    def test_2_commit_feature_under_repos(self):
        self.assertEqual(self.run_hook("git commit -m x", cwd=self.feat_repo), 0)

    def test_3_commit_main_outside_repos_blocked(self):
        self.assertEqual(self.run_hook("git commit -m x", cwd=self.ws), 2)
        self.assertEqual(self.run_hook("git commit -m x", cwd=self.out_main), 2)

    def test_3b_commit_feature_outside_repos(self):
        self.assertEqual(self.run_hook("git commit -m x", cwd=self.out_feat), 0)
        self.allowed("git checkout -b feature/q && git commit -m x", cwd=self.out_main)
        self.blocked("git checkout main && git commit -m x", cwd=self.out_feat)

    def test_4_push(self):
        self.assertEqual(self.run_hook("git push origin x", cwd=self.other), 2)

    def test_5_merge(self):
        self.assertEqual(self.run_hook("git merge x", cwd=self.ws), 2)

    def test_6_netsuite_cli(self):
        self.assertEqual(self.run_hook(NS_CLI), 2)

    def test_7_cd_then_commit(self):
        self.assertEqual(self.run_hook("cd %s && git commit -m x" % self.main_repo), 2)

    def test_7b_relative_cd(self):
        self.assertEqual(self.run_hook("cd client-a && git commit -m x", cwd=self.repos), 2)

    def test_7c_cd_feature_ok(self):
        self.assertEqual(self.run_hook("cd %s && git commit -m x" % self.feat_repo, cwd=self.main_repo), 0)

    def test_8_git_dash_C(self):
        self.assertEqual(self.run_hook("git -C %s commit -m x" % self.main_repo), 2)

    def test_8b_relative_dash_C(self):
        self.assertEqual(self.run_hook("git -C client-a commit -m x", cwd=self.repos), 2)

    def test_10_heredoc_prose_passes(self):
        cmd = "cat >> notes.md <<'EOF'\nmerge blocks for " + "suite" + "cloud stay global\ngit push stays blocked\nEOF"
        self.assertEqual(self.run_hook(cmd), 0)

    def test_11_echo_quoted_passes(self):
        self.assertEqual(self.run_hook('echo "git push"'), 0)

    def test_12_npx_cli_blocked(self):
        self.assertEqual(self.run_hook("npx " + NS_CLI), 2)

    def test_13_env_assignment_push_blocked(self):
        self.assertEqual(self.run_hook("FOO=1 git push"), 2)

    def test_14_chained_push_blocked(self):
        self.assertEqual(self.run_hook("ls && git push origin x"), 2)

    def test_15_heredoc_then_push_blocked(self):
        self.assertEqual(self.run_hook("cat <<EOF\nhello\nEOF\ngit push"), 2)

    def test_16_commit_message_prose_passes(self):
        self.assertEqual(self.run_hook('git commit -m "block push and merge"', cwd=self.feat_repo), 0)

    def test_17_dash_C_push_blocked(self):
        self.assertEqual(self.run_hook("git -C ../Repos/x push"), 2)

    def test_18_dash_c_merge_blocked(self):
        self.assertEqual(self.run_hook("git -c a=b merge y"), 2)

    def test_19_log_grep_passes(self):
        self.assertEqual(self.run_hook("git log --grep=merge"), 0)

    def test_20_checkout_force_blocked(self):
        self.assertEqual(self.run_hook("git checkout -f"), 2)

    def test_21_branch_force_blocked(self):
        self.assertEqual(self.run_hook("git branch -f x"), 2)

    def test_22_clean_force_blocked(self):
        self.assertEqual(self.run_hook("git clean -fd"), 2)

    def test_23_rm_force_passes(self):
        self.assertEqual(self.run_hook("rm --force tmp.txt"), 0)

    def test_24_reset_hard_blocked(self):
        self.assertEqual(self.run_hook("git --no-pager reset --hard HEAD~1"), 2)

    def test_25_branch_delete_blocked(self):
        self.assertEqual(self.run_hook("git branch -D x"), 2)

    def test_26_reset_soft_passes(self):
        self.assertEqual(self.run_hook("git reset --soft HEAD~1"), 0)

    # cycle 2: recursion, command position, unquoting, wrappers, aliases, branch tracking
    def blocked(self, cmd, cwd=None):
        self.assertEqual(self.run_hook(cmd, cwd=cwd), 2, cmd)

    def allowed(self, cmd, cwd=None):
        self.assertEqual(self.run_hook(cmd, cwd=cwd), 0, cmd)

    def test_30_shell_dash_c(self):
        for c in ["bash -c 'git push'", 'sh -lc "git push"', "zsh -ec 'ls && git merge x'",
                  "bash -c '" + NS_CLI + "'", 'eval "git push"']:
            self.blocked(c)
        self.blocked("bash -c 'git commit -m x'", cwd=self.main_repo)
        self.allowed("bash -c 'echo hi'")

    def test_31_command_position_anywhere(self):
        for c in ["echo $(git push)", "echo `git push`", "echo \"$(git push)\"", "(git push)",
                  "{ git push; }", "if true; then git push; fi", "for i in 1; do git push; done", "! git push"]:
            self.blocked(c)

    def test_32_unquote(self):
        for c in ['"git" push', "'git' push", "\\git push", '"' + "suite" + 'cloud" x', 'git "push"']:
            self.blocked(c)

    def test_33_wrappers(self):
        for c in ["env -i git push", "env -u X git push", "nice -n 5 git push", "timeout 5 git push",
                  "timeout -s KILL 5 git push", "sudo -u bob git push", "echo x | xargs -n1 git push",
                  "find . -exec git push \\;", "nohup git push", "stdbuf -oL git push",
                  "pnpm dlx " + "suite" + "cloud x", "npm x " + "suite" + "cloud", "yarn dlx " + "suite" + "cloud",
                  "npx -y @oracle/" + "suite" + "cloud-cli x", "./node_modules/.bin/" + "suite" + "cloud x"]:
            self.blocked(c)
        self.allowed("env -i ls")
        self.allowed("grep -r " + "suite" + "cloud .")

    def test_34_alias_and_send_pack(self):
        self.blocked("git -c alias.p=push p")
        self.blocked("git -c alias.x='!sh -c foo' x")
        self.blocked("git send-pack x")
        self.allowed("git -c alias.st=status st")

    def test_35_git_dir_pushd_cd_dashdash(self):
        self.blocked("git --git-dir=%s/.git --work-tree=%s commit -m x" % (self.main_repo, self.main_repo))
        self.blocked("git --git-dir %s/.git commit -m x" % self.main_repo)
        self.blocked("pushd %s && git commit -m x" % self.main_repo)
        self.blocked("cd -- %s && git commit -m x" % self.main_repo)

    def test_36_branch_tracking(self):
        self.allowed("git switch -c feature/q && git commit -m x", cwd=self.main_repo)
        self.allowed("git checkout -b hotfix/q && git commit -m x", cwd=self.main_repo)
        self.blocked("git checkout main && git commit -m x", cwd=self.feat_repo)
        self.blocked("git switch main && git commit -m x", cwd=self.feat_repo)
        self.blocked("git checkout -b feature/q && git checkout main && git commit -m x", cwd=self.feat_repo)

    def test_10_push_feature_branch_allowed(self):
        f = self.feat_repo
        for c in ["git push", "git push origin feature/x", "git push -u origin feature/x", "git push origin HEAD",
                  "git push origin feature/x:feature/x", "git push --set-upstream origin refs/heads/feature/x",
                  "git -C %s push origin feature/x" % f]:
            self.allowed(c, cwd=f if "-C" not in c else self.other)
        self.allowed("git switch -c feature/q && git push -u origin feature/q", cwd=self.main_repo)

    def test_11_push_protected_blocked(self):
        f, m = self.feat_repo, self.main_repo
        for c in ["git push origin main", "git push origin master", "git push origin develop", "git push origin release/1",
                  "git push origin HEAD:main", "git push origin feature/x:main", "git push origin refs/heads/main",
                  "git push origin main:feature/x", "git push -u origin main"]:
            self.blocked(c, cwd=f)
        self.blocked("git push", cwd=m)
        self.blocked("git push origin HEAD", cwd=m)
        self.blocked("git checkout main && git push", cwd=f)

    def test_12_push_force_delete_bulk_blocked(self):
        f = self.feat_repo
        for c in ["git push --force origin feature/x", "git push -f origin feature/x", "git push --force-with-lease",
                  "git push origin +feature/x", "git push origin :feature/x", "git push --delete origin feature/x",
                  "git push --all", "git push --mirror", "git push --prune origin", "git push origin 'refs/heads/*:refs/heads/*'",
                  "git push --receive-pack=x origin feature/x", "git push -c x", "git -c remote.origin.push=main push",
                  "git -c url.x.insteadOf=y push origin feature/x"]:
            self.blocked(c, cwd=f)

    def test_13b_push_outside_repos(self):
        o, m = self.out_feat, self.out_main
        for c in ["git push", "git push -u origin feature/y", "git push origin HEAD", "git -C %s push origin feature/y" % o]:
            self.allowed(c, cwd=o if "-C" not in c else self.feat_repo)
        self.allowed("cd %s && git push -u origin feature/y" % o, cwd=self.other)
        self.allowed("git switch -c feature/q && git push -u origin feature/q", cwd=m)
        for c in ["git push", "git push origin main", "git push origin HEAD:main", "git push --force origin feature/y",
                  "git push origin :feature/y", "git push --all"]:
            self.blocked(c, cwd=m if c in ("git push", "git push origin main") else o)
        self.blocked("git checkout main && git push", cwd=o)

    def test_13b2_push_unresolvable_repo_blocked(self):
        self.blocked("git push origin feature/x", cwd=self.other)
        self.blocked("git -C %s push origin main" % self.out_feat, cwd=self.other)

    def test_13c_no_workspace_push_exception(self):
        for c in ["git push", "git push origin main", "git push -u origin main"]:
            self.blocked(c, cwd=self.ws)

    def test_13d_push_needs_no_repos_dir_config(self):
        home2 = os.path.join(os.path.dirname(self.home), "home2")
        os.makedirs(home2)
        with open(os.path.join(home2, "config.json"), "w") as f:
            json.dump({}, f)
        env = dict(os.environ, ATLAS_HOME=home2)
        for cmd, want in [("git push -u origin feature/y", 0), ("git push origin main", 2)]:
            p = subprocess.run([sys.executable, SCRIPT], capture_output=True, text=True, env=env,
                               input=json.dumps({"tool_input": {"command": cmd}, "cwd": self.out_feat}))
            self.assertEqual(p.returncode, want, cmd)

    # GitHub CLI
    def test_40_gh_deny(self):
        for c in ["gh pr merge 3", "gh pr merge 3 --squash", "gh pr close 3", "gh pr edit 3 --title x",
                  "gh pr reopen 3", "gh repo delete o/r --yes", "gh repo archive o/r", "gh repo edit o/r",
                  "gh -R o/r pr merge 3", "gh pr merge 3 -R o/r", "gh --repo o/r pr close 3",
                  "bash -c \"gh pr merge 1\"", "eval 'gh pr merge 1'", "FOO=1 gh pr merge 1",
                  "gh api repos/o/r/pulls/1/merge -X PUT", "gh api repos/o/r/pulls/1/merge",
                  "gh api repos/o/r/git/refs/heads/x -X DELETE", "gh api repos/o/r --method delete",
                  "gh api -XDELETE repos/o/r/issues/1/comments/2", "gh api repos/o/r --method=DELETE",
                  "echo $(gh pr merge 1)"]:
            rc, dec = self.decide(c)
            self.assertEqual((rc, dec), (2, None), c)

    def test_41_gh_ask(self):
        for c in ["gh pr review 12 --approve", "gh pr review 12 --request-changes -b x", "gh pr review 12 -c -b x",
                  "gh pr comment 12 -b hi", "gh issue comment 5 --body hi", "gh -R o/r pr review 12 --approve",
                  "gh pr review 12 --approve -R o/r", "bash -c 'gh pr comment 1 -b x'",
                  "gh api repos/o/r/pulls/1/reviews -f event=APPROVE", "gh api repos/o/r/pulls/1/reviews -F x=1",
                  "gh api repos/o/r/pulls/1/reviews --field x=1", "gh api repos/o/r/x --raw-field a=b",
                  "gh api repos/o/r/x --input body.json", "gh api repos/o/r/x -X POST", "gh api repos/o/r/x --method put",
                  "gh api repos/o/r/x -X PATCH", "gh pr review 12 --approve && echo done"]:
            rc, dec = self.decide(c)
            self.assertEqual((rc, dec), (0, "ask"), c)

    def test_42_gh_ask_reason_names_target(self):
        self.decide("gh pr review 12 --approve -R o/r")
        self.assertIn("gh pr review --approve on o/r#12", self.last_reason)
        self.assertIn("Confirm before it posts", self.last_reason)
        self.decide("gh -R o/r pr comment 7 -b hi")
        self.assertIn("gh pr comment on o/r#7", self.last_reason)
        self.decide("gh pr review 3 --comment", cwd=self.feat_repo)
        self.assertIn("on client-b#3", self.last_reason)

    def test_43_gh_allow(self):
        for c in ["gh pr view 3", "gh pr diff 3", "gh pr list", "gh pr checks 3", "gh search prs foo",
                  "gh api repos/o/r/pulls/1", "gh api repos/o/r/pulls/1 -q .title", "gh api repos/o/r/pulls/1 -H 'Accept: x'",
                  "gh api repos/o/r/x -X GET", "gh pr create --title t --body b", "gh auth status",
                  "gh -R o/r pr view 3", 'echo "gh pr merge 1"', "git log --grep='gh pr merge'"]:
            rc, dec = self.decide(c)
            self.assertEqual((rc, dec), (0, None), c)

    def test_44_deny_wins_over_ask(self):
        rc, dec = self.decide("gh pr review 1 --approve && gh pr merge 1")
        self.assertEqual((rc, dec), (2, None))
        rc, dec = self.decide("gh pr merge 1 && gh pr review 1 --approve")
        self.assertEqual((rc, dec), (2, None))

    def test_45_pr_review_submit(self):
        for c in ["python3 /p/scripts/pr_review.py submit o/r 12 --event APPROVE --pick 1,3",
                  "python pr_review.py submit o/r 12 --event COMMENT --pick 1",
                  "python3 -u ${CLAUDE_PLUGIN_ROOT}/scripts/pr_review.py submit o/r 12 --event=REQUEST_CHANGES",
                  "/p/scripts/pr_review.py submit o/r 12 --event APPROVE --pick 2",
                  "bash -c 'python3 pr_review.py submit o/r 12 --event APPROVE'"]:
            rc, dec = self.decide(c)
            self.assertEqual((rc, dec), (0, "ask"), c)
        self.decide("python3 pr_review.py submit o/r 12 --event APPROVE --pick 1,3")
        for part in ("o/r#12", "APPROVE"):
            self.assertIn(part, self.last_reason)

    def test_46_pr_review_other_allowed(self):
        for c in ["python3 pr_review.py submit o/r 12 --event APPROVE --pick 1 --dry-run",
                  "python3 pr_review.py fetch o/r 12", "python3 pr_review.py list o/r",
                  "cat pr_review.py", 'echo "pr_review.py submit o/r 1"']:
            rc, dec = self.decide(c)
            self.assertEqual((rc, dec), (0, None), c)

    def test_9_non_git(self):
        self.assertEqual(self.run_hook("ls -la"), 0)

    def test_9_malformed_input_exits_clean(self):
        for raw in ("not json", "[1]", ""):
            p = subprocess.run([sys.executable, SCRIPT], input=raw, capture_output=True, text=True,
                               env=dict(os.environ, ATLAS_HOME=self.home))
            self.assertEqual(p.returncode, 0, raw)


if __name__ == "__main__":
    unittest.main(verbosity=2)
