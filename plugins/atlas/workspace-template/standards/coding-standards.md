# Zypheryon Coding Standards

The single source of truth is the conventions file shipped with Atlas, `conventions/zypheryon-suitescript-conventions.md` (skills pass its full path when they need it).
Read it for every dev task: review, debug, query, test plan, handoff. Section 0 holds the team's standing decisions; sections 1 through 11 are the standards themselves. Cite the section number in any finding that relies on it.

If the file is missing, stop and say so rather than falling back to memory or an older copy.

## Workspace overrides
| Topic | Conventions file says | This workspace uses | Why |
|---|---|---|---|
| Deploys (section 10.3) | SuiteCloud CLI validate and deploy | Leads deploy to Zypheryon or sandbox accounts; the technical team to sandbox accounts only; every deploy asks first | Client production deploys go through a technical team member or an outside dev partner, never through Atlas. Atlas never deploys to client production; it only reads (object:import, file:import). Hook-enforced |
