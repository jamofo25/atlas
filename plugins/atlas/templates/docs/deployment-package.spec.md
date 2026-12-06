---
title: Deployment Package
client: [Client legal name, "Client"]
project: NetSuite Support - [MRD ticket]
customization: [Feature name]
problem: [One or two sentences]
solution: [One or two sentences]
impact: [One or two sentences]
assumptions: [Assumption 1] ;; [Assumption 2]
author: [Author]
date: [YYYY-MM-DD]
version: 1.0
---
# 1 Overview and Scope
## 1.1 Request and Solution
[Two short paragraphs: what was requested, what the design delivers.]
## 1.2 What Is Built
| Component | Type | Purpose |
|---|---|---|
| [Name] | [Script type, record, field, list, saved search] | [One sentence] |
## 1.3 Scope
**In scope**
- [Item]

**Out of scope**
- [Item]
## 1.4 Open Questions
| # | Question | Owner | Status |
|---|---|---|---|
| OQ-01 | [Question, or "None; all questions were resolved in the interview"] | [Owner] | [Open or Closed] |
# 2 Functional Requirements
| ID | Requirement | Realized by | Test case |
|---|---|---|---|
| FR-01.1 | The system shall [observable, testable behavior]. | [Script or object] | UAT-01 |
# 3 Deployment Plan
## 3.1 Prerequisites
| Prerequisite | Why it matters | Who confirms |
|---|---|---|
| Common library `mrd_common_functions` is the current 198-line version at SuiteScripts/Meridian/CommonFunctions | Generated scripts call functions that older copies lack | Technical team |
| For any UI deliverable, `mrd_ui.css` (with section 7b, the Meridian loader) and `mrd_loader.js` are the current versions at SuiteScripts/Meridian/CommonFunctions | Pages built from the sample show the loader; an older `mrd_ui.css` renders it unstyled | Technical team |
## 3.2 Objects to Create, in Order
| Order | Type | Script ID | Label | Key settings |
|---|---|---|---|---|
| 1 | [Custom list, record, field, script, deployment] | [id] | [label] | [settings] |
## 3.3 Dependencies
[Which object needs which other object to exist first, and why the order above is the safe one.]
## 3.4 Script Parameters and Values
| Script | Parameter ID | Label | Type | Value to set | Purpose |
|---|---|---|---|---|---|
| [script] | [custscript_mrd_...] | [label] | [type] | [value or "set in account"] | [purpose] |
## 3.5 Deployment Settings
| Deployment | Status | Roles and audience | Execute as | Log level | Schedule or trigger |
|---|---|---|---|---|---|
| [customdeploy_...] | [status] | [roles] | [role] | AUDIT | [trigger] |
## 3.6 Saved Searches to Build
[One table per search. The searches are not generated as XML; the technical team builds them in the UI before the script parameters are set.]
| Search ID | Record type | Criteria | Result columns (label must match exactly) |
|---|---|---|---|
| [customsearch_mrd_...] | [type] | [each filter] | [label: field, summary type] |
## 3.7 Manual Configuration After Deployment
- [Step]
## 3.8 Deploy Steps
1. Run SuiteCloud validation on the SDF project and fix every error.
2. Deploy to the sandbox account.
3. Run the UAT test cases in section 4.
4. Merge by pull request, then deploy to production.
## 3.9 Verification After Deployment
- [Check, for example: deployment status, parameter values, first run log]
# 4 UAT Test Cases
> These test cases have not been run. Nothing in this package has been executed in NetSuite.
| ID | Requirement | Steps | Expected result | Pass/Fail |
|---|---|---|---|---|
| UAT-01 | FR-01.1 | [Numbered steps in one cell, separated by <br>] | [Observable result] |  |
## 4.1 Verification Checklist
| Item | Why it needs checking | Done |
|---|---|---|
| [Uncertain name, attribution gap, recipient list, or unresolved assumption] | [Reason] | [ ] |
# 5 Rollback and Kill Switch
## 5.1 Turn It Off
| Script or deployment | How to disable | Effect | Check that it worked |
|---|---|---|---|
| [customdeploy_...] | [Set the deployment status to Testing or Not Scheduled] | [What stops] | [What to look at] |
## 5.2 Reverse the Data
[What data the automation changed, how to find those records, how to undo it. Say "No data reversal is needed" if true.]
## 5.3 Manual Fallback
[What the business does while the automation is off, who does it, and for how long.]
## 5.4 Who to Notify
| Person or group | When | Why |
|---|---|---|
| [name or role] | [trigger] | [reason] |
:::pagebreak
# 6 Technical Handoff (Internal)
> Internal section. Remove sections 6 and 7 before sending this document to the client.
## 6.1 Requested and Built
| Requested | Built |
|---|---|
| [Short] | [Short] |
## 6.2 Files Created or Changed
| File | Status | Notes |
|---|---|---|
| [path] | [Created or Changed] | [One line] |
## 6.3 Design Decisions and Rejected Alternatives
| Decision | Rejected alternatives and why they lost | Confirmed by |
|---|---|---|
| [Script type for X] | [Alternative 1: reason; Alternative 2: reason] | [Name and role, or "accepted on recommendation"] |
## 6.4 Assumptions to Confirm
- [Assumption]
## 6.5 Flags
| Flag | Detail |
|---|---|
| [Scope larger than a one-pager, undeterminable item, convention gap, documentation-derived XML shape, volume above 25,000 rows] | [Detail] |
## 6.6 Not Verified
- Nothing in this package has been run in NetSuite. The code is untested.
- SuiteCloud validation was [not run | run with result: ...]. The offline preflight is not SuiteCloud validation.
- Self-check items that need a live account stay unchecked: [list]
## 6.7 Suggested Code Review Focus
- [Area]
## 6.8 Next Steps
**Functional team does**
- Hand this package (the zip) to the technical team.
- [Item]

**Technical team does**
- Code review, GitHub (branch feature/MRD-####), sandbox deployment, testing, release.
- [Item]
## 6.9 Verification Checklist
| Item | Why it needs checking | Done |
|---|---|---|
| [Item] | [Reason] | [ ] |
# 7 Interview Log (Internal)
| # | Topic | Decision | Alternatives rejected | Confirmed by |
|---|---|---|---|---|
| 1 | [Topic] | [Decision] | [Alternatives] | [Who] |
# 8 Document Control
| Date | Author | Version | Change Reference |
|---|---|---|---|
| [YYYY-MM-DD] | [Author] | 1.0 | Initial draft |
