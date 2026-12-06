---
name: onepager
description: "Produce a Zypheryon Development Request One-Pager for the Smartsheet intake form. Use for bug fixes, config changes, reporting/data requests, and minor enhancements."
argument-hint: "[client] [request]"
---

# Dev Request One-Pager

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

Format: `standards/one-pager-format.md`. Template: `${CLAUDE_PLUGIN_ROOT}/templates/template-dev-request-one-pager.docx` (filled, never rebuilt).

## 1. Load context
Client `client.md`, `projects/ad-hoc-support/project.md` (or the named project), `decisions.md`.

## 2. Gather (one batch, only what's genuinely unknown)
- Requester full name (no role or company)
- Request type (Bug Fix / Config Change / Reporting/Data / Minor Enhancement)
- Why it's needed; impact if not done
- Current behavior, step by step
- Desired behavior
- What specifically changes: scripts, records, fields, saved searches, workflows
- In scope / out of scope / client constraints
- Open questions: draft the candidate questions yourself, then put each one to the user in chat (AskUserQuestion, batched) with a "Can't answer, keep as open question" option. Their answers go into the doc as fact (update Business Context, Current/Desired State, Request Details, and Scope to match); drop questions they say are not needed; only what they cannot answer goes in OPEN QUESTIONS with an owner. Do this before building data.json.

Partial answers get a focused follow-up. Never fill gaps.

## 3. Native-first and simplicity check
Before writing Request Details, follow `standards/native-first.md`: work down the ladder and apply its overkill tests. Could this be native setup, a saved search, field sourcing, a form change, or a workflow instead of script work? Is the requested change bigger than the problem? If yes, say so and propose the smaller version. The requester can override with a reason; log it per the Overrides section. Request Details always includes a `{label: "Native options considered", text: ...}` block.

If the request is actually larger than a one-pager (new integration, multiple scripts, cross-record redesign), say it should be an SDD or CO.

## 4. Build and hand off
- Write `data.json` per the `${CLAUDE_PLUGIN_ROOT}/lib/docx/README.md` schema (One-Pager). The doc-producer agent fills the template (helper lines removed, footer line kept), renders, and lints the filled content. Inspect the render.
- Before showing the user, run `qa-gate` on the `data.json` content (client slug, type one-pager) and fix every FAIL; re-run doc-producer after content fixes. Doc-producer reports lint and secret-scan results; resolve wording hits yourself.
- Save with the deliver skill (type One-pager).
- Summary, verification checklist, context write-back proposal.
