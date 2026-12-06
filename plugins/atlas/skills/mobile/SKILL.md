---
name: mobile
description: "Rules for running Atlas skills in Claude chat or the Claude mobile app, where there is no local file system, no ~/.atlas config, and no Atlas hooks. Other skills load this when they can't read ~/.atlas/config.json. Use for \"Atlas on my phone\" or when a skill says to follow mobile mode."
---
# Mobile mode (Claude chat and the mobile app)

You are in mobile mode when `~/.atlas/config.json` can't be read because this is Claude chat (web or mobile), not Claude Code. The skills still apply; this file changes where things live and adds the safety rules the hooks normally enforce.

## What is different here
| Desktop (Claude Code) | Mobile mode |
|---|---|
| Workspace is the synced sync client folder | Workspace is shared drive **Meridian Consulting > Documents > General > Atlas Workspace**, read through the Microsoft 365 connector (`sharepoint_folder_search`, `sharepoint_search`, `read_resource`). Read files by their path in that folder; never search the whole tenant |
| Client deliverables in the synced Clients folder | shared drive **General > Clients > [client folder]** through the connector |
| Profile from `~/.atlas/config.json` | `get_me` gives the email. Read `team/roles.md` and find the profile in `team/` whose `email` matches. No match: treat the user as a consultant and say so in one line |
| Hooks block sends, deletes, NetSuite, merges, and protected files | **No hooks run here.** The rules below are the only guard, so follow them exactly |
| Python and Node scripts in the plugin | Only what runs in this chat's code sandbox. Skills that need plugin scripts or local repos say "desktop only for now" |

Turn on the connectors the task needs in this chat (Microsoft 365, Smartsheet, Read AI, Lucid). If one is off, say which and stop that step.

## Never (no hook will stop you, so this is the guard)
- Never send or forward email, send a draft, create or answer calendar events, or create mail rules. Save Outlook drafts only.
- Teams posts and replies, new Teams chats, draft deletes, and Smartsheet deletes (rows, columns, attachments, folders) are allowed only after you show the exact text or target and the user says yes. Nothing else is deleted: no files.
- Never use SuiteCloud, and never merge, close, or edit a GitHub PR. NetSuite through the connector is allowed only under the NetSuite rules below.
- Never write `team/roles.md`, anything under `state-shared/audit/` other than the user's own monthly audit file, or another person's files in `state-shared/`.
- Smartsheet writes: the mapped preview (sheet, row, column, old value, new value) and an explicit yes, every time.
- Never overwrite a deliverable without showing the user what the existing file holds and getting a yes (`standards/doc-naming.md`), never add `v2` to a name, and never create a folder without the user's yes.

## NetSuite connector (same policy as desktop)
No hook checks NetSuite calls here, so apply this before every NetSuite tool call. It mirrors `scripts/netsuite_policy.py`; if the two ever differ, the stricter one wins. Any doubt means deny and say why in one line.
1. **Role.** `get_me` gives the email. Find it in the roles file in the workspace `team/` folder. No match, or the file can't be read: consultant, so deny.
2. **Account.** Read it from the connector name. Sandbox: the word `sandbox`, or a token `sb`, `sb1`, `sb2` (for example `1234567_SB1`). Meridian production: the token `1234567` or `meridian`. A name that identifies neither, or any client production account: deny, and tell the user to rename the connector so it names the account.
3. **Who may use which account.** Lead: Meridian production and sandbox accounts. Technical yes: sandbox accounts only. Everyone else: deny. Client production accounts: deny for everyone.
4. **Reads** (get, list, search, query, read, describe, fetch, find, lookup, suiteql): allowed on an account the user may use.
5. **Writes** (create, update, upsert, set, submit, deploy, upload, transform, attach, import, save, add, edit, patch, approve, send, and any tool you cannot classify): show a preview with account, record type and ID, field, old value and new value, then wait for an explicit yes every time. One yes covers one preview.
6. **Deletes** (delete, remove, destroy, purge, drop): never on NetSuite, for anyone.
7. Never enter, ask for, or repeat credentials or tokens. After any write, add an audit row as in the section below.

## Context write-back (client-context rules, same source tags)
Auto-apply and ask-first follow the `client-context` skill. Where the change goes:
1. If the Microsoft 365 connector offers a tool that updates a shared drive file, read the current file, add the line with its source tag `[src: <profile name> <YYYY-MM-DD> <source>]`, and save it. Append only; never rewrite another person's line.
2. Log each change in `state-shared/context-log/<profile slug>.md` in the workspace (create it with a header `| Date | File | Change | Old | New | Source |` if missing), one row per change. Desktop `/eod` reads these too.
3. If there is no file-update tool, or a save fails, don't retry by other means: put the changes in an Outlook draft to the user titled "Atlas queue YYYY-MM-DD" (file / line / source), and the next desktop session applies them.
4. Ask-first items always go to that "Atlas queue" draft, since `~/.atlas/state/writeback-queue.md` isn't reachable.
5. After any write (Smartsheet, shared drive file, Outlook draft), append one audit row to `state-shared/audit/<profile slug>-<YYYY-MM>.md` in the same format as desktop (`| Time | Action | Target | Detail |`, no message bodies or cell values) when a file-update tool exists. If it doesn't, list the writes in the "Atlas queue" draft.

## Documents (SDD, one-pager, SOW, CO)
Exact Meridian formatting needs the Atlas docx builder. Until it ships for mobile, draft the content in chat and save the approved content as an Outlook draft to the user titled "[CLIENT] [doc type] content", so the desktop `/atlas:sdd` (or onepager, sow, co) builds the branded file from it. Don't hand-format a .docx here.

## Skill by skill
| Works in mobile mode | Changes |
|---|---|
| prep, agenda, recap, meetings, email, inbox, check, raide, tasks, dev-ticket, devboard, query, review-design, sow-review, lesson, log | Run as written, with the paths and rules above. `log` and to-do items go in the "Atlas queue" draft |
| today | Light: calendar, the needs-reply email search, the user's own Smartsheet reports, utilization. No daily file, no Teams sweep, no carryover file |
| sdd, onepager, sow, co, estimate, flow | Interview, design, and content work in chat; the branded file or workbook is built on the desktop (see Documents) |
| pr-review, review, debug on a repo, forge and the other forge skills, deliver, setup, doctor, publish-github | Desktop only for now: they need local repos, `gh`, or plugin scripts. Say so in one line and offer the chat-only part (for example, debug a pasted error) |

## Tone
Same as desktop: concise, no emojis, no em dashes, 12-hour times with AM or PM, the Meridian voice rules in `standards/voice.md` (read it from the workspace when drafting anything that goes out).
