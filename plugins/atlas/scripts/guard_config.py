#!/usr/bin/env python3
"""SessionStart and PreToolUse hook that enforces config integrity.

SessionStart: runs config_integrity.check_integrity(). On hard divergence, prints
a warning that tells Claude to refuse generation skills until the user runs /setup.

PreToolUse: for generation-related tools, checks the legal gate on the template
being used. If the template is unreviewed and legal-gated, blocks the tool call.

Always exits 0. Output is hookSpecificOutput JSON on stdout."""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config_integrity  # noqa: E402

HOOK_EVENT = os.environ.get("CLAUDE_HOOK_EVENT", "")


def session_start():
    """Check config integrity at session start."""
    result = config_integrity.check_integrity()
    if not result["bundle_found"]:
        return

    messages = []
    if result["hard"]:
        messages.append("ATLAS CONFIG INTEGRITY FAILURE — hard divergence detected:")
        for item in result["hard"]:
            messages.append(f"  - {item}")
        messages.append("")
        messages.append("Generation skills (/forge, document generation) are BLOCKED.")
        messages.append("Run /setup to restore approved configuration, or contact your admin.")

    if result["soft"]:
        if not messages:
            messages.append("Atlas config warnings:")
        else:
            messages.append("")
            messages.append("Additional warnings:")
        for item in result["soft"]:
            messages.append(f"  - {item}")

    if messages:
        output = {"hookSpecificOutput": {"message": "\n".join(messages)}}
        print(json.dumps(output))


def pre_tool_use():
    """Check legal gates before generation tool calls."""
    try:
        raw = sys.stdin.read()
        event = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return

    tool_name = event.get("tool_name", "")
    tool_input = event.get("tool_input", {})

    generation_tools = {"Write", "Edit", "NotebookEdit"}
    if tool_name not in generation_tools:
        return

    path = tool_input.get("file_path", "") or tool_input.get("path", "")
    if not path:
        return

    template_markers = {
        "sow": "template-sow-fixed.docx",
        "sow-fixed": "template-sow-fixed.docx",
        "sow-tm": "template-sow-tm.docx",
        "sow-t-m": "template-sow-tm.docx",
        "change-order": "template-change-order.docx",
        "change_order": "template-change-order.docx",
    }

    path_lower = path.lower()
    matched_template = None
    for marker, template_file in template_markers.items():
        if marker in path_lower:
            matched_template = template_file
            break

    if not matched_template:
        return

    allowed, reason = config_integrity.check_legal_gate(matched_template)
    if not allowed:
        output = {
            "hookSpecificOutput": {
                "decision": "block",
                "reason": reason,
            }
        }
        print(json.dumps(output))


if __name__ == "__main__":
    if HOOK_EVENT == "SessionStart":
        session_start()
    elif HOOK_EVENT == "PreToolUse":
        pre_tool_use()
