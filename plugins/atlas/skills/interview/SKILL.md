---
name: interview
description: "The Meridian Forge design interview. Pins down trigger, source of truth, state model, failure behavior, idempotency, permissions, footprint, rollback, fallback and every data object; challenges each script's type with alternatives; records everything until the readiness checklist can pass. Use after intake is confirmed and whenever a session resumes mid-design."
---

# Interview

Follow `house-rules` and `session-state`. This is a hard gate: no code, SDF XML or deployment content until the `readiness-gate` skill passes. No partial drafts, and never offer to "draft something to get started".

Skip anything the input already answers; confirm it in one line instead. An SDD's 4.4 tables and function specs (deployments, parameters, searches named in steps, field mappings, errors and volume) are answered design facts: record them, and ask only about their TBD cells. Ask in rounds of up to 4 questions through the question tool. After every round, update `session.json`, append decisions to `interview-log.md`, and tighten the readiness evidence.

## Areas to cover (minimum)

| Area | What to pin down | Functional wording | Technical wording |
|---|---|---|---|
| 1 Trigger and timing | What starts it, how often, rows or records per run (average and peak) | "What kicks this off, and how many records at a time?" | "Entry event, frequency, expected and peak volume per run" |
| 2 Source of truth | Which system owns each field; what happens on disagreement | "If two places disagree, which one wins?" | "Owner per field, conflict resolution" |
| 3 Record and state model | Records touched, statuses, legal transitions | "What records change and what statuses can they be in?" | "Records, status values, allowed transitions" |
| 4 Failure behavior | Error, partial success, timeout, duplicate submission, governance limits | "What should happen when something goes wrong halfway?" | "Per-failure behavior: retry, flag, rethrow, notify; governance headroom" |
| 5 Idempotency | Result of running twice on the same record; a crash between two writes | "If it runs twice on the same record, what should happen?" | "Re-run semantics, dedupe key, non-atomic steps" |
| 6 Permissions | Roles that execute it; roles that see output | "Who runs it and who should see the results?" | "Execute-as role, deployment audience, output visibility" |
| 7 Existing footprint | What already exists that this touches or duplicates (the user must say; you cannot look) | "Is anything already set up for this: scripts, workflows, saved searches, fields?" | "Existing scripts, workflows, deployments, fields on these records" |
| 8 Rollback | How it is turned off if it misbehaves | "How do we switch it off fast if it misbehaves?" | "Disable procedure per deployment; data reversal" |
| 9 Manual fallback | What the business does if automation is down | "What does the team do by hand while it is off?" | "Fallback process, owner, duration" |
| 10 Data | Every custom record, field, list and script parameter: label, ID, type, purpose | "What information do we need to store, and what should each field be called?" | "Full inventory with IDs, types, sourcing, defaults, applies-to" |

Also always ask: expected volume per run (record it; volumes above 25,000 rows get a handoff flag), what the saved searches must return (criteria and columns with snake_case labels), execute-as role, schedule or trigger details, log level expectations (default AUDIT), and who gets notified on failure.

## Propose names and IDs

Use the conventions file. Propose a feature abbreviation (3 to 8 lowercase letters or digits) and record it in `session.json`. Build IDs from it (`customscript_mrd_<type>_<abbrev>_<name>`, `custscript_mrd_<abbrev>_<purpose>`, `custrecord_mrd_<abbrev>_<purpose>`, and so on). Check each against the length budget in conventions section 0.6 and shorten before the user sees it. Script file names are `mrd_<type>_<name>.js` with no client code.

## Challenge the design

Before any script exists in the design, run the native-first check from the Atlas workspace's `standards/native-first.md` (if the workspace isn't available, apply the same ladder: native setup, no-code tools, a SuiteApp the client owns, then script). Record in the interview log, for each custom component, which native options were checked and why they don't meet a stated requirement. If the user overrides a native option you judged sufficient, record that too.

For every script, in this order:

1. Propose a type and give a one-sentence justification.
2. Name at least two alternatives and say why each loses.
3. Run all six tests and report any hit to the user as pushback:

| Test | Question |
|---|---|
| User Event doing heavy or high-volume work | Should this be Map/Reduce? (Any loop that loads or saves records goes to Map/Reduce.) |
| Scheduled script polling for changes | Could a User Event catch the change instead? |
| Suitelet where a saved search, custom form or workflow would do | Is custom UI actually needed? |
| Client script holding validation | Must the rule also hold for CSV import, web services and integrations? Then it belongs on the server. |
| RESTlet | Does an existing SuiteTalk or REST endpoint already cover it? |
| Workflow chosen for logic that will outgrow it | Will this logic grow beyond what a workflow handles? |

Also challenge: timer-based polling of something an event could catch, work that is not atomic (post, then stamp), unbounded queue searches (no date window or watermark), flags written onto posted transactions only to drive notifications, hard-coded values that belong in parameters, and duplicated logic across entry points.

For a functional user: state the recommendation in plain language and why, ask them to accept it or push back, and log it as "accepted on recommendation" so the handoff flags it for technical review. If a decision truly needs a technical person, name who and record an open question.

## When someone cannot answer

Do not fill the gap. Add an open question with a named owner (for example "client finance lead", "NetSuite administrator", "the lead developer"), tell the user exactly who needs to answer and what to ask, set the session to stop, and explain how to come back: `/atlas:forge-resume`. Do not continue past a blocking unknown.

## Saved searches

They are queues and data sources. For each, capture: ID (`customsearch_mrd_<abbrev>_<purpose>`), record type, every filter (including the exclusion that removes processed or errored records), and every result column with its snake_case label (a column labelled `internal_id` is required whenever the script needs record IDs). They are delivered as written specs; never as XML.

## Testable requirements

Rewrite every requirement as one testable statement with an ID: "The system shall ..." (FR-01.1, FR-01.2, ...). Offer the rewrite to the user; do not ask them to redo their document. Each requirement later gets at least one UAT case, including re-run and bad-data cases.

## Finish

When the six readiness items look satisfiable and no open question remains, hand off to the `readiness-gate` skill. Set `phase` to `interview` until then.
