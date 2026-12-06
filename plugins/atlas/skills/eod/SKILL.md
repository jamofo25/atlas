---
name: eod
description: "End-of-day close: mark today's plan items done, queue write-backs, and set carryover for tomorrow. Use for \"/eod\", \"wrap up my day\", or \"close out today\"."
argument-hint: "[sent]"
---
# End of Day

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

No agents beyond the meeting sweep and the Teams sweep. Reads local files only after step 0, unless the argument is `sent`.

0. Run the `/meetings` sweep first (skip if the user's latest `Captured at` in the user's own ledger file `state-shared/meetings/<profile slug>.md` is under an hour old). Its writes land in today's context log, so step 3 covers them.
0b. Run the `/teams` sweep (3 business days, skip if one ran in the last hour). New rows land in `~/.atlas/state/todo.md`; replies the user already sent close their rows. The step 2 multi-select then covers them.
1. Read `~/.atlas/daily/YYYY-MM-DD.md` (today). Missing: say so and offer to build one from this session's work.
2. Ask in one multi-select which open items and first passes are finished. Include open rows from `~/.atlas/state/todo.md` in that multi-select and mark finished ones done (Done = today). Update statuses (open / in progress / done) in the file.
3. Context digest: show today's `~/.atlas/state/context-log.md` lines as a table (client / file / change / source) so the user can spot errors after the fact; they revert any they dislike by saying which (restore the old text from the log; shared drive version history is the second undo). Then show remaining `~/.atlas/state/writeback-queue.md` ask-first items and ask which to apply (multi-select). No commit step: the workspace is a shared folder, not a repo.
4. Write a `## Carry to tomorrow` section in today's file: unfinished items with source, ranked, plus any meeting prep tomorrow needs. `/today` reads the latest one.
5. Reply with a 3-line summary: done count, carried count, context changes.
