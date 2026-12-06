import json, os, subprocess, sys, unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "guard_tools.py")
UUID = "mcp__00000000-fake-uuid-0000-000000000000__"


def run(payload, raw=None):
    return subprocess.run([sys.executable, SCRIPT], input=raw if raw is not None else json.dumps(payload),
                          capture_output=True, text=True)


def decide(tool):
    p = run({"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {}})
    assert p.returncode == 0, p.stderr
    if not p.stdout.strip():
        return None, ""
    out = json.loads(p.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse"
    return out["permissionDecision"], out["permissionDecisionReason"]


class GuardTools(unittest.TestCase):
    def test_deny(self):
        for t in ["outlook_send_mail", "outlook_send_draft", "outlook_forward_mail",
                  "outlook_create_filter", "outlook_delete_filter", "outlook_delete_event",
                  "outlook_respond_to_event"]:
            for prefix in (UUID, "mcp__m365__"):
                self.assertEqual(decide(prefix + t)[0], "deny", prefix + t)

    GOOD_BODY = ("<p><b>Purpose:</b> First day setup</p><p><b>Agenda:</b></p>"
                 "<ul><li>Access check</li><li>Lay of the land</li></ul><p><b>Pre-Work:</b> None</p>")

    def event(self, **over):
        ti = {"subject": "Al + Sam First Day Setup",
              "start": {"dateTime": "2026-12-01T08:00:00", "timeZone": "America/Chicago"},
              "end": {"dateTime": "2026-12-01T08:30:00", "timeZone": "America/Chicago"},
              "attendees": [{"email": "al@example.com", "name": "Al"}],
              "body": self.GOOD_BODY, "bodyType": "html", "isOnlineMeeting": True}
        ti.update(over)
        p = run({"hook_event_name": "PreToolUse", "tool_name": UUID + "outlook_create_event", "tool_input": ti})
        out = json.loads(p.stdout)["hookSpecificOutput"]
        return out["permissionDecision"], out["permissionDecisionReason"]

    def test_create_event_asks_and_shows_everything(self):
        d, reason = self.event()
        self.assertEqual(d, "ask")
        for needle in ("Al + Sam First Day Setup", "2026-12-01T08:00:00", "al@example.com",
                       "Purpose: First day setup", "- Access check", "- Lay of the land", "Pre-Work: None"):
            self.assertIn(needle, reason)
        self.assertNotIn("<p>", reason)
        self.assertNotIn("<li>", reason)

    def test_create_event_long_body_not_cut_at_700(self):
        body = self.GOOD_BODY.replace("Access check", "x" * 1500)
        d, reason = self.event(body=body)
        self.assertEqual(d, "ask")
        self.assertIn("x" * 1500, reason)

    def test_create_event_denied_without_template_sections(self):
        for missing in ("Purpose:", "Agenda:", "Pre-Work:"):
            d, reason = self.event(body=self.GOOD_BODY.replace(missing, "Nope:"))
            self.assertEqual(d, "deny", missing)
            self.assertIn(missing.rstrip(":"), reason)

    def test_create_event_denied_when_incomplete_or_malformed(self):
        for over in ({"subject": ""}, {"body": None}, {"start": None}, {"end": "8am"}):
            self.assertEqual(self.event(**over)[0], "deny", over)
        p = run({"hook_event_name": "PreToolUse", "tool_name": UUID + "outlook_create_event", "tool_input": "x"})
        self.assertEqual(json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_create_event_without_invitees_says_so(self):
        d, reason = self.event(attendees=[])
        self.assertEqual(d, "ask")
        self.assertIn("none (hold on your calendar only)", reason)

    def test_sends_and_deletes_ask(self):
        for t in ["outlook_delete_draft", "teams_send_chat_message", "teams_send_channel_message",
                  "teams_reply_channel_message", "teams_create_chat", "delete_rows", "delete_column",
                  "delete_attachment", "delete_folder"]:
            for prefix in (UUID, "mcp__m365__"):
                self.assertEqual(decide(prefix + t)[0], "ask", prefix + t)

    def test_teams_ask_shows_message_text(self):
        text = "Can you confirm the cutover is Friday at 9 AM? " * 4
        p = run({"hook_event_name": "PreToolUse", "tool_name": "mcp__m365__teams_send_chat_message",
                 "tool_input": {"chatId": "19:abc", "content": text}})
        out = json.loads(p.stdout)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "ask")
        self.assertIn("19:abc", out["permissionDecisionReason"])
        self.assertIn(text[:150], out["permissionDecisionReason"])

    def test_deny_reason_is_plain(self):
        d, reason = decide(UUID + "outlook_send_mail")
        self.assertEqual(d, "deny")
        self.assertIn("never sends email", reason)

    def test_ask(self):
        for t in ["add_rows", "update_rows", "add_columns", "update_column", "attach_url", "create_sheet",
                  "create_folder", "create_workspace", "execute_sheet_write", "execute_report_write",
                  "share_sheet", "share_workspace", "get_sheet_share_link", "post_document_thread_comment",
                  "create_meeting_agent", "outlook_create_label", "outlook_delete_label"]:
            self.assertEqual(decide("mcp__abc123__" + t)[0], "ask", t)

    def test_passthrough(self):
        for t in ["outlook_email_search", "outlook_create_draft", "outlook_create_reply_draft", "get_sheet",
                  "get_columns", "teams_list_chats", "execute_sheet_read", "search_meetings"]:
            self.assertEqual(decide("mcp__abc123__" + t)[0], None, t)

    def test_netsuite_server_denied_whatever_the_tool(self):
        for name in ("mcp__netsuite__get_record", "mcp__claude_ai_NetSuite__runSuiteQL", "mcp__my-netsuite-x__anything"):
            d, reason = decide(name)
            self.assertEqual(d, "deny", name)
            self.assertIn("NetSuite", reason)

    def test_netsuite_tool_on_uuid_server_denied(self):
        self.assertEqual(decide(UUID + "netsuite_run_query")[0], "deny")

    def test_non_mcp_and_malformed(self):
        self.assertEqual(decide("Bash")[0], None)
        self.assertEqual(decide("Read")[0], None)
        for raw in ("", "not json{", "[]", "null", json.dumps({"tool_name": 5}), json.dumps({})):
            p = run(None, raw=raw)
            self.assertEqual((p.returncode, p.stdout), (0, ""), raw)

    def ask_reason(self, tool_input):
        p = run({"hook_event_name": "PreToolUse", "tool_name": "mcp__abc__update_rows", "tool_input": tool_input})
        out = json.loads(p.stdout)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "ask")
        return out["permissionDecisionReason"]

    def test_ask_reason_shows_the_change(self):
        reason = self.ask_reason({"sheetId": 42, "rows": [
            {"id": 111, "cells": [{"columnId": 5, "value": "In Progress"}, {"columnId": 7, "value": "2026-11-03"}]},
            {"id": 222, "cells": [{"columnId": 5, "value": "Complete"}]}]})
        self.assertIn("Details: sheetId=42; rows: 2", reason)
        self.assertIn("row 111, 5=In Progress, 7=2026-11-03", reason)
        self.assertIn("row 222, 5=Complete", reason)

    def test_ask_reason_is_capped(self):
        rows = [{"id": i, "cells": [{"columnId": 1, "value": "x" * 80}] * 10} for i in range(20)]
        reason = self.ask_reason({"sheetId": 1, "rows": rows})
        self.assertLessEqual(len(reason.split("Details: ", 1)[1]), 700)
        self.assertIn("+15 more", self.ask_reason({"rows": [{"id": i} for i in range(20)]}))

    def test_ask_reason_without_input_has_no_details(self):
        self.assertNotIn("Details:", self.ask_reason({}))


if __name__ == "__main__":
    unittest.main()
