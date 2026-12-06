# lib/pptx: Zypheryon deck builder

Builds a branded 16:9 deck (20 x 11.25 in) from a `deck.json`. The default look is a neutral blue-and-ink theme in Calibri; edit `tokens.json` to match your brand. Every color, size, and position lives in `tokens.json` and `build.js`; content never sets styling. pptxgenjs is vendored in `vendor/` (jszip comes from `lib/docx/vendor`), so there is no npm install.

## Run
```
node lib/pptx/cli.js <deck.json> <out.pptx>          # exit 1: "FAIL Slide N (type): reason"
node lib/pptx/check.js <out.pptx>                    # exit 1 on ERROR lines; WARN lines are for the main session
node lib/pptx/filled-text.js <out.pptx> | python3 scripts/lint_voice.py -
lib/docx/render-check.sh <out.pptx> <outdir>         # soffice to PDF, pdftoppm to PNG
lib/pptx/build-all.sh                                # every fixture into lib/pptx/out/ plus check.js
```
PNG paths resolve relative to the deck.json file. Images must be real PNGs.

## Rules the builder enforces
| Rule | Behavior |
|---|---|
| No shrinking | Type sizes are fixed. Content that does not fit throws a capacity error naming the slide; split the slide or cut words |
| Accent words | `**text**` in headlines, ledes, and body text renders in the accent color (blue on light, cyan on dark) |
| Caps | Eyebrows, slide titles, card labels, and step titles are uppercased by the builder; write them in sentence case |
| Speaker notes | Written only when the deck sets `"speakerNotes": true`. Otherwise slide `notes` are dropped with a warning |
| Footer | Slide master: tagline plus slide number field on every slide (ink bar on light slides, cyan bar on section slides) |
| Theme | Theme colors (accent1 blue 4A7BE8, accent2 cyan 53C7ED) and theme fonts (Calibri) are set, so edits in PowerPoint stay on brand |

## check.js
| Level | Check |
|---|---|
| ERROR | Color outside `tokens.json` (slides, master, charts) |
| ERROR | Font other than Calibri (bullet symbol fonts excepted) |
| ERROR | Shape outside the slide |
| ERROR | Text estimated to overflow its box (Calibri metrics in `measure.js`, 8 percent tolerance) |
| ERROR | Em dash in slide text |
| WARN | Dollar amount on a slide (no pricing on slides; confirm it is not a price) |
| WARN | Slide with no text and no image, table, or chart |

## deck.json
| Field | Type | Notes |
|---|---|---|
| title | string | File properties only |
| client | string | Optional; file properties and the skill's file name |
| author | string | File properties |
| speakerNotes | boolean | Default false |
| slides | slide[] | Required, in order |

Every content slide (all types except cover, closing, section) takes the header fields below, plus the optional bottom fields.

| Header field | Notes |
|---|---|
| eyebrow | Small caps label with the cyan bar. Optional |
| title | Required. One line, about 38 characters |
| lede | Optional. Two lines max |

| Bottom field | Notes |
|---|---|
| band | `{label, text}` strip (text two lines max), or `{equation: [term, term, result]}` (2 to 4 terms; the last is bold blue) |
| footnote | One centered line in small gray type |
| notes | Speaker notes (see Rules) |

### Panels
Cards, split stacks, asides, the steps lead card, and architecture side columns are all panels.

| Field | Notes |
|---|---|
| label | Small caps, accent color |
| title | Bold. `titleSize` overrides (points) |
| text | Body paragraph |
| bullets | string[] |
| foot | `{label, text}` pinned to the bottom under a divider (tiers "Best fit" pattern) |
| badge | Pill on the top edge (for example "Recommended") |
| style | `light` (default), `highlight` (blue outline), `dark`, `blue`, `plain`, `outline-dark` |

### Types and capacities
| type | Fields | Capacity |
|---|---|---|
| cover | headline (accent markup), subtitle?, badges? (default: the three Zypheryon badges; `[]` hides them) | Headline two lines; subtitle two lines; 3 badges |
| closing | Same as cover; headline defaults to "Let's talk about what's next." | Same |
| section | Dark divider. eyebrow?, headline, items? (panels, numbered) | Headline two lines; 0 to 4 items |
| agenda | items: {title, text?}[] | 2 to 6 items |
| statement | body (large text, accent markup), callout? (panel, dark by default) | Body about 4 lines with a callout |
| bullets | bullets: (string or {text, sub: string[]})[], aside? (panel, dark by default) | 8 top-level bullets; must fit the area |
| cards | items: panel[], numbered? | 1 to 8 (4 per row, 2 rows) |
| steps | items: {title, text? or bullets?}[], lead? (panel) | 2 to 6. Without lead: a rail with numbered columns. With lead: dark lead card plus a numbered card grid |
| stats | stats: {value, text}[], dark?, then cards? (panel[]) or tags? ({label?, items: string[]}) | 2 to 4 stats; 8 tags |
| split | left: panel[], right?: panel[], connector? (label between the first two left panels), leftWidth? (inches, default 8.3) | Panels stack at natural height and must fit |
| architecture | left (panel, blue), center: {title, rows: {name, text}[]}, right (panel, dark) | About 7 rows |
| flow | label?, steps: {title, text}[], highlight? (1-based step), cards? (panel[]) | 3 to 6 steps |
| table | columns: string[], rows: string[][], widths? (relative numbers), firstColBold? (default true) | About 10 short rows; split longer tables |
| chart | chartType (bar, column, stacked, line, donut), categories, series: {name, values}[], showValues?, format? (Excel number format), aside? | Donut takes one series. Editable native chart |
| image | png, caption?, aside? | Scaled to fit, aspect kept |
| timeline | periods: string[], items: {name, start, end?, status? (done, active, planned), milestone?}[], today? (period position, may be fractional) | 2 to 16 periods; 12 rows |

Fixture with every type: `fixtures/all-types.json`.
