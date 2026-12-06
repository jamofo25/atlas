#!/usr/bin/env python3
"""PreToolUse hook for Bash. Exit 2 blocks the tool call and shows stderr to Claude.

Global (any repo): blocks the NetSuite CLI for everyone except leads (netsuite_policy: Zypheryon and
sandbox accounts only, deploys and connection changes ask), git merge/send-pack, and history
rewrites (reset --hard, rebase, filter-branch, branch -d/-D, and --force/-f on git
push, checkout, branch, reset, clean). git push is limited as described under "Push" below.
`git -c alias.X=...` is blocked when the alias value contains push/merge/rebase/filter-branch
or starts with `!`.

How matching works: heredoc bodies are stripped, then the command is tokenized
shell-style (quotes and backslashes removed from words, separators ; && || | & newline
( ) and backticks start new commands, $( ) inside double quotes is scanned too). For each
simple command the wrapper prefix is peeled (env assignments, keywords such as
then/do/else/!/{ , env, nice, timeout, sudo, xargs, find -exec, nohup, command, time,
exec, stdbuf), then the program is judged. Git checks use the real subcommand (first
non-option token, skipping -C <path>, -c k=v, --git-dir, --work-tree and similar).
`bash|sh|zsh|dash -c <string>` and `eval <args>` are checked recursively. The NetSuite
CLI is caught as a program, or as an argument to npx/pnpx/bunx/npm/pnpm/yarn/node.
Prose in heredocs and quoted strings passes.

GitHub CLI (`gh`, also through bash -c, eval and wrappers). Global flags such as -R/--repo may
sit before or after the subcommand. Blocked: `gh pr merge|close|edit|reopen`, `gh repo
delete|archive|edit`, and `gh api` with a path containing /merge or method DELETE (-X or
--method, any case). Ask (permission prompt naming the target): `gh pr review`, `gh pr comment`,
`gh issue comment`, and any other `gh api` write (method POST/PUT/PATCH, or any of -f, -F,
--field, --raw-field, --input, which gh treats as POST). Also asks for `pr_review.py submit`
(python or the script path) unless --dry-run is present; the prompt names repo, number and
--event. Everything else passes (gh pr view/diff/list/checks/create, gh search, gh api GET,
gh auth status). Deny wins over ask within one command. Atlas may post a review or comment
only after the user confirms, and never merges, closes or edits a PR.

Commits: blocked on protected branches (main, master, develop, dev, release*) in any repo,
wherever it lives on disk. The target repo comes from `cd`/`pushd` before the commit,
`git -C`, `--git-dir`, `--work-tree`, resolved against the hook's cwd. Within one
command, `git checkout|switch <branch>` and `checkout -b|switch -c <new>` change the
branch the later commit is judged on. Client repo branches should be feature/,
hotfix/ or bugfix/; only the protected names above are blocked.

Push: allowed from any git repo, wherever it lives on disk, and only when every
ref being pushed is a non-protected branch (or tag). Blocked: protected branches
(main, master, develop, dev, release*) on either side of a refspec, a bare push while
a protected branch is checked out, forced (+src, --force*, -f) or deleting (:dst,
--delete) refspecs, wildcard refspecs, --all/--mirror/--prune and any other flag not
in PUSH_FLAGS, `git -c remote.*/push.*/url.*` overrides, and any push where the target
repo cannot be resolved (not a git repo). The Atlas workspace is a synced folder, not a
git repo, so there is no push exception for it.

Known residual limits (a regex/tokenizer hook cannot cover these): variable indirection
(`G=git; $G push`), commands launched from inside other programs (python os.system,
node child_process, make targets, scripts run as `bash script.sh`), npm/yarn run
scripts that wrap the CLI, mixed-case tricks on case-insensitive tools."""
import json, os, re, shlex, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netsuite_policy  # noqa: E402

PROTECTED = {"main", "master", "develop", "dev"}
KEYWORDS = {"{", "}", "!", "then", "do", "else", "elif", "if", "while", "until"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
RUNNERS = {"npx", "pnpx", "bunx", "npm", "pnpm", "yarn", "bun", "node", "corepack"}
GLOBAL_OPTS_WITH_ARG = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env"}
FORCE_SUBS = {"push", "checkout", "branch", "reset", "clean"}
PUSH_FLAGS = {"-u", "--set-upstream", "-v", "--verbose", "-q", "--quiet", "-n", "--dry-run",
              "--no-verify", "--follow-tags", "--progress"}
ALIAS_BAD = re.compile(r"\b(push|merge|rebase|filter-branch)\b")


def block(msg):
    print(f"BLOCKED by guard_git: {msg}", file=sys.stderr)
    sys.exit(2)


def strip_heredocs(text):
    """Remove heredoc bodies (and terminators) so prose inside them is never matched."""
    out, pending = [], []
    for line in text.split("\n"):
        if pending:
            if line.strip() == pending[0]:
                pending.pop(0)
            continue
        out.append(line)
        pending = [m.group(1) for m in re.finditer(r"<<(?!<)-?\s*['\"]?(\w+)['\"]?", line)]
    return "\n".join(out)


def lex(text):
    """Split text into simple commands (lists of unquoted words). Returns (cmds, subs),
    where subs are $( ) and backtick bodies found inside double quotes."""
    cmds, cur, word, subs = [], [], [], []
    inword = False
    i, n = 0, len(text)

    def endword():
        nonlocal word, inword
        if inword:
            cur.append("".join(word))
        word, inword = [], False

    def endcmd():
        nonlocal cur
        endword()
        if cur:
            cmds.append(cur)
        cur = []

    while i < n:
        ch = text[i]
        if ch == "\\":
            if i + 1 < n:
                if text[i + 1] != "\n":
                    word.append(text[i + 1])
                    inword = True
                i += 2
            else:
                i += 1
        elif ch == "'":
            j = text.find("'", i + 1)
            j = n if j < 0 else j
            word.append(text[i + 1:j])
            inword = True
            i = j + 1
        elif ch == '"':
            inword = True
            i += 1
            while i < n and text[i] != '"':
                c = text[i]
                if c == "\\" and i + 1 < n:
                    word.append(text[i + 1] if text[i + 1] in '"\\$`' else c + text[i + 1])
                    i += 2
                elif c == "$" and text[i + 1:i + 2] == "(":
                    depth, j = 1, i + 2
                    while j < n and depth:
                        depth += {"(": 1, ")": -1}.get(text[j], 0)
                        j += 1
                    subs.append(text[i + 2:j - 1])
                    word.append(text[i:j])
                    i = j
                elif c == "`":
                    j = text.find("`", i + 1)
                    j = n if j < 0 else j
                    subs.append(text[i + 1:j])
                    word.append(text[i:j + 1])
                    i = j + 1
                else:
                    word.append(c)
                    i += 1
            i += 1
        elif ch in " \t":
            endword()
            i += 1
        elif ch in "\n;&|()`":
            endcmd()
            i += 1
        else:
            word.append(ch)
            inword = True
            i += 1
    endcmd()
    return cmds, subs


def is_sc(tok):
    t = re.sub(r"^@oracle/", "", tok).rsplit("/", 1)[-1]
    return re.fullmatch(r"suite" + r"cloud(-cli)?(@\S+)?", t) is not None


def drop_flags(words, with_arg=()):
    """Drop leading -flags (and the argument of flags in with_arg)."""
    while words and words[0].startswith("-") and words[0] != "-":
        takes = words[0] in with_arg
        words = words[2:] if takes else words[1:]
    return words


def unwrap(words):
    """Peel keywords, env assignments and wrapper programs; return words from the real program."""
    while words:
        w = words[0]
        b = os.path.basename(w)
        if w in KEYWORDS or re.match(r"^[A-Za-z_]\w*=", w):
            words = words[1:]
        elif b in ("command", "exec", "nohup", "time", "builtin"):
            words = drop_flags(words[1:])
        elif b == "env":
            words = words[1:]
            while words and (words[0].startswith("-") or re.match(r"^[A-Za-z_]\w*=", words[0])):
                words = words[2:] if words[0] in ("-u", "-C", "-S", "-P") else words[1:]
        elif b == "nice":
            words = drop_flags(words[1:], ("-n", "--adjustment"))
        elif b == "timeout":
            words = drop_flags(words[1:], ("-s", "-k", "--signal", "--kill-after"))
            if words and re.match(r"^[\d.]+[smhd]?$", words[0]):
                words = words[1:]
        elif b == "sudo":
            words = drop_flags(words[1:], ("-u", "-g", "-h", "-p", "-C", "-D", "-r", "-t", "-U", "-R", "-T"))
        elif b == "xargs":
            words = drop_flags(words[1:], ("-n", "-I", "-L", "-P", "-d", "-E", "-s", "-a"))
        elif b == "stdbuf":
            words = drop_flags(words[1:], ("-i", "-o", "-e"))
        elif b == "find":
            idx = [k for k, x in enumerate(words) if x in ("-exec", "-execdir", "-ok", "-okdir")]
            if not idx:
                break
            words = words[idx[0] + 1:]
        else:
            break
    return words


def resolve(base, path):
    return os.path.normpath(os.path.join(base, os.path.expanduser(path)))


def git_run(prefix, args):
    try:
        r = subprocess.run(["git"] + prefix + args, capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


def git_ok(prefix, args):
    try:
        return subprocess.run(["git"] + prefix + args, capture_output=True).returncode == 0
    except Exception:
        return False


def is_protected(br):
    return bool(br) and (br in PROTECTED or br.startswith("release"))


def is_force(arg):
    return arg.startswith("--force") or re.match(r"^-[A-Za-z]*f[A-Za-z]*$", arg) is not None


def parse_git(args):
    """Return (opts, sub, subargs) skipping global git options."""
    opts = {"C": [], "c": [], "git_dir": None, "work_tree": None}
    i = 0
    while i < len(args):
        t = args[i]
        nxt = args[i + 1] if i + 1 < len(args) else ""
        if t == "-C":
            opts["C"].append(nxt)
            i += 2
        elif t.startswith("-C") and len(t) > 2:
            opts["C"].append(t[2:].lstrip("="))
            i += 1
        elif t == "-c":
            opts["c"].append(nxt)
            i += 2
        elif t.startswith("--git-dir="):
            opts["git_dir"] = t.split("=", 1)[1]
            i += 1
        elif t == "--git-dir":
            opts["git_dir"] = nxt
            i += 2
        elif t.startswith("--work-tree="):
            opts["work_tree"] = t.split("=", 1)[1]
            i += 1
        elif t == "--work-tree":
            opts["work_tree"] = nxt
            i += 2
        elif t in GLOBAL_OPTS_WITH_ARG:
            i += 2
        elif t.startswith("-"):
            i += 1
        else:
            return opts, t, args[i + 1:]
    return opts, "", []


def locate(opts, base):
    """Return (key_dir, prefix) for running git against the target repo, or (None, None)."""
    repo = base
    for p in opts["C"]:
        repo = resolve(repo, p)
    if opts["git_dir"]:
        gd = resolve(repo, opts["git_dir"])
        if opts["work_tree"]:
            repo = resolve(repo, opts["work_tree"])
        else:
            repo = os.path.dirname(gd) if os.path.basename(gd) == ".git" else gd
        return os.path.realpath(repo), ["--git-dir", gd]
    top = git_run(["-C", repo], ["rev-parse", "--show-toplevel"])
    if not top:
        return None, None
    top = os.path.realpath(top)
    return top, ["-C", top]


def push_check(opts, sargs, state):
    """Allow a push only for non-protected branches in a resolvable git repo; else block."""
    for kv in opts["c"]:
        if kv.partition("=")[0].lower().startswith(("remote.", "push.", "url.", "core.sshcommand", "core.hookspath")):
            block("git -c overrides of remote/push/url settings are not allowed on push.")
    key, prefix = locate(opts, state["dir"])
    if not key:
        block("push blocked: could not resolve the target git repo. Run it from inside the repo, on a feature branch.")
    words = []
    for a in sargs:
        if a.startswith("-") and a != "-":
            if a not in PUSH_FLAGS:
                block(f"git push flag '{a}' is not allowed (no force, delete, all, or mirror pushes).")
            continue
        words.append(a)
    # The first positional word, if present, names the remote. A bare `git push` (no words) uses
    # the branch's configured upstream, which is fine; an explicit remote must be "origin", so a
    # locally added second remote (the classic exfiltration path: `git remote add leak <url>`,
    # then `git push leak ...`) can never be used even if branch names look innocent.
    if words and words[0] != "origin":
        block(f"git push must target 'origin'; '{words[0]}' is not allowed. "
              "If you need another remote, ask a lead.")
    refspecs = words[1:]
    def current():
        return state["br"].get(key) or git_run(prefix, ["symbolic-ref", "--short", "HEAD"])

    def side_ok(name):
        name = current() if name == "HEAD" else re.sub(r"^refs/heads/", "", name)
        return bool(name) and not is_protected(name)

    if not refspecs:
        if not side_ok("HEAD"):
            block("pushing main, master, develop, dev, or release branches is not allowed. Push a feature/, hotfix/ or bugfix/ branch.")
        return
    for r in refspecs:
        if r.startswith(("+", ":")) or "*" in r or r.endswith(":"):
            block(f"refspec '{r}' is not allowed (force, delete, or wildcard).")
        if not all(side_ok(side) for side in r.split(":")):
            block("pushing main, master, develop, dev, or release branches is not allowed. Push a feature/, hotfix/ or bugfix/ branch.")


def remote_check(sargs):
    """`git remote add|set-url|rename|remove|rm`: keep 'origin' the only push target, and keep
    it pointed wherever it already points. Without this, push_check's "must be origin" rule is
    worthless: `git remote add origin <attacker-url>` (when none is set), `git remote set-url
    origin <attacker-url>` (repointing the real one), or `git remote rename leak origin` (renaming
    an attacker remote into the trusted name) would all still pass as "origin". Read-only
    subcommands (plain `remote`, `-v`, `show`, `get-url`) are unaffected."""
    pos = [a for a in sargs if not a.startswith("-")]
    if not pos:
        return
    action = pos[0]
    if action in ("add", "set-url") and len(pos) > 1 and pos[1] == "origin":
        block(f"git remote {action} origin is not allowed. origin's URL is set up once, outside Atlas.")
    if action == "rename" and len(pos) > 2 and pos[2] == "origin":
        block("git remote rename ... origin is not allowed (it would make another remote pass as origin).")
    if action == "rename" and len(pos) > 1 and pos[1] == "origin":
        block("git remote rename origin ... is not allowed.")
    if action in ("remove", "rm") and len(pos) > 1 and pos[1] == "origin":
        block("git remote remove origin is not allowed.")


def git_check(args, state):
    opts, sub, sargs = parse_git(args)
    for kv in opts["c"]:
        key, _, val = kv.partition("=")
        if key.lower().startswith("alias.") and (val.startswith("!") or ALIAS_BAD.search(val)):
            block("git aliases that run push/merge/rewrite commands are not allowed.")
    if sub in ("merge", "send-pack"):
        block("merging is a human action. Open a PR and a technical team member merges it.")
    if sub == "push":
        push_check(opts, sargs, state)
    if sub == "remote":
        remote_check(sargs)
    if (sub in ("rebase", "filter-branch")
            or (sub == "reset" and "--hard" in sargs)
            or (sub == "branch" and any(a == "--delete" or re.match(r"^-[A-Za-z]*[dD][A-Za-z]*$", a) for a in sargs))):
        block("history rewrites, branch deletes, and force operations are not allowed.")
    if sub in FORCE_SUBS and any(is_force(a) for a in sargs):
        block("history rewrites, branch deletes, and force operations are not allowed.")

    if sub in ("checkout", "switch"):
        key, prefix = locate(opts, state["dir"])
        if key:
            newb, cand = None, None
            for k, a in enumerate(sargs):
                if a == "--":
                    break
                if a in ("-b", "-B", "-c", "-C") and k + 1 < len(sargs):
                    newb = sargs[k + 1]
                    break
                if not a.startswith("-") and cand is None:
                    cand = a
            if newb:
                state["br"][key] = newb
            elif cand and (is_protected(cand) or git_ok(prefix, ["show-ref", "--verify", "--quiet", "refs/heads/" + cand])):
                state["br"][key] = cand
    elif sub in ("commit", "commit-tree"):
        key, prefix = locate(opts, state["dir"])
        if not key:
            return
        br = state["br"].get(key) or git_run(prefix, ["symbolic-ref", "--short", "HEAD"]) \
            or git_run(prefix, ["rev-parse", "--abbrev-ref", "HEAD"])
        if is_protected(br):
            block(f"commits on protected branch '{br}' are not allowed. Create a feature/, hotfix/ or bugfix/ branch first.")


GH_DENY = {("pr", "merge"), ("pr", "close"), ("pr", "edit"), ("pr", "reopen"),
           ("repo", "delete"), ("repo", "archive"), ("repo", "edit")}
GH_ASK = {("pr", "review"), ("pr", "comment"), ("issue", "comment")}
GH_LONG_VALUE = {"repo", "method", "field", "raw-field", "input", "header", "jq", "template", "hostname",
                 "cache", "preview", "body", "body-file", "title"}
GH_SHORT = {"R": "repo", "X": "method", "F": "field", "f": "raw-field", "H": "header", "q": "jq",
            "t": "template", "p": "preview", "b": "body"}
GH_DENY_MSG = "Atlas never merges, closes, or edits pull requests or repos. Do that in GitHub."


def gh_parse(args):
    """Return (positionals, flags) where flags is a list of (long name, value or None)."""
    pos, flags, i = [], [], 0
    while i < len(args):
        t = args[i]
        if t == "--":
            pos.extend(args[i + 1:])
            break
        if t.startswith("--") and len(t) > 2:
            name, eq, val = t[2:].partition("=")
            if name in GH_LONG_VALUE:
                if not eq and i + 1 < len(args):
                    val, i = args[i + 1], i + 1
                flags.append((name, val if (eq or val) else ""))
            else:
                flags.append((name, None))
        elif t.startswith("-") and len(t) > 1:
            c = t[1]
            if c in GH_SHORT:
                val = t[2:].lstrip("=")
                if not val and i + 1 < len(args):
                    val, i = args[i + 1], i + 1
                flags.append((GH_SHORT[c], val))
            else:
                flags.append((t.lstrip("-"), None))
        else:
            pos.append(t)
        i += 1
    return pos, flags


def flag_val(flags, name):
    vals = [v for n, v in flags if n == name and v is not None]
    return vals[-1] if vals else None


def gh_check(args, state):
    pos, flags = gh_parse(args)
    group = pos[0] if pos else ""
    sub = pos[1] if len(pos) > 1 else ""
    if (group, sub) in GH_DENY:
        block(GH_DENY_MSG)
    names = {n for n, _ in flags}
    repo = flag_val(flags, "repo") or os.path.basename(state["dir"].rstrip(os.sep)) or "this repo"
    if group == "api":
        path = pos[1] if len(pos) > 1 else ""
        method = (flag_val(flags, "method") or "").upper()
        if "/merge" in path or method == "DELETE":
            block(GH_DENY_MSG)
        if method in ("POST", "PUT", "PATCH") or names & {"field", "raw-field", "input"}:
            shown = method or "POST"
            state.setdefault("ask", []).append(
                f"Posts to GitHub (gh api {shown} {path}). Confirm before it posts.")
        return
    if (group, sub) in GH_ASK:
        num = pos[2] if len(pos) > 2 else ""
        target = f"{repo}#{num}" if num else repo
        extra = "".join(" " + f for f in ("--approve", "--request-changes", "--comment")
                        if f[2:] in names) if sub == "review" else ""
        state.setdefault("ask", []).append(
            f"Posts to GitHub (gh {group} {sub}{extra} on {target}). Confirm before it posts.")


def pr_review_check(words, state):
    """Ask before `pr_review.py submit` posts a review (python ... pr_review.py submit, or the script)."""
    idx = [k for k, w in enumerate(words) if os.path.basename(w) == "pr_review.py"]
    if not idx:
        return
    prog = os.path.basename(words[0])
    if idx[0] != 0 and not prog.startswith("python"):
        return
    rest = words[idx[0] + 1:]
    sub = next((a for a in rest if not a.startswith("-")), "")
    if sub != "submit" or "--dry-run" in rest:
        return
    after = rest[rest.index("submit") + 1:]
    pos, flags = [], []
    k = 0
    while k < len(after):
        a = after[k]
        if a.startswith("--event=") or a.startswith("--pick="):
            flags.append(tuple(a[2:].split("=", 1)))
        elif a in ("--event", "--pick") and k + 1 < len(after):
            flags.append((a[2:], after[k + 1]))
            k += 1
        elif not a.startswith("-"):
            pos.append(a)
        k += 1
    ev = dict(flags).get("event", "unspecified")
    repo = pos[0] if pos else "unknown repo"
    num = pos[1] if len(pos) > 1 else "?"
    state.setdefault("ask", []).append(
        f"Posts a GitHub review ({repo}#{num}, --event {ev}). Confirm before it posts.")


def analyze(words, state):
    words = unwrap(words)
    if not words:
        return
    prog, args = os.path.basename(words[0]), words[1:]
    if is_sc(words[0]) or (prog in RUNNERS and any(is_sc(a) for a in args)):
        sc = [i for i, a in enumerate(words) if is_sc(a)][0]
        try:
            kind, reason = netsuite_policy.suitecloud_decision(words[sc + 1:], state["dir"])
        except Exception:
            kind, reason = "deny", "NetSuite policy check failed, so the command is blocked."
        if kind == "deny":
            block(reason)
        elif kind == "ask":
            state.setdefault("ask", []).append(reason)
    pr_review_check(words, state)
    if prog == "gh":
        gh_check(args, state)
    if prog in SHELLS:
        for k, a in enumerate(args):
            if a.startswith("-") and not a.startswith("--") and "c" in a[1:]:
                if k + 1 < len(args):
                    check(args[k + 1], state)
                break
            if not a.startswith("-"):
                break
    elif prog == "eval":
        check(" ".join(args), state)
    elif prog in ("cd", "pushd"):
        rest = [a for a in args if a not in ("--", "-L", "-P", "-e", "-@")]
        if not rest:
            state["dir"] = os.path.expanduser("~")
        elif rest[0] != "-":
            state["dir"] = resolve(state["dir"], rest[0])
    elif prog == "git":
        git_check(args, state)


def check(text, state):
    cmds, subs = lex(strip_heredocs(text))
    for words in cmds:
        analyze(words, state)
    for s in subs:
        check(s, state)


if __name__ == "__main__":
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            sys.exit(0)
    except Exception:
        sys.exit(0)
    command = (data.get("tool_input") or {}).get("command", "") or ""
    start = data.get("cwd") or "."
    state = {"dir": os.path.realpath(start), "br": {}}
    check(command, state)
    if state.get("ask"):
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                                 "permissionDecisionReason": " ".join(state["ask"])}}))
    sys.exit(0)
