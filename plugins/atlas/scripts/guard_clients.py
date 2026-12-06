#!/usr/bin/env python3
"""PreToolUse hook that protects the client folders in the synced shared-drive Clients library.

The Clients root is `clients_root` in the Atlas config. With no root configured, or with
malformed input, this prints nothing and exits 0. Output is the PreToolUse hookSpecificOutput
JSON (permissionDecision ask or deny); exit 0 always.

Write, Edit, NotebookEdit (paths are resolved with realpath, spaces are fine):
  under the root and the parent folder is missing      ask (creates new folder)
  under the root and the file already exists           ask (overwrite or edit)
  new file in an existing folder, or outside the root  no output

Bash: a command that names the root (or its realpath, or CloudStorage/.../Clients/), or that
runs with its working directory inside the root, is judged by its command words:
  rm rmdir unlink trash, or find with -delete          deny
  mkdir mv cp ditto rsync, file writers (tee, touch, truncate, ln, install, dd, patch, curl,
  wget, unzip, sed -i, perl -i), output redirects (> >>), inline scripts (python -c, perl -e,
  osascript, eval)                                     ask
  everything else                                      no output
Commands are tokenized with shell quoting first, so separators inside quoted names
("A&E Conveyor Systems", "Design (old)") never split a command.
`deliver.py place ... --replace` asks wherever it appears (it overwrites an existing deliverable).
`deliver.py ... --create-dir` asks wherever it appears (its --dest-dir is usually relative to
the root, so the command text need not name the root). `deliver.py place` without --create-dir
and `deliver.py find` pass."""
import json, os, re, shlex, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atlas_config  # noqa: E402

DENY_WORDS = {"rm", "rmdir", "unlink", "trash"}
ASK_WORDS = {"mkdir", "mv", "cp", "ditto", "rsync"}
WRITE_WORDS = {"tee", "touch", "truncate", "ln", "install", "dd", "patch", "curl", "wget", "unzip", "tar"}
SCRIPT_WORDS = {"osascript", "eval", "source", "."}
SEP_TOKENS = {";", "&&", "||", "|", "&", "(", ")", "|&", ";;"}
REDIRECTS = {">", ">>", ">|", "&>", "&>>", "1>", "2>"}
WRAPPERS = {"sudo", "env", "nohup", "command", "time", "exec", "nice", "xargs", "builtin", "stdbuf", "timeout"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
CLOUD_RE = re.compile(r"CloudStorage/[^\n]*?/Clients(?:/|[\"'\s]|$)")
DENY_REASON = "Atlas never deletes files in client shared drive folders."


def decision(kind, reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": kind,
                                             "permissionDecisionReason": reason}}))


def inside(path, root_real):
    return path == root_real or path.startswith(root_real.rstrip(os.sep) + os.sep)


def missing_dirs(parent):
    """Folders that would be created for a file in `parent`, outermost first."""
    out = []
    p = parent
    while p and not os.path.exists(p):
        out.append(p)
        nxt = os.path.dirname(p)
        if nxt == p:
            break
        p = nxt
    return list(reversed(out))


def judge_file(tool, tool_input, cwd, root_real):
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(path, str) or not path:
        return None
    path = os.path.expanduser(path)
    if not os.path.isabs(path):
        path = os.path.join(cwd or os.getcwd(), path)
    real = os.path.realpath(path)
    if not inside(real, root_real):
        return None
    if os.path.isfile(real):
        if tool == "Write":
            return "ask", f"This overwrites an existing file in the client's shared drive: {real}. Atlas never overwrites without your OK."
        return "ask", f"This edits an existing file in the client's shared drive: {real}. Confirm before it changes."
    if tool == "Write":
        new = missing_dirs(os.path.dirname(real))
        if new:
            return "ask", (f"This creates a new folder in the client's shared drive: {new[0]}. "
                           "Atlas only creates client folders with your OK.")
    return None


def unquoted_newlines_to_semicolons(command):
    out, quote, esc = [], None, False
    for ch in command:
        if esc:
            out.append(ch); esc = False; continue
        if ch == "\\" and quote != "'":
            out.append(ch); esc = True; continue
        if quote:
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
        elif ch in ("\n", "`"):
            out.append(";"); continue
        out.append(ch)
    return "".join(out)


def segments(command):
    """Simple commands as token lists. Quotes are honored, so quoted separators stay inside an argument."""
    text = unquoted_newlines_to_semicolons(command)
    try:
        lex = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>")
        lex.whitespace_split = True
        tokens = list(lex)
    except ValueError:
        tokens = text.replace(";", " ; ").replace("&&", " && ").replace("|", " | ").split()
    seg = []
    for tok in tokens:
        if tok in SEP_TOKENS:
            if seg:
                yield seg
            seg = []
        else:
            seg.append(tok)
    if seg:
        yield seg


def peel(tokens):
    """Drop env assignments and wrapper programs from the front of a simple command."""
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t) or os.path.basename(t) in WRAPPERS or t in ("{", "}", "!", "then", "do", "else"):
            i += 1
            continue
        if i > 0 and tokens[i - 1] in ("timeout", "nice") and re.match(r"^[-+]?[\d.]+[smhd]?$", t):
            i += 1
            continue
        break
    return tokens[i:]


def classify(command, depth=0):
    """Return a list of (kind, detail): kind is deny, ask or create (deliver --create-dir)."""
    found = []
    for raw in segments(command):
        if any(t in REDIRECTS or t.startswith((">", "1>", "2>", "&>")) for t in raw):
            found.append(("ask", "write by redirect"))
        toks = peel(raw)
        if not toks:
            continue
        prog = os.path.basename(toks[0])
        if prog in SHELLS and depth < 3 and "-c" in toks[1:]:
            idx = toks.index("-c")
            if idx + 1 < len(toks):
                found += classify(toks[idx + 1], depth + 1)
            continue
        if prog.startswith(("python", "perl", "ruby", "node")) and any(f in toks[1:] for f in ("-c", "-e", "-i", "-pi", "-pie")):
            found.append(("ask", prog + " inline script"))
        if prog.startswith("python") and len(toks) > 1:
            rest = toks[1:]
            while rest and rest[0].startswith("-"):
                rest = rest[1:]
            if rest and os.path.basename(rest[0]) == "deliver.py":
                toks = rest
                prog = "deliver.py"
        if prog == "deliver.py":
            if "place" in toks and any(t.startswith("--create") for t in toks):
                dest = ""
                if "--dest-dir" in toks and toks.index("--dest-dir") + 1 < len(toks):
                    dest = toks[toks.index("--dest-dir") + 1]
                found.append(("create", dest))
            if "place" in toks and "--replace" in toks:
                found.append(("replace", ""))
            continue
        if prog in DENY_WORDS:
            found.append(("deny", prog))
        elif prog == "find":
            if "-delete" in toks:
                found.append(("deny", "find -delete"))
            for k, t in enumerate(toks):
                if t in ("-exec", "-execdir", "-ok") and k + 1 < len(toks) and os.path.basename(toks[k + 1]) in DENY_WORDS:
                    found.append(("deny", "find -exec " + toks[k + 1]))
        elif prog in ASK_WORDS:
            found.append(("ask", prog + " " + " ".join(t for t in toks[1:] if not t.startswith("-"))))
        elif prog in WRITE_WORDS or prog in SCRIPT_WORDS:
            found.append(("ask", prog))
        elif prog == "sed" and any(t.startswith("-i") or t == "--in-place" for t in toks[1:]):
            found.append(("ask", "sed -i"))
    return found


def touches_root(command, root, root_real, cwd):
    flat = command.replace("\\ ", " ")
    for text in (command, flat):
        if root in text or root_real in text or CLOUD_RE.search(text):
            return True
    return bool(cwd) and inside(os.path.realpath(cwd), root_real)


def judge_bash(command, cwd, root, root_real):
    found = classify(command)
    creates = [d for k, d in found if k == "create"]
    if creates:
        dest = creates[0] or "the folder given with --dest-dir"
        return "ask", (f"This creates a new folder in the client's shared drive: {dest}. "
                       "Atlas only creates client folders with your OK.")
    if any(k == "replace" for k, _ in found):
        return "ask", ("This replaces an existing file in the client's shared drive (deliver.py --replace). "
                       "Atlas only replaces after you have seen what the current file holds and said yes.")
    if not touches_root(command, root, root_real, cwd):
        return None
    for kind, detail in found:
        if kind == "deny":
            return "deny", DENY_REASON
    for kind, detail in found:
        if kind == "ask":
            if detail.startswith("mkdir"):
                return "ask", (f"This creates a new folder in the client's shared drive: {detail[6:].strip() or 'see the command'}. "
                               "Atlas only creates client folders with your OK.")
            return "ask", (f"This changes files in the client's shared drive ({detail.strip()[:200]}). "
                           "Atlas never overwrites, moves, or rewrites client files without your OK.")
    return None


def main():
    try:
        data = json.loads(sys.stdin.read())
        if not isinstance(data, dict):
            return 0
        tool = data.get("tool_name")
        tool_input = data.get("tool_input")
        if not isinstance(tool, str) or not isinstance(tool_input, dict):
            return 0
        root = atlas_config.clients_root()
        if not root:
            return 0
        root_real = os.path.realpath(root)
        cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else ""
        if tool in ("Write", "Edit", "NotebookEdit"):
            result = judge_file(tool, tool_input, cwd, root_real)
        elif tool == "Bash" and isinstance(tool_input.get("command"), str):
            result = judge_bash(tool_input["command"], cwd, root, root_real)
        else:
            result = None
    except Exception:
        return 0
    if result:
        decision(*result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
