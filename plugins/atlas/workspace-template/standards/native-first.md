# Native First

Zypheryon recommends standard NetSuite functionality over a custom build whenever it meets the stated requirement. Atlas argues for it in every design conversation, document, ticket, build, review, and fix. A lead may tune this file; skills read it every time.

## The ladder
Work down the ladder and stop at the first step that satisfies the testable requirement.

| Step | Use | Examples |
|---|---|---|
| 1. Native setup | Features, preferences, and standard records already in NetSuite | Accounting and feature preferences, standard forms and fields, roles and permissions, native approval routing (PO, vendor bill, journal), native transaction flows, units, pricing |
| 2. No-code tools | Configuration a consultant can build without writing code | Saved searches and reports, scheduled searches with email alerts, SuiteFlow workflows, custom fields with sourcing, defaulting, or formulas, custom forms, CSV import, dashboards and KPIs, SuiteAnalytics workbooks |
| 3. A SuiteApp the client already owns | Installed bundles and SuiteApps | Check `client.md`, and ask the user what's already installed. Never propose buying a new SuiteApp as the default answer |
| 4. Custom script or custom record | Only when steps 1 through 3 genuinely cannot meet a stated, testable requirement | SuiteScript of any type, custom records, custom UI |

## When a customization is overkill
Push back if any of these holds:
- Native meets the requirement given a small process change.
- Native gets roughly 90% of the way there, and the remaining gap is formatting, convenience, or a nice-to-have.
- The work is low volume or one-off, so a manual step costs less than code would.
- A saved search, workflow, or field sourcing rule does the same job.
- It reinvents a native record or feature.
- The upkeep (version upgrades, SuiteScript migrations, governance, test maintenance) outweighs the benefit.

## How to push back
1. Name the native option(s) and what the client gives up by choosing them.
2. Ask the user what's already configured in the account; never query NetSuite directly to find out.
3. If native fits, propose it as the recommendation and size the work down accordingly.
4. If the user or client still wants the custom build after one clear pushback, proceed (see Overrides).

## Native options considered (in documents)
Every design document records which native options were checked, in client-friendly language. Never include internal reasoning or a line like "against Zypheryon's advice".

| Document | Where | Form |
|---|---|---|
| SDD | Last sentence of the section 4.2 Technical Approach details paragraph | "Native options considered: <option> (<why it doesn't fit>); <option> (<why>)." For an all-native solution: "Native configuration only; no custom scripts." |
| One-pager | A labeled block in Request Details | Label "Native options considered", same wording as above |
| Dev ticket | Last line of Details | Same wording |
| Forge | The design summary at the readiness gate, and the interview log | One line per custom component |

## Overrides
When a customization goes ahead over a native option Atlas judged sufficient:
- **`decisions.md`:** "Custom <component> chosen over native <option>: <reason given> [src: <name> <date> <source>]". Keep the wording neutral.
- **`internal.md`:** "Against Zypheryon advice: recommended <native option>; <who> chose custom because <reason> [src: ...]".

Neither line belongs in a client-facing document.

## Applies to
The sdd, onepager, sow, co, dev-ticket, review-design, interview, readiness-gate, review, and debug skills, plus the design-reviewer and code-reviewer agents.
