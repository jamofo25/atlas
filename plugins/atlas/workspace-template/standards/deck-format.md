# Zypheryon Deck Format

Every Zypheryon deck (prospect intros, pitches, kickoffs, steering committee, status, training, internal) is built with the `deck` skill through the plugin's `lib/pptx/` builder. The look follows the November 2026 Zypheryon Introduction decks. Builder schema, slide types, and per-slide capacities: `${CLAUDE_PLUGIN_ROOT}/lib/pptx/README.md`.

## Look
| Item | Value |
|---|---|
| Canvas | 16:9, 20 x 11.25 in |
| Font | Calibri everywhere, since it ships with every Office install; replaces the Archivo used in the original source decks |
| Colors | Ink 0B0D12, Zypheryon blue 4A7BE8, cyan 53C7ED, grays 374151 / 4B5563 / 6B7280 / 9CA3AF, panels F5F7FA with E0E5EE lines. Nothing outside this set |
| Title slide | White background, Zypheryon logo, a large headline with accent words in blue, three partner badges |
| Content slides | Cyan bar plus an eyebrow label, uppercase title, optional lede, content, footer bar with tagline and slide number |
| Section slides | Ink background, cyan accent words, optional numbered cards, cyan footer bar |
| Type | Fixed sizes. Content that overflows splits across slides; it's never shrunk to fit |

## Slide types
| Type | Use for |
|---|---|
| cover, closing | First and last slide |
| section | A divider between parts of a longer deck ("From here on, it's about you") |
| agenda | What the meeting covers, 2 to 6 items |
| statement | One big idea, with an optional dark callout |
| bullets | Findings, themes, discussion points; optional side panel |
| cards | Services, options, tiers, benefits, 2 to 8 side by side |
| steps | Methodology, phases, a process in 2 to 6 steps, with room for a lead card at phase zero |
| stats | Proof points and numbers, with cards or tags below |
| split | Two columns of stacked panels: current vs. future, keep vs. add, the case for a decision |
| architecture | System of record, integration layer, execution system |
| flow | A lifecycle across 3 to 6 stages, with outcome cards below |
| table | RAIDE summaries, scope, comparisons, decision logs |
| chart | Budget burn, hours by phase, ticket mix, adoption (native, editable) |
| image | Lucid process flows (from `atlas:flow`), screenshots |
| timeline | Project plan, milestones, the first 90 days |

## Content rules
- Outline first; the user signs off on the slide list before anything gets built.
- One idea per slide. Titles around 38 characters, one line. Ledes, two lines at most.
- No pricing, rates, or fees on a slide or in its notes; pricing belongs in the SOW or proposal.
- Nothing from `internal.md` appears on a slide or in its notes.
- No em dashes, no emojis, no banned phrases (`voice.md`). Dates MM.DD.YYYY. Action items carry an owner or "Owner TBD".
- Accent markup touches one to three words per headline, not more.
- Speaker notes only when the user asks for them: one to three sentences of talking points per slide.
- Never invent a figure. Every number on a slide traces back to a client file, the user, or a cited source.

## Files
| Item | Rule |
|---|---|
| File name | `Zypheryon - [Client] - [Deck Title] Deck.pptx`; internal decks use `Zypheryon - Internal - [Deck Title] Deck.pptx`. No version in the name; log revisions in the project's `Artifacts` table (see `standards/doc-naming.md`) |
| Client decks | Saved with the deliver skill (type Deck) into the client's shared drive project folder |
| Internal decks | Saved wherever the user says, asked every time |
| PDF | Offered alongside the .pptx for sending |

## Verify
1. `check.js` passes (palette, font, bounds, overflow, em dash).
2. Every slide gets rendered to PNG and actually looked at.
3. Voice lint comes back clean on the filled text.
4. Client-facing deck: qa-gate PASS and the verification checklist posted in chat.
