---
name: scratch
description: "Build a disposable scoped SDF project from a client repo for one solution, to validate or deploy to a sandbox (or, for a lead, production from main). Use for \"/scratch\", \"deploy this solution to sandbox\", \"build a scratch project\", or before any SuiteCloud deploy of a client repo. Technical users only."
argument-hint: "[client] [solution name]"
---

# Scratch SDF project

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/atlas_config.py" show` must confirm technical yes; if not, decline in one sentence. Every question you ask stands on its own (`standards/voice.md`, Asking questions).

The client repo holds one big SDF project and it is the only source of truth. Never deploy that whole project, and never hand-copy files into a loose one-off project. A scratch project is generated from the repo, deployed, and thrown away: repo to scratch, never scratch to repo. Fixes are made in the repo and the scratch project is built again.

Solution READMEs live in the repo for GitHub and are never deployed. The builder never copies one, and the SuiteCloud guard refuses a whole-project deploy when READMEs sit in the project's File Cabinet.

`SC="${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon_scratch_sdf.py"`

## 1. Repo, branch and solution

- Client and repo path as in `readme` step 1 (client.md "Repo" row; never guess a path). Solution: the argument, else list the folders under `src/FileCabinet/SuiteScripts/Zypheryon` and ask.
- Sandbox or test builds: any feature branch is fine. Uncommitted changes are included as they are on disk; say so, and commit before the PR.

## 2. Build

`python3 "$SC" build "<repo>" "<solution>" --authid "<sandbox authid>"` (omit `--authid` if the user has not named one; never write a production authid into it).

It reads the deploy list from the `deploy-objects` block in the solution README. If the README is missing it derives the list from the code and warns: tell the user the README must be written before the PR (`readme` skill). If the README list is incomplete it warns that too; fix the README rather than the scratch project.

Show the user: scratch path, files and objects copied (counts and names), the `prerequisites_must_exist_in_target_account` list, and every warning. Prerequisites are things the solution references that are not in the project: shared libraries such as CommonFunctions, custom records or lists from other solutions. Ask the user to confirm each exists in the target account before deploying.

## 3. Validate and deploy

Show the `next` commands from the build output with the real authid filled in. Rules from the NetSuite policy apply and the hooks enforce them:

- `suitecloud project:validate` is a read; run it when asked.
- `suitecloud project:deploy` asks for confirmation each time and only on a sandbox or the Zypheryon account; a lead is needed for Zypheryon production. Run it only after an explicit yes, from the scratch folder.
- Client production is never deployed to by Atlas (reads only). Production releases follow the release path.

Never run SuiteCloud from inside the client repo.

## 4. Production release builds (lead)

Production comes from main. In a clean clone on the default branch, level with origin, build with `--prod`. It refuses otherwise, and it requires the README deploy list. Before deploying, follow the SOP: download each existing production file, compare it with the scratch file in VS Code, and keep the previous file for rollback. After deploying, monitor the script logs for 24 hours.

## 5. Check and clean up

`python3 "$SC" verify "<scratch folder>"` confirms every scratch file still matches the repo and that no markdown file or stray file is in the project. Report any mismatch; it means the repo changed after the build, so build again.

The scratch folder lives under `~/.atlas/scratch`. Delete it when the deploy is done. It is never committed and never edited by hand.

## Rules

- Do not edit the repo from this skill.
- A deploy list that names something missing from the repo stops the build. Say what is missing; do not work around it.
- Nothing has run in NetSuite until the user's deploy runs. Say "built and verified against the repo", never "tested".
