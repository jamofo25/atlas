---
name: devboard
description: "Triage the Zypheryon Development Tracker in Smartsheet: unassigned, blocked, aging, missing one-pagers, mismatched status. Use for dev board review or assignment planning."
argument-hint: "[client] [details]"
---
# Dev Tracker Triage

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

First, check the effective role with `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/atlas_config.py" show` (roles come from `team/roles.md`, never the profile file). If it is not `pm` or `lead`, reply "Triage is for leads and PMs. Use dev-ticket to submit a ticket." and stop.

Sheet: Zypheryon Development Tracker (ID in `standards/tools.md`). Row IDs are ZY.####, the same ticket number used in branch names (`feature/ZY-####`). `scout` fetches the rows (filtered by client if given) and returns a compact table; you apply the flags below.

Flag, in this order:
1. Status Submitted or Backlog with no Assigned To.
2. On Hold, or Due Date passed and not Closed.
3. Not modified in 14 days and not Closed.
4. Documentation Needed checked with no Supporting Documentation link (missing one-pager or SDD).
5. Status that contradicts other columns (Closed but Done unchecked, In Development with no assignee).
6. Missing PR evidence, Type not Investigation: Internal Review with PR Link blank, Client Review with PR Approved unchecked, or Closed with Merged to Main unchecked. These are the board's gate rules; the columns are written by the dev-automation sync, so suggest opening or fixing the PR, never ticking the box.

Table: Ticket / Client / Issue / Suggested action / Suggested owner (team roster in `team/`; DevPartner for execution work). Suggestions only. Any status or assignment change goes through preview (Row / Column / Old / New), explicit confirmation, and read-back verify.
