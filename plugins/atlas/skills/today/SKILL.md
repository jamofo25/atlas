---
name: today
description: "The user's daily plan. Pulls today's calendar and mail, their own RAIDE, plan, and dev items, their reports' work, and their clients' open items from Smartsheet feeds, builds a time-blocked day, carries forward yesterday's open items, saves it with notes, and lists first passes. Use for \"today,\" \"morning brief,\" \"plan my day,\" or \"what's on my plate.\""
argument-hint: "[client] [full]"
---
# Today

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

**No questions.** `/today` never calls AskUserQuestion and never stops to confirm. The user wants the plan spelled out: top priorities, meetings, what to review. Where something is unclear, take the sensible default and note it in one line on the page. This overrides the "ask when underspecified" rule for this skill only. Questions, the write-back queue, and close-outs belong to `/eod`.

Read-only. Nothing is written to the calendar, mailbox, Teams, or Smartsheet. Times in the profile `timezone`. Source IDs, schemas, and the hours tiers are in `standards/tools.md` under "Atlas feeds". Never pull a report into the main session; `scout` reads and reduces.

## Scope (from the profile)

| Group | Who or what |
|---|---|
| Me | Profile `name`, `email`, `employee_id` |
| Team | Profile `reports` (names; match email and display-name variants). If `reports` is empty, omit this group everywhere |
| My clients | Profile `clients` slugs (resolve aliases and sheet names via `clients/roster.md`). Empty `clients` (internal admins): omit this group, the client scouts, and the client flags, even with `full` |

## Keep it lean
`/today` is the first prompt of the day and must stay cheap. Every turn re-reads the whole context, so:
- Start the two scouts and `/teams quick` in one message, and wait for all three.
- Read the profile, the effective role, the carryover file, and `~/.atlas/state/todo.md` once each. Never re-read a file already in context.
- Build the page from the scout tables, then write the daily file with one Write. No drafts, no second pass.

## 0. Mode (decide, don't ask)
- **Role:** run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/atlas_config.py" show` once. Effective role `lead` or `pm` = **flags on** (Team and Client groups). Anyone else = **flags off**: skip the all-client reports and the Team and client flags section, unless the user passes `full`.
- **Today's file already exists** (usually built at `/eod` the night before): refresh it. Run Scout B for calendar changes and email since the file was written, plus `/teams quick`. Skip Scout A. Merge the deltas into the page and show it.
- **No file for today:** full build (steps 1 to 3).
- `full` argument: full build even if the file exists, flags on for everyone, and the full Teams sweep.

## 1. Carryover
Read the most recent prior `~/.atlas/daily/` file. Every first pass or item not marked done, plus anything under `## Carry to tomorrow` and `## Notes` marked open, comes forward with its original date. If that day was never closed (no `/eod`), carry everything not marked done and say so in one line; `/eod` or the user marks things done later.

## 2. Fetch (in parallel: two `scout` calls plus `/teams quick`)
**Teams.** Run `/teams quick` alongside the scouts, in no-ask mode: unmapped chats are logged with Confirmed `no` and left for `/eod`. Its one-line report goes in the header. `full` runs the full `/teams` sweep instead.

**Scout A, Smartsheet.** Report and sheet IDs and column schemas are in `standards/tools.md`, section "Atlas feeds". Pass them in the brief so the scout makes no discovery calls (`get_columns`, `search`, `get_resource_guide`). Compact tables only, capped at 40 rows per section, sorted by due date. Call budget: one call per feed listed below, plus pagination.
- **Me (current-user reports, no name filtering needed):**
  - "All Project RAIDES Assigned to me": drop Complete or Closed.
  - "Atlas - My Open Cases": Subject / Client / Status / Priority / Due / Case #.
  - "Atlas - My Plan Tasks": Task / Plan / Status / Finish / % Complete.
  - "Atlas - My Dev Tickets": Ticket / Task / Client / Status / Priority / Due / Estimated LOE.
  - RAIDE rows with no due date are counted in one line, not listed (`full` lists them).
- **Utilization:** one filtered lookup on Employee Internal ID = profile `employee_id`, returning WTD / MTD / QTD / YTD only.
- **DevPartner Project Tracker** (Status not Closed): only if the profile has `devpartner: yes`.
- **Flags on only:** "MS - Ad-Hoc Support (Open)" and "Phase One, Two, Three - Open Items (All Clients)". Keep rows for the user's clients, or assigned to someone in the profile `reports` (Team group, only if `reports` is not empty). Return only Subject / Client / Assigned To / Status / Due / Flag columns.
- **Fallback:** if a "Atlas - My ..." report has no ID in the feeds table yet, or isn't shared with the user, say so in one line. For cases, filter the MS Ad-Hoc report to the user. For plan tasks, read only the plan sheets of clients with a meeting today. For dev tickets, read the Dev Tracker filtered to the user.

Tag each row Me, Team (with the person), or Client (with the client) so the main session can group without re-reading. A row assigned to the user is Me only, even when it also matches a client; dedupe by sheet and row ID.

**Scout B, Microsoft 365.** Call budget: one calendar search and at most two email searches.
- **Calendar:** today's events with attendees and the user's response, plus a count of meetings for the rest of the week. Note gaps of 30 minutes or more.
- **Email:** one search for the last 3 business days with the user on To where the last message is from someone else and asks for something or is unanswered; one search for flagged. Skip newsletters, automated, noreply, calendar notices. Cap 15 threads.

`full` (weekly sweep) adds: Me rows with no due date or a due date more than 7 days out (normally capped); 5 business days of email and Teams; yesterday's sent mail and meetings for unlogged commitments; all of the user's clients in the client flags; a stale cleanup list (open Me RAIDE and case items with no update in 90+ days (use the sheet's Modified column when the report lacks one)) as a first pass. A client name limits the client flags to that client.

## 3. The plan (what the user sees in chat)
Short and in this order. Buckets: Overdue / Due today / Due in 7 days / Urgent or high / On hold. Due "TBD" or blank counts as no date, never overdue.

1. **Header (one or two lines):** date, utilization WTD / MTD / QTD / YTD, meetings today, open focus time, Teams line. Technical users (effective `technical` true) also get the review line from `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/pr_review.py" queue --count` (run alongside the scouts; skip silently if it exits non-zero). The oldest PR becomes a first pass: "`/pr-review repo#n`".
2. **Meetings today:** Time (12-hour, for example 9:30 AM) / Meeting / Note. Note is one line: what to bring or decide, "not accepted", "moved", or a prep pointer. Focus blocks go in the gaps, tied to a named priority. Flag conflicts.
3. **Top priorities (max 10, ranked):** what the user must do or review today. Order: blocking someone, overdue, due today, meeting-dependent, then the rest. One line each with source and Case # or MRD #. Include open `~/.atlas/state/todo.md` rows (source `todo #n`); rows open over 14 days get a stale flag. Hours-tier crossings (tier text from `standards/tools.md`) count as a priority only when newly crossed.
4. **Meeting prep:** one or two lines per client meeting (open items from the feeds plus anything new). Mention `/agenda <client>` for status meetings; don't run it.
5. **Team and client flags (flags on only; max 5 rows each; omit Team if the profile has no reports).** With flags off, show one line instead: "Client flags: say `/today full`." The section covers: overdue, blocked or on hold, aging, Owner TBD. Person or Client / Item / Due / Flag. The rest goes to the file only.
6. **First passes:** up to 3 numbered one-liners (reply draft, prep notes, recap, nudge draft, agenda). The user says a number when they want one; no question, no AskUserQuestion. This list is the end-of-task "what else" offer.
7. One line if `~/.atlas/state/writeback-queue.md` has entries: "<n> ask-first items queued for /eod." Never walk the queue here.

## 4. Save and notes
Write `~/.atlas/daily/YYYY-MM-DD.md` with the full detail: the plan above plus tiles (counts per bucket for RAIDE, plan, dev), the complete team and client tables, every open item with source and row ID, first passes with status (open / in progress / done), and a `## Notes` section.
- Any time the user says "note", "remember for today", or gives context about an item, append it to `## Notes` with the time (12-hour, for example 2:05 PM) and the row or client. Mark notes open or done.
- Update statuses in the file as items finish during the day.
- When the user asks what needs attention, paste the top priorities and overdue items in chat.
- Smartsheet changes the user asks for from the page (due date, status, comment) follow the write rule in `standards/tools.md`: Sheet / Row / Column / Old / New preview, then a yes.
