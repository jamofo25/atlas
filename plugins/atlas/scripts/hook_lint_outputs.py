#!/usr/bin/env python3
"""Lint hook for generated outputs and Outlook drafts.

PostToolUse Write|Edit: files under clients/*/projects/*/outputs/ or clients/*/outputs/
(.md, .txt, .docx) are linted. Voice issues warn (exit 0, additionalContext JSON).
Secret hits exit 2 with stderr telling Claude to remove the secret now.
PreToolUse on outlook_create_draft, outlook_create_reply_draft, outlook_create_reply_all_draft
(matched by tool-name suffix, any MCP server): lints the body (HTML stripped, the user's
signature lines skipped); voice warns, secrets block (exit 2). The signature lines are built
from the profile (name, phone, "Book time with <name>"); with no profile nothing is skipped.
Both paths also run guard_internal: text that repeats a client's internal.md is added to the
warnings (exit 0, never blocks). Any other tool or path, or malformed input: exit 0."""
import html, io, json, os, re, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lint_voice import RULES, scan_secrets  # noqa: E402
import atlas_config  # noqa: E402
import guard_internal  # noqa: E402

DRAFT_TOOLS = ("outlook_create_draft", "outlook_create_reply_draft", "outlook_create_reply_all_draft")
OUTPUT_PATH = re.compile(r"(?:^|/)clients/[^/]+/(?:projects/[^/]+/)?outputs/")


def sig_lines():
    """Signature line patterns built from the profile. Empty when there is no profile."""
    prof = atlas_config.load_profile()
    out = []
    name = prof.get("name")
    if isinstance(name, str) and name:
        out.append(re.compile("^" + re.escape(name) + "$"))
    phone = prof.get("phone")
    if isinstance(phone, str) and phone:
        out.append(re.compile("^" + re.escape(phone) + r" \|"))
    if isinstance(name, str) and name:
        out.append(re.compile("^Book time with " + re.escape(name)))
    return out


def voice_issues(text):
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        for label, rx in RULES:
            for m in rx.finditer(line):
                out.append(f"{label} line {n}: '{m.group(0)}'")
    return out


def docx_text(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>|<w:br/>", " ", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def html_to_text(body):
    body = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</tr>", "\n", body)
    return html.unescape(re.sub(r"<[^>]+>", "", body))


def strip_signature(text):
    sig = sig_lines()
    return "\n".join(l for l in text.splitlines() if not any(r.match(l.strip()) for r in sig))


def emit(event, issues, label):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event,
                      "additionalContext": f"LINT WARNINGS ({label}): " + "; ".join(issues[:20])}}))


def check(event, text, label, slugs=None):
    secrets = scan_secrets(text)
    if secrets:
        lines = ", ".join(f"line {n}" for n, _, _ in secrets[:10])
        sys.stderr.write(f"BLOCKED: suspected secret in {label} ({lines}). Remove the secret now "
                         "and rewrite without it; never place credentials in outputs or drafts.\n")
        return 2
    issues = voice_issues(text)
    ws = atlas_config.workspace()
    if ws:
        try:
            if slugs is None:
                slugs = guard_internal.slugs_in_text(text, ws)
            for slug in slugs:
                issues += guard_internal.check(text, slug, ws)
        except Exception:
            pass
    if issues:
        emit(event, issues, label)
    return 0


def main():
    try:
        data = json.loads(sys.stdin.read())
        tool = data.get("tool_name", "")
        inp = data.get("tool_input") or {}
        event = data.get("hook_event_name", "")
    except Exception:
        return 0
    short = tool.split("__")[-1]
    if event == "PreToolUse" and short in DRAFT_TOOLS:
        body = inp.get("body") or ""
        if not isinstance(body, str):
            return 0
        return check("PreToolUse", strip_signature(html_to_text(body)), "email draft")
    if event == "PostToolUse" and tool in ("Write", "Edit"):
        path = (inp.get("file_path") or "").replace("\\", "/")
        if not OUTPUT_PATH.search(path) or not os.path.isfile(path):
            return 0
        ext = os.path.splitext(path)[1].lower()
        try:
            if ext in (".md", ".txt"):
                text = open(path, encoding="utf-8", errors="replace").read()
            elif ext == ".docx":
                text = docx_text(path)
            else:
                return 0
        except Exception:
            return 0
        slug = guard_internal.slug_from_path(path)
        return check("PostToolUse", text, os.path.basename(path), [slug] if slug else [])
    return 0


if __name__ == "__main__":
    sys.exit(main())
