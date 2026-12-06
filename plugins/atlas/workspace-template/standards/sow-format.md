# SOW and Change Order Format

Four templates live in the plugin's `${CLAUDE_PLUGIN_ROOT}/templates/`: `template-sow-fixed-fee.docx`, `template-sow-time-and-materials.docx`, `template-change-order-fixed-fee.docx`, `template-change-order-time-and-materials.docx`. Current layout: no Document Control table, no address header, no numbered sections. Fill through the plugin's `lib/docx/` tooling (data.json, doc-producer agent). A change order uses the CO template's own language; never a SOW with "SOW" swapped for "CO" in place.

## Sections (template order)
| Section | Contents |
|---|---|
| Header table | Title row ("Meridian Consulting Statement of Work ("SOW")" or "...Change Order ("CO")"), Client Name, Project Name (NetSuite Support - [Project #]), Customization Name (SOW) or Change Order Name (CO), then Total Fee (FF) or Estimated Hours (T&M) |
| Basic Business Overview | Callout table: Problem, Solution, Business Impact (1-2 sentences each), then Assumptions |
| Process Overview | Titled Lucid diagrams only, PNG 6.9in wide. No narrative text |
| Scope and Deliverables | Bullets nested up to 3 levels. The standing bullets stay: Project Management, Documentation, Configuration, Development, Solution Walkthrough, UAT Support, Cutover & Support. Leaf bullets read "Type: description" (e.g., "Suitelet: Order intake form with vendor lookup") |
| Estimated Fees and Billing | FF: the fixed-fee paragraph, the change-order paragraph, half invoiced at signing, the remainder at the start of UAT, invoices due within 15 days. T&M: the estimate paragraph, the template's native Estimated Hours and Fees table (Design, Configuration, Development, UAT, Training, Cutover, Support, Project Oversight (the estimate's %), Hourly Totals, Estimated Fees), then the invoicing paragraph (billed the 15th and last calendar day, in arrears, due within 15 days) |
| Signature block | "AGREED TO AND ACCEPTED" line, acceptance date left blank. Client: signer named in `client.md`. Meridian Consulting LLC: your authorized signatory |

Out of Scope does not appear by default. Add it as a sub-list under Scope and Deliverables only when the user asks for it or supplies items.

## Standard assumptions
On by default for every SOW and CO; editable per document. Add any client-specific assumptions after these, phrased "Client will...":
1. Client will perform the testing needed to confirm the solution works as built.
2. A scope change estimated above 8 hours of effort needs a formal change order and client sign-off.
3. A scope change estimated at 8 hours or less is handled under the existing ad-hoc support agreement.
4. Once the solution goes live, it carries 5 business days of support under this SOW; after that, support moves to the ad-hoc agreement.
5. Meridian sizes the effort in good faith from its initial review.

In a CO, assumption 4 reads "under this CO" rather than "under this SOW".

## Pricing and terms
- Every dollar figure (Total Fee, the signing invoice, the remaining balance, Estimated Fees) stays `PRICING-PROVIDE-BEFORE-SENDING` until a lead or PM fills it in. T&M hour figures come from the project's estimate sheet. Only a pm or lead (per `team/roles.md`) enters pricing; everyone else leaves the placeholder. Never invent or back into a number.
- The T&M template's rate language stays at the standard rate ($225) unless a lead or PM authorizes the discounted rate ($200).
- Cutover support window: five business days (FF), two weeks (T&M), as the templates state.
- Every SOW and CO needs an estimate sheet first (the estimate skill, `templates/estimation-template.xlsx`). Hours by phase come from that sheet, and the SOW's Project Oversight percentage matches the estimate's own figure (15% by default, as of 2026-10-23).

## Rules
- The delivery lead signs off on the level of effort before any SOW goes out. If that sign-off hasn't happened, the handoff note says: "Confirm the delivery lead has signed off on LOE before sending."
- Ask rather than guess when it's unclear whether the engagement is fixed-fee or time-and-materials.
- Template boilerplate is exempt from the voice lint; only the content Claude writes gets linted.
- Name the file `Meridian - [Client] - [Project] SOW.docx` (CO: `Meridian - [Client] - [Project] CO.docx`) per `standards/doc-naming.md`, no date or version suffix, saved with the deliver skill into the client's shared drive project folder. The current template has no Document Control table, so log each revision (version, date, change) in the project's `Artifacts` table instead. Keep drafts in `~/.atlas/work/` with ` Draft` before the extension.
