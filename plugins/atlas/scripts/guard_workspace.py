#!/usr/bin/env python3
"""PreToolUse hook that keeps Atlas out of the paths people must control.

  <workspace>/team/roles.md        only leads change roles, in the shared drive
  <workspace>/state-shared/audit/  written only by the audit hook (audit_log.py)
  ~/.atlas/config.json            changed only by `atlas_config.py init`
  ~/.claude.json                   the Claude account file (role checks depend on it)

Output is the PreToolUse hookSpecificOutput JSON (permissionDecision deny). Reading is allowed.
With malformed input, this prints nothing and exits 0. With no workspace configured only the two
account/config files are protected.

Write, Edit, NotebookEdit: the target path is compared after realpath (case-folded on macOS and
Windows).

Bash: every simple command is judged with shell quoting honored (guard_clients.segments). The judge
tracks the working directory (the hook's cwd, then cd/pushd), in-command VAR=value assignments,
$VAR, ~, braces and globs. It denies:
  - a redirect (> >> &> and friends) whose target is protected;
  - writers (tee, touch, mv, cp, rm, ln, truncate, mkdir, sed -i, dd, patch, install, ditto, rsync,
    curl -o/-O, wget, unzip, tar x, cpio -i, git checkout/restore/clean/..., find -delete/-exec
    writer, xargs writer, awk with a print redirect) that name a protected path. For cp, rsync,
    install and ditto only the destination counts, so reading roles.md stays allowed;
  - destructive operations (rm, rmdir, mv, find -delete, rsync --delete, recursive cp or rsync,
    tar x and unzip destinations, git writers) on a protected ancestor: the workspace root, its
    parent folders, team/, state-shared/ and the ~/.atlas folder;
  - interpreters (python, perl, ruby, node, osascript, swift, ...) whose command text mentions a
    protected path in any letter case, and inline or stdin interpreters while the working directory
    is inside audit/ or team/.
Residual risks (documented, not blocked): paths built at runtime by shell variables or globs that
are not set in the same command, scripts that only name the path inside the file, string splitting
such as 'roles'+'.md' inside an interpreter, and anything a person does outside Atlas."""
import glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atlas_config  # noqa: E402
from guard_clients import segments, SHELLS, REDIRECTS, WRAPPERS, decision, inside  # noqa: E402

ROLES_REASON = "Only leads change roles, in the shared drive."
AUDIT_REASON = "Atlas audit logs are written only by the audit hook."
CONFIG_REASON = "Atlas settings and the Claude account file change only through setup."
REASONS = {"roles": ROLES_REASON, "audit": AUDIT_REASON, "config": CONFIG_REASON, "claude": CONFIG_REASON}

CASEFOLD = sys.platform in ("darwin", "win32")

DESTROY = {"rm", "rmdir", "unlink", "shred", "trash", "srm"}
COPYISH = {"cp", "ditto", "rsync", "install", "scp"}
PLAIN_WRITERS = {"ln", "tee", "touch", "truncate", "mkdir", "patch", "chmod", "chown", "chgrp", "chflags",
                 "xattr", "dd", "sponge", "mkfifo", "mknod", "split", "csplit",
                 # Text editors that can write a named file non-interactively; treated as plain writers
                 # because the file to edit is a plain positional argument, same as `touch` or `tee`.
                 "vim", "vi", "nvi", "ex", "ed", "nano", "pico", "micro", "joe"}
AWKS = {"awk", "gawk", "nawk", "mawk"}
GIT_WRITERS = {"checkout", "restore", "clean", "reset", "stash", "apply", "am", "merge", "pull", "rebase", "revert",
               "cherry-pick", "switch", "rm", "mv", "checkout-index", "read-tree"}
INTERP_RE = re.compile(r"^(python[\d.]*|pypy[\d.]*|perl|ruby|node|nodejs|deno|bun|php|osascript|swift|lua|tclsh)$")
DESTRUCTIVE_XARGS = DESTROY | {"mv", "tee", "truncate", "dd", "ln", "sh", "bash", "zsh", "dash", "ksh"}
CURL_WRITE_FLAGS = {"-o", "-O", "-D", "-c", "-J", "--output", "--remote-name", "--remote-name-all", "--dump-header",
                    "--cookie-jar", "--trace", "--trace-ascii", "--output-dir", "--stderr"}
CURL_CWD_FLAGS = {"-O", "-J", "--remote-name", "--remote-name-all"}
GLOB_RE = re.compile(r"[*?\[]")
ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
REDIR_RE = re.compile(r"^(\d*>{1,2}&?|&>>?|>\|)$")
SHELL_C_RE = re.compile(r"^-[A-Za-z]*c[A-Za-z]*$")


def nc(path):
    return path.lower() if CASEFOLD else path


def expand_vars(text, variables):
    def rep(m):
        name = m.group(1) or m.group(2)
        if name in variables:
            return variables[name]
        return os.environ.get(name, m.group(0))
    return re.sub(r"\$(?:\{(\w+)\}|(\w+))", rep, text)


def braces(text, limit=64):
    m = re.search(r"\{([^{}]*,[^{}]*)\}", text)
    if not m:
        return [text]
    out = []
    for alt in m.group(1).split(","):
        out += braces(text[:m.start()] + alt + text[m.end():], limit)
        if len(out) > limit:
            break
    return out[:limit]


def pieces(tok):
    """Strings inside a token that may be paths: the token, or the value glued to a flag or key."""
    if tok.startswith("-"):
        if tok.startswith("--"):
            return [tok.split("=", 1)[1]] if "=" in tok else []
        if len(tok) > 2 and tok[1] in "oCdDPtfO" and ("/" in tok[2:] or "." in tok[2:]):
            return [tok[2:]]
        return []
    out = [tok]
    m = re.match(r"^[A-Za-z_]\w*=(.+)$", tok)
    if m:
        out.append(m.group(1))
    return out


class Paths:
    """The protected set. Kinds: roles, audit, config, claude."""

    def __init__(self, ws):
        self.files, self.trees, self.anc = [], [], {}
        self.token_markers, self.text_markers = [], []
        self.team = None
        self.audit = None

        def add_file(kind, path):
            self.files.append((kind, nc(os.path.realpath(path))))

        cfg = atlas_config.config_path()
        add_file("config", cfg)
        for cj in {os.path.expanduser("~/.claude.json"), atlas_config.claude_json_path()}:
            add_file("claude", cj)
            self.token_markers.append((cj.lower(), "claude"))
        self.token_markers += [(cfg.lower(), "config"), (".atlas/config.json", "config"), (".claude.json", "claude")]
        home = os.path.realpath(atlas_config.atlas_home())
        self.anc[nc(home)] = "config"
        if ws:
            wr = os.path.realpath(ws)
            add_file("roles", os.path.join(wr, "team", "roles.md"))
            self.team = nc(os.path.realpath(os.path.join(wr, "team")))
            self.audit = nc(os.path.realpath(os.path.join(wr, "state-shared", "audit")))
            self.trees.append(("audit", self.audit))
            self.anc[nc(wr)] = "roles"
            self.anc[self.team] = "roles"
            self.anc[nc(os.path.realpath(os.path.join(wr, "state-shared")))] = "audit"
            user_home = nc(os.path.realpath(os.path.expanduser("~")))
            parent = os.path.dirname(wr)
            while parent and parent != os.path.dirname(parent) and nc(parent) != user_home:
                self.anc[nc(parent)] = "roles"
                parent = os.path.dirname(parent)
            for base in {ws, wr}:
                self.token_markers.append((os.path.join(base, "team", "roles.md").lower(), "roles"))
                self.token_markers.append((os.path.join(base, "state-shared", "audit").lower(), "audit"))
            self.token_markers += [("team/roles.md", "roles"), ("state-shared/audit", "audit")]
        self.text_markers = list(self.token_markers)
        if ws:
            self.text_markers.append(("roles.md", "roles"))

    def kind_real(self, real, ancestors=False):
        r = nc(real)
        for kind, f in self.files:
            if r == f:
                return kind
        for kind, t in self.trees:
            if inside(r, t):
                return kind
        if ancestors and r in self.anc:
            return self.anc[r]
        return None

    def zone(self, cur):
        """audit or roles when the directory is inside audit/ or team/, else None."""
        r = nc(os.path.realpath(cur))
        if self.audit and inside(r, self.audit):
            return "audit"
        if self.team and inside(r, self.team):
            return "roles"
        return None

    def file_kind(self, path, cwd):
        p = os.path.expanduser(path)
        if not os.path.isabs(p):
            p = os.path.join(cwd or os.getcwd(), p)
        return self.kind_real(os.path.realpath(p))

    def text_kind(self, text):
        """Kind named anywhere in free text (inline scripts, heredocs), in any letter case."""
        low = text.lower()
        for m, kind in self.text_markers:
            if m in low:
                return kind
        if self.audit and "state-shared" in low and "audit" in low:
            return "audit"
        if ".atlas" in low and "config.json" in low:
            return "config"
        return None


def split_args(args):
    flags, plain, target = [], [], None
    after = False
    k = 0
    while k < len(args):
        a = args[k]
        if not after and a == "--":
            after = True
        elif not after and a.startswith("-") and a != "-":
            flags.append(a)
            if a in ("-t", "--target-directory") and k + 1 < len(args):
                target = args[k + 1]
                k += 1
            elif a.startswith("--target-directory="):
                target = a.split("=", 1)[1]
        else:
            plain.append(a)
        k += 1
    return flags, plain, target


class Judge:
    def __init__(self, paths, cwd, command, depth=0, variables=None):
        self.p = paths
        try:
            self.cur = os.path.realpath(cwd or os.getcwd())
        except Exception:
            self.cur = cwd or "/"
        self.vars = dict(variables or {})
        self.command = command
        self.depth = depth
        self.segs = []
        for seg in segments(command):
            cur = []
            for t in seg:
                if re.fullmatch(r"[<>]\(+", t):
                    if cur:
                        self.segs.append(cur)
                    cur = []
                else:
                    cur.append(t)
            if cur:
                self.segs.append(cur)
        self.all_tokens = [t for s in self.segs for t in s]

    # path helpers
    def candidates(self, piece, cur):
        t = os.path.expanduser(expand_vars(piece, self.vars))
        out = []
        for b in braces(t):
            p = b if os.path.isabs(b) else os.path.join(cur, b)
            out.append(p)
            if GLOB_RE.search(b) and len(b) < 300:
                out += glob.glob(p)[:200]
        return out

    def hit(self, tok, ancestors=False, cur=None):
        if not isinstance(tok, str) or not tok:
            return None
        low = tok.lower()
        for m, kind in self.p.token_markers:
            if m in low:
                return kind
        base = cur or self.cur
        for piece in pieces(tok):
            try:
                for cand in self.candidates(piece, base):
                    k = self.p.kind_real(os.path.realpath(cand), ancestors)
                    if k:
                        return k
            except Exception:
                continue
        return None

    def hit_all(self, toks, ancestors=False):
        for t in toks:
            k = self.hit(t, ancestors)
            if k:
                return k
        return None

    def dest_hit(self, dest, srcs, ancestors):
        k = self.hit(dest, ancestors)
        if k:
            return k
        for s in srcs:
            base = os.path.basename(s.rstrip("/"))
            if base:
                k = self.hit(dest.rstrip("/") + "/" + base)
                if k:
                    return k
        return None

    # main loop
    def run(self):
        for raw in self.segs:
            k = self.segment(raw)
            if k:
                return k
        return None

    def segment(self, raw):
        toks, heredoc = [], False
        i = 0
        while i < len(raw):
            t = raw[i]
            if t in REDIRECTS or REDIR_RE.match(t):
                nxt = raw[i + 1] if i + 1 < len(raw) else None
                if nxt is not None:
                    if re.fullmatch(r"\d*>{1,2}&", t) and re.fullmatch(r"\d+|-", nxt):
                        pass
                    else:
                        k = self.hit(nxt)
                        if k:
                            return k
                i += 2
                continue
            if re.fullmatch(r"\d*<{1,3}-?&?", t):
                if t.startswith("<<"):
                    heredoc = True
                i += 2
                continue
            m = re.match(r"^[0-9&]*>{1,2}\|?(.+)$", t)
            if m:
                k = self.hit(m.group(1))
                if k:
                    return k
                i += 1
                continue
            toks.append(t)
            i += 1
        toks, via_xargs = self.unwrap(toks)
        if not toks:
            return None
        prog = os.path.basename(toks[0])
        args = toks[1:]
        if prog in ("cd", "pushd"):
            self.change_dir(args)
            return None
        if prog in ("export", "declare", "local", "typeset", "readonly"):
            for a in args:
                if ASSIGN_RE.match(a):
                    n, v = a.split("=", 1)
                    self.vars[n] = expand_vars(v, self.vars)
            return None
        if prog in SHELLS and self.depth < 3:
            for idx, a in enumerate(args):
                if SHELL_C_RE.match(a) and idx + 1 < len(args):
                    return Judge(self.p, self.cur, args[idx + 1], self.depth + 1, self.vars).run()
            return None
        if prog == "eval" and self.depth < 3:
            return Judge(self.p, self.cur, " ".join(args), self.depth + 1, self.vars).run()
        if via_xargs and self.writerish(prog):
            k = self.xargs_risk(prog)
            if k:
                return k
        return self.command_kind(prog, args, heredoc)

    def unwrap(self, toks):
        i, via = 0, False
        while i < len(toks):
            t = toks[i]
            b = os.path.basename(t)
            if ASSIGN_RE.match(t):
                n, v = t.split("=", 1)
                self.vars[n] = expand_vars(v, self.vars)
                i += 1
                continue
            if b == "xargs":
                via = True
                i += 1
                while i < len(toks) and toks[i].startswith("-") and toks[i] != "--":
                    f = toks[i]
                    i += 1
                    if f in ("-I", "-n", "-P", "-L", "-s", "-d", "-E", "-J", "-R", "-S") and i < len(toks):
                        i += 1
                continue
            if b in WRAPPERS or t in ("{", "}", "!", "then", "do", "else", "elif"):
                i += 1
                if b in WRAPPERS:
                    while i < len(toks) and toks[i].startswith("-") and len(toks[i]) > 1:
                        f = toks[i]
                        i += 1
                        if (b == "timeout" and f in ("-s", "-k")) or \
                                (b == "sudo" and f in ("-u", "-g", "-h", "-p", "-C", "-D", "-R", "-T")):
                            i += 1
                    if b in ("nice", "timeout") and i < len(toks) and re.match(r"^[-+]?[\d.]+[smhd]?$", toks[i]):
                        i += 1
                continue
            break
        return toks[i:], via

    def change_dir(self, args):
        d = next((a for a in args if not a.startswith("-")), "~")
        if d == "-":
            return
        try:
            cands = braces(os.path.expanduser(expand_vars(d, self.vars)))
            if len(cands) != 1 or GLOB_RE.search(cands[0]):
                return
            c = cands[0]
            self.cur = os.path.realpath(c if os.path.isabs(c) else os.path.join(self.cur, c))
        except Exception:
            return

    def writerish(self, prog):
        return (prog in DESTROY or prog in COPYISH or prog in PLAIN_WRITERS or INTERP_RE.match(prog) is not None
                or prog in SHELLS or prog in AWKS
                or prog in ("mv", "sed", "git", "tar", "unzip", "curl", "wget", "cpio", "rsync", "find"))

    def xargs_risk(self, prog):
        destructive = prog in DESTRUCTIVE_XARGS
        for t in self.all_tokens:
            k = self.hit(t, ancestors=destructive)
            if k:
                return k
        return self.hit(self.cur, ancestors=destructive)

    # per-command rules
    def command_kind(self, prog, args, heredoc=False):
        flags, plain, target = split_args(args)
        if prog in DESTROY:
            return self.hit_all(plain, ancestors=True)
        if prog == "mv":
            k = self.hit_all(plain, ancestors=True)
            if k:
                return k
            dest = target or (plain[-1] if plain else None)
            if dest:
                return self.dest_hit(dest, plain[:-1] if not target else plain, False)
            return None
        if prog in COPYISH:
            dest = target or (plain[-1] if plain else None)
            if dest is None:
                return None
            srcs = plain if target else plain[:-1]
            delete = any(f.startswith("--del") or f == "--remove-source-files" for f in flags)
            rec = prog == "ditto" or any(f in ("--recursive", "--archive") or re.fullmatch(r"-[A-Za-z]*[rRa][A-Za-z]*", f)
                                          for f in flags)
            k = self.dest_hit(dest, srcs, rec or delete)
            if k:
                return k
            if "--remove-source-files" in flags:
                return self.hit_all(srcs, ancestors=True)
            return None
        if prog in PLAIN_WRITERS:
            return self.hit_all(args)
        if prog == "sed":
            for a in args:
                if not a.startswith("/") and re.search(r"(?:^|[\s;{}/])[wW]\s+\S", a):
                    k = self.p.text_kind(a)
                    if k:
                        return k
            if any(f.startswith(("-i", "--in-place")) or (re.fullmatch(r"-[A-Za-z]+", f) and "i" in f) for f in flags):
                return self.hit_all(args)
            return None
        if prog in AWKS:
            return self.awk(args)
        if prog == "find":
            return self.find(args)
        if prog in ("curl", "wget"):
            return self.fetch(prog, args)
        if prog == "unzip":
            return self.unzip(args)
        if prog == "tar":
            return self.tar(flags, plain, args)
        if prog == "cpio":
            if any(re.fullmatch(r"-[A-Za-z]*[i][A-Za-z]*", f) or f == "--extract" for f in flags):
                return self.hit(self.cur, ancestors=True)
            if any(re.fullmatch(r"-[A-Za-z]*p[A-Za-z]*", f) for f in flags) and plain:
                return self.hit(plain[-1], ancestors=True)
            return None
        if prog == "git":
            return self.git(args)
        if INTERP_RE.match(prog):
            return self.interpreter(prog, args, heredoc)
        return None

    def awk(self, args):
        text = " ".join(args)
        writes = re.search(r"\b(print|printf)\b[^;}]*>|system\s*\(|\|\s*[\"']|>>", text) is not None
        if "inplace" in args:
            return self.hit_all(split_args(args)[1])
        if not writes:
            return None
        k = self.p.zone(self.cur)
        if k:
            return k
        for a in args:
            k = self.hit(a)
            if k:
                return k
            for s in re.findall(r"[\"']([^\"']+)[\"']", a):
                k = self.hit(s)
                if k:
                    return k
        return None

    def find(self, args):
        k = 0
        while k < len(args) and args[k] in ("-H", "-L", "-P", "-E", "-X", "-x", "-s"):
            k += 1
        starts = []
        while k < len(args) and not args[k].startswith(("-", "(", "!")) and args[k] != ",":
            starts.append(args[k])
            k += 1
        starts = starts or ["."]
        destructive = "-delete" in args
        inners = []
        for idx, a in enumerate(args):
            if a in ("-exec", "-execdir", "-ok", "-okdir"):
                inner = args[idx + 1:]
                if "+" in inner:
                    inner = inner[:inner.index("+")]
                if inner:
                    inners.append(inner)
                    if self.writerish(os.path.basename(inner[0])):
                        destructive = True
            elif a in ("-fprint", "-fprint0", "-fprintf", "-fls") and idx + 1 < len(args):
                kind = self.hit(args[idx + 1])
                if kind:
                    return kind
        if destructive:
            kind = self.hit_all(starts, ancestors=True)
            if kind:
                return kind
        for inner in inners:
            kind = self.command_kind(os.path.basename(inner[0]), inner[1:])
            if kind:
                return kind
        return None

    def fetch(self, prog, args):
        flags = [a for a in args if a.startswith("-")]
        if prog == "curl":
            writes = any(a in CURL_WRITE_FLAGS or (a.startswith("-o") and not a.startswith("--") and len(a) > 2)
                         or a.startswith(("--output=", "--output-dir=")) for a in flags)
            if not writes:
                return None
        urls_skipped = [a for a in args if "://" not in a]
        for idx, a in enumerate(args):
            if a in ("-P", "--directory-prefix", "--output-dir") and idx + 1 < len(args):
                k = self.hit(args[idx + 1], ancestors=True)
                if k:
                    return k
            elif a.startswith(("--directory-prefix=", "--output-dir=")):
                k = self.hit(a.split("=", 1)[1], ancestors=True)
                if k:
                    return k
        k = self.hit_all(urls_skipped)
        if k:
            return k
        if prog == "wget" or any(a in CURL_CWD_FLAGS for a in flags):
            return self.p.zone(self.cur)
        return None

    def unzip(self, args):
        flags = [a for a in args if a.startswith("-")]
        if any(re.fullmatch(r"-[lpZtvz]+", f) for f in flags):
            return None
        dest = self.cur
        for idx, a in enumerate(args):
            if a == "-d" and idx + 1 < len(args):
                dest = args[idx + 1]
            elif a.startswith("-d") and len(a) > 2:
                dest = a[2:]
        return self.hit(dest, ancestors=True)

    def tar(self, flags, plain, args):
        ext = any(f in ("--extract", "--get") or (not f.startswith("--") and re.fullmatch(r"-[A-Za-z]*x[A-Za-z]*", f))
                  for f in flags)
        if not ext and plain and re.fullmatch(r"[A-Za-z]*x[A-Za-z]*", plain[0]):
            ext = True
        if not ext:
            return self.hit_all(plain)
        dest = self.cur
        for idx, a in enumerate(args):
            if a in ("-C", "--directory") and idx + 1 < len(args):
                dest = args[idx + 1]
            elif a.startswith("--directory="):
                dest = a.split("=", 1)[1]
            elif a.startswith("-C") and len(a) > 2:
                dest = a[2:]
        return self.hit(dest, ancestors=True)

    def git(self, args):
        k, base = 0, self.cur
        while k < len(args) and args[k].startswith("-"):
            a = args[k]
            if a == "-C" and k + 1 < len(args):
                d = os.path.expanduser(expand_vars(args[k + 1], self.vars))
                base = os.path.realpath(d if os.path.isabs(d) else os.path.join(base, d))
                k += 2
                continue
            if a in ("-c", "--git-dir", "--work-tree", "--namespace", "--exec-path") and k + 1 < len(args):
                k += 2
                continue
            k += 1
        if k >= len(args) or args[k] not in GIT_WRITERS:
            return None
        kind = self.hit(base, ancestors=True)
        if kind:
            return kind
        for t in args[k + 1:]:
            if t.startswith("-"):
                continue
            kind = self.hit(t, ancestors=True, cur=base)
            if kind:
                return kind
        return None

    def interpreter(self, prog, args, heredoc):
        flags, plain, _ = split_args(args)
        if re.match(r"^(python|pypy)", prog):
            inline = any(a == "-c" or (a.startswith("-c") and not a.startswith("--")) or re.fullmatch(r"-[A-Za-z]{1,3}c", a)
                         for a in args)
        elif prog in ("perl", "ruby"):
            inline = any(re.fullmatch(r"-[A-Za-z]+", a) and re.search("[eEi]", a) for a in args)
        elif prog in ("node", "nodejs", "bun"):
            inline = any(a in ("-e", "--eval", "-p", "--print") or re.fullmatch(r"-[pe]+", a) for a in args)
        elif prog == "php":
            inline = "-r" in args
        elif prog == "deno":
            inline = bool(plain) and plain[0] == "eval"
        else:
            inline = True
        stdin_form = not inline and (heredoc or not plain or plain[0] == "-")
        if prog in ("osascript", "swift") and not plain and not any(a in ("-e",) for a in args):
            stdin_form = True
        text = self.command if (stdin_form or heredoc) else " ".join([prog] + args)
        k = self.p.text_kind(text)
        if k:
            return k
        if inline or stdin_form:
            return self.p.zone(self.cur)
        return None


def judge_command(command, cwd, paths):
    return Judge(paths, cwd, command).run()


def judge_file(tool_input, cwd, paths):
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(path, str) or not path:
        return None
    return paths.file_kind(path, cwd)


def main():
    try:
        data = json.loads(sys.stdin.read())
        if not isinstance(data, dict):
            return 0
        tool, tool_input = data.get("tool_name"), data.get("tool_input")
        if not isinstance(tool, str) or not isinstance(tool_input, dict):
            return 0
        paths = Paths(atlas_config.workspace())
        cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else ""
        kind = None
        if tool in ("Write", "Edit", "NotebookEdit"):
            kind = judge_file(tool_input, cwd, paths)
        elif tool == "Bash" and isinstance(tool_input.get("command"), str):
            kind = judge_command(tool_input["command"], cwd, paths)
    except Exception:
        return 0
    if kind:
        decision("deny", REASONS[kind])
    return 0


if __name__ == "__main__":
    sys.exit(main())
