---
name: intake
description: "First stage of a Zypheryon Forge session. Collects role, client and ticket; reads a Development Request One-Pager or Solution Design Document (.docx path or pasted text); handles enhancements to existing scripts; restates the request and gets confirmation. Use at the start of /atlas:forge."
---

# Intake

Follow `house-rules` and `session-state`. No code, SDF XML or deployment content at this stage.

## 1. Environment and role

1. Run the environment check from `session-state`. Stop with a plain explanation if Perl is missing.
2. Set the session role from Atlas, not by asking: run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/atlas_config.py" show`. Technical yes there (from `team/roles.md`) means `technical`; anything else means `functional`. If Atlas isn't set up, ask the role. In one question-tool call ask: the client name, the client's short code for the file name (for example ACME), and the ZY ticket number (offer "Not assigned yet").
3. Ask for the feature in a few words; derive the slug from the answer and confirm it in the same restatement later.
4. Create the session folder with `zypheryon-session.pl init`. If it already exists, offer to resume it (`/atlas:forge-resume`) instead of overwriting.

## 2. Get the source

Ask: does the user have a .docx path, or will they paste the text?

- **Path:** confirm the file exists with a test command. If missing, ask again; never assume it exists. Extract with `perl "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-docx2txt.pl" "<path>" markup "<session>/inputs/source.txt"` and read the whole output. If the read hangs, the file is probably a cloud-only sync client placeholder: tell the user to right-click it and choose "Always keep on this device", then retry.
- **Pasted text:** save it verbatim to `inputs/pasted.txt`.
- Tracked changes show as `{+added+}` and `{-removed-}`; comments are listed at the end. Treat comments as reviewer feedback to resolve. The note about embedded images means diagrams were not read: ask the user to describe anything the design depends on.
- Do not copy source content anywhere except the session folder.

## 3. Recognize the document

| Kind | How to spot it | Parse |
|---|---|---|
| **SDD** | Title bar and cover table (Client Name, Project Name, Customization Name), Basic Business Overview, numbered sections | Overview and Assumptions, FR-NN.M requirements, Component Table, script outlines with their 4.4 function specs (input, bulleted steps, output, payload) and tables (Deployments, Script Parameters, per-function Field mappings, Errors, Volume, and Governance), field tables (label, ID, type, purpose), Open Questions, sign-off. Add every 1.3 question marked "(build-critical)" and every TBD in a 4.4 function spec, Field Mappings, or Deployments row to `openQuestions` as `open` with its owner, so the readiness gate blocks code until they close |
| **One-pager** | Banner text and six fixed headings (overview, context, current vs desired state, request details, scope in and out, open questions), a Request Type label | Same model; the Request Type label is an input only, never the verdict |

Tolerate author-added sub-headings. Strip grey template prompt text.

## 4. Decline what this tool does not do

If the deliverables are documents only (for example a root cause analysis, options and an estimate, with the fix deferred), this is not a build request. Say so in a few sentences, explain that v1 only produces code and a deployment package, and stop. Do not start an interview.

## 5. Build the working model

Read everything, then fill `session.json` (requirements, scripts, objects, integrations, open questions). Do not re-ask what the document already answers. Then run these consistency checks and note every hit as a flag or open question:

- Counts and names agree across scope text, component table and script outlines; IDs are spelled the same everywhere.
- Requirement wording matches the script outline behavior (for example, "every receipt is marked" vs a flag set only on send).
- Leftover template text or placeholder values.
- An Open Questions table that says only "N/A" or has a blank pre-filled row means "not reviewed", not "no questions". Import real items as OQ-NN with owner and status `open`.
- An assumption that defers a decision to the client is an open question; give it an owner.
- Stated causes ("it times out") and stated solutions ("use Map/Reduce") are hypotheses; log them as such, separate from facts.

## 6. Size by risk, not just count

Assess object count (scripts, custom records, integrations) and risk (posts to the general ledger, shared counters, finite pools, hard stops, inventory or financial impact). If the request is larger than a minor request, or risk is high despite a small count, continue, and record a prominent flag for the handoff: "scope beyond a one-pager" or "high risk for its size". Warn the user; do not block.

## 7. Enhancements to existing scripts

If any script already exists:

1. Ask for the local path to the current script files (a folder or the files). Verify they exist.
2. Read them fully. Copy them to `inputs/original/`.
3. Summarize current behavior back (a short table: script, type, trigger, what it does, parameters). Get explicit confirmation from the user before designing.
4. Preserve the existing style. Make the smallest change that meets the requirement. If an edited file is below SuiteScript 2.1, ask whether to convert it as the standards require; do not do it silently.

## 8. Restate and confirm

Show a short restatement: problem, proposed solution in one paragraph, scripts and objects touched (table), what the document already answers, what is still unknown, and any flags. Ask for confirmation with the question tool ("Yes, matches", "Mostly, with corrections", "No"). Apply corrections and repeat until confirmed.

On confirmation, set `phase` to `interview` and hand off to the `interview` skill.
