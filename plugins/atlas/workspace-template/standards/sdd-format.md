# Solution Design Document (SDD) Format

The primary client-facing design artifact, written to be readable by both technical and non-technical stakeholders. No code or code snippets: function names and plain-language descriptions only. Template: `${CLAUDE_PLUGIN_ROOT}/templates/template-sdd.docx`.

## Structure (template order, don't reorder)
Fill `${CLAUDE_PLUGIN_ROOT}/templates/template-sdd.docx` through the plugin's `lib/docx/` tooling (data.json, doc-producer agent). Heading text and numbering follow the template exactly, quirks included ("1 Business Context", then "2. Scope").

| Section | Contents |
|---|---|
| Header table | Title row "Client Solution Design Document", then Client Name, Project Name (NetSuite Support - [Project #]), Customization Name |
| Basic Business Overview | Callout table: Problem, Solution, Business Impact (1-2 sentences each), then Assumptions rows |
| Table of Contents | Rewritten from the actual headings; the field is flagged to update on open (Word prompts once) |
| 1 Business Context | 1.1 Current State, 1.2 Desired State (bullets, roughly 5 each), 1.3 Open Questions (# / Question / Owner / Status) |
| 2. Scope | 2.1 In Scope, 2.2 Out of Scope (bullets) |
| 3. Functional Requirements | One Heading 2 per group ("FR-01 [Group name]") with its own table. Exactly two columns: ID / Requirement (FR-01.1, FR-01.2). Never add a Notes or Status column. Every row has to be testable |
| 4. Solution Design | 4.1 Process Flow, 4.2 Technical Approach, 4.3 Integrations and Dependencies, 4.4 Script Outlines |
| 5. Data Model | 5.1 New Custom Records, 5.2 Key Custom Fields (one bold record-type label and table per record: Field Label / Field ID / Type / Purpose) |
| 6. Approval and Sign-Off | The template's sign-off sentence, a table of Name / Organization / Role / Date / Decision, then "Conditions:" bullets. Include the Meridian technical lead for the project (confirmed during the SDD interview; never defaulted) |
| 7. Document Control | Date / Author / Version / Change Reference. No Lucid link here; that sits under the 4.1 diagram |

Assumptions live only in the Basic Business Overview box. There's no separate 2.3 for them.

## 4.1 to 4.3
- 4.1 Process Flow: the template's intro sentence, then the Lucid PNG export embedded at content width (required). Remove the template's INCLUDEPICTURE link. The Lucid edit link sits as one line, "Edit in Lucid: <url>", directly under the 4.1 diagram image.
- 4.2 Technical Approach: a title, one short details paragraph that ends with the "Native options considered" sentence (`standards/native-first.md`), a component table (Component / Type / Purpose), then "Key Logic Notes" bullets.
- 4.3 Integrations and Dependencies: a table of System / Relationship / Notes.

## 4.4 Script Outline format (one block per script)
In this order:
1. Heading line: **MRD - [Script Name]** (a dash; the template's "MRD | [Script Name]" pipe gets replaced on fill).
2. **Filename:** mrd_[type]_[feature].js
3. **Folder:** SDF folder path
4. **Script Type:** User Event / Client / Map/Reduce / Scheduled / Suitelet / RESTlet / Workflow Action / Portlet / Mass Update
5. **Script ID:** customscript_mrd_[type]_[feature]
6. **Deployments:** navy-header table, columns Applies To (record type, or "n/a" for Map/Reduce, Scheduled, or Suitelet) / Context and Event (for example "UI create, CSV edit; afterSubmit") / Audience (roles) / Status (Testing or Released) / Log Level. Omit the table if there are none.
7. **Script Parameters:** navy-header table, columns Name / Type / Value (Value may read TBD). Omit if there are none.
8. **Script Outline (function specs):** one block per function, written so a junior or outsourced developer could build it without needing to ask how:
    - **functionName(params)** in bold, then one sentence stating its purpose. Bold function names, never backtick-styled.
    - **Input:** what it receives and where it comes from, only when that isn't already obvious (for example "context.newRecord, the saved Return Authorization").
    - **Steps,** numbered. Plain language mixed with light pseudocode. Branches read "IF [condition]: [action]; ELSE [action]". Loops read "For each [line or result] where [condition]". Name every record created or updated and point to its mapping table ("Create a Task with the field mappings below"). A step that runs a search or query names it (the open PO lines search, or its script parameter) and, if the search is new, states its key filters and the columns read. No separate searches table. State what happens when the step can fail (the MRD_ error code and the message the user sees). No module or method names (never record.load, search.lookupFields); leave the actual calls to the developer.
    - **Output:** what the function returns, the redirect or response, or the resulting state, whenever another function or the user depends on it.
    - **Field mappings (functionName):** only for a function that actually creates, updates, or transforms a record. Navy-header table, columns Action (Create, Update, Transform, Read) / Source / Target / Rule. Source and Target use `record.fieldid` form (for example salesorder.custbody_mrd_xyz_flag), or "constant", "parameter", "computed". Rule states the plain-language transform or default. Add a Read row only when that field actually drives a branch in the steps. A function that writes nothing and has no such read gets no table at all; never add one just to have one.
    - **Payload:** RESTlets, any Suitelet that accepts a POST, and integrations get a short sample request and response in JSON, with realistic field names.
    - A function with fewer than two steps is usually too thin, unless it genuinely does just one thing.
9. **Errors, Volume, and Governance:** navy-header table Item / Detail, always present, rows in this order: Expected volume / Governance estimate / Error handling / Logging / Idempotency key / Turn off (kill switch).

Table typography everywhere: header and label cells (shaded) are Calibri 11pt, every other table cell is 10pt, matching every other Atlas document; the builder applies this. Body text is Calibri 11pt.

TBD is allowed in any 4.4 cell. Every TBD field ID, mapping, role, or value needs a matching open question in 1.3, with an owner. A build-critical TBD (a field ID, mapping rule, a function's steps or branches, an output another function depends on, a payload field, or a deployment's record type or context) says "(build-critical)" in that open question; the Forge won't generate code until those close. The SDD can still go to the client with build-critical TBDs open. Field IDs come from the Oracle records reference (standard fields), the client repo's existing SDF objects (existing custom fields), or the conventions file's naming rules (new fields, also listed in 5.2). Never guessed.

## Writing rules
- The shortest document a client can approve and a developer can actually build from.
- No restating: if it's already in the FR table, don't say it again in Section 4.
- Exception: the 4.4 tables are the developer's actual specification. They list every deployment, search, field mapping, and operating detail even when an FR already names the field. No code or API calls anywhere; the only exceptions are the light pseudocode in function steps and the sample payload JSON.
- Cut "This section describes" and "In order to" openers. One idea per sentence.
- Technical Approach describes what actually gets built. One sentence of justification per script.
- Assumptions are testable statements the client can agree or disagree with.
- An empty section reads "Not applicable to this solution." No padding, and tables are trimmed to their real content row count.
- Banned words per `voice.md`.
- A question resolved during the interview never gets reintroduced as an open item.
- Name the file `Meridian - [Client] - [Feature] SDD.docx` per `standards/doc-naming.md` (no version in the name), saved with the deliver skill into the client's shared drive project folder. Every revision adds a Document Control row (date, author, version, change reference). If the file already exists, deliver shows what would be replaced and the user approves before `--replace`.

The interview and gating process itself lives in the sdd skill.
