---
name: query
description: "Write or fix SuiteQL queries and saved search formulas (CASE WHEN, NVL, DECODE, TO_CHAR, HTML formula fields). Use for any query or formula question."
argument-hint: "[client] [details]"
---
# Query Helper

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".
- Read the query and N/query sections of the Zypheryon SuiteScript conventions file (`${CLAUDE_PLUGIN_ROOT}/conventions/zypheryon-suitescript-conventions.md`) and cite them when a convention applies.
- Ask for the record types, fields, and expected output if not given. Never guess field IDs; ask the user or check the client repo (`repos_dir` in `~/.atlas/config.json`, or the local path the user gives). Never run it against NetSuite.
- Return the query or formula, then a 2 to 4 line explanation of non-obvious parts.
- Known traps: status internal IDs vs display text, NVL on nulls before math, ABS tolerance for float comparisons, TO_CHAR for dates in SuiteQL, joins that multiply rows.
- Inside a script: parameterized N/query, never string-concatenated values.
