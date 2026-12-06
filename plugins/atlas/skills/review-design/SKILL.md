---
name: review-design
description: "Adversarial native-first review of a NetSuite solution design, SDD draft, one-pager, or Forge design. Pushes for standard functionality over customization when a customization is overkill. Use for \"review this design\", \"is this overkill\", \"can we do this natively\", or before an SDD is finalized."
argument-hint: "[client] [project or file]"
---

# Review Design

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

Run the design-reviewer agent on: $ARGUMENTS. Pass it the design (file path, or the locked design summary from this conversation), the client slug, and `standards/native-first.md`.

Report its table as is, then one line: the cheapest design on the native-first ladder that still meets every testable requirement. Change nothing yourself. If the user decides to keep a customization that the review called overkill, log the override per `standards/native-first.md`.
