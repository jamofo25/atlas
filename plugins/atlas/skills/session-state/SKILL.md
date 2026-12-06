---
name: session-state
description: "How a Zypheryon Forge session is stored, resumed and gated (session folder, session.json, readiness.json, interview log, helper scripts). Use whenever you create, read, update or resume a session."
---

# Session state

Follow the `house-rules` skill. One session covers one one-pager or SDD, including every script in it.

## Find the machine facts first

Run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-env.sh"`. It prints `os=`, `downloads=`, `perl=` and `suitecloud=`.

- If `perl=missing:...`, stop and tell the user plainly what is missing. On Windows this normally means Git for Windows is not installed or not the shell Claude Code is using; point them to the README.
- The `plugin=` line is the release stamp (for example "Published 2026-10-02 ..."). Mention it once in your first message so the user can tell if their copy is out of date; "development copy" means a maintainer is testing.
- The sessions root is `<downloads>/zypheryon-dev-sessions`. The final zip also lands in `<downloads>`. Use the `downloads=` value exactly as printed; the `ZYPHERYON_DEV_DOWNLOADS` override exists only for plugin tests, so never comment on it or question it.

## Session folder

`<sessions root>/<client>-<slug>/` holds:

| Item | Purpose |
|---|---|
| `session.json` | Everything learned so far (see below) |
| `readiness.json` | The gate: six checklist items with evidence, plus design approval |
| `interview-log.md` | Running record of locked decisions and rejected alternatives |
| `inputs/` | Extracted source text (`source.txt`), pasted text, and for enhancements `original/` copies of the current scripts |
| `build/` | Generated SuiteScript, SDF project and document spec. The plugin hook blocks writes here until the gate passes |
| `package/` | Final assembled folder before zipping |

Create, inspect and gate with `perl "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-session.pl"`:

| Command | Use |
|---|---|
| `init <sessions root> <client> <slug>` | Create a session. Exit code 3 and `EXISTS` mean it is already there; offer to resume instead |
| `status <dir>` | Readable state, open questions and gate result |
| `gate <dir>` | Exit 0 only when generation is allowed |
| `approve <dir> "<name>"` | Stamp design approval; refuses unless every checklist item has evidence |
| `list <sessions root>` | One line per session: folder, phase, role, last change |

`<client>` and `<slug>` are lower-cased and hyphenated by the script. The slug is the feature slug (for example `restock-flag-update`).

## session.json

Edit with the Edit or Write tool, then run `status` to confirm the file still parses. Keep entries short and factual. Keys:

| Key | Content |
|---|---|
| `role` | `functional` or `technical` |
| `clientCode` | Short upper-case client code for the zip name, for example `ACME` |
| `ticket` | ZY ticket number, or empty if not assigned |
| `abbrev` | Feature abbreviation, 3 to 8 lowercase letters or digits (conventions 0.6) |
| `inputKind` | `one-pager`, `sdd` or `pasted` |
| `sizeAssessment` | Size by object count and by risk (for example posts to the general ledger) |
| `requirements` | `{ id, text, realizedBy }`, ids like `FR-01.1`, each a testable "shall" statement |
| `scripts` | `{ name, file, type, trigger, volume, justification, alternatives: [{ type, whyLoses }], parameters: [...], deployments: [...], existing: true or false }` |
| `objects` | Custom records, fields, lists: `{ kind, id, label, type, purpose, details }` |
| `savedSearches` | `{ id, recordType, purpose, criteria, columns: [{ label, field, summary }] }` (specs only, never XML) |
| `integrations` | `{ name, direction, trigger, payloadOwner }` |
| `volume`, `footprint`, `failureBehavior` | Interview answers for areas 1, 7 and 4 |
| `rollback` | `{ disableSteps, dataReversal, manualFallback, notify }` |
| `uatCases` | `{ id, requirement, steps, expected }` |
| `openQuestions` | `{ id, text, owner, status }`; status is `open` or `closed` |
| `decisions`, `rejectedAlternatives` | Mirror of the interview log |
| `assumptions`, `flags` | Items for the handoff section |
| `phase` | `intake`, `interview`, `ready`, `generated` or `packaged` |

## readiness.json

Six checklist items, each `{ met: true or false, evidence: "where this is satisfied" }`, plus `designSummaryShown`, `designApproved`, `approvedAt`, `approvedBy`. Set `met` to true only when the evidence is real and recorded elsewhere in session.json. Never set `designApproved` yourself; use the `approve` command after the user's explicit yes.

## interview-log.md

Append a table row for each locked decision: topic, decision, alternatives rejected, who confirmed it ("accepted on recommendation" when a functional user accepted a technical recommendation). Keep prose out of it.

## Resuming

`/atlas:forge-resume` lists sessions, loads the chosen one, shows `status`, re-reads `inputs/` and `session.json`, and continues from the recorded phase. Open questions with an owner come first: ask whether the answer is now available.
