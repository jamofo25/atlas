---
name: check
description: "Check text the user wrote themselves (email, Teams message, doc text) for voice, internal leakage, invented owners, and dates before it goes out. Use for \"/check\", \"look this over\", or \"is this safe to send\"."
argument-hint: "<client> [email | message | doc] then paste the text"
---
# Check

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

Read-only. Never rewrites unless asked. Never sends.

1. Resolve the client from the argument or the text (roster aliases). Internal-only text (all Zypheryon recipients): lint only, skip step 3.
2. Save the text to the scratchpad and run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/lint_voice.py" <file>`. Report every hit with its line.
3. Client-facing: run `qa-gate` with the client slug, output type (email, message, or other), and the file path. It checks leakage against `internal.md`, invented owners, date format, banned phrases, and the checklist.
4. Output one table: Check / Result / Quoted line / Why. Then a verdict: Ready, Fix first (list), or Ask the user (list).
5. Always output a rewritten version in the user's voice (direct, concise, no filler, lead with the ask), fixing failed checks and tightening wording. Keep their meaning and facts; never add commitments, dates, or owners. Paste-ready in chat, never sent.
6. Client-facing text always ends with the verification checklist (recipients, uncertain names, inferred commitments or dates).
