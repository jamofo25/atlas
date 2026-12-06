---
name: dev-ticket
description: "Submit a ticket to the Meridian Development Tracker in Smartsheet. Use on \"dev ticket\", \"submit a ticket\", \"log a bug for DevPartner\", \"request a development change\", \"add to the dev tracker\". Open to everyone; triage is the devboard skill."
argument-hint: "[client] [what is needed]"
---

# Dev Ticket

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

Sheet ID, cached schema, and column IDs: `standards/tools.md` (Dev Tracker). Skip `get_columns`. Contact cells take `objectValue` `{"objectType":"CONTACT","email":...}`.

## 1. Interview (AskUserQuestion, one batch, only what is not already stated)
- **Client:** strict picklist. Offer the clients from the profile `clients`, plus Other (only Other when `clients` is empty). If the sheet rejects a value, show the error and ask again; never invent a value.
- **Type:** Task, Solution, Enhancement, Bugfix, Hotfix, Investigation.
- **Task Name:** short, specific, starts with the object or script (not "Fix issue").
- **Details:** what is wrong or wanted, where it shows up, the expected result. For a bug: repro steps and what should happen.
- **Priority:** Low, Medium, High, Critical. Default Medium.
- **NetSuite Case #:** optional.

Never fill gaps. A vague answer gets one focused follow-up.

## 2. Clarity gate
First, native check: follow `standards/native-first.md`. If native setup, a no-code tool, or an owned SuiteApp would meet the request, say so and offer to submit that instead (often a config ticket, not a dev ticket). If the user still wants custom work, log the override and continue. End Details with the "Native options considered" line.

- **Details only (no doc):** simple and unambiguous. A bugfix with repro steps and an expected result; a label, field, or form tweak; a single saved search change.
- **Doc first:** anything that could lack clarity: unclear trigger or data source, more than one record type or script, an integration, or no clear acceptance criteria. Tell the user why, then:
  - enhancement or small change: run the onepager skill
  - multi-script solution or integration: run the sdd skill

  Wait for the document. Put its shared-drive link in Supporting Documentation (ask the user for the link after they upload it; never invent a URL).

## 3. Duplicate check
Read open rows (Status not Closed; the Done box is unreliable) for the same client. Compare task names for similarity. Show matches as Ticket / Task / Status / Assigned To. The user decides: submit anyway, or stop. Do not auto-skip.

## 4. Fixed fields
| Column | Value |
|---|---|
| Status | Submitted |
| Submitted By | profile email, as a contact `objectValue` |
| Date Identified | today |
| Documentation Needed | checked when no document is attached |
| Assigned To, Due Date | blank (triage sets them) |

Only Priority and NetSuite Case # are submitter-set beyond the description fields (Client, Type, Task Name, Details, Supporting Documentation). Omit unused columns instead of passing blanks. Project is not set by the submitter.

## 5. Write
1. Show a mapped preview: Sheet / Column / Value, one line per column.
2. Get explicit confirmation.
3. `add_rows` (the plugin asks for permission; that is expected).
4. Read the row back. Verify the picklist cells (Client, Type, Priority, Status) hold values, not plain text, and Submitted By is a contact. Report any mismatch; do not silently fix.
5. Return the MRD.#### ID and the row link.

Pipe Task Name and Details through `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/lint_voice.py" -` before the preview and fix any hit.
