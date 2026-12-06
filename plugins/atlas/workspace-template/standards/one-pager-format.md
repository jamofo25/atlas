# Development Request One-Pager Format

The formal intake document for the Smartsheet dev-ticketing pipeline. Not the same as an internal task brief. Template: `${CLAUDE_PLUGIN_ROOT}/templates/template-dev-request-one-pager.docx`, filled through the plugin's `lib/docx/` tooling (data.json, doc-producer agent). Does not apply to Lucid diagram requests.

## Sections (template order)
| Section | Contents |
|---|---|
| Title banner | "MERIDIAN CONSULTING", "Development Request One-Pager", and the template's subtitle line |
| REQUEST OVERVIEW | Table: Client / Project, Requested By (full name), Request Type |
| BUSINESS CONTEXT | Why the work is needed; the cost of leaving it undone |
| CURRENT STATE VS. DESIRED STATE | Two-column table: Current State / Desired State |
| REQUEST DETAILS | The specific change: scripts, records, fields, saved searches, workflows affected. For a bug, the steps to reproduce it. Always closes with a labeled "Native options considered" line (`standards/native-first.md`) |
| SCOPE & CLIENT GUARDRAILS | Two-column table: In Scope / Out of Scope / Constraints |
| OPEN QUESTIONS | Table: # / Question / Owner / Status |
| Footer text line | "Meridian Consulting  |  Development Request One-Pager  |  Attach to Smartsheet Intake Form" (keep as shipped) |

## Rules
- The grey italic helper text under each heading is instructional only and is stripped from the final output. The footer line stays.
- Request Type is exactly one of: Bug Fix, Config Change, Reporting/Data, Minor Enhancement. Never make up a new type.
- Open Questions are numbered OQ-01, OQ-02, and so on; every row needs an owner; Status opens as "Open". No open questions: a single "N/A" row.
- Never paper over a gap with an assumption. A partially answered question goes back to the user as a focused follow-up.
- Use real Word bullets or numbered lists, not hyphens typed into plain text.
- Name the file `Meridian - [Client] - [Topic] One Pager.docx` per `standards/doc-naming.md` (no date, no version suffix); log each revision in the project's `Artifacts` table instead. Save it with the deliver skill into the client's shared drive project folder (an ad-hoc request goes into that client's ad-hoc support folder, usually under Managed Services).
