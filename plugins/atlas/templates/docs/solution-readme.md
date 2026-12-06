# [Solution name]

**Client:** [client]
**Status:** [Confirmed by NAME on YYYY-MM-DD | Inferred from code, unverified]
**Owner:** [primary owner]
**Backup:** [backup owner]
**Last updated:** [YYYY-MM-DD by NAME]
**Tickets:** [ZY-#### list, or None found]

## What it does and why

[Two to five sentences. The business problem, what the solution changes, and why it was built this way instead of a native option. Facts only.]

## How it works

[One short paragraph or a numbered list per script: trigger, what it reads, what it writes, what happens on failure. Keep to what the code and the developer confirm.]

## Scripts and deployments

| Script | Type | File | Deployment | Record or trigger | Status |
|---|---|---|---|---|---|
| [name] | [type] | [file] | [deployment id] | [record or schedule] | [Released or Testing] |

Script parameters: [list each parameter id and purpose, or None.]

## Data objects

| Object | Type | Purpose |
|---|---|---|
| [id] | [custom record, field, list, saved search] | [purpose] |

## Dependencies

[Shared libraries (for example CommonFunctions), other Zypheryon solutions it calls, SuiteApps, integrations, account features. Or None.]

## Client quirks and preferences

[What the client asked for that the code does not explain: naming, timing, who must approve, things they do by hand. Or None known.]

## Known limits and history

[Volume limits, edge cases not handled, past incidents, and the tickets that changed this solution and why. Or None known.]

## Deploy objects

Used by the scratch SDF project script. Paths are relative to src/FileCabinet. Object ids are script ids from src/Objects. Keep this block in sync with the solution.

```deploy-objects
files:
  - SuiteScripts/Zypheryon/[Solution folder]/[file].js
objects:
  - [customscript_zy_example]
```
