---
name: recap
description: "Build a Meridian meeting recap from Read AI data. Use when the user asks for a recap, meeting recap, status meeting recap, or recap email for any client or internal meeting, even if they don't name the meeting precisely."
argument-hint: "[client] [meeting or date]"
---

# Meeting Recap

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

Format is authoritative in `standards/recap-format.md`. This skill is the workflow.

## 1. Identify client and meeting
- Resolve the client via `clients/roster.md`. Read `clients/<slug>/client.md` (Read AI folder ID, glossary, contacts, active projects) and the relevant `project.md` files.
- Ambiguous date or client: check the Outlook calendar first for the exact window and attendee list.
- Finding the meeting: `scout` lists Read AI candidates (client folder when `client.md` has a folder ID, otherwise the full local day in UTC) and the Outlook invite.
- More than one candidate: list title, time, attendees and ask. Never guess.
- Bot never joined (no data, or `end_time_ms` null long after the slot): say so and ask for notes or a transcript.
- **Notes mode:** when the user pastes notes or a transcript instead, skip step 2 (no `meeting-analyst`, no Read AI pull). Take attendees and times from the Outlook invite, build from their notes only, and mark every action owner or decision not stated in the notes as "Owner TBD" or leave it out. Steps 3 to 9 still apply, and the checklist adds "Built from the user's notes, not a recording." Never fill gaps from the invite title or past meetings.

## 2. Pull
Send the meeting ID to `meeting-analyst`. It pulls the meeting (transcript only when needed), fixes names against the glossary, and returns structured JSON. Work from that JSON, not the raw meeting.

## 3. Clean
- Review `glossary_suspects` against `standards/tools.md` and the client glossary. Unresolvable names go to the checklist, never silently guessed.
- Attendance and recipients come from the Outlook invite, not Read AI.

## 4. Internal vs client-facing
- All attendees @meridian-consulting.example: internal variant, named owners in bullets. Same Decisions Made, Action Items, Risks format as every recap; only an external status meeting recap adds Budget Metrics.
- Any external attendee: client-facing. Exclude everything in `internal.md` and anything about budget internals, staffing, politics, escalations.

## 5. Build
- Group Action Items by party (Meridian / client). Decisions Made and Risks are always flat bullet lists with no sub-labels or nesting; name the workstream inside the bullet only where it helps.
- Decisions Made: real decisions plus brief or soft ones (agreed plans, processes, priorities), past tense, complete. Never open policy questions. Only `firm` decisions go to `decisions.md`.
- Outlook connector cannot style tables (see `standards/recap-format.md`). Create the Budget Metrics table plain and add "Apply table borders and header fill in Outlook" to the checklist.
- Budget Metrics: include ONLY in an external status meeting recap (the client's recurring status meeting, e.g. "Weekly Status Meeting"). Leave the whole section out for working sessions, design sessions, internal meetings, and any other recap. When in doubt about the meeting type, ask.
  - Table is Project | Budgeted Hours | Actual Hours | Hours Remaining, one row per project or ad-hoc support line, built from the project RAIDE (or MS RAIDE) via `scout` (Estimated Hours, Case Total Hours, Case Total Hours this month); cite the sheet.
  - Fixed-fee rows: Budgeted Hours "N/A (fixed fee)", Actual and Remaining left blank.
  - Only sourced numbers. Note missing ones in a line under the table; never invent.
  - In the Outlook draft, render it as an HTML table in the style given in `standards/recap-format.md`. Use only allowed tags and no style attributes (`standards/tools.md`, Draft font); borders and fills cannot be applied.
- Risks holds risks only. Open questions, pending verifications, and unresolved items go under Action Items (Owner TBD if no owner stated), never under Risks. Omit Risks if none.
- Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/lint_voice.py"` on the draft.
- Client-facing: run `qa-gate` (client slug, type recap) and fix every FAIL before showing the user. Internal recaps skip the gate.

## 6. Output
- Default: paste-ready subject + body in chat.
- Always create the Outlook draft automatically once the recap passes lint (and `qa-gate` for client-facing). Do not ask first. Draft only, never send.
  - Recipients mirror the Outlook invite (not Read AI's participant list), excluding the user (the sender), for internal and client-facing recaps alike: Required attendees on To, Optional attendees on Cc. Read the event with `read_resource` on its calendar URI (each attendee has `type` required or optional; `outlook_calendar_search` does not return it). Internal recaps are never addressed to the user only. The connector has no reply tool for calendar events, so create a new draft with the invite's To and Cc (same as the email skill's reply-all rule).
  - Subject and body exactly as shown in chat. The body ends with the signature from the profile (format in `standards/tools.md`); the chat copy does not include it.
  - The verification checklist and RAIDE proposals stay in chat. Never put the checklist in the draft body.
  - Unresolved items (Owner TBD, inferred owners, missing budget figures) stay in the draft as written, and the checklist in chat flags them so the user can fix them in Outlook before sending.
  - If the invite cannot be found or has no external attendees on a client meeting, say so and skip the draft rather than guessing recipients.
- Also show the paste-ready recap in chat, then confirm the draft was saved.
- Dates are MM.DD.YYYY everywhere, including the subject line and the Budget Metrics "As of EOD" line.
- No .docx. Recaps are text or Outlook drafts only.

## 7. Verification checklist (client-facing, always)
- Names or terms possibly mistranscribed
- Action items where the owner or ask was inferred
- Recipient list used
- Budget figures without a clear source (status meeting recaps only)

## 8. RAIDE and project log proposals (client and internal meetings)
1. Use the meeting-analyst JSON (`raide_candidates`, `internal_only`). Get sheet IDs: MS RAIDE from `client.md`, project RAIDE and project plan from the relevant `project.md`. Pick the RAIDE per the raide routing rule. Missing ID: say so and skip that sheet.
2. Have `scout` pull the RAIDE rows (use the cached schema in `client.md`; no `get_columns` unless missing). Rows created or modified between the meeting's start and end time mean the RAIDE was updated live. In that case, propose only items from this meeting that are still missing. If no rows changed in the window, propose every qualifying item.
3. Route by type. Risks, Issues, Decisions, Escalations and client-facing Actions go to the RAIDE. Task-level work (build, configure, test, deploy) goes to the project plan sheet.
4. Both sheets are client-visible. Apply the client-facing rules from step 4 to every proposal, even for internal meetings. An item that only makes sense with internal context is left off the sheets and mentioned to the user in chat, and any stakeholder or budget dynamics go to the `internal.md` write-back.
5. Match against existing rows. Update a matching row rather than adding a duplicate. Keep the proposal concise: fewest rows that capture the meeting (normally 1 to 3); merge actions with the same owner and workstream into one row with steps in Details; fold dependencies into the action; skip assumptions, events, and target dates unless they block a deadline; if more than 3 seem needed, show the 3 most important and list the rest in one line.
6. Owner TBD stays TBD. Never assign an owner or a due date that wasn't stated.
7. Show the RAIDE and project plan preview only (client-visible sheets): Sheet / Action (Add/Update) / Row / Column / Old / New. Nothing on those sheets is written until the user confirms. On confirm, write through the raide and tasks rules.

## 9. Context write-back
Propose updates per the client-context skill: new decisions to `decisions.md`, status/budget/open items to `project.md`, sensitive dynamics to `internal.md`, new glossary corrections to `client.md`.

Then record the meeting in the user's own ledger file, `state-shared/meetings/<profile slug>.md` (Captured by `<profile name> (recap)`). If the meeting ID is already in any file in `state-shared/meetings/`, don't add a row, and skip write-back items that capture already applied.
