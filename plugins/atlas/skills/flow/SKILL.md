---
name: flow
description: "Build a Zypheryon-standard process flow diagram in Lucid, verify it, export PNG. Used by SDD and SOW skills and for standalone flow requests."
argument-hint: "[client] [feature]"
---

# Lucid Flow

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

Standards: `standards/lucid-standards.md`. Follow them exactly.

1. Confirm actors/systems and steps with the user (or take them from the locked SDD design). Decide lanes by causal adjacency before placing anything.
2. Build via the Lucid connector using true `AdvancedSwimLaneBlock` lanes.
3. Re-fetch and verify every item in the "Mandatory verification" list. Fix and re-verify until clean.
4. File in Process Flows / [Client] as `[Client] - [Feature] Process Flow`.
5. Export the PNG to `~/.atlas/work/<slug>/<project>/`. When it's a deliverable on its own (not only embedded in an SDD), save it with the deliver skill (type Flow). Return the path and the edit link.
6. Record the Lucid doc link in the project's `project.md` (via write-back proposal).
