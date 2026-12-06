---
name: feedback
description: "Log a Atlas bug or request for the team. Use on \"feedback\", \"this skill is broken\", \"Atlas got this wrong\", \"I wish Atlas could\", or \"log a bug\"."
argument-hint: "[what went wrong or what you want]"
---

# Feedback

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

Read-only except one append to `feedback.md` in the workspace.

1. Ask with AskUserQuestion, one batch: **Type** (bug / request) and **Skill** (the skill involved, or "general").
2. Take the details from the conversation so far and the user's text. Do not interview. If nothing specific is there, ask one question: what happened, or what would they like.
3. Write one factual sentence or two. No client confidential content, no credentials, no names of people outside Zypheryon.
4. Append one row to `feedback.md`: `| YYYY-MM-DD | <profile name> | <skill> | <bug or request> | <details> | Open |`. Use today's date. Keep the table intact; never edit or remove other rows.
5. Reply in one line: logged, with the type and skill.
