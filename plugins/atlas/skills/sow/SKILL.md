---
name: sow
description: "Produce a Zypheryon Statement of Work or Change Order (Fixed Fee or Time and Materials). Use when the user asks for a SOW, CO, change order, or estimate document."
argument-hint: "[client] [topic] [ff|tm]"
---

# SOW / Change Order

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

Format: `standards/sow-format.md`. Templates: `${CLAUDE_PLUGIN_ROOT}/templates/template-sow-*.docx` and `template-change-order-*.docx` (filled, never rebuilt).

## 0. Estimate gate (SOWs and COs)
No SOW or CO is drafted until the project has an estimate sheet. Look in the project's `Artifacts` table for an Estimate, then in the project's shared drive folder for `*Estimate*.xlsx`. If there isn't one, say so and run the estimate skill first; stop here until it's saved. If there is one, run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/build_estimate.py" read --file <path>` and use its phase hours and oversight % for the SOW. If the estimate looks older than the latest SDD or scope change, ask whether to update it first.

## 1. Determine document
SOW vs CO, Fixed Fee vs T&M. Infer from context (a CO amends an existing SOW in `project.md`). If ambiguous, ask.

## 2. Gather (one batch, only unknowns)
- Client, project number, customization/CO name
- Problem, solution, business impact
- Assumptions beyond the 5 standard ones (default on, editable; wording in `standards/sow-format.md`), phrased "Client will..."
- Configuration and development deliverables, typed ("Suitelet: ...")
- Out of scope items, only if the user asks for them or provides them (not included by default)
- Whether pricing and hours are available. Fill pricing only when the effective role from `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/atlas_config.py" show` is pm or lead AND the user supplies the numbers. Otherwise every dollar amount stays `PRICING-PROVIDE-BEFORE-SENDING`, always. Hours come from the estimate sheet (step 0), never from guesses
- Whether the delivery lead has signed off on LOE
- Any candidate open questions or gaps: ask the user in chat first (AskUserQuestion, batched, "Can't answer, keep as open question" option); only what they cannot answer goes in the doc

Pull what's already known from `project.md`, `decisions.md`, and any SDD listed in the project's `Artifacts` table (in the client's shared drive folder).

## 3. Scope sanity
Push back per `standards/native-first.md` if deliverables imply custom work where native config would do (log any override per its Overrides section), or if scope is vague enough to invite creep. Out of Scope is included only when the user asks for it or provides items.

## 4. Build
- Process Overview: titled Lucid diagrams only (flow skill), PNG 6.9in wide, no narrative.
- Scope and Deliverables nested up to 3 levels. Out of Scope only when the user asks for it or provides items.
- Pricing never invented: Total Fee, 50% split, balance, and T&M hours are `PRICING-PROVIDE-BEFORE-SENDING` unless the effective role (from `team/roles.md`) is pm or lead and the user supplied the numbers. T&M uses the template's native Estimated Hours and Fees table.
- Signature block: client signer from `client.md`, Zypheryon signer your authorized signatory (name it in the roster or profile), acceptance date blank.
- Write `data.json` per the `${CLAUDE_PLUGIN_ROOT}/lib/docx/README.md` schema (kind sow|co, pricing ff|tm). For T&M, `fees.hours` takes the estimate's phase hours, oversight hours, and hourly total from step 0, and `fees.oversightPct` is the estimate's oversight % times 100. `estimatedHours` is the hourly total. The doc-producer agent fills the template, renders, and lints the filled content. Inspect the render.
- Before showing the user, run `qa-gate` on the `data.json` content (client slug, type SOW or CO) and fix every FAIL; re-run doc-producer after content fixes. Doc-producer reports lint and secret-scan results; resolve wording hits yourself.
- Save with the deliver skill (type SOW or CO). SOWs and COs go in the project folder.

## 5. Handoff
Summary. If LOE sign-off unconfirmed: "Confirm the delivery lead has signed off on LOE before sending." Verification checklist. Context write-back (scope and pricing status to `project.md`).
