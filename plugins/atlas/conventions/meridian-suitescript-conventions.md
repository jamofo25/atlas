# Meridian SuiteScript Conventions

A coding standard for NetSuite SuiteScript and SDF work, written for use by both people and
Atlas's Forge skills (`generate-code`, `generate-sdf`, `review`, `debug`, `query`,
`pre-pr`). It ships with sensible defaults; a team adopting Atlas should read section 0, then
edit any rule here that doesn't match how they actually work; the file is meant to be edited in
place, not treated as fixed.

## 0. Plugin rules and decisions (read this first)

### 0.1 Precedence

When this file conflicts with `workspace-template/standards/coding-standards.md` (the workspace's
own, locally-edited standard), the workspace file wins — it's the one the team actually keeps
current. This file is the fallback Atlas ships with, and the one the Forge skills check
when the workspace file is silent on a point.

### 0.2 Missing or marked convention: stop

If a skill needs a convention this file doesn't cover, and the workspace's own standard doesn't
either, it should say so in its output and ask, rather than invent a rule and apply it silently.
A convention here marked "team decision" is a placeholder a lead should set once, not something
to guess per script.

### 0.3 Defaults — team decisions still open

These are reasonable starting points, not settled rules. A lead should confirm or change each one
early, since several other rules (branch naming, the identifier budget, governance thresholds)
assume a value here.

| # | Topic | Default | Who should confirm it |
|---|---|---|---|
| 1 | SuiteScript version | 2.1 for new work; migrate 2.0 opportunistically, never 1.0 | Technical lead |
| 2 | Script ID prefix | A 2–4 letter company prefix (`mrd`), lowercase, no underscore inside it | Technical lead |
| 3 | Branch naming | `feature/<PREFIX>-####`, `hotfix/<PREFIX>-####`, `bugfix/<short-desc>` | Technical lead |
| 4 | Governance thresholds (section 3.2) | The defaults below, tuned to the account's actual processing tier | Whoever owns NetSuite account health |
| 5 | Logging level in production | `audit` for business events, `error` for failures, `debug` off | Technical lead |
| 6 | Common library name and location | `mrd_common_functions.js`, deployed once per account under `SuiteScripts/Meridian/CommonFunctions/` | Technical lead |
| 7 | Code review gate | A second person reviews every script before deploy to a shared account | Technical lead |
| 8 | SuiteQL vs saved search as the default read path | SuiteQL, with saved search for cases that need the native UI | Technical lead |

### 0.4 Skeleton defaults

When a skill scaffolds a new script and the SDD doesn't say otherwise:
- SuiteScript 2.1, strict mode (`"use strict";` is implicit in 2.1; do not add the pragma, it's a
  2.0 habit).
- A JSDoc header per 1.2, filled in, not left as a placeholder.
- One entry point per file for a server script; a module per logical area for a shared library.
- No commented-out code, no "TODO" left in a script that is about to be deployed to a shared
  account — track it as a ticket instead.

### 0.5 When this file and the workspace standard disagree on wording, not substance

Prefer whichever is more specific. A generic rule here ("name search filters descriptively") loses
to a specific one in the workspace file ("prefix every saved search filter variable with `filt`").
Silence in the workspace file is not disagreement; this file still applies.

### 0.6 Identifier rules and length budget

NetSuite SDF internal IDs for custom fields and records are capped (typically 40–60 characters
depending on the record type; check the current SuiteScript Records Browser for the exact limit
on the type in question before assuming 40). Budget the prefix and purpose so the ID still reads
clearly at that length:

```
custrecord_<prefix>_<area>_<purpose>        # custom record field
customrecord_<prefix>_<entity>              # custom record
custscript_<prefix>_<purpose>               # script parameter
customscript_<prefix>_<type>_<purpose>      # script
customdeploy_<prefix>_<purpose>             # deployment
```

Keep `<purpose>` to two or three words, abbreviated consistently (`cfg` for configuration, `qty`
for quantity, `addr` for address) rather than truncated arbitrarily. Two fields that differ only
by a truncated suffix are a sign the name is too long for the budget, not that truncation is fine.

A new feature's abbreviation (the token that goes between the prefix and the purpose in every ID
it introduces) is 3 to 8 lowercase letters or digits, chosen once at intake and reused everywhere
for that feature — not re-abbreviated per object.

### 0.7 Common library reference (`mrd_common_functions`)

Every account this team deploys to should have one shared library of small, dependency-free
helpers — logging wrappers, saved-search pagination, safe field getters, date formatting — so
individual scripts don't each reimplement them slightly differently. Treat it as a contract:
changing a function's signature or behavior is a breaking change for every script that imports it,
so version it deliberately (a new function name, not a silent behavior change, when the old
behavior is still needed somewhere).

A generated script that imports this library should never assume which functions exist without
checking; the deployment plan for any new script must confirm the target account already has the
current version of the library deployed, and name it as a prerequisite if not. Do not have a
generation skill invent its own one-off copy of a helper this library should own — that's exactly
how a codebase ends up with five slightly different versions of the same pagination loop.

### 0.8 Writing rules for code and comments

- Comments explain *why*, not *what*: `// NetSuite won't return more than 1000 search results per
  page; page explicitly` is useful; `// loop over the results` is not.
- No comment references a person, a ticket system only this company can see, or an internal
  Slack/Teams thread. A comment should still make sense to someone who joins the team later with
  none of that context.
- American English spelling in generated code and comments, matching the SuiteScript API itself
  (`color`, `initialize`).
- No emoji, no decorative ASCII art banners, in code or comments.

### 0.9 Pull requests and agents

A generation or review skill that opens or comments on a PR identifies itself as doing so
(`Opened by Atlas's generate-code skill`, not silence that lets a human reviewer assume another
person wrote it). It cites the specific rule number from this file or the workspace standard for
any comment that cites a convention, so a reviewer can check the citation rather than take it on
faith.

**Standing reviewer handles** (team decision, section 0.3): none shipped by default. A lead who
wants Atlas to suggest reviewers automatically lists GitHub handles here, one per line, and the
`publish-github` skill will offer them; until then it asks the user who to tag, every time.

## Standards (sections 1 to 11)

## 1. Baseline

### 1.1 SuiteScript version and module format

New work targets SuiteScript 2.1 (ES2021 module syntax: `export`, `import`, no `define()`
wrapper). Don't write new 2.0 (`define(['N/record'], function(record) {...})`) unless the script
type or a dependency genuinely isn't available in 2.1 yet — check the current NetSuite release
notes, not an assumption carried over from an older project. Existing 2.0 scripts are migrated
opportunistically (when touched for another reason), not as a standalone project, unless the SDD
says otherwise.

### 1.2 JSDoc header block

Every script file opens with a header naming the script, what it does, every entry point it
exposes with the triggers that call it, every script parameter with its internal ID and purpose,
and the `@NApiVersion`/`@NScriptType`/`@NModuleScope` tags SuiteScript requires:

```js
/**
 * <Feature Name> — <Script Type> <short description>
 *
 * <One paragraph: what this script does and why it exists.>
 *
 * Entry points:
 *   beforeSubmit - <trigger: e.g. Create, Edit> - <what it does>
 *
 * Parameters:
 *   custscript_<prefix>_<name>   (<field type>)
 *     <what it's for, and what happens if it's blank>
 *
 * @NApiVersion 2.1
 * @NScriptType UserEventScript
 * @NModuleScope SameAccount
 */
```

A parameter with no description, or a script with entry points not documented here, fails review.

### 1.3 Module imports

Group imports: `N/` modules first, alphabetically; then this team's shared libraries; then
anything local to the feature. One import per line. Don't import a module the file doesn't use —
a lingering `import * as search from 'N/search';` with no call to `search.*` is a review finding,
not a style nit, because it hides whether the script actually needs search governance.

## 2. Naming and structure

### 2.1 Files, scripts, deployments, custom objects

File name mirrors the script's internal ID: `<prefix>_<type>_<feature>_<purpose>.js` (for example
`mrd_ue_salesorder_default_values.js`). Script type abbreviations: `cs` client script, `ue` user
event, `ss` scheduled script, `mr` map/reduce, `sl` suitelet, `rl` restlet, `wfa` workflow action
script. The internal script ID and the deployment ID follow the same stem, differing only by
`customscript_`/`customdeploy_` and, when more than one deployment exists, a short suffix
(`_sb1`, `_v2`) that says why there's more than one.

### 2.2 Function naming and order within a file

Entry-point functions (`beforeLoad`, `afterSubmit`, `execute`, `getInputData`, `map`, `reduce`,
`summarize`) come first, in the order the runtime calls them, each delegating quickly to a named
helper rather than holding the whole implementation inline. Helpers are named for what they
return or do (`buildCustomerAddress`, `isDuplicateLine`), not how (`doStuff`, `helper2`). Group
helpers by the entry point that uses them when a file has more than one entry point.

### 2.3 Entry points vs helpers

An entry-point function reads its context, validates what it needs to proceed, and calls into
helpers; it does not itself contain large blocks of record-field logic. This keeps the entry point
readable as a table of contents for the file, and makes the helpers independently testable outside
the NetSuite runtime context where that's possible.

### 2.4 Shared libraries

A function belongs in a shared library (section 0.7) when more than one script needs it and it has
no feature-specific knowledge baked in. A function that only makes sense for one feature's record
shape stays local to that feature's file, even if it looks superficially reusable.

### 2.5 Folder structure

Mirror the account's intended File Cabinet layout in the repo: `src/FileCabinet/SuiteScripts/
<Company>/<Feature>/` for feature scripts, `.../CommonFunctions/` for shared libraries. SDF object
XML lives in parallel under `src/Objects/`. A script's SDF deployment XML and its JS file should
be easy to find from each other by name alone.

## 3. Script type selection

### 3.1 Decision rules

- **Need it before the record saves, to validate or default a field?** User Event (`beforeSubmit`)
  for anything that must happen regardless of who or what triggers the save (UI, CSV import, API).
  Client script (`fieldChanged`, `saveRecord`) only for interactive, in-browser feedback — never as
  the only enforcement, since it's bypassed by anything that doesn't load the UI.
- **Bulk, scheduled, or over the search-result threshold in 3.2?** Map/Reduce, not a Scheduled
  Script looping in `execute`. A Scheduled Script that processes an unbounded or growing result set
  is a governance failure waiting to happen.
- **Called from outside NetSuite, synchronously?** RESTlet. Called from inside NetSuite by another
  script needing a return value? A library function, not a RESTlet to itself.
- **A custom UI page, inside or outside the standard NetSuite chrome?** Suitelet.

### 3.2 Governance and volume thresholds

Defaults (confirm against the actual account's processing tier in section 0.3 item 4):

| Situation | Threshold | Script type |
|---|---|---|
| Records touched per run | > 200 | Map/Reduce over User Event/Scheduled |
| Saved search / SuiteQL rows read in one call | > 1,000 (consider paging regardless) | Paged read, see 4.4 |
| Governance units available per execution context | UE ~1,000, SS ~10,000, MR per-stage ~varies | Check `runtime.getCurrentScript().getRemainingUsage()` rather than assume |

### 3.3 Anti-patterns to push back on

- A User Event script that runs a saved search per record in a `beforeSubmit` triggered by a CSV
  import of thousands of rows. Push this to Map/Reduce or batch the search once.
- A Client Script as the *only* validation for something that must always be true (a required
  relationship between two fields) — it has to also live server-side.
- A Scheduled Script re-implementing what Map/Reduce exists specifically to do safely
  (resumable, governance-aware bulk processing).

## 4. Searches and queries

### 4.1 Which API to use

SuiteQL (`N/query`) for read-only reporting and lookups where the shape of the result is a table
you'll consume programmatically — it's faster, and joins are explicit SQL rather than saved-search
join columns that are harder to read later. Saved search (`N/search`) when the result needs to be
visible and editable in the NetSuite UI, or when a non-technical user needs to maintain the
criteria themselves. Don't maintain the same logic twice in both forms "just in case."

### 4.2 Saved search conventions

Name saved searches with the same prefix convention as scripts: `<prefix> <Feature> <Purpose>`.
A search a script depends on by ID is documented in that script's header, including which columns
and filters the script assumes exist — so a well-meaning edit to the search in the UI doesn't
silently break the script.

### 4.3 Calling the helper, adding filters

Build filters as an array of filter expressions, not string-concatenated SuiteQL fragments with
interpolated values — string-built SQL is both an injection risk (section 6, OWASP coverage
elsewhere in this plugin) and harder to review. Use parameterized SuiteQL (`query.runSuiteQL` with
a `params` array) for any value that comes from user input or another record.

### 4.4 Paging, the 4,000-row limit, governance

`search.run().getRange()` returns at most 1,000 rows per call; a search result over 4,000 rows
needs `search.runPaged()` or a SuiteQL cursor, not a manual loop incrementing `start`/`end` past
4,000, which NetSuite will reject. Page explicitly and check remaining governance between pages in
a long-running context.

## 5. Record handling

### 5.1 Dynamic vs standard mode

Standard mode (`record.load()`/`.save()` with direct field sets) for simple field updates.
Dynamic mode (`record.create({isDynamic: true})`) when the record has sourcing/filtering logic that
only fires in dynamic mode (most sublists with dependent fields). Don't default to dynamic mode
everywhere "to be safe" — it's slower and the extra UI-simulation behavior isn't free.

### 5.2 submitFields vs load/save

`record.submitFields()` for updating a small, known set of body fields on one or many records
without the overhead of loading the whole record and recalculating its sourcing — much cheaper in
governance units. Use `load()`/`save()` when the update needs sourcing to recalculate, touches
sublists, or needs validation logic that only fires in a full record lifecycle.

### 5.3 Sublists

Set sublist line values with `setSublistValue`/`setCurrentSublistValue` matching standard vs
dynamic mode consistently within one function — mixing the two APIs on the same sublist in the
same function is a common source of silent no-ops. Commit a line (`commitLine`) before moving to
the next in dynamic mode.

### 5.4 Save flags

Pass `{enableSourcing: true, ignoreMandatoryFields: false}` deliberately, not by habit copied from
another script — `ignoreMandatoryFields: true` should be rare and justified in a comment, since
it's how a required-field bug ships silently.

## 6. Error handling and logging

### 6.1 try/catch

Every entry point wraps its logic in try/catch. On catch: log the error with enough context to
diagnose without reproducing (record ID, script parameter values, the operation that failed), then
either re-throw (so NetSuite's own error handling and the user see it) or handle it explicitly —
never swallow an error silently. The one exception is `summarize` in Map/Reduce (6.3), which only
logs, since there's nothing left to retry at that stage.

### 6.2 Log levels and format

`log.error` for anything that stopped the operation; `log.audit` for business-significant events
worth keeping even after debug logs age out; `log.debug` for anything that should be off in
production (confirm the production default in section 0.3 item 5). Log title is short and
greppable (`"Order Sync: deploy"`, not a full sentence); detail carries the specifics.

### 6.3 Map/Reduce summarize

`summarize` runs after every stage completes and cannot retry anything — its job is to inspect
`summary.mapSummary`/`reduceSummary` for errors, log a clear summary (counts succeeded/failed, and
the actual error for each failure), and nothing else. Don't put business logic in `summarize`.
Implement it on every Map/Reduce script, even one that "shouldn't" fail — it's the only place a
silent per-record failure becomes visible at all.

### 6.4 Surfacing failures

A failure a human needs to act on (a sync that silently stopped, a batch job with partial
failures) should be visible somewhere a human will actually see it — email, a dashboard, a ticket
— not only in the script execution log, which no one checks unless they already suspect a problem.

## 7. Configuration

### 7.1 Where values live

Account-specific values (internal IDs, URLs, feature flags) live in script parameters or a config
custom record, never hardcoded in the script body. A script that only works in one account because
an internal ID is hardcoded is a script that will silently do the wrong thing, or nothing, the
first time it's deployed somewhere else.

### 7.2 Sandbox vs production

A script's behavior should not need to know which account it's in, except through configuration
values that differ per account (the config record above). Don't branch on `runtime.accountId`
inside business logic as a substitute for proper configuration.

### 7.3 Kill switches

A script that could do meaningful damage if it misbehaves (bulk update, an integration that writes
to an external system) should have a configuration flag that disables it without a deploy — a
custom record field or script parameter checked at the top of the entry point.

## 8. Integrations

### 8.1 RESTlet structure

One RESTlet function per HTTP verb it needs to support; validate the request body's shape before
touching any record; return a consistent JSON error shape on failure (`{error: {code, message}}`)
rather than letting an unhandled exception's default NetSuite error page leak internal detail to
the caller.

### 8.2 Outbound calls (`N/https`)

Set an explicit timeout; check the response code before parsing the body; never log the full
response body if it might contain anything sensitive (tokens, PII) — log enough to diagnose, not
the raw payload by default.

### 8.3 External systems and idempotency

Any integration that can be retried (a sync job, a webhook handler) should be idempotent — running
it twice on the same input produces the same result, not a duplicate record. Use an external ID
field to detect and skip a record NetSuite has already processed, rather than relying on the
external system to never retry.

### 8.4 Authentication and secrets

No API key, token, or credential in script source, ever — use NetSuite's credential-storage
mechanisms (OAuth 2.0 / TBA, or a config record whose value is masked) and `N/crypto` where secrets
must be stored at rest. See `netsuite-owasp-secure-coding` (bundled in the `netsuite-suitecloud`
marketplace entry) for the fuller treatment.

## 9. Client scripts

### 9.1 Client vs server

Client-side validation is for user feedback speed, never the only enforcement of a business rule —
restate anything that must always be true in a User Event script too (section 3.1). A client
script that calls back to the server (via a Suitelet or RESTlet) to validate should not block the
UI thread for long; show a loading state.

### 9.2 Validation and messaging

Use `N/ui/message` or the field's own error state for user-facing validation feedback, not a raw
`alert()`. Messages are specific about what's wrong and what to do (`"Quantity must be greater
than zero"`, not `"Invalid input"`).

### 9.3 Suitelet HTML apps

A Suitelet serving a custom HTML/CSS/browser-JS page keeps that front-end code in its own files
under the feature folder, not inlined as a giant string literal inside the `.js` entry point,
except for the minimal bootstrap needed to serve it. Escape any value interpolated into HTML
server-side (see the OWASP output-encoding reference) — a Suitelet rendering unescaped user input
is a stored XSS risk inside the NetSuite UI itself.

## 10. Quality and delivery

### 10.1 Comments

See 0.8. A reviewer should be able to understand *why* a non-obvious piece of logic exists from
its comment, without needing the original ticket.

### 10.2 Testing

Where NetSuite's SuiteCloud unit-testing support covers the module (most record/search logic can
be exercised against a sandbox or with the SuiteCloud Jest harness), write a test for new business
logic. Where it can't be meaningfully tested outside the live runtime (most UI-triggered client
script behavior), say so in the PR instead of skipping silently.

### 10.3 Version control and SDF

Every object this feature touches — the script, its deployment, any new custom field or record —
ships as SDF XML in the same PR as the code, never created by hand directly in a shared account
outside of a sandbox used for throwaway experimentation.

### 10.4 Pre-handoff checklist

Before a script is handed off for deployment, confirm:
- [ ] JSDoc header complete (1.2), every parameter documented
- [ ] No hardcoded account-specific values (7.1)
- [ ] try/catch at every entry point, with useful log detail (6.1)
- [ ] Governance-appropriate script type for the actual volume (3.1, 3.2)
- [ ] No secrets or credentials in source (8.4)
- [ ] SDF object XML for every new or changed object, in the same change (10.3)
- [ ] The common library (0.7) is a documented prerequisite if this script imports it and the
  target account doesn't have it yet

### 10.5 Mistakes worth watching for

These aren't hypothetical — they're the shape of real bugs that show up repeatedly in NetSuite
codebases, independent of any one company's history:

- A saved search or SuiteQL result silently truncated at 1,000 or 4,000 rows because paging wasn't
  implemented, producing correct-looking but incomplete output that isn't caught until volume grows.
- `ignoreMandatoryFields: true` left in from a one-off data-fix script and never removed, quietly
  disabling a required-field check in production.
- A Client Script treated as sufficient validation, bypassed the first time a CSV import or
  integration writes the record directly.
- A shared library function changed in place (same name, new behavior) instead of versioned,
  silently changing behavior for every script that already depends on the old one.
- An account ID or internal ID hardcoded during testing in a sandbox, never parameterized before
  the script reached production in a different account.

## 11. Hard rules

### 11.1 Never

- Never hardcode a credential, API key, or secret in script source.
- Never deploy a script to a shared production account without the review this file's section 0.3
  item 7 requires.
- Never disable TLS/certificate verification on an outbound call to "make it work."
- Never let a Scheduled Script process an unbounded result set (3.1, 3.2).
- Never build SQL or SuiteQL by string-concatenating untrusted input (4.3).

### 11.2 Always

- Always wrap entry points in try/catch with real diagnostic detail (6.1).
- Always document every script parameter (1.2).
- Always ship SDF object XML alongside the code that needs it (10.3).
- Always check governance remaining in a loop that might exhaust it (3.2, 4.4).
- Always escape output rendered into HTML from a Suitelet (9.3).

## Maintaining this file

This is a starting point, not a finished standard. As the team makes its own decisions — a
different branch convention, a stricter governance threshold, a library function renamed — edit
this file (or the workspace's own `coding-standards.md`, which takes precedence per 0.1) so the
decision reaches every future skill run the same way a shared standard should, instead of living
only in one person's memory.
