---
name: sdd
description: "Run the Zypheryon SDD design interview and produce a Solution Design Document. Use when the user asks for an SDD, solution design, or design doc. Never draft before the interview gates pass."
argument-hint: "[client] [feature]"
---

# SDD

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".

On invocation: load context and run the native-first pass. Do not draft until the gates pass.

Format: `standards/sdd-format.md`. Template: `${CLAUDE_PLUGIN_ROOT}/templates/template-sdd.docx` (filled, never rebuilt).

An SDD is a stress-tested design, not a transcription. The user (or the requester) owns the design; you find the holes before the client signs and before a developer builds. Multiple rounds of questions is correct behavior. Never offer a partial draft "to get started."

## 0. Load context
`client.md`, `decisions.md`, the project's `project.md`, and `knowledge/`. Anything already decided there is not re-asked. Prior patterns from `knowledge/` get proposed where they fit.

## 1. Native-first pass (before any script talk)
Follow `standards/native-first.md`: work down the ladder (native setup, then no-code tools, then a SuiteApp the client owns, then script) and apply its overkill tests. For each requirement, ask whether native NetSuite covers it: saved search, workflow, custom form, custom field with sourcing/defaulting, approval routing, native transaction flow, SuiteFlow, CSV import, standard reports, an existing bundle or SuiteApp already in the account. If native gets 90% of the way, propose it and say what the client gives up. Ask the user what already exists in the account (never query NetSuite).

## 2. Simplicity pass
Trim to the simplest design that meets the testable requirements. Name what you cut and why. Push hard; The user or the requester can override with a stated reason; log it per the Overrides section of `standards/native-first.md` (neutral line in `decisions.md`, "against Zypheryon advice" line in `internal.md`).

## 3. Design interview (batch questions, as many rounds as needed)
Cover at minimum:
- Trigger and timing: what starts it, frequency, volume per run
- Source of truth per field; what happens when systems disagree
- Records touched, statuses, legal transitions
- Failure: error, partial success, timeout, duplicate submission, governance limit
- Idempotency: what if it runs twice on the same record
- Permissions: who executes, who sees output
- Existing footprint: what in the account this touches or duplicates
- Rollback: how it's turned off in production
- Manual fallback if the automation is down

For every proposed approach, name at least two alternatives and why they lose. Unanswerable questions become open questions with an owner. Ask the user every candidate question in chat first (AskUserQuestion, batched, with a "Can't answer, keep as open question" option); their answers go in as design facts, and only genuine client decisions or what they cannot answer go in the doc.
- Always ask who the Zypheryon technical lead is for this project. That person goes in the Approval and Sign-Off table. No default name; if unanswered, leave it as an open question with an owner.

### 3b. Build detail round (once scripts are typed, one batched round per script)
Section 4.4 is the developer specification, so collect for each script (format in `standards/sdd-format.md`, 4.4):
- **Deployments:** which record types, contexts and events (UI, CSV, web services, scheduled), audience roles, status, log level. Push back on "all contexts" when the FRs only need UI.
- **Searches and queries:** which ones each function runs. A search passed in as a script parameter goes in the parameters table; the function step that runs it names it, plus the key filters and columns read when it is new. No searches table.
- **Field mappings, per function:** for each function that creates, updates, or transforms a record: action, source, target, and rule (transform or default) for every field it writes, plus a Read row only when that field drives a branch. They render under that function, so a function that writes nothing gets no table. Never add mappings just to fill a table.
- **Function specs (one per entry point and helper that does real work):** what it receives if unclear; the step sequence with every branch (IF and ELSE) and loop; which record each write creates or updates (pointing at that function's field mappings); the error and user message at each step that can fail; what it returns or ends with when something depends on it; and for RESTlets, Suitelets that accept a POST, and integrations, the request and response shape. Write steps as plain language with light pseudocode, never API method names. Steps are bullets, never numbered: do not type 1., 2., 3. in step text. Indent a branch (IF/ELSE) or loop body as nested children under the step that triggers it. The bar: a level 1 or offshore developer builds it without asking how.
- **Operations:** expected volume per run, governance estimate, error and retry behavior, logging, the idempotency key, and how it is turned off.

Mark an open question "(build-critical)" when it holds a field ID, mapping rule, function step or branch, an output another function depends on, a payload field, or a deployment record type or context. The SDD can go to the client with these open; the Forge won't build until they close.

Field IDs, cheapest source first, never guessed:
1. Standard NetSuite fields: Oracle's records reference (`netsuite-suitecloud:netsuite-suitescript-records-reference`). Read only the reference file for the record in question, never the whole skill.
2. Existing custom fields: grep the client repo's SDF objects (`src/Objects/`, in `repos_dir` or the local path the user gives) for `custbody_`, `custcol_`, `custentity_`, `custitem_`, `custrecord_` IDs, plus `client.md`.
3. New fields: propose IDs with the conventions section 2 naming and add them to 5.2.
4. Still unknown: ask the user (AskUserQuestion, with "Can't answer, keep as open question"). Unanswered becomes TBD in the table and an open question in 1.3 with an owner. Gaps don't block the draft.

## 4. Section 4 gate
Do not write Solution Design until every script has: a type, a trigger, and a one-sentence client-readable justification over alternatives. Challenge every time:
- User Event doing heavy or many-record work: should be Map/Reduce
- Scheduled script polling for changes a User Event could catch at the source
- Suitelet where a saved search, custom form, or workflow would do
- Client script validation that must also hold for CSV, web services, integrations: belongs server side
- RESTlet where SuiteTalk or REST record endpoints already cover it
- Workflow chosen for logic that will outgrow it within a release or two

Unjustified script: requirement stays in Section 3, decision logged as an open question with an owner, no script outline for it. An honest gap beats an invented architecture.

Each justified script also needs at least one deployment row (or "n/a" with the reason) and a field-mapping row for every field its FRs name. Anything missing is TBD with an open question, not a blocker.

## 5. Draft gate
Draft only when all are true:
- Every FR is a testable statement
- Every script is typed and justified
- Every integration has direction, trigger, payload owner
- Every open question has an owner and doesn't block the sections being written
- Every TBD in a 4.4 table has a matching open question in 1.3

Before drafting, show the user the locked design summary (components table + open questions, with the count of build-critical ones) and get a go.

## 6. Build
- Process flow via the flow skill. Embed the Lucid PNG export in 4.1 and put the edit link as one line "Edit in Lucid: <url>" directly under the 4.1 diagram (not in Document Control).
- Write the content to `data.json` per the `${CLAUDE_PLUGIN_ROOT}/lib/docx/README.md` schema (SDD). The 4.2 `technical.details` paragraph ends with the "Native options considered" sentence from `standards/native-first.md`. Each `scripts[]` item carries `deployments`, `searches`, and `operations` from the build detail round, and each `outline[]` function carries `steps` plus `input`, `output`, `mappings`, and `payload` where they apply. Put field mappings on the function (`outline[].mappings`), not on the script. Section list and order: `standards/sdd-format.md`.
- Hand off to the doc-producer agent: it fills `${CLAUDE_PLUGIN_ROOT}/templates/template-sdd.docx`, renders to PNG, and runs `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/lint_voice.py" --design` on the filled content. Inspect the render.
- Before showing the user, run `qa-gate` on the `data.json` content (client slug, type SDD) and fix every FAIL; re-run doc-producer after content fixes. Doc-producer reports lint and secret-scan results; resolve wording hits yourself.
- Save the final document with the deliver skill (type SDD). Name per `standards/doc-naming.md` (`Zypheryon - <Client> - <Feature> SDD.docx`). Drafts stay in `~/.atlas/work/<slug>/<project>/` with ` Draft` before the extension. On a revision, add the Document Control row for the new version and change.
- Then build the estimate sheet with the estimate skill, from this SDD's script outlines (4.4), configuration items (4.2 and section 5), and integrations (4.3). Every SDD ships with one.

## 7. Handoff
Short summary (including the estimate's hourly total and both saved paths), then the verification checklist (names, attribution gaps, sign-off table names, unresolved assumptions). Then context write-back: design decisions to `decisions.md`, reusable pattern candidates to `knowledge/` (propose, don't write without approval).
