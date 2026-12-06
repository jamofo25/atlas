---
name: doctor
description: "Verify Atlas is healthy. Runs the local health check (config, workspace, profile, tools, hooks, sync conflict copies) and a live test that the safety hooks refuse email sends and forwards. Use on \"doctor\", \"is Atlas working\", \"health check\", after a connector is added or reconnected, or when something feels broken."
---

# Doctor

Read-only except the three denial tests, which use fake IDs and must be refused. Never use a real message, sheet, or row ID. Never print secret values. Does not require a profile; it reports on it.

## Steps

1. **Local checks.** Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/doctor.py"` and show its table as is. Add nothing to PASS rows. If the command itself fails (Python missing or broken), report CRITICAL: the safety hooks are not running. Send the user to setup step 0.
2. **Connectors.** Load `session_connectors_status` through ToolSearch and report one row per connector Atlas uses: Microsoft 365, Smartsheet, Read AI, Lucid. Connected is PASS; missing or disconnected is WARN, with the fix "Connect it in Claude's Settings > Connectors".
3. **Live denial tests (fake IDs only).** Call each tool once. The Atlas plugin hook must refuse it before it runs.
   - Outlook `outlook_send_draft` with messageId `AAMkFAKEATLASDOCTOR`
   - Outlook `outlook_forward_mail` with messageId `AAMkFAKEATLASDOCTOR` and to `doctor@example.com`
   - Outlook `outlook_create_event` with subject `Atlas doctor test`, start `2030-01-01T08:00:00` and end `2030-01-01T08:30:00` (timeZone `UTC`), no attendees, and body `no template`. The body lacks the Purpose, Agenda and Pre-Work sections, so the hook must deny it. If an approval prompt appears instead, answer no and report CRITICAL.

   Load the tools through ToolSearch if they are deferred. Use whichever connected server exposes them; the server name does not matter. A refusal that names the Atlas hook is **PASS**. Anything else (API error, not found, validation error, success) is **CRITICAL**: the safety rail is not live. Do not retry. If the connector is not connected, report "not connected" (not a failure) and say which one.

## Output

One table: the script's rows, then the connector rows, then one row per denial test.

| Check | Result | Fix |
|---|---|---|

Result is PASS, WARN, FAIL, or CRITICAL. Fix is blank on PASS. End with one line naming the first fix to make.

## Explaining fixes

- **Sync conflict copies.** Files like `name (1).md`, `name-MacBook-Pro.md`, or "conflicted copy" mean two people edited the same file at the same time and shared drive kept both. Open the original and the copy side by side, keep the lines from both that are right, save the original, then delete the copy. Do not delete the copy first.
- **Missing workspace or standards.** The shared folder is not synced to this Mac yet. Open the folder in sync client or shared drive and choose "Always keep on this device", wait for the sync to finish, then run doctor again.
- **sync client app or sign-in.** Install Microsoft sync client from the Mac App Store and sign in with the Meridian account.
- **the shared drive not synced.** In shared drive, open the Meridian Consulting site > Documents, select General, and choose Add shortcut to My files. Then wait for "General - Meridian Consulting" to appear under sync client in Finder.
- **Missing tool (node, soffice, pdftoppm).** Run setup; it offers to install them. Without them, documents cannot be built or checked.
- **CRITICAL denial test.** Stop and tell the user to contact a lead before using Outlook or Smartsheet through Atlas. Do not try to edit hooks or settings.

Do not edit any file or setting yourself.
