---
name: lesson
description: "Quick-capture a reusable NetSuite pattern, gotcha, or mistake into knowledge/. Runs automatically after debug, review, query, design, and dev work when something reusable came out of it. Also use for \"/lesson\", \"remember this pattern\", or after solving something reusable."
argument-hint: "<one or two lines: what happened or what works>"
---
# Lesson

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

No agents, no research. Applies immediately; no approval needed (logged for review in `/eod`). `knowledge/` is in the shared workspace, so entries help the whole team: add to existing entries, never rewrite another person's.

Bar: reusable across clients and not already in `knowledge/`. Skip one-off fixes and anything client-specific. When unsure, skip.

1. Read `knowledge/README.md` and grep `knowledge/` for the topic. If a matching entry exists, add the new detail to it instead of creating a duplicate; if it contradicts the entry, show both and ask.
2. Write the entry in this shape, in the matching topic file (or a new `knowledge/<topic>.md`):
   - **Problem** (one line)
   - **Pattern** (what works, with the key detail)
   - **Where used** (client and project links, no confidential specifics)
   - **Caveats** (one line, or omit)
   - Source tag: `[src: <profile name> <YYYY-MM-DD> <source>]`, where source is the meeting or ticket it came from, or `stated in chat`.
3. Facts only. No credentials, keys, or client-confidential data.
4. Append one line to `~/.atlas/state/context-log.md`: date | knowledge/<file> | add or edit | old | new | source.
5. Reply in one line: what was added and where.
