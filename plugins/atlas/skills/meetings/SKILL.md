---
name: meetings
description: "Sweep Read AI for every meeting since the last sweep that hasn't been processed, and write its context, decisions, and action items into the client and project files (or internal/meetings.md for Zypheryon-internal meetings). Use for \"/meetings\", \"capture my meetings\", \"sweep Read AI\", or \"don't lose context from today\". Runs automatically as the first step of /eod."
argument-hint: "[since YYYY-MM-DD | today | <client>]"
---

# Meeting Sweep

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

Goal: no conversation goes uncaptured. Every Read AI meeting gets processed exactly once by the team, by this sweep or `/recap`, and is logged in the team ledger: one file per person in `state-shared/meetings/<profile slug>.md`. Read every file in that folder; write only your own (one writer per file, so sync client never makes conflict copies). A meeting in anyone's file is already captured and is skipped.

Write-back follows the `client-context` skill (auto-apply vs ask-first, source tags, `~/.atlas/state/context-log.md`). Smartsheet is never written here. Nothing is sent. No recaps or drafts are produced.

## 1. Window
- Default: from the user's last sweep to now, capped at 5 business days back. Last sweep = the latest `Captured at` in the user's own ledger file. If the cap cut anything off, say so in one line and offer `/meetings since YYYY-MM-DD`.
- No such row: the last 5 business days.
- `since YYYY-MM-DD`: that date to now (cap still applies unless the user confirms a wider window). `today`: today only. A client name: same window, that client only.
- Times are in the profile `timezone`. Convert to a UTC range covering full local days, per `standards/tools.md` (Read AI).

## 2. List and dedupe (inline, no agent)
1. `list_meetings` for the window, no expand. Paginate until done; say if anything was not covered. This lists the user's own meetings.
2. Re-read the ledger files in `state-shared/meetings/` now (they may have changed). Drop any meeting whose Read AI ID is already in any of them: someone else, or an earlier run, captured it.
3. Also drop a meeting processed before the ledger existed: same date and title appears as a source tag in `~/.atlas/state/context-log.md` or in the client files. Add it to the user's own ledger file with Captured by `prior` so the check is not repeated.
4. Drop meetings with no data (bot never joined, or `end_time_ms` null long after the slot). Keep them for the gap check in step 3.
5. Show one table before processing: Date / Time (12-hour, for example 2:30 PM) / Title / Likely client / Status (new, skipped, no data). If more than 8 new meetings, process them in batches of 6 and keep going without asking.

## 3. Gap check (one `scout` call, in parallel with step 4)
Ask `scout` for Outlook calendar events in the window that the user attended or organized (not declined, not personal blocks, not OOO), with attendees. Return only events with no Read AI meeting at a matching time and similar title. These are conversations at risk of being lost: list them in the final summary and offer to capture from the user's notes (recap notes mode rules: notes only, nothing filled from the invite title).

## 4. Analyze (parallel `meeting-analyst`, one per new meeting)
Prompt each with the meeting ID plus: "Also return `context_facts`: [{target: client|project|internal, text, stated_by}] for durable facts stated in the meeting: project status, dates committed to, new contacts with roles they stated, systems or integrations, glossary corrections. Facts only, no inference. Also return `project_hint`: the project or workstream discussed, from the title and topics, or null."

The analyst resolves the client via `clients/roster.md`. Classify each result:
| Result | Route |
|---|---|
| Client resolved | Client write-back (step 5) |
| All attendees Zypheryon (see `team/`) and no client discussed | Internal log (step 6) |
| Zypheryon-internal meeting about one client (prep, design huddle) | Client write-back, with internal-only items to `internal.md` |
| Prospect or unknown external party | Internal log, flagged; offer new-client scaffolding (see `client-context`) if it looks like an engagement |
| Personal or non-work | Skip, list in summary |
| Client ambiguous | Nothing written; queue in `~/.atlas/state/writeback-queue.md` with candidates |

## 5. Client write-back (auto-apply per `client-context`)
Pick the project: if the client has one active project, use it; else match `project_hint` and the title against `clients/<slug>/projects/*/project.md`. No clear match: write client-level facts only and queue the action items in `~/.atlas/state/writeback-queue.md` with the candidate projects.

| From the analyst JSON | Goes to |
|---|---|
| `decisions` with `firm: true` | `decisions.md` (append-only, who decided, source) |
| `decisions` with `firm: false` | `project.md` Status line only if it changes status; otherwise drop |
| `action_items` | `project.md` Open items: Item / Owner (as stated, else "Owner TBD") / Status "Open". Due date in the Item text only if stated. Match existing rows first: update status on a match, never duplicate |
| `open_questions` | `project.md` Open items, prefixed "Q:", owner as stated or "Owner TBD" |
| `context_facts` | `client.md` or `project.md` per the auto-apply table; status lines carry "as of" the meeting date |
| `internal_only` | `internal.md`, facts only |
| `glossary_suspects` | Ask-first queue, never auto-applied |
| `raide_candidates` + client-facing action items | Queue under the client in `~/.atlas/state/writeback-queue.md` as "Open Smartsheet proposals (from /meetings)", one line per candidate. `/recap` or `/raide` previews and writes them on the user's yes |

Every line gets `[src: <profile name> <YYYY-MM-DD> ReadAI "<title>"]`. Every change gets a `~/.atlas/state/context-log.md` line. Conflicts with an existing sourced line, pricing, scope, and budget hours go to the ask-first queue, never auto-applied. Never rewrite a line authored by another person.

## 6. Internal log
Append to `internal/meetings.md` in the workspace under the meeting's date, newest first:
```
### YYYY-MM-DD | <title> [src: <profile name> <YYYY-MM-DD> ReadAI "<title>"]
Attendees: <names>
- Decision: ...
- Action: <item> | Owner: <name or Owner TBD> | Due: <stated or blank>
- Open: <question> | Owner: <name or Owner TBD>
```
People and HR items (intern feedback, performance, compensation, staffing) are written as plain facts only, never characterized. Log each entry in `~/.atlas/state/context-log.md`.

## 7. Ledger and close
- Add one row per processed meeting to the user's own file, `state-shared/meetings/<profile slug>.md` (create it from `state-shared/meetings/_template.md` if missing), using its columns: Meeting ID / Date / Title / Client (slug, or `internal`) / Captured by (`<profile name>`) / Captured at (now, profile timezone, as `MM.DD.YYYY h:mm AM/PM`, for example `10.28.2026 2:05 PM`). Re-read the ledger files in `state-shared/meetings/` just before writing and add only IDs still absent from all of them. Skipped personal meetings are not added.
- Lesson capture (see the `lesson` skill) applies if a design meeting produced something reusable.
- Reply in this shape, nothing longer:
  - One line: "Processed N meetings (X client, Y internal), skipped Z (W already captured by others). Context updated: N changes (see /eod)."
  - Short table: Meeting / Routed to / Decisions / Actions / Queued.
  - At-risk list from the gap check, if any.
  - Client meetings the user attended, offered as `/recap` first passes.

## Rules
- Never invent owners, dates, or decisions. Owner TBD stays TBD.
- Never move `internal.md` content toward client-facing files, and never into the Smartsheet queue.
- No credentials, ever. Record locations only.
- Read AI mistranscribes names; check the client glossary and `standards/tools.md` before writing a name into any file. Unconfirmed names go to the ask-first queue.
