---
name: client-context
description: "Maintain per-client and per-project context files in the shared workspace. Handles the post-task write-back and new-client scaffolding."
---

# Client Context

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

The workspace is shared by the team. Several people write to the same client files, so every write is append-only and attributed.

## File roles
| File | Holds | Client-facing safe? |
|---|---|---|
| `client.md` | Overview, contacts, NetSuite footprint, integrations, conventions, glossary, tool IDs (Read AI folder, Smartsheet sheets, Lucid folder), active projects list | Yes, as source material |
| `decisions.md` | Dated, append-only log: decision, why, who decided, source | Yes |
| `internal.md` | Stakeholder dynamics, escalations, budget/resourcing internals, decisions made against Zypheryon advice, relationship notes | **Never** |
| `projects/<p>/project.md` | Scope, SOW/CO refs, status, budget hours, open items, artifacts (SDD, Lucid links) | Yes |

## Line rules
- Every fact carries a source tag: `[src: <profile name> <YYYY-MM-DD> <source>]`, where source is the origin, for example `ReadAI "Weekly Status"`, `Outlook from j.doe`, `Smartsheet RAIDE r123`, or `stated in chat`.
- Facts, not interpretation. If you're inferring, don't write it.
- Prefer durable phrasing over figures that go stale; dated figures live in `project.md` Status with an "as of" date.
- `decisions.md` is append-only. Superseded decisions get a new entry referencing the old one.
- Append-only for everything else too: add lines or add a dated update line; never rewrite or delete a line authored by another person. A line tagged with the user's own name may be corrected, with the change logged.
- A new fact that conflicts with an existing sourced line (anyone's) is never applied: queue both in `~/.atlas/state/writeback-queue.md`.

## Write-back (end of every task, auto-apply)
Apply durable facts directly to the files. Do not ask the user. Then append one line per change to `~/.atlas/state/context-log.md`: `YYYY-MM-DD | file | add/edit | old text or (none) | new text | source`. Reply with one line: "Context updated: N changes (see /eod)", or "No context updates."

**Auto-apply (with source tag):**
| File | What |
|---|---|
| `client.md` | Contacts and roles, glossary corrections, tool IDs, sheet schemas, integrations, conventions stated in a source |
| `project.md` | Status with an as-of date, open items (owner as stated, else "Owner TBD"), artifact links, dates stated in a source |
| `decisions.md` | Only decisions explicitly reached in the source, with who decided. Append-only; a changed decision is a new entry referencing the old |
| `internal.md` | Facts the user stated, or explicit resourcing, budget, or relationship facts from a source; facts only |

**Ask first (queue in `~/.atlas/state/writeback-queue.md`, or ask now if the current task depends on it):**
- Pricing, SOW or CO scope, budgeted hours
- A fact that conflicts with an existing sourced line (show both; never silently overwrite)
- Anything inferred, or from an ambiguous source (unconfirmed client, mistranscribed names)
- Roles or titles guessed from a name or email domain
- Deleting content, or changing a line authored by another person (replace only with the old text logged)
- Anything that would move `internal.md` content toward a client-facing file

**Never:** credentials, keys, or tokens (record the location only); `internal.md` content in any client-facing file.

Undo: restore the old text from `~/.atlas/state/context-log.md`. shared drive version history is the second undo. There is no commit step; the workspace is a shared folder, not a repo.

## New client scaffolding (ask first)
Copy `clients/_template/` to `clients/<slug>/` and add a row to `clients/roster.md` with aliases. Show the user the slug, aliases, and row before writing. Ask for the contacts' email domain, Read AI folder, and key Smartsheet sheets; leave unknowns blank, never guessed.

## Repo CLAUDE.md (technical team only)
For a client with a local repo clone (in the profile `repos_dir` by default, or the path the user gives), write `<repo>/CLAUDE.md` from `${CLAUDE_PLUGIN_ROOT}/templates/repo-CLAUDE.md` (fill client slug, script prefix, shared libraries, quirks from client context; leave unknowns blank) and append `CLAUDE.md` to that repo's `.git/info/exclude`. Never commit it; confirm `git status` in the repo does not list it. Only when `team/roles.md` marks the user technical.
