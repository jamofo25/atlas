---
name: log
description: "The user's personal to-do list. Add an item, mark one done, or list open items. Open items surface in /today (Needs you) and /eod. Use for \"/log [text]\", \"/log done [n or keyword]\", \"/log list\", or \"add this to my to-do\"."
argument-hint: "<text> [by <date>] | done <n or keyword> | list"
---
# Log

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

A small personal to-do list in `~/.atlas/state/todo.md` (personal, never synced or shared). Local only: no Smartsheet, no email, no agents, no approval needed. For client RAIDE items use `/raide`; for dev work use `/tasks`.

## File shape
`~/.atlas/state/todo.md` holds one table. Numbers are permanent, never reused.

| # | Item | Client | Due | Added | Status | Done |
|---|---|---|---|---|---|---|

Status is `open` or `done`. Added and Done are `YYYY-MM-DD`. Create the file with this header if missing.

## Commands
**`/log <text> [by <date>]`** (default)
1. Match the client against `clients/roster.md` aliases found in the text. No match: leave Client blank. Never guess.
2. Parse a due date only if the user gave one ("by Friday", "10.16", "before OOO"). Resolve to `YYYY-MM-DD` using today's date in the profile timezone; relative to OOO or ambiguous phrases: leave blank and keep the phrase in Item. Otherwise blank.
3. Append a row with the next number, status `open`. Keep Item to the user's wording, trimmed to one line. No em dashes.
4. If an open row has near-identical text, say so in one line and skip the add.
5. Reply with one line: `Logged #<n>: <item> (<client>, due <date>)`.

**`/log done <n or keyword>`**
Match by number, or by keyword against open Items. One match: mark `done`, set Done to today, reply in one line. Several matches: ask which, through AskUserQuestion. None: say so and show open items.

**`/log list`**
Show open items as a table (# / Item / Client / Due / Age in days), overdue first, then by due date, then undated oldest first. Add one line: `<n> done in the last 7 days`. Nothing open: say so.

## Teams rows
`/teams` appends rows here automatically (Item starts `Teams <chat>, <from>:` or `Promised:`). The message id and link live in `~/.atlas/state/teams-processed.md`, so no duplicate is added for a message already logged. `/log done <n>` on a Teams row also marks its ledger row `closed todo #n`.

## Used by other skills
- `/today` reads open rows and lists them in Needs you (source `todo #n`); overdue or due-today rows rank with the other overdue items, undated rows go under Low.
- `/eod` asks which open rows are finished and marks them done.
- Rows older than 14 days that are still open get a "stale" flag in `/today`.
