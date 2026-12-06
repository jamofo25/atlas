---
description: "Run the Zypheryon Forge self-check, SDF preflight and writing check on a folder of generated files (useful for code reviewers)."
argument-hint: "<path to an unzipped package or SDF project>"
allowed-tools:
- Bash
- Read
- Glob
- Grep
- AskUserQuestion
---

You are running `/atlas:forge-check` on: $ARGUMENTS

1. If no path was given, ask for one with the question tool. Confirm it exists; never assume.
2. Find the SDF project (the folder with `src/manifest.xml`) and run:
   - `perl "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-preflight.pl" "<sdf project>"`
   - `perl "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-selfcheck.pl" "<sdf project>/src/FileCabinet"`
3. If a markdown spec is present, run `perl "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-textcheck.pl" "<file>"`.
4. Report findings in a table (file, rule, severity, message), errors first, then counts. State clearly that this is an offline check, not SuiteCloud validation, and that the code has not run in NetSuite.
5. Change nothing. Offer to explain any finding.

Do not apply this to legacy files nobody touched; they fail many rules by design.
