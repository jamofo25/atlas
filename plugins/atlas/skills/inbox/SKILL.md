---
name: inbox
description: "Batch inbox triage and reply drafting. Use for \"clear my inbox,\" \"draft replies for the last few emails.\""
argument-hint: "[client] [details]"
---
# Inbox Triage

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

1. `scout` fetches unread mail (noise filtered: newsletters, automated, noreply) mail only. Teams asks come from `/teams` (run it, or read open `teams` rows in `~/.atlas/state/todo.md`), so the two never double-list. Teams is read-only; no Teams writes. Teams items are listed in Needs attention, and any reply is drafted as text for the user to post themselves.
2. List Sender / Subject / Received / Needs, mail and Teams in separate tables. Ask which to draft and any direction (AskUserQuestion).
3. Draft each mail via the email skill and save as Outlook reply drafts, ending with the signature block built from the profile (see `standards/tools.md`). Never send.
