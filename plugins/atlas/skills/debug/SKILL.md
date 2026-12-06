---
name: debug
description: "Debug a NetSuite script or integration from an error, execution log, stack trace, or symptom. Use for \"this is failing,\" \"why is X happening,\" pasted logs, or SSS_ errors."
argument-hint: "[client] [details]"
---
# Debug

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".
Read `standards/coding-standards.md` and the Meridian SuiteScript conventions file (`${CLAUDE_PLUGIN_ROOT}/conventions/meridian-suitescript-conventions.md`) first. Cite section numbers for any standard a root cause violates.

1. Get the evidence: error text, execution log, record/script IDs, when it started, what changed. If missing, ask (AskUserQuestion).
2. Locate the code in the client repo (`client.md` Repo row, check `repos_dir` in `~/.atlas/config.json` first; not there: ask the user for the local path of their clone, then the clone URL if there is none). Read the script and its deployment XML. Dirty or mid-ticket checkout: stop and ask; default offer is commit WIP on its branch, checkout main, create the new branch.
3. Form 2 to 3 hypotheses ranked by likelihood with the evidence for each. Common traps: null objects (ScriptNullObjectAdapter), internal ID vs display text, sublist line context, governance exhaustion, UE recursion, context type filters, date format/time zone, permissions/role context.
4. Say what the user can check in the account to confirm (never query NetSuite yourself): a saved search, a record field, a log filter.
5. Once confirmed, prefer a configuration or no-code fix when it resolves the root cause (per `standards/native-first.md`); otherwise propose the minimal code fix on `hotfix/MRD-####` (production fix tied to a ticket) or `bugfix/<short-desc>`. Run the review skill (10.4 checklist), show diff and `type: summary` message before committing. Link MRD-#### to its Dev Tracker row (MRD.####).
6. Propose a `knowledge/` entry if the root cause is reusable.
