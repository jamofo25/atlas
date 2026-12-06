---
name: co
description: "Produce a Zypheryon Change Order (Fixed Fee or Time and Materials) that amends an existing SOW. Use when the user asks for a CO, change order, or scope change document."
argument-hint: "[client] [topic] [ff|tm]"
---

# Change Order

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

Follow the `sow` skill and `standards/sow-format.md` with kind = CO, including its estimate gate (no CO without an estimate sheet for the change), including the native-first pushback from `standards/native-first.md` for any added custom work. Use the CO template's own wording (`${CLAUDE_PLUGIN_ROOT}/templates/template-change-order-*.docx`), "Change Order Name" in the header table, and amend the SOW named in `project.md`. Pricing stays `PRICING-PROVIDE-BEFORE-SENDING` unless the effective role (from `team/roles.md`) is pm or lead and the user supplies the numbers. Arguments: $ARGUMENTS
