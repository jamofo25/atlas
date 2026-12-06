---
name: generate-readme
description: "Writes the solution README for an approved Zypheryon Forge build from the design session and the generated SDF project, and keeps it out of the deployable project. Use after generate-sdf and before generate-docs."
---

# Generate the solution README

Follow `house-rules` and `session-state`. Confirm `zypheryon-session.pl gate` prints `GATE PASS` first. No questions unless something below is genuinely unknown.

Every script the Launchpad builds ships with a README for its solution folder. It is written from the design the developer already confirmed in the interview, so it needs no new interview. The README goes to GitHub with the code and never to NetSuite: it is built outside the SDF project, travels in the package next to it, and `publish-github` copies it into the client repo. Template: `${CLAUDE_PLUGIN_ROOT}/templates/docs/solution-readme.md`. Checker: `zypheryon_readme_scan.py`.

## 1. Gather

- `session.json`, `interview-log.md` and the approved design summary.
- `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon_readme_scan.py" scan "<session>/build/sdf-project" "<Feature Name>"` for scripts, script objects, deployments, data objects, parameters, dependencies and the deploy list. Run it for every feature folder under `build/sdf-project/src/FileCabinet/SuiteScripts/Zypheryon`; there is normally one.

## 2. Write

Copy the template to `<session>/build/readme/<Feature Name>/README.md` (folder name equals the SuiteScripts folder name exactly) and fill every section. Never put it under `build/sdf-project`.

| Part | Source |
|---|---|
| Header fields | Client from the session. Owner and Last updated: the profile name and today's date. Backup: "Not assigned" unless the interview named one. Tickets: the session ticket, or "None found". Status: `Confirmed by NAME on YYYY-MM-DD (design interview; code not yet run in NetSuite)` |
| What it does and why | The confirmed restatement and the native-first outcome from the interview log |
| How it works | Trigger, reads, writes and failure behavior per script from the interview areas (trigger, state model, failure, idempotency) |
| Scripts and deployments | The scan: type, file, deployment id, record or schedule, status |
| Data objects, parameters | The scan plus the interview data inventory |
| Dependencies | The scan, plus anything the interview recorded under existing footprint |
| Client quirks, known limits | The interview and the handoff flags (volume above the stated limit, unvalidated XML shapes, open risks). "Not known" when the interview did not cover it |
| Deploy objects | `deploy_list` from the scan, unchanged |

Facts only. Nothing in it may claim the code was tested. No credentials, tokens or NetSuite account ids.

## 3. Check

`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon_readme_scan.py" check "<session>/build/readme/<Feature Name>/README.md" --repo "<session>/build/sdf-project"`. Fix every error, review every warning, and re-run until the errors are zero. Then run `find "<session>/build/sdf-project/src" -name "*.md"`: it must print nothing.

Record the README path in `session.json` and the interview log.

## 4. Existing solutions

For an enhancement of a solution that already has a README in the client repo, the repo copy wins: `publish-github` never overwrites an existing README. Write this README as the proposed update, tell the developer the repo README must be refreshed with the `readme` skill (the pre-PR gate fails a changed solution whose README did not change), and carry the confirmed facts across.

Continue with `generate-docs`.
