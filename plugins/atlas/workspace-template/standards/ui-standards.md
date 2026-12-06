# UI Standards (Suitelet HTML apps and record overlays)

Applies to every custom screen Meridian builds inside NetSuite: Suitelet HTML apps, and overlays (modals, side panels, banners) injected into native record pages. Not for documents (see `branding.md`) and not for Lucid flows.

**Goal:** it should feel like a modern consumer app, not like NetSuite itself. Calm, spacious, fast, obvious. A user should never need a manual to use it.

## 1. Stack

| Rule | Standard |
|---|---|
| Framework | `mrd-ui`, Meridian's in-house CSS framework. One file, `mrd_ui.css` (plugin `templates/ui/`). Deployed once to `SuiteScripts/Meridian/CommonFunctions/` as a prerequisite next to `mrd_common_functions`, never regenerated per feature (`mrd_loader.js` deploys beside it), and injected through `<!-- %common.styles% -->` |
| Dependencies | None: no Bootstrap, jQuery, Font Awesome, Tailwind, or web fonts. Browser JS is plain ES2020 |
| Fonts | The system stack (SF Pro on Apple devices, Segoe UI Variable on Windows). Never load a web font |
| Icons | Inline SVG, 24px grid, 2px stroke, rounded caps, `currentColor`. No icon fonts, no emoji |
| Scope | Every class and ID is prefixed `mrd-`. All styles live under a `.mrd-app` wrapper; never style a bare element or `body` directly |
| Reference | `templates/ui/mrd_ui_sample.html` in the plugin is the visual and structural source of truth. Copy its structure rather than inventing a new component where one already exists |

## 2. Design language

| Area | Rule |
|---|---|
| Color | Meridian navy `#1F3864` and blue `#2E75B6` only as accents (primary button, links, focus, selection, progress). Neutral surfaces carry the rest of the page. One primary action per view |
| Surfaces | Soft off-white page, white cards, 22px card radius, 1px hairline border, a layered soft shadow. No heavy borders, no gradients outside the logo mark and progress bars |
| Type | 15px body text. A large bold page title (28px), a small uppercase blue eyebrow above it. Tabular numerals for every number |
| Spacing | 4px grid. 20 to 24px card padding, 16px gaps, generous white space; never pack a screen tight |
| Buttons | Pill shaped, 38px tall, one filled primary button per view, secondary is white, destructive is a tinted red. Verb labels ("Release order", not "Submit") |
| Controls | A segmented control for 2 to 5 filters or modes. Pill-shaped search. 10px radius inputs with a 4px blue focus ring |
| Status | Tinted pill badges with a dot (ok, warn, danger, info). Never color alone: the label always states the actual state |
| Motion | 180ms ease on hover and press, 320ms spring on overlays. Nothing loops except skeleton shimmer and the Meridian loader. Respects `prefers-reduced-motion` out of the box |
| Dark mode | Supported by default through `prefers-color-scheme`. Never hard-code a color outside the token block |

## 3. Components (all live in `mrd_ui.css`)

| Need | Use |
|---|---|
| Page shell | `.mrd-app` > `.mrd-topbar` + `.mrd-container` |
| Summary numbers | `.mrd-grid.mrd-grid-3` of `.mrd-card.mrd-stat` |
| Table | `.mrd-card.mrd-card-flush` > `.mrd-table`. Rows are clickable and open an overlay |
| Filters | `.mrd-seg` with `aria-pressed` buttons |
| Forms | `.mrd-field` with `.mrd-label`, `.mrd-input` or `.mrd-select`, `.mrd-hint`. Label above, hint below |
| Status | `.mrd-badge-ok / warn / danger / info` |
| Progress | `.mrd-progress` when progress is known, `.mrd-skeleton` blocks for partial refreshes inside an already-loaded page. Every page and overlay that loads data opens behind the Meridian loader (`.mrd-loader`, markup in `templates/ui/mrd_loader.html`, helper `mrd_loader.js`). No other spinner |
| Empty state | `.mrd-empty` with a bold line and one sentence naming the next step |
| Confirmation | `.mrd-toast`, bottom center, auto-dismisses at 2.8s |
| Modal | `.mrd-overlay` > `.mrd-sheet` (head, body, foot). Becomes a bottom sheet on phones automatically |
| Side panel | Add `.mrd-overlay-right` to the overlay. Use it for a detail or edit view while the list stays visible behind it |

## 4. Overlays on native record pages

| Rule | Standard |
|---|---|
| Injection | Add a container with `class="mrd-app mrd-host"` to the page from a User Event `beforeLoad` inline HTML field, or from a Client Script `pageInit` (append to `document.body`). `mrd-host` keeps the wrapper itself transparent so only the overlay content shows |
| Opening | Triggered from a form button added in `beforeLoad` (`form.addButton`), not on page load, unless the requirement says otherwise |
| Isolation | Never style or read NetSuite's own DOM classes (`uir-*`, `n-w-*`) beyond appending the host element. NetSuite changes these between releases |
| Layering | Overlay z-index is 10050, toast is 10060, both above NetSuite's own header and menus. Verify this in the sandbox on the actual target record |
| Data | Read and write through a RESTlet or the record APIs. Show the Meridian loader (`mrdLoader.show('Loading <what>')`) before the first call and hide it on both success and error; reserve `.mrd-skeleton` for later partial refreshes |
| Exit | Esc, a backdrop click, and a visible close button all close it. Return focus to whatever element opened it |
| Unsaved record | If the underlying record is dirty, say so inside the overlay before any action that would reload the page |

## 5. Rules for every screen

- Escape all user- and NetSuite-supplied text before it enters the DOM (`esc()` in the sample). Never set `innerHTML` with raw data.
- Never use `alert()` or `confirm()` (conventions section 9.2). Use an overlay or toast instead.
- Every interactive element is a real `button`, `a`, or form control: keyboard reachable, with a visible focus ring. Overlays carry `role="dialog"`, `aria-modal="true"`, and a labelled title.
- Text contrast meets WCAG AA in both themes. Don't shrink body text below 13px.
- Works from 360px wide up through desktop. Tables scroll inside `.mrd-table-wrap`, never the page itself.
- Copy stays short, plain, and specific. Name the value and the fix in an error message (conventions section 9.2). No jargon, no exclamation marks.
- Test the screen in both light and dark, in Chrome and Safari, inside the client's sandbox.

## 6. Self-check before delivery

| Check | Pass |
|---|---|
| Loads only `mrd_ui.css` and the feature's own `mrd_` files | No CDN links |
| One filled primary button per view | Yes |
| Every number uses `.mrd-num` | Yes |
| Empty, loading, and error states all exist | Yes |
| Meridian loader markup is the first child of `.mrd-app`, its caption names what's loading, and `mrdLoader.hide()` runs on both success and error | Yes |
| No hard-coded color outside the token set | Yes |
| Esc closes every overlay | Yes |

## Change log

| Date | Change |
|---|---|
| 2026-11-11 | v1. Replaces the earlier Bootstrap Spacelab guidance in conventions section 9.3 |
