---
name: estimate
description: "Build the Zypheryon estimate sheet (hours by phase across the Functional, Technical NetSuite, and Integration tabs) from an SDD, one-pager, or scope description, and save it to the client's shared drive project folder. Required before any SOW or change order, and produced with every SDD. Hours for everyone; rates only from leads. Use for \"/estimate\", \"estimate this\", \"how many hours is this\", or before a SOW or CO."
argument-hint: "[client] [scope text, one-pager, or SDD]"
---

# Estimate

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. Get the effective role with `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/atlas_config.py" show`.

The output is the Zypheryon estimation workbook (`${CLAUDE_PLUGIN_ROOT}/templates/estimation-template.xlsx`) filled with rows, plus a phase summary in chat.

## 1. Scope
Read the SDD or one-pager (from the project's `Artifacts` table or the path the user gives), or the pasted scope. Resolve the client. Read `client.md`, the relevant `project.md` (budgeted hours of similar past work), and `knowledge/`. If the design isn't final, say so, and list the open questions that would move the number.

## 2. Native first
Apply `standards/native-first.md` to every item. Estimate only what truly needs configuration or build. Items native setup covers go on the Functional tab as configuration, not on the Technical tab as code.

## 3. Rows
Break the scope into rows on the template's three tabs:

| Tab | Row fields |
|---|---|
| Functional | Task / Design / Configuration / UAT / Training / Cutover / Support |
| Technical NetSuite | Task / Type (Map/Reduce, Mass Update, Workflow Action, RESTlet, Scheduled, Suitelet, User Event, Client) / Design / Development / UAT / Training / Cutover / Support |
| Integration | Flow / Method / Frequency / Source system and record / Target system and record / Design / Development / UAT / Training / Cutover / Support |

- **SDD source:** one Technical row per script in 4.4 Script Outlines, sized by its field mapping rows, the searches its steps run, and its deployment contexts (more mappings, searches, or contexts means more development and UAT hours; TBD rows widen the range), and Functional rows for the saved searches, custom fields, forms, and workflows in 4.2 and section 5. Integrations come from 4.3.
- **Hours:** anchor to the template's placeholder shapes (for example Map/Reduce 4 design, 12 development, 4 UAT, 2 cutover, 4 support; Client script 2 / 6 / 4 / 2 / 1), then adjust with similar past work from `project.md` and the user's input. Every figure carries its basis (template shape, past project, or the user). Never invent a basis.
- Show the rows in chat as tables and confirm or adjust them with the user through AskUserQuestion before building.

## 4. Pricing cells
- **Project Oversight:** 15% unless the user says otherwise for this estimate.
- **Rate and discount:** filled only when the effective role is lead or pm AND the user gives the numbers. Never default them, and never copy them from another estimate. Otherwise leave them blank; the fee cells show $0 and the sheet carries a note for a lead.

## 5. Build and save
1. Write the rows to `~/.atlas/work/<slug>/<project>/estimate.json` in the format in `${CLAUDE_PLUGIN_ROOT}/docs/estimate-format.md`.
2. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/build_estimate.py" build --data <json> --out <work folder>/<file name>`. The file name is `Zypheryon - <Client> - <Project or feature> Estimate.xlsx` (`standards/doc-naming.md`). Exit 2 means invalid data: fix and rerun.
3. Save it with the deliver skill (type Estimate). It goes in the project's Contracts or SOW subfolder.
4. Record the saved path and the hourly total in the project's `project.md` (`Artifacts` table, plus a line `Estimate: <total> hours, <date>`).

## 6. Hand off
Show the phase summary from the script's output: Design, Configuration, Development, UAT, Training, Cutover, Support, Project Oversight, and Hourly Totals. Then list the assumptions and the open questions with owners. Always add: "Confirm the delivery lead has signed off on the LOE before the SOW goes out." Offer to start the SOW or CO.
