---
name: deck
description: "Build a Zypheryon-branded PowerPoint deck: prospect intros and pitches, kickoffs, steering committee and status decks, training and internal team decks. Use for any request for a deck, slides, a presentation, or a PowerPoint. Outline first, then a branded .pptx."
argument-hint: "[client or internal] [topic]"
---

# Deck

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead: draft the outline in chat and build the file on the desktop. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

Format: `standards/deck-format.md`. Builder: `${CLAUDE_PLUGIN_ROOT}/lib/pptx/` (schema and capacities in its `README.md`). Never hand-build slides with another tool or skill; the builder is the only way decks get their look.

## 1. Load context
- **Client deck:** identify the client from `clients/roster.md`, then read `client.md`, the project's `project.md`, and `decisions.md`. Never put `internal.md` content on a slide or in the notes.
- **Internal deck** (training, team meeting, intern program): no client files. Read the source material the user points at.

## 2. Gather (one AskUserQuestion batch, only what's genuinely unknown)
- Audience and the decision or outcome the deck is for
- Length (number of slides or minutes)
- Key messages, in the user's words
- Source material: SDD, one-pager, meeting, RAIDE, estimate, notes, files
- Speaker notes: yes or no (default no)
- Internal decks and prospects not yet on the roster: where to save it (ask every time; offer `~/Downloads` and the Workspace as options)

Partial answers get a focused follow-up. Never fill gaps with assumptions.

## 3. Outline first
Show a slide-by-slide outline before building anything:

| # | Type | Title | Key points |
|---|---|---|---|

Pick types from the catalog in `standards/deck-format.md`. One idea per slide. Respect the capacities in the builder README; plan a split rather than a crowded slide. Put every open question (a fact, number, name, or date you don't have) to the user through AskUserQuestion, batched, with a "Can't answer, leave it off the slide" option. Answers go in as fact; what can't be answered stays off the slide or becomes "TBD" with an owner.

The user approves or edits the outline. Do not build until they approve it.

## 4. Content rules
- No pricing, rates, or fees on any slide or in the notes. Point to the SOW or proposal instead.
- No em dashes, no emojis, no banned phrases (`standards/voice.md`). Dates MM.DD.YYYY.
- Action items carry an owner, or "Owner TBD".
- Accent markup `**text**` on one to three words per headline, not whole sentences.
- Write titles and labels in sentence case; the builder uppercases them.

## 5. Build
- Write `deck.json` to `~/.atlas/work/<slug or internal>/<topic>/` (images such as `atlas:flow` PNGs go in the same folder, referenced by relative path). Set `speakerNotes` from step 2.
- Hand the absolute path to the doc-producer agent (deck mode). It builds, runs `check.js`, renders PNGs, and lints the text.
- A capacity error names the slide: split it or cut words, show the user what changed if the meaning moved, and rebuild.
- Inspect every PNG yourself. LibreOffice substitutes Carlito for Calibri with the same metrics, so spacing in the render is accurate.
- `check.js` WARN lines about dollar amounts: confirm each is not a price (revenue scale is fine). Remove any price.

## 6. Review and save
- **Client-facing:** run `qa-gate` on the filled text (output type deck, client slug) and fix every FAIL before the user sees it.
- **Client deck:** save with the deliver skill (type Deck). **Internal deck, or a prospect with no client folder yet:** save to the destination the user picked in step 2 (ask it there for prospects too); never into a client folder.
- File name `Zypheryon - [Client] - [Deck Title] Deck.pptx` (internal: `Zypheryon - Internal - [Deck Title] Deck.pptx`) per `standards/doc-naming.md`. Offer a PDF copy (`soffice --headless --convert-to pdf`) for sending.
- Client-facing decks end with the verification checklist in chat: uncertain names, attribution gaps, figures to confirm, unresolved assumptions.
- Context write-back per the client-context skill (client decks only).
