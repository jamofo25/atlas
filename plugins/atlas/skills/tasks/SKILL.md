---
name: tasks
description: "Push recap action items to Smartsheet task sheets or the Zypheryon Development Tracker. Use after a recap or when the user says \"add these to Smartsheet.\""
argument-hint: "[client] [details]"
---
# Action Items Sync

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

Source is a meeting: have `meeting-analyst` extract the action items first (its `action_items` field); otherwise work from the recap or notes given.
Owner TBD items stay TBD; never assign. Map each item to sheet, columns, owner, due date. Preview (Sheet / Row / Column / Old / New), get explicit confirmation, write, then read the rows back and verify (picklist and contact cells sometimes render as text). Development work routes to the Zypheryon Development Tracker only if the user says it's a dev ticket (for submitting a ticket, `dev-ticket` is the path).
