---
description: "Reopen a Zypheryon Forge session from its output folder, to answer open questions, continue the interview, or revise a finished package."
argument-hint: "[optional path to a session folder]"
model: opus
allowed-tools:
- Bash
- Read
- Write
- Edit
- Glob
- Grep
- AskUserQuestion
- Skill
- Agent
---

You are running `/atlas:forge-resume`. The user may have passed a session folder: $ARGUMENTS

1. Load the `house-rules` and `session-state` skills (Skill tool, or Read `${CLAUDE_PLUGIN_ROOT}/skills/<name>/SKILL.md`).
2. Find the sessions root with `zypheryon-env.sh`, then list sessions with `zypheryon-session.pl list`. If a path was given, use it after confirming it exists and holds `session.json`. Otherwise ask which session to open with the question tool (most recent first).
3. Show `zypheryon-session.pl status`, then re-read `inputs/`, `session.json`, `readiness.json` and `interview-log.md`.
4. Continue by phase:
   - **intake or interview:** ask whether each open question has an answer now (owners first), update the files, then continue the `interview` skill.
   - **ready or generated:** continue from the next unfinished skill (`generate-code`, `generate-sdf`, `generate-readme`, `generate-docs`, `package`).
   - **packaged (revision):** ask what changed. Clear approval for the affected readiness items, run `readiness-gate` again, regenerate only what changed, update Document Control, and package again under the same name, asking before the existing zip is replaced (`standards/doc-naming.md`). Record the version and change in Document Control.
5. Resuming a built session as a technical user: `publish-github` can push it to the client repo. Helper agents follow the `delegate` skill (bigger builds only; do not ask again if the answer is already in `session.json`).
6. Never skip the gate. Keep chat casual and concise.
