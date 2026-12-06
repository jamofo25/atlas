#!/usr/bin/env python3
"""PreToolUse hook for MCP tools. Decides by tool-name suffix, so connector ids do not matter.

Tool names look like mcp__<server>__<tool>. The suffix after the last "__" is matched.
  deny: sending or forwarding mail, deleting filters and events, answering calendar
        invites, creating filters. A server or tool name containing "netsuite" goes to
        netsuite_policy: leads (Zypheryon and sandbox) and the technical team (sandbox only),
        writes ask, deletes deny.
  ask:  Smartsheet and similar writes (add_rows, update_rows, ...), sharing, creating
        sheets or folders, meeting agents, mail label changes, deleting drafts, Teams
        messages and chats, and Smartsheet deletes (rows, columns, attachments, folders).
        Creating a calendar event (outlook_create_event) asks, and only when the body has the
        Purpose, Agenda and Pre-Work sections; otherwise it is denied. The prompt shows the
        full title, time, invitees and body.
  else: no output, normal permission flow.
Every ask reason ends with "Details:" and a compact summary of the tool input (targets, row and
cell values, capped at 700 characters), so the permission prompt itself shows what will change.
The prompt is local to the user; nothing here is logged.
Output is the PreToolUse hookSpecificOutput JSON on stdout; exit 0 always.
Malformed input produces no output."""
import fnmatch, html, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netsuite_policy  # noqa: E402

DENY = {
    "outlook_send_mail": "Atlas never sends email; save a draft instead.",
    "outlook_send_draft": "Atlas never sends email; leave the draft for you to review and send.",
    "outlook_forward_mail": "Atlas never forwards email; save a draft instead.",
    "outlook_create_filter": "Atlas does not create mailbox filters.",
    "outlook_delete_filter": "Atlas does not delete mailbox filters.",
    "outlook_delete_event": "Atlas does not delete calendar events.",
    "outlook_respond_to_event": "Atlas does not respond to meeting invites.",
}

ASK_REASONS = {
    "outlook_delete_draft": "This deletes an Outlook draft.",
    "teams_send_chat_message": "This posts a Teams chat message as you; it cannot be unsent.",
    "teams_send_channel_message": "This posts a Teams channel message as you; it cannot be unsent.",
    "teams_reply_channel_message": "This posts a Teams channel reply as you; it cannot be unsent.",
    "teams_create_chat": "This starts a new Teams chat.",
    "delete_rows": "This deletes Smartsheet rows.",
    "delete_column": "This deletes a Smartsheet column.",
    "delete_attachment": "This deletes an attachment.",
    "delete_folder": "This deletes a folder.",
}

ASK_EXACT = {
    "add_rows", "update_rows", "add_columns", "update_column", "attach_url",
    "create_sheet", "create_folder", "create_workspace", "post_document_thread_comment",
    "create_meeting_agent", "outlook_create_label", "outlook_delete_label",
}
ASK_PATTERNS = ("execute_*_write", "share_*", "*_share_link")


CAP = 700


def _short(v, n=60):
    s = " ".join(str(v).split())
    return s if len(s) <= n else s[:n - 3] + "..."


def _row(r):
    """One Smartsheet-style row: its id plus column=value pairs, else its scalar fields."""
    if not isinstance(r, dict):
        return _short(r)
    bits = []
    rid = r.get("id") or r.get("rowId") or r.get("row_id")
    if rid:
        bits.append(f"row {rid}")
    cells = r.get("cells")
    if isinstance(cells, list):
        for c in cells[:6]:
            if isinstance(c, dict):
                col = c.get("columnId") or c.get("column_id") or c.get("title") or "?"
                val = c.get("value", c.get("objectValue", c.get("displayValue", "")))
                bits.append(f"{col}={_short(val, 40)}")
        if len(cells) > 6:
            bits.append(f"+{len(cells) - 6} more cells")
    else:
        bits += [f"{k}={_short(v, 40)}" for k, v in r.items() if isinstance(v, (str, int, float, bool))][:6]
    return ", ".join(bits) or "(row)"


LONG_FIELDS = {"content", "body", "message", "text", "comment"}


def describe(tool_input):
    """Compact, human-readable summary of what a write tool will change."""
    if not isinstance(tool_input, dict) or not tool_input:
        return ""
    parts = []
    for k, v in tool_input.items():
        if isinstance(v, (str, int, float, bool)):
            parts.append(f"{k}={_short(v, 400 if k in LONG_FIELDS else 60)}")
        elif isinstance(v, list):
            parts.append(f"{k}: {len(v)}")
            parts += [_row(r) for r in v[:5]]
            if len(v) > 5:
                parts.append(f"+{len(v) - 5} more")
        elif isinstance(v, dict):
            parts.append(f"{k}: {_row(v)}")
    text = "; ".join(parts)
    return text if len(text) <= CAP else text[:CAP - 3] + "..."


def with_details(reason, tool_input):
    d = describe(tool_input)
    return f"{reason} Details: {d}" if d else reason


EVENT_SECTIONS = ("Purpose:", "Agenda:", "Pre-Work:")
EVENT_CAP = 3000


def _plain(body):
    """HTML body to readable text: list items become bullets, tags are dropped."""
    t = re.sub(r"(?i)<li[^>]*>", "\n- ", str(body))
    t = re.sub(r"(?i)</p>|<br\s*/?>|</ul>|</ol>", "\n", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t)
    return "\n".join(line.strip() for line in t.splitlines() if line.strip())


def event_decision(tool_input):
    """outlook_create_event: deny unless the body follows the Zypheryon invite format, else ask
    with the full event shown. Fails closed on anything unexpected."""
    if not isinstance(tool_input, dict):
        return "deny", "Atlas creates calendar events only through the invite skill, with a title, time and body."
    subject = tool_input.get("subject")
    start, end = tool_input.get("start"), tool_input.get("end")
    body = tool_input.get("body")
    if not (isinstance(subject, str) and subject.strip() and isinstance(start, dict) and isinstance(end, dict)
            and isinstance(body, str)):
        return "deny", "A calendar event needs a title, a start and end time, and a body. Use the invite skill."
    text = _plain(body)
    missing = [s for s in EVENT_SECTIONS if s not in text]
    if missing:
        return "deny", ("The invite body must have Purpose, Agenda and Pre-Work sections. Missing: "
                        + ", ".join(m.rstrip(":") for m in missing) + ". Use the invite skill.")
    atts = tool_input.get("attendees")
    people = []
    for a in atts if isinstance(atts, list) else []:
        if isinstance(a, dict) and a.get("email"):
            kind = a.get("type") or "required"
            people.append(f"{a.get('name') or a['email']} <{a['email']}> ({kind})")
    when = (f"{start.get('dateTime', '?')} to {end.get('dateTime', '?')} "
            f"{start.get('timeZone', '')}").strip()
    lines = [
        "This creates an Outlook calendar event and emails the invite to every invitee at once; it cannot be unsent. "
        "Approve only if the title, invitees and body are right.",
        f"Title: {subject.strip()}",
        f"When: {when}",
        "Invitees: " + ("; ".join(people) if people else "none (hold on your calendar only)"),
        "Teams meeting: " + ("yes" if tool_input.get("isOnlineMeeting") else "no"),
        "Body:", text if len(text) <= EVENT_CAP else text[:EVENT_CAP - 3] + "...",
    ]
    return "ask", "\n".join(lines)


def decision(kind, reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": kind,
                                             "permissionDecisionReason": reason}}))


def main():
    try:
        data = json.loads(sys.stdin.read())
        if not isinstance(data, dict):
            return 0
        name = data.get("tool_name")
        if not isinstance(name, str) or not name.startswith("mcp__"):
            return 0
    except Exception:
        return 0
    parts = name.split("__")
    server = parts[1] if len(parts) > 2 else ""
    tool = parts[-1]
    if "netsuite" in server.lower() or "netsuite" in tool.lower():
        try:
            kind, reason = netsuite_policy.mcp_decision(server, tool)
        except Exception:
            kind, reason = "deny", "NetSuite policy check failed, so the call is blocked."
        if kind:
            decision(kind, with_details(reason, data.get("tool_input")) if kind == "ask" else reason)
    elif tool == "outlook_create_event":
        decision(*event_decision(data.get("tool_input")))
    elif tool in DENY:
        decision("deny", DENY[tool])
    elif tool in ASK_REASONS:
        decision("ask", with_details(f"{ASK_REASONS[tool]} Confirm before it runs.", data.get("tool_input")))
    elif tool in ASK_EXACT or any(fnmatch.fnmatchcase(tool, p) for p in ASK_PATTERNS):
        decision("ask", with_details(f"This changes data in a connected tool ({tool}). Confirm the change before it runs.",
                                     data.get("tool_input")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
