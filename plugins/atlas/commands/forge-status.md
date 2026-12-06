---
description: "Show where a Zypheryon Forge session stands: readiness checklist, open questions with owners, and whether code generation is allowed."
argument-hint: "[optional path to a session folder]"
allowed-tools:
- Bash
- Read
- Glob
- AskUserQuestion
---

You are running `/atlas:forge-status`. Optional session folder: $ARGUMENTS

1. Run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-env.sh"` and read `downloads=`. The sessions root is `<downloads>/zypheryon-dev-sessions`.
2. If no folder was given, run `perl "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-session.pl" list "<root>"`. With one session, use it; with several, ask which with the question tool.
3. Run `perl "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-session.pl" status "<session>"` and `gate "<session>"`.
4. Summarize in a short table: phase, checklist items met, open questions (owner for each), design approved or not. Tell the user the next step in one sentence. Change nothing.

Casual tone, no filler.
