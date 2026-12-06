---
name: delegate
description: "Decides whether a Zypheryon Forge build is big enough to hand work to Sonnet subagents (dev agents and an independent tester), and how the lead dev briefs and triages them. Use at the start of generate-code. For small builds the lead dev does everything itself."
---

# Delegate (lead dev only)

Follow `house-rules` and `session-state`. You are the lead dev. The main session runs on Opus and owns the interview, the design, the briefs and every decision. Subagents run on Sonnet and only execute tight briefs. Usage is the reason for this skill: **delegate only when the solution is big enough that doing it yourself would cost more.**

## 1. Size the build

Count from `session.json`:

| Signal | Threshold |
|---|---|
| Scripts to write | 3 or more |
| Custom records, fields and lists | 8 or more objects, together with 2 or more scripts |
| High risk flag (general ledger posting, shared counters, finite pools) | together with 2 or more scripts |

- **Small (none of the above):** do not use agents. Write the code yourself, run the self-check and preflight, and move on. Do not offer agents and do not mention them.
- **Big (any row true):** continue below.

## 2. Ask once

Ask with the question tool, once per session: "This is a bigger build. Use helper agents? They write the scripts in parallel and an independent tester reviews the result. It is faster but uses more of your allowance." Options: "Yes, use agents (Recommended)" and "No, do it all in this session". Record the answer in `session.json` under `flags` and do not ask again on resume. If the user says no, behave as for a small build.

## 3. Dev agents (parallel writing)

Use one `zypheryon-dev-agent` per script, or per tightly coupled group (for example a Suitelet and the Map/Reduce it hands off to). Launch independent ones in a single message so they run in parallel. Do not delegate libraries or the SDF XML; you write those, because they depend on every script's final parameters and IDs.

Write each brief yourself; its quality is the whole point of the lead dev. A brief contains:

1. Session folder and plugin root paths.
2. Output file path(s), exactly.
3. The full script spec copied from `session.json`: type, trigger, volume, parameters (ID, type, purpose), saved search ID and required column labels, records and fields touched with IDs, status values and legal transitions, failure and idempotency rules, deployment details.
4. Which skeleton to adapt, and which conventions rows matter most for this script (cite section 0 rows).
5. The requirements it realizes (FR IDs and text).
6. What not to touch, and the instruction to stop and ask rather than guess.

Do not paste the whole interview. Do not tell it to be creative.

When agents return, read every file they wrote. Fix small problems yourself. If a brief was at fault, fix the brief and re-run that agent once. Never accept a report at face value.

## 4. Tester agent (independent review)

After all code and the SDF project exist and the automated checks show `E=0`, launch one `zypheryon-tester` (read-only). Give it only: the requirements (FR IDs and text), the UAT cases, the paths of the generated files, the conventions path and the check commands. Do not give it your reasoning or the dev agents' reports; its value is independence.

Triage its table:

| Severity | What you do |
|---|---|
| **Blocker** | Fix it, re-run the automated checks, and include it in the handoff flags |
| **Should fix** | Fix when cheap; otherwise list it under "Suggested code review focus" |
| **Note** | List under flags if useful, otherwise drop |

Allow at most two fix rounds. Re-run the tester only if a blocker needed a substantial change. Anything still open after round two goes to the user and into the handoff flags, stated plainly.

## 5. Record it

Add to the handoff flags: whether agents were used, which scripts the dev agents wrote, and the tester's verdict line. State that all code is untested regardless of review.
