---
name: generate-code
description: "Writes the SuiteScript files for an approved Meridian Forge design, following the conventions file and the validated skeletons, then runs the self-check until it is clean. Use only after the readiness gate has passed."
---

# Generate code

Follow `house-rules` and `session-state`. Start by running `perl "${CLAUDE_PLUGIN_ROOT}/scripts/meridian-session.pl" gate "<session>"`. If it does not print `GATE PASS`, stop and return to the interview.

## 1. Read the conventions

Read `${CLAUDE_PLUGIN_ROOT}/conventions/meridian-suitescript-conventions.md` in full, section 0 first.

- If the file is missing, empty, or marked "NOT FOUND, ask ..." for anything this build needs, stop and name the missing convention. Do not invent one.
- Precedence: section 0 decisions, then rule text, then snippets, then existing code.

## 1b. Decide who writes the code

Invoke the `delegate` skill. For a small build it tells you to write everything yourself (the normal path below). For a big build, and only if the user agreed to helper agents, the lead dev briefs one Sonnet `meridian-dev-agent` per script or script group, reads everything they return, and writes libraries and the SDF XML itself. The self-check in step 4 applies to every file either way.

## 2. Pick the skeleton for each script

The validated skeletons are in `${CLAUDE_PLUGIN_ROOT}/templates/code/`. They show the structure; adapt them, do not paste their business logic.

| Type | Skeleton |
|---|---|
| Map/Reduce | `mrd_mr_xyz_restock_update.js` |
| User Event | `mrd_ue_xyz_order_default.js`, `mrd_ue_xyz_print_button.js` (button plus client script) |
| Client | `mrd_cs_xyz_item_default.js`, `mrd_cs_xyz_print.js` |
| Suitelet | `mrd_sl_xyz_bulk_export.js` (POST hands off to Map/Reduce) |
| RESTlet | `mrd_rl_xyz_lookup.js` |
| Scheduled | `mrd_ss_xyz_token_refresh.js` |
| Workflow Action | `mrd_wfa_xyz_create_task.js` |
| Library | `mrd_utility_xyz.js` |
| Suitelet HTML app or record overlay (UI) | `${CLAUDE_PLUGIN_ROOT}/templates/ui/mrd_ui_sample.html`, `mrd_ui.css`, `mrd_loader.html` and `mrd_loader.js`; rules in Workspace `standards/ui-standards.md` |

`xyz` stands for the feature abbreviation; replace it everywhere.

## 3. Write each file

- SDD source: the 4.4 function specs are the build contract. Implement each function's steps and IF and ELSE branches in order, use each function's field mappings for every create, update, and key read, return or end with the stated Output, and treat payload JSON as the RESTlet or Suitelet contract. Choosing the N/ calls is yours. A behavior the spec doesn't define becomes an open question, never an invention.

- Location: `<session>/build/sdf-project/src/FileCabinet/SuiteScripts/Meridian/<Feature Name>/` (Title Case folder). Name `mrd_<type>_<name>.js`, lowercase snake case, no client code.
- Header block: NetSuite tags (`@NApiVersion 2.1`, `@NScriptType`, `@NModuleScope SameAccount`), then `MRD | <Readable Name> <TYPE>`, Purpose, Flow, and every Script Parameter with type and expectation. The script record name in the XML must match.
- Imports: `N/` modules, then the common library `'SuiteScripts/Meridian/CommonFunctions/mrd_common_functions'` aliased `meridianFunctions`, then local libraries. Do not import `N/log`.
- Searches: every search ID comes from a script parameter and runs through `meridianFunctions.getSavedSearchData`. Never `search.create`. Read result columns as `<label>_value` and `<label>_text`. Pass filters as an array of `{ Name, Join, Operator, Values }`.
- Parameters: read and validate all of them in one `getScriptParams()` helper; missing means a clear error (conventions skeleton defaults 3 and 4).
- Errors: try/catch in every Map/Reduce stage and wherever conventions 6.1 requires it (not on trivial entry points); Map/Reduce `reduce` catches, logs, flags the record's error field, then rethrows; `getInputData` logs and rethrows; `summarize` always implemented (conventions 6.3).
- Idempotency: mark processed or errored records so a re-run is safe; never overwrite populated data; locate sublist lines with `findSublistLineWithValue`, never `line_id` minus 1 alone.
- Configuration: no hard-coded internal IDs, emails, folder or employee IDs, account URLs or credentials. No `runtime.envType` branching. Kill switch is deployment status only.
- Comments explain why. No commented-out code, no emojis, no em dashes, ASCII only.
- Do not generate `mrd_common_functions.js`, `mrd_ui.css` or `mrd_loader.js`; all three are prerequisites in the deployment plan (the loader styles are section 7b of `mrd_ui.css`, so an older `mrd_ui.css` in the client account must be replaced).
- UI: any Suitelet HTML app or record overlay follows Workspace `standards/ui-standards.md`. Read it first, build from the `mrd_ui_sample.html` structure, use only `mrd-` classes from `mrd_ui.css`, and add no third-party CSS or JS. Paste `templates/ui/mrd_loader.html` as the first child of `.mrd-app` with a caption that names what is loading, load `mrd_loader.js`, and wrap the first data call in `mrdLoader.wrap(caption, work)`. Include empty and error states, and escape every value placed in the DOM.
- Enhancements: edit a copy of the original from `inputs/original/`, keep its style, change as little as possible, and say in the handoff what changed and why.

## 4. Self-check until clean

Run `perl "${CLAUDE_PLUGIN_ROOT}/scripts/meridian-selfcheck.pl" "<session>/build/sdf-project/src/FileCabinet"`.

- Fix every `E`. Fix every `W` unless there is a stated reason; record any `W` you keep in the handoff flags.
- Re-run until `E=0`. Some items cannot be checked offline (for example whether a column label exists in the search); list them as not verified.
- Never say the code works. It has not run in NetSuite. In your summary, call it untested.

Record each file in `session.json` (path, type, summary) for the handoff, set `phase` to `generated` after the SDF step, and continue with `generate-sdf`.
