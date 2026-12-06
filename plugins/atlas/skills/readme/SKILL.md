---
name: readme
description: "Write or refresh the README for a solution folder in a client SDF repo, from the code plus a short developer interview. Use for \"/readme\", \"write the README for [solution]\", \"backfill READMEs for [client]\", or when pre-pr reports a missing or stale solution README. Technical users only."
argument-hint: "[client] [solution name, or all]"
---

# Solution README

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/atlas_config.py" show` must confirm technical yes; if not, decline in one sentence. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

Every solution folder under `src/FileCabinet/SuiteScripts/Zypheryon` in a client repo has a `README.md`. The Forge drafts one for new work; this skill covers the backfill and any later refresh. One template for both: `${CLAUDE_PLUGIN_ROOT}/templates/docs/solution-readme.md`.

Keep usage low. The scanner does the reading, so no agents and no broad file reads.

## 1. Repo and ticket

- Client: the argument, else ask. Read the client's `client.md` for the repo path (Tool IDs table, "Repo" row) and the current owner. Repo not in `repos_dir`: ask for the path; never guess one.
- Ticket: ask for the ZY number of the backfill ticket (README work is a dev ticket). Never invent one.
- Follow `standards/dev-workflow.md`. `git status` must be clean on a feature branch; if it is dirty or mid-ticket, stop and ask. Default offer: commit work in progress on its branch, check out `main`, create `feature/ZY-####`. Never touch uncommitted work.

## 2. Pick the solutions

`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon_readme_scan.py" list "<repo>"` returns every solution folder with README status (missing, stale, current). Read `~/.atlas/state/readme/<client slug>.json` if it exists (done and skipped lists from earlier sittings).

- Show a table: Solution / Scripts / README. Ask which to do this sitting; default to the next 3 missing, then stale.
- The scan covers `SuiteScripts/Zypheryon` only. If the result lists `loose_files`, or a note says there is no Zypheryon folder, say so and ask whether to scope by script folder. Third-party code (bundles, other firms) is not documented here unless the user asks.
- READMEs stay in the solution folder and go to GitHub only. They are kept out of NetSuite by deploying from a scratch project (`scratch` skill), which never copies a README, and by the SuiteCloud guard, which refuses a whole-project deploy while READMEs sit in the File Cabinet. `deploy_xml_includes_whole_cabinet: true` is normal; say once in the report that a hand-run whole-project deploy would upload them, so developers deploy only from a scratch project.

## 3. For each solution

1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon_readme_scan.py" scan "<repo>" "<solution>"`. This returns scripts with types and header comments, script objects with deployments, data objects, parameters, dependencies, git authors and tickets, and the deploy list. Work from this JSON.
2. Read source only where the JSON is thin: a script listed in `thin_headers`, or a behavior the header does not explain. At most 150 lines per script, entry points first. Never read whole large files.
3. Draft from the template. Fill every section from facts in the scan. Tag nothing as confirmed yet. Unknown means "Not known" in that cell, never a guess.
4. Interview the developer, one batch of at most 6 questions with the question tool. Ask only what code cannot show, and skip anything the scan already answers:
   - Why it was built this way, and the business problem (if the header lacks it).
   - Client preferences or quirks the code does not explain.
   - Known limits, past incidents, anything changed and why.
   - Who is the backup owner.
   - Anything in `referenced_ids_not_in_project` or `files_without_script_object` (missing or dead pieces).
5. Who answers: the original developer (`git.first_author`) when they are the person running this. If they are not here, or the code came from a former employee, DevPartner or another firm, the current client owner answers. If nobody can answer, write the README from the code alone with Status `Inferred from code, unverified` and say which sections are unconfirmed. Never answer a question for the developer.
6. Set Status: `Confirmed by NAME on YYYY-MM-DD` only for facts the developer confirmed in this sitting; otherwise `Inferred from code, unverified`. Set Owner, Backup, Last updated (today, by the developer) and Tickets (from the scan plus this ticket).
7. Fill the `deploy-objects` block from `deploy_list` (files relative to `src/FileCabinet`, object ids from `src/Objects`). Keep it in sync with the scripts table.
8. Write `README.md` in the solution folder (or the path chosen in step 2). Then run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon_readme_scan.py" check "<readme>" --repo "<repo>"`. Fix every error and review every warning. It also runs the voice and secret scan; no credentials, tokens or NetSuite account ids in a README.
9. Show the user the finished README and the check result. Ask once: "Write this README and commit it?" with "Yes" and "No, change something". Only a clear yes counts.
10. Commit the file only, with message `ZY-####: add README for [Solution]` (conventions: no emojis, no em dashes). Update the state file: add the solution to `done`.

## 4. Finish

Report in two lines: solutions done this sitting and how many remain for the client. Do not push, merge or open a PR from this skill. Offer the next steps: run `pre-pr` on the branch, then push the feature branch and open the PR (title `ZY-####: summary`, one human reviewer who is not the author), as the dev workflow describes. Remind that the ticket moves to Internal Review only when the PR exists.

## Rules

- Facts only. No marketing words, no claim that code works (nothing ran in NetSuite).
- Never edit code, objects, manifests or deploy files. This skill writes README files and the state file only.
- A refresh keeps what the developer confirmed earlier. Show what changed against the existing README and ask before replacing a confirmed section.
- If the scan shows no script objects for a script, say so in the README ("no script record in the project") and flag it in the report; do not invent a deployment.
