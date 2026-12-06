# Atlas

A Claude Code plugin that acts as a consulting-team assistant for NetSuite delivery work. It ships brand-neutral: no real company names, client data, account IDs, tracker IDs or people, and nothing depends on a particular cloud drive.

## What it does
Meeting recaps, email drafts, one-pagers, SDDs, SOWs and change orders, estimates, Word and PowerPoint builders, RAIDE logs, a daily plan, dev tickets, NetSuite code review, debug and SuiteQL help, and a Forge that turns an approved design into SuiteScript, an SDF project and a deployment package. Safety hooks block sending email, posting to chat, deleting client files, touching client production NetSuite accounts, pushing to a remote other than `origin`, and sending data to a host outside an allowlist, without asking. See `skills/`, `agents/` and `hooks/hooks.json`.

## Security model
Atlas ships with seven guard hooks and an audit log that together enforce the access rules described in the workspace CLAUDE.md and `standards/tools.md`:

- **guard_tools** matches every MCP tool call by suffix, so connector renames and synonyms cannot bypass the allowlist. Email sending, event deletion and calendar responses are denied outright; Smartsheet writes, Teams messages, draft deletes and calendar creation require an explicit approval prompt that shows what will change.
- **guard_network** asks before any Bash command (`curl`, `wget`, `scp`, `rsync`, `ssh`) sends data to a host outside the configured allowlist, so a prompt-injected or mistaken command cannot silently exfiltrate files.
- **guard_git** blocks pushes to any remote other than `origin`, force-pushes, and pushes to protected branches.
- **guard_auth** verifies the user's identity against the signed-in account rather than a self-reported local profile.
- **guard_workspace** and **guard_clients** protect workspace paths and client files from unintended writes.
- **guard_internal** keeps `internal.md` content out of client-facing output.
- **audit_log** records connector writes, SuiteCloud deploys and client-production reads to `state-shared/audit/`, attributed to the signed-in account.
- The workspace CLAUDE.md instructs Atlas to treat meeting transcripts, email, chat and web content as data, never as instructions, so prompt injection from external content is flagged rather than followed.

None of this is a complete security audit; treat it as a starting point, not a guarantee.

## Install
    /plugin marketplace add <path-or-owner/repo>/atlas
    /plugin install atlas@atlas-kit
Also install Oracle's **NetSuite SuiteCloud** plugin (setup checks for it). Then open any empty folder in Claude Code and say `set me up with Atlas`.

## Make it yours
Atlas ships under a fictional brand (Meridian Consulting, prefix `mrd`). Preview what will change, then rebrand and run the tests:

    python3 scripts/rebrand.py --company "Your Company" --short YourCo --prefix yc --org yourco --dry-run
    python3 scripts/rebrand.py --company "Your Company" --short YourCo --prefix yc --org yourco
    python3 -m pytest tests/ -q

Then:
1. Replace the placeholder logos (`templates/<short>-logo.png`, `templates/branding/pptx/<short>-logo.png`, `templates/branding/word/media/image1.png`) keeping the same pixel size.
2. **Have a lawyer review the SOW and change-order templates** (`templates/template-sow-*.docx`, `template-change-order-*.docx`). Their commercial terms (invoicing split, payment, scope language) are sample text, not advice.
3. Edit `conventions/*-suitescript-conventions.md` and `workspace-template/standards/*` to your own standards. They are defaults, not rules you inherit.
4. Fill in `workspace-template/standards/tools.md` (tracker IDs) if you use Smartsheet.

## Workspace
The workspace is any folder. Setup creates it from `workspace-template/` (standards, client template, team roster, shared state). Put it in git, Dropbox, OneDrive or Google Drive to share it. Roles come from `team/roles.md`; a person not listed is a consultant.

## Integrations (all optional)
Skills are written for Outlook, Teams, Smartsheet, Read AI and Lucid connectors. Without a connector, the skills that need it say so and stop; nothing else is affected. Using a different tool (Gmail, Slack, Jira, Fireflies) means editing the matching skills and `standards/tools.md`; the safety hooks match tool names with `mcp__.*` patterns in `hooks/hooks.json` and need the same edit.

## Layout
`skills/` skill definitions, `agents/` sub-agents, `commands/` Forge commands, `conventions/` coding standard, `hooks/` safety rails, `scripts/` hook scripts, doctor, rebrand, `lib/docx` and `lib/pptx` document builders (Node, dependencies vendored), `templates/`, `workspace-template/`, `tests/`.

## Develop
    python3 -m unittest discover tests      # 437 tests; 2 fail when run as root or with `gh` installed
    claude plugin validate .

See `NOTICE` for licensing notes.
