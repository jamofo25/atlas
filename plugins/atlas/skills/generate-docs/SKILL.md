---
name: generate-docs
description: "Writes the single consolidated, Zypheryon-branded deployment package document (deployment plan, UAT test cases, rollback and kill switch, technical handoff, interview log) from an approved design and builds it as a Word file that matches the Zypheryon SDD template. Use after generate-readme."
---

# Generate the consolidated document

Follow `house-rules` and `session-state`. Confirm `zypheryon-session.pl gate` prints `GATE PASS` first.

The user wants one document with everything. Client-facing parts come first (sections 1 to 5); the internal technical handoff and the interview log follow (sections 6 and 7) and are marked for removal before sending to a client. Document control is last.

## 1. Write the spec

Copy `${CLAUDE_PLUGIN_ROOT}/templates/docs/deployment-package.spec.md` to `<session>/build/package-spec.md` and fill every placeholder from `session.json`. Delete rows and sections that truly do not apply and say why in one line; never leave bracketed placeholders.

| Section | Content source |
|---|---|
| Cover fields | Client, project (`NetSuite Support - ZY-####`), feature name, problem, solution, impact, assumptions |
| 1 Overview and Scope | Confirmed restatement, components, scope, open questions (`OQ-NN`) |
| 2 Functional Requirements | The `FR-NN.M` "shall" statements and what realizes them |
| 3 Deployment Plan | Prerequisites (common library version, features), objects in creation order (type, script ID, label, key settings), dependencies, parameters and values, deployment settings (status, roles, audience, execute-as, log level, schedule or trigger), written saved search specs, manual configuration, deploy steps (validate, sandbox, UAT, pull request, production), verification steps |
| 4 UAT Test Cases | One or more case per requirement; always add a re-run (idempotency) case and a bad-data case. Pass/Fail column stays blank. Ends with a Verification Checklist |
| 5 Rollback and Kill Switch | Disable steps per deployment (deployment status is the only switch), data reversal, manual fallback, who to notify |
| 6 Technical Handoff (internal) | Requested vs built, files table, decisions and rejected alternatives, assumptions to confirm, flags, not verified, code review focus, next steps in two lists, Verification Checklist |
| 7 Interview Log (internal) | From `interview-log.md` |
| 8 Document Control | Date, author, version, change reference |

Rules:

- Tables by default; bullets only for simple lists and steps. Headers and bold for scanning. Write numbers into headings yourself.
- No code snippets anywhere in this document. Name script files, IDs and settings in table cells instead.
- State plainly that the work is untested and has not run in NetSuite. Never claim it works.
- Include in flags: scope beyond a one-pager, high risk for size, volume above 25,000 rows, decisions accepted on recommendation by a functional user, documentation-derived XML shapes, anything undeterminable, convention gaps, any self-check `W` kept, and the validation status (offline preflight only).
- The Verification Checklist lists uncertain names, attribution gaps, the recipient list, and unresolved assumptions. Treat UAT as client-facing.
- Direct but fair tone. Cover fields use plain ASCII.

## 2. Check the writing standards

Run `perl "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-textcheck.pl" "<session>/build/package-spec.md"`. Fix every `E` (emoji, em dash, banned phrase, code fence, claim that code works) and review every `W`. Re-run until `E=0`.

## 3. Build the Word file

Run `perl "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-docx-build.pl" "<session>/build/package-spec.md" "<session>/build/Zypheryon - <Client> - <Feature> Deployment Package.docx"` (name per `standards/doc-naming.md`; every revision adds a section 8 Document Control row).

Then read it back with `zypheryon-docx2txt.pl` and confirm every section, table and the cover appear. The branding (logo, navy table headers, Calibri, heading colors, page numbers) comes from the bundled template parts and must not be changed.

The table of contents lists headings without page numbers; in Word, right-click it and choose Update Field to add them. Say this once in your summary.

Continue with `package`.
