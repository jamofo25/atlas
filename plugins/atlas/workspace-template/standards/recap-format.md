# Meeting Recap Format

Recaps are paste-ready text plus an auto-created Outlook draft; there's no recap .docx or template. These standing rules override anything older.

## Subject line
`[Client Name] - Meeting Recap | [Topic] | [MM.DD.YYYY]`

## Client-facing body
```
Hello [Client Name] Team,

Thanks for your time in today's [status meeting / working session / meeting]. Below is a recap of key updates and action items[, and budgets for open projects and ad-hoc support (status meetings only)].

[Status meeting recaps only; omit for all other recaps]
**Budget Metrics** (As of EOD [MM.DD.YYYY], last business date):
| Project | Budgeted Hours | Actual Hours | Hours Remaining |

**Decisions Made**
- ...

**Action Items**
*Meridian:*
- ...
*[Client Name]:*
- ...

**Risks**
- [Risk]: [context and impact]
```

## Rules
- Every date uses MM.DD.YYYY, in the subject line and in the Budget Metrics "As of EOD" line.
- The section right after the budget is always **Decisions Made**: every decision reached, including a soft or informal one (an agreed plan, process, priority, or timeline the group accepted), so every topic the meeting covered shows up somewhere. Never list an open policy question here. Past tense, complete thoughts, client-ready. Only firm decisions get written into `decisions.md`.
- When a meeting spans several workstreams (say, Ad-Hoc Support plus two named projects), group Decisions and Action Items by workstream rather than listing them in chronological order.
- Client-facing action items carry the action text only; no owner name or due date inside the bullet itself. Owner comes from the party heading. When it's ambiguous: "Owner TBD".
- Budget Metrics appears only in the external status-meeting recap (the client's recurring status meeting). It never appears in working sessions, design sessions, internal meetings, or any other recap, not even as an empty table or a "no figures" note.
- The Budget table carries only rows backed by real numbers from the source. If a named project had no figures that week, say so in one line under the table rather than inventing anything.
- Fixed-fee rows read Budgeted Hours as "N/A (fixed fee)", with Actual Hours and Hours Remaining left blank. Hourly rows (e.g., Ad-Hoc Support) show real numbers, like 75 / 9 / 66.
- Outlook HTML styling: the connector has rejected style attributes since 2026-11-30, so only the table structure carries over; borders, fills, fonts, and widths can't be set directly. For the structure that was last matched to the 10.06.2026 client recap: a bold "Budget Metrics" label with the as-of text, then a 4-column table with 1px solid #ABABAB borders, collapsed, a header row filled #CCE4F6 with bold black text, plain body cells, Aptos 11pt font, and column widths around 210 / 124 / 113 / 159 px.
- Every recap, internal or client-facing, uses the same three sections in the same order: **Decisions Made**, **Action Items**, **Risks**. Never substitute a different header (no "Other", no per-topic top-level headers).
- **Decisions Made is always one flat bullet list.** No sub-labels, no nesting, no workstream headings inside it. When several workstreams were covered, open each bullet with the workstream's name only where that helps clarity. Sub-labels belong only under Action Items (Meridian / client party headings) and never appear in Decisions Made or Risks.
- Action items never carry a due date of any kind, relative phrasing ("within a month") included.
- **Outlook table styling, enforced:** the `outlook_create_draft` call on the Outlook connector rejects every style, border, bgcolor, or class attribute, so the Budget Metrics table ships as plain `table/tr/th/td` markup. Don't retry with styling added. After the draft is created, tell the user the #ABABAB borders and #CCE4F6 header fill still need to be applied by hand in Outlook, and include that in the verification checklist rather than presenting the table as already styled.
- Decisions Made: if nothing was decided, keep the section and write "No decisions were made in this meeting."
- Risks: real risks only, meaning something that could actually hurt scope, schedule, budget, quality, or adoption. An open question, a pending check, or an unresolved item is not a risk; put those under Action Items with an owner or "Owner TBD" instead. Drop the section entirely if there are none.
- No "Next Steps" section. The recap ends after Risks (or after Action Items, if Risks is empty).
- No internal Meridian commentary: nothing about budget internals, staffing, resourcing, office politics, or escalations.

## Internal variant (all attendees @meridian-consulting.example)
- Opens with "Team,". Same three sections as every recap (Decisions Made, Action Items, Risks), but never a budget table.
- Action items name the actual individual owner in the bullet.
- Drafts are addressed the same way as any recap: Required calendar attendees on To, Optional attendees on Cc, the user (the sender) excluded (as of 2026-10-13; never addressed to the sender alone).

## Output
- Default output is paste-ready subject and body in chat.
- An Outlook draft is created automatically with every recap (draft only, never sent), addressed to the calendar invite's attendee list, not Read AI's participant list: Required on To, Optional on Cc, always excluding the user. Drafts end with the signature block from `standards/tools.md`. The chat copy carries no signature, but does carry the verification checklist.
