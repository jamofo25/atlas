---
name: readiness-gate
description: "The hard gate between the Zypheryon Forge interview and any code or deployment content. Checks the six readiness items with evidence, shows a short design summary, and gets the user's explicit confirmation before generation. Use when the interview looks complete."
---

# Readiness gate

Follow `house-rules` and `session-state`. Nothing is generated until `zypheryon-session.pl gate` passes.

## 1. Check the six items

For each item, record `met` and a short `evidence` pointer in `readiness.json` only if it is genuinely true. If not, go back to the `interview` skill for that item.

| Key | True only when |
|---|---|
| `requirementsTestable` | Every functional requirement is a testable "shall" statement with an ID, and each has at least one planned test case |
| `scriptsNamed` | Every script has a named type, a trigger, a one-sentence justification, and two rejected alternatives; all six design-challenge tests were run |
| `integrationsSpecified` | Every integration has a named direction, trigger and payload owner, or the session records that there are none |
| `objectsSpecified` | Every custom record, field, list, parameter, saved search spec and deployment is fully specified: label, ID (within the length budget), type, purpose, and for deployments status, audience, execute-as, log level, schedule or trigger |
| `rollbackAndFallbackDefined` | Disable steps per deployment, data reversal (or "none needed"), manual fallback with an owner, and who to notify are recorded |
| `noUnresolvedQuestions` | `openQuestions` has no item with status `open`, and nothing in the source documents is still ambiguous. For an SDD source, that includes every "(build-critical)" item and 4.4 TBD imported at intake: list those first, with owners, when this fails. They close by an answer logged in the interview or by a revised SDD (v2 through `deliver`) |

Also confirm: the feature abbreviation is set; the conventions file covers everything this build needs (if a needed convention is missing, empty or marked NOT FOUND, stop and name it); volumes are recorded.

## 2. Design summary

The summary includes a "Native options considered" line for each custom component, taken from the interview log. If any custom component has no recorded native check, the gate does not pass: go back to the interview.

Show a short summary, tables first:

- Request in one sentence and the confirmed restatement.
- Scripts: name, type, trigger, one-line justification.
- Data objects: count by kind, with the key records and fields.
- Saved searches to be built.
- Deployments: status, execute-as, schedule.
- Rollback and manual fallback in one line each.
- Flags: scope beyond a one-pager, high risk for size, volume above 25,000 rows, items accepted on recommendation.
- Reminder: output is untested and will be reviewed and finished by the technical team.

## 3. Explicit confirmation

Ask with the question tool: "Lock this design and generate?" with options "Yes, generate" and "No, I want changes". Only a clear yes counts. If the answer is no or anything else, return to the interview.

On yes, run `perl "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-session.pl" approve "<session>" "<user name>"`. If it refuses, fix the missing evidence. Then run `gate` and confirm it prints `GATE PASS`. Only then move to `generate-code`.

## Revisions after approval

Any change to a locked decision clears approval for the affected items: set the item's `met` to false, set `designApproved` to false, edit, re-run this skill, and log the change in `interview-log.md`.
