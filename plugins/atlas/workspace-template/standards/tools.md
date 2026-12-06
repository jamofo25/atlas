# Tool Rules

## NetSuite
Leads and the technical team are the ones listed in `team/roles.md`. Anyone else asks a lead or logs a dev ticket instead.

| Rule | Detail |
|---|---|
| Who, where | Leads (marked lead in `team/roles.md`): Zypheryon production (1234567) and sandbox accounts. Technical team (technical: yes): sandbox accounts only, through the connector and the SuiteCloud CLI; Zypheryon production is blocked for them. Client production accounts: SuiteCloud reads only, open to everyone with Atlas whether or not they have a role; everything else on a client production account is blocked for everyone |
| Connector | One NetSuite connector per account. Name it after the account: the account ID, or `zypheryon` for Zypheryon's own account, or `sandbox`/`_SB1` for a sandbox (`1234567_SB1`, `acme-sandbox`). A connector whose account can't be identified from its name is blocked |
| SuiteCloud | Name every authid the same way (`zypheryon`, `acme-sb`). A client production authid must contain `prod`, `production`, or `prd` (`acme-prod`); without that marker the account can't be identified and is blocked. A name containing both `sb` and `prod` is blocked outright. The account itself comes from `--authid`, or from `defaultAuthId` in the project's `project.json` |
| Reads | Run through the normal permission flow |
| Writes and deploys | Always ask first, naming the account. Zypheryon's production account gets an extra warning. An unrecognized tool name is treated as a write |
| Deletes | Blocked entirely. Do them by hand in NetSuite |
| Client production reads | `object:import`, `file:import`, `object:list`, `file:list`, `project:validate` on a `prod` authid run through the normal permission flow and get logged. Every other command on that authid is blocked, `file:upload`, `object:update`, and `project:deploy` included. The connector itself stays blocked there |
| Audit | Connector writes, SuiteCloud deploys, and SuiteCloud reads against client production all get logged in `state-shared/audit/` |
| Never | A write, deploy, or delete against a client's production account, no matter who asks |

## Read AI (primary meeting source)
- Finding meetings: `list_meetings` with a UTC range that covers the full local calendar day (the profile's `timezone`, mindful of daylight-saving offsets), `expand: ["summary"]`.
- Where a client folder exists, `list_folder_items` scoped to it is more reliable. Record that folder's ID in the client's `client.md`.
- A full pull: `get_meeting_by_id` with `expand: ["summary","chapter_summaries","action_items","key_questions","topics"]`. Add `transcript` only when a verbatim quote is needed, or the summary is too thin. Add `metrics` only if asked for.
- It only captures meetings the bot actually joined. No data means ask the user for notes or a transcript; never fabricate anything.
- It mistranscribes proper nouns, especially product and vendor names (a vendor named Celigo can come back as Saligo, for instance). Each client's `client.md` keeps a Glossary for known cases. Cross-check before anything client-facing goes out.
- It misattributes in-room or shared-device participants as "conference room participant" or marks them "not attended". Use the Outlook invite itself for attendance and the recipient list.

## Microsoft 365 (Outlook)
- Read and search mail and calendar; create drafts, including reply and reply-all drafts that keep the thread and CC intact.
- Draft deletes (`outlook_delete_draft`) ask first, showing the subject and recipient before the call runs. Sending is never available: `outlook_send_mail`, `outlook_send_draft`, and `outlook_forward_mail` are all denied by the plugin hook. Attaching files isn't available either.
- Calendar events: only the `invite` skill creates one (`outlook_create_event`). The user approves the title, time, invitees, and body in chat, then again at the plugin hook's permission prompt, which shows the whole event. The hook denies any body missing Purpose, Agenda, and Pre-Work sections. Deleting an event and responding to one (`outlook_delete_event`, `outlook_respond_to_event`) both stay denied.
- Drafts are built in HTML using `<p>` tags.
- Draft fonts: the Outlook connector validates draft HTML against an outbound allowlist and strips `style=`, `class=`, and `id=`. Allowed tags: p, br, a (href, name, target), b/strong, i/em, ul/ol/li, h1-h6, table/thead/tbody/tr/th/td, code, pre, hr, div, strike. Send plain HTML with no wrapper div and no attributes beyond those on `a`. Drafts render in Calibri 12pt as a result, which is fine, since a rejected call just means a second approval click. Don't retry a draft with styling added back in.
- Signature (canonical as of 2026-10-06/2026-10-07): every draft ends with a signature block built from the sender's profile (`team/<slug>.md`). API-created drafts never carry the sender's own Outlook signature, so don't rely on it being there. Never stack a second sign-off or name line above this one.
  - Content: line 1 `{name}`; line 2 `{phone} | {email}` with the email rendered as a `mailto:` link; line 3 the text "Book time with {name}" linked to `{bookings_url}`. Drop line 3 when `bookings_url` is blank; drop the phone and its separator when `phone` is blank.
  - HTML (the body's final `<p>`; one paragraph using `<br>` so the lines sit tight). The whole block is bold, and the email address is a `mailto:` link; never revert that:
    ```
    <p><b>{name}<br>{phone} | <a href="mailto:{email}">{email}</a><br><a href="{bookings_url}">Book time with {name}</a></b></p>
    ```
  - Plain text (chat preview and fallback):
    ```
    {name}
    {phone} | {email}
    Book time with {name}: {bookings_url}
    ```
  - Applies to emails and Outlook drafts only, never to .docx output or a paste-ready recap body, unless the user specifically wants the recap sent as an email.
- Finding an email by description: search by sender, subject keyword, or date. Several matches: list sender / subject / received / a one-line summary and ask which one. No match: say so plainly.
- Batch inbox work: pull the unread set, filter out newsletters and automated/noreply senders, list what's left with a one-line summary of what each needs, and ask which to draft.
- A recipient not found in `team/` or a client's contacts gets flagged.
- Tool capability has shifted over time; confirm a given call still works before building a workflow around it.

## Smartsheet
- Used for RAIDE logs (one per client), the Zypheryon Development Tracker, project plans, and tasks.
- Get row and column IDs with `get_sheet_summary` / `get_columns` before any write.
- Skip columns you're not using rather than passing them blank.
- Every write gets a mapped preview and an explicit confirmation first. Deletes (rows, columns, attachments, folders) ask first and show exactly what will go.

## Teams
- Reading is unrestricted. Posting (`teams_send_chat_message`, `teams_send_channel_message`, `teams_reply_channel_message`) and starting a new chat (`teams_create_chat`) all ask first. Show the target chat or channel and the full message text in chat, get a yes from the user, then call the tool; the hook asks again regardless. Never post text the user hasn't seen. Client-facing chats follow the same voice rules as email, and nothing from `internal.md` goes into them.
- Attachments: the connector only attaches a link (`attach_url`); it never uploads a local file. The user either drags the file onto the message, or hands over a shared-drive link to attach (confirmed working 2026-10-19).
- The Dev Tracker's Project column is a non-strict picklist: adding a new value needs `strict: false` on the cell (confirmed working 2026-10-19, ZY.0557).
- Record each client's key sheet IDs in their `client.md`.

### Sheet registry (fill in your own IDs)
Atlas ships with no tracker IDs of its own. Build the sheets and reports below in your own Smartsheet account, then record their IDs here. A skill that reads or writes a tracker (`dev-ticket`, `devboard`, `tasks`, `raide`, `today`, `pr-review`) reports "not configured" until the matching ID is filled in, and never guesses one.

| Sheet | ID | Notes |
|---|---|---|
| Development Tracker | `<sheet id>` | Your dev ticket sheet. The row ID (e.g. `ZY.####`, from the auto-number column) is the ticket number used in branch names |
| External partner tracker (optional) | `<sheet id>` | Where an outside dev partner's work is tracked. Skip this row if you don't use one |
| Client RAIDEs and project plans | per client | Record the RAIDE sheet in each `client.md`; the project's RAIDE and plan sheet in each `project.md` |

Run `get_columns` once per sheet and cache the column IDs here, with a date, so later calls can skip that step.

**Development Tracker columns Atlas expects** (rename these in the skills if yours differ): Row ID (auto-number, primary or system), Type, Project, Task Name, Client (strict picklist), Status (Submitted, Backlog, Queued, In Development, Internal Review, Client Review, On Hold, Closed), Priority, Assigned To, Due Date, Estimated LOE, Supporting Documentation (link).

**RAIDE feed columns:** Subject (primary), Sheet Name, Type, Status, Priority, Due Date, Assigned To, Done, Details, % Complete.

**Plan sheet columns:** Task Name (primary), Duration, Start, Finish, Predecessors, Assigned To, % Complete, Status, Comments.

### Atlas feeds (used by `/today`)
Build these as Smartsheet reports and record each ID below. Each row comes back at roughly 4 KB of JSON, so never pull a feed straight into the main session; the `scout` agent reads them and returns compact tables instead.

| Source | ID | Group | Use |
|---|---|---|---|
| My RAIDE items | report `<id>` | Me | A current-user filtered report, so Smartsheet returns only the reader's own items. Drop anything Status Complete or Closed |
| Open support cases (all clients) | report `<id>` | Me, Team, Client | Open cases with Due Date, Assigned To, Case Number. Me = Assigned To includes the user; Team = someone in the profile's `reports`; Client = one of the user's own clients |
| Open project items (all clients) | report `<id>` | Me, Team, Client | Open project RAIDE items with a Due Date |
| Atlas - My Open Cases | report `<id>` | Me | A current-user filtered copy of the open cases report |
| Atlas - My Plan Tasks | report `<id>` | Me | Plan tasks finishing anywhere from 30 days back through the next 7 days, excluding Complete |
| Atlas - My Dev Tickets | report `<id>` | Me | Current-user filtered Dev Tracker rows, Status not Closed |

Smartsheet's MCP can't edit a report's filters after it's created (changing a filter means building a new report) and rejects a fixed date inside a filter; use a relative operator instead (LAST_N_DAYS, TODAY, FUTURE, NEXT_N_DAYS).

**Hours flags:** if you track approved hours per case, record your own thresholds here (for instance, "nearing the approved hours" or "over the approved hours: confirm re-approval is documented"). Atlas only applies the flags you actually define.

## Lucid
See `lucid-standards.md`.

## docx
- Build through the plugin's `lib/docx/` tooling (the template-fill engine: `node "${CLAUDE_PLUGIN_ROOT}/lib/docx/cli.js"`, schemas documented in `${CLAUDE_PLUGIN_ROOT}/lib/docx/README.md`), normally run through the doc-producer agent. See `branding.md`.
- Render to PDF and check it visually before handoff.
