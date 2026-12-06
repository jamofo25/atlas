#!/usr/bin/env python3
"""PostToolUse hook that appends one line per notable action to the shared audit log.

File: <workspace>/state-shared/audit/<slug>-<YYYY-MM>.md, where <slug> is the profile file name
without .md. The file name alone is not proof of identity (it is still just the local config's
"profile" pointer, which that machine's own user controls); when atlas_config reports an
identity_warning (the signed-in Claude account's email does not match the profile's own email
field), this hook writes that warning into the row itself instead of trusting the pointer
silently, so a mismatch is visible to whoever reads the log. Created with a header when missing.
Row format: | Time | Action | Target | Detail |
Time is local, 12-hour to the minute (2026-10-28 2:05 PM). Each cell has pipes and newlines turned into spaces and is cut
to 200 characters. Message bodies, cell values and file contents are never logged.

Events: Smartsheet writes, Outlook drafts, Lucid create/update, NetSuite connector writes and SuiteCloud deploys, `deliver.py place`, `git commit`
and `git push`, GitHub reviews and comments (`pr_review.py submit` without --dry-run logs "GitHub review" with
`<repo>#<n>` and `<EVENT>, <k> picked`; `gh pr review` logs "GitHub review" and `gh pr comment` logs
"GitHub comment", target `<repo or cwd folder>#<n>`, detail the review flag; body text is never logged), `zypheryon-zip.pl create`, and Write/Edit under the workspace clients/, knowledge/,
standards/, team/ and internal/ folders. Everything else logs nothing.

This is a visibility log, not tamper-proof. It never blocks: it always exits 0 and prints
nothing, including on malformed input, missing config, or an unwritable file."""
import datetime, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atlas_config  # noqa: E402
import netsuite_policy  # noqa: E402
from guard_clients import segments, peel  # noqa: E402

HEADER_COL = "| Time | Action | Target | Detail |\n|---|---|---|---|\n"
CAP = 200
SMARTSHEET_TOOLS = {"add_rows", "update_rows", "add_columns", "update_column", "attach_url", "create_sheet",
                    "create_folder", "create_workspace"}
OUTLOOK_DRAFTS = {"outlook_create_draft", "outlook_create_reply_draft", "outlook_create_reply_all_draft"}
CONTEXT_DIRS = ("clients", "knowledge", "standards", "team", "internal")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
RECIPIENT_KEYS = ("to", "cc", "bcc", "toRecipients", "ccRecipients", "bccRecipients", "recipients")
GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}


def clean(value):
    text = "" if value is None else str(value)
    text = re.sub(r"[|\r\n]", " ", text).strip()
    return text[:CAP]


def tool_suffix(name):
    return name.split("__")[-1]


def first_str(d, *keys):
    for k in keys:
        v = d.get(k)
        if isinstance(v, (str, int)) and str(v).strip():
            return str(v)
    return ""


def emails_in(tool_input):
    found = []
    for k in RECIPIENT_KEYS:
        if k in tool_input:
            for e in EMAIL_RE.findall(json.dumps(tool_input[k], default=str)):
                if e.lower() not in [x.lower() for x in found]:
                    found.append(e)
    return found


def mcp_event(name, tool_input):
    suffix = tool_suffix(name)
    if suffix in SMARTSHEET_TOOLS or (suffix.startswith("execute_") and suffix.endswith("_write")):
        rows = tool_input.get("rows")
        return (f"Smartsheet {suffix}", first_str(tool_input, "sheet_id", "sheetId", "sheetID"),
                f"{len(rows)} rows" if isinstance(rows, list) else "")
    if suffix in OUTLOOK_DRAFTS:
        return "Outlook draft", first_str(tool_input, "subject"), ", ".join(emails_in(tool_input))
    if suffix.startswith("lucid_create_") or suffix == "lucid_update_document":
        return (f"Lucid {suffix}", first_str(tool_input, "title", "document_id", "documentId", "doc_id", "id"), "")
    server = name.split("__")[1] if name.count("__") >= 2 else ""
    if ("netsuite" in server.lower() or "netsuite" in suffix.lower()) and netsuite_policy.tool_kind(suffix) != "read":
        return f"NetSuite {suffix}", netsuite_policy.classify_account(server) or server, ""
    return None


def response_text(tool_response):
    if isinstance(tool_response, dict):
        out = tool_response.get("stdout") or tool_response.get("output") or ""
        return out if isinstance(out, str) else ""
    return tool_response if isinstance(tool_response, str) else ""


def git_parts(toks, cwd):
    """For a peeled `git ...` command: (subcommand, folder name, args after it), or None."""
    folder = os.path.basename((cwd or "").rstrip(os.sep))
    i = 1
    while i < len(toks):
        t = toks[i]
        if t in GIT_VALUE_OPTS and i + 1 < len(toks):
            if t == "-C":
                folder = os.path.basename(toks[i + 1].rstrip(os.sep)) or folder
            i += 2
        elif t.startswith("-"):
            i += 1
        else:
            return t, folder, toks[i + 1:]
    return None


def commit_message(args):
    for i, t in enumerate(args):
        if t in ("-m", "--message") and i + 1 < len(args):
            return args[i + 1]
        if t.startswith("--message="):
            return t[len("--message="):]
        if re.fullmatch(r"-[a-zA-Z]*m", t) and i + 1 < len(args):
            return args[i + 1]
        if t.startswith("-m") and len(t) > 2:
            return t[2:]
    return ""


GH_VALUE_FLAGS = {"-R", "--repo", "-b", "--body", "-F", "--body-file", "-t", "--title", "-X", "--method",
                  "-H", "--header", "-f", "--field", "--raw-field", "--hostname"}
REVIEW_FLAGS = {"-a": "--approve", "--approve": "--approve", "-r": "--request-changes",
                "--request-changes": "--request-changes", "-c": "--comment", "--comment": "--comment"}


def gh_event(toks, cwd):
    """For `gh pr review|comment ...`: (action, target, detail), or None. Never reads body values."""
    pos, repo, flag, i = [], "", "", 1
    while i < len(toks):
        t = toks[i]
        if t in ("-R", "--repo") and i + 1 < len(toks):
            repo, i = toks[i + 1], i + 1
        elif t.startswith("--repo="):
            repo = t[len("--repo="):]
        elif t.startswith("-R") and len(t) > 2 and not t.startswith("--"):
            repo = t[2:]
        elif t in GH_VALUE_FLAGS:
            i += 1
        elif t.startswith("-"):
            flag = flag or REVIEW_FLAGS.get(t, "")
        else:
            pos.append(t)
        i += 1
    if len(pos) < 2 or pos[0] != "pr" or pos[1] not in ("review", "comment"):
        return None
    folder = repo or os.path.basename((cwd or "").rstrip(os.sep))
    target = f"{folder}#{pos[2]}" if len(pos) > 2 else folder
    if pos[1] == "review":
        return "GitHub review", target, flag
    return "GitHub comment", target, ""


def pr_review_event(toks):
    """For `pr_review.py submit <repo> <n> --event E --pick a,b`: a row, or None (also None for --dry-run)."""
    names = [os.path.basename(t) for t in toks]
    if "pr_review.py" not in names:
        return None
    rest = toks[names.index("pr_review.py") + 1:]
    if "--dry-run" in rest or "submit" not in rest:
        return None
    pos, event, pick, i = [], "", None, rest.index("submit") + 1
    while i < len(rest):
        t = rest[i]
        if t in ("--event", "--pick") and i + 1 < len(rest):
            if t == "--event":
                event = rest[i + 1]
            else:
                pick = rest[i + 1]
            i += 1
        elif t.startswith("--event="):
            event = t[len("--event="):]
        elif t.startswith("--pick="):
            pick = t[len("--pick="):]
        elif not t.startswith("-"):
            pos.append(t)
        i += 1
    target = f"{pos[0]}#{pos[1]}" if len(pos) > 1 else (pos[0] if pos else "")
    detail = event.upper()
    if pick is not None:
        detail += f", {len([p for p in pick.split(',') if p.strip()])} picked"
    return "GitHub review", target, detail


def bash_events(command, stdout, cwd):
    events = []
    for raw in segments(command):
        toks = peel(raw)
        if not toks:
            continue
        prog = os.path.basename(toks[0])
        if prog == "git":
            parts = git_parts(toks, cwd)
            if parts and parts[0] == "commit":
                events.append(("Git commit", parts[1], commit_message(parts[2])))
            elif parts and parts[0] == "push":
                events.append(("Git push", parts[1], " ".join(parts[2])))
            continue
        if prog == "gh":
            e = gh_event(toks, cwd)
            if e:
                events.append(e)
            continue
        e = pr_review_event(toks)
        if e:
            events.append(e)
            continue
        names = [os.path.basename(t) for t in toks]
        sc = [i for i, t in enumerate(toks) if re.fullmatch(r"(@oracle/)?suite" + r"cloud(-cli)?(@\S+)?", os.path.basename(t))]
        if sc:
            args = toks[sc[0] + 1:]
            sub = next((a for a in args if not a.startswith("-")), "")
            if sub not in netsuite_policy.SC_LOCAL:
                authid = netsuite_policy._flag_value(args, ("--authid", "-a")) or netsuite_policy._project_authid(cwd, args)
                # Local commands are never logged; reads are logged only against client production.
                if sub not in netsuite_policy.SC_READ or netsuite_policy.classify_account(authid) == "client-prod":
                    events.append((f"SuiteCloud {sub or 'command'}", authid, os.path.basename((cwd or "").rstrip(os.sep))))
            continue
        if "deliver.py" in names and "place" in toks[names.index("deliver.py") + 1:]:
            lines = [ln.strip() for ln in stdout.splitlines() if ln.strip()]
            if lines:
                events.append(("Deliverable saved", lines[-1], ""))
        elif "zypheryon-zip.pl" in names:
            args = toks[names.index("zypheryon-zip.pl") + 1:]
            if args and args[0] == "create":
                pos = [a for a in args[1:] if not a.startswith("--")]
                events.append(("Dev package", pos[1] if len(pos) > 1 else "", ""))
    return events


def workspace_event(tool_input, ws, cwd):
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(path, str) or not path:
        return None
    p = os.path.expanduser(path)
    if not os.path.isabs(p):
        p = os.path.join(cwd or os.getcwd(), p)
    real, ws_real = os.path.realpath(p), os.path.realpath(ws)
    rel = os.path.relpath(real, ws_real)
    if rel.startswith("..") or os.path.isabs(rel):
        return None
    if rel.split(os.sep)[0] not in CONTEXT_DIRS or len(rel.split(os.sep)) < 2:
        return None
    return rel.replace(os.sep, "/")


def events_for(data, ws):
    tool, tool_input = data.get("tool_name"), data.get("tool_input")
    if not isinstance(tool, str) or not isinstance(tool_input, dict):
        return []
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else ""
    if tool.startswith("mcp__"):
        e = mcp_event(tool, tool_input)
        return [e] if e else []
    if tool == "Bash" and isinstance(tool_input.get("command"), str):
        return bash_events(tool_input["command"], response_text(data.get("tool_response")), cwd)
    if tool in ("Write", "Edit", "NotebookEdit"):
        rel = workspace_event(tool_input, ws, cwd)
        return [("Workspace write", rel, tool)] if rel else []
    return []


def append(ws, slug, name, rows):
    now = datetime.datetime.now()
    d = os.path.join(ws, "state-shared", "audit")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f"{slug}-{now:%Y-%m}.md")
    stamp = f"{now:%Y-%m-%d} {now.hour % 12 or 12}:{now:%M} {now:%p}"  # 12-hour for readers, e.g. 2026-10-28 2:05 PM
    fresh = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", encoding="utf-8") as f:
        if fresh:
            f.write(f"# Atlas audit: {clean(name) or slug}\n\n" + HEADER_COL)
        for action, target, detail in rows:
            f.write(f"| {stamp} | {clean(action)} | {clean(target)} | {clean(detail)} |\n")


def main():
    try:
        data = json.loads(sys.stdin.read())
        if not isinstance(data, dict):
            return 0
        ws = atlas_config.workspace()
        cfg = atlas_config.load_config() or {}
        rel = cfg.get("profile")
        if not ws or not isinstance(rel, str) or not rel:
            return 0
        rows = events_for(data, ws)
        if not rows:
            return 0
        slug = re.sub(r"\.md$", "", os.path.basename(rel))
        profile = atlas_config.effective_profile()
        warning = profile.get("identity_warning")
        if warning:
            # Someone is signed in as an account that does not match this profile's own email.
            # Say so in every row rather than silently filing the action under the profile's name.
            rows = [(action, target, f"{detail} [IDENTITY: {warning}]" if detail else f"[IDENTITY: {warning}]")
                    for action, target, detail in rows]
        append(ws, slug, atlas_config.load_profile().get("name"), rows)
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        pass
    sys.exit(0)
