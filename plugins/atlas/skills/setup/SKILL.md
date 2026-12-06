---
name: setup
description: "First-run setup for Atlas. Chooses the workspace folder and optional client folders, builds your profile, installs the tools Atlas needs, and runs the health check. Mandatory before any other skill. Use on \"setup\", \"set up Atlas\", \"first time\", \"edit my profile\", or when another skill says to run setup."
---

# Setup

Mandatory first run. Re-running edits the existing profile: read it first, show the current values, and ask only what the user wants to change. Chat is casual and brief. Use AskUserQuestion for every question, batched, several rounds. Never write an absolute `/Users/...` path into any workspace file; paths live only in `~/.atlas/config.json`.

## 0pre. Config bundle (optional fast path)
If the user has an `atlas-config.json` file (exported from Atlas Admin) or a URL to one (e.g. from GitHub Pages), import it first:
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/import_config.py" --file <path> --workspace "<workspace path>"`
or
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/import_config.py" --url <url> --workspace "<workspace path>"`
This pre-fills brand identity, team roster, guardrail settings, and integration config. The rest of setup still runs — the bundle seeds the data, setup verifies and completes it. If the user doesn't have a bundle, skip this step entirely.

## 0. Python first (blocking)
Run `python3 --version`. Atlas's safety rails are Python hooks. If Python is missing they fail open, so nothing stops a send or a delete. If the command fails or opens an install prompt, tell the user to install Xcode Command Line Tools (`xcode-select --install`, which they run themselves), and stop setup until `python3 --version` works.

## 0a. NetSuite SuiteCloud plugin (blocking)
Every Atlas user needs Oracle's NetSuite SuiteCloud plugin. Check: the doctor row "NetSuite SuiteCloud plugin" (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/doctor.py" --json`), or `netsuite-suitecloud:` skills in this session's skill list. Either one counts as installed.
If neither shows it, walk the user through it in plain words: in Claude, open Customize > Plugins > Browse, search "NetSuite SuiteCloud" (by Oracle NetSuite), install it, and turn it on. Then ask them to start a new session and say "set me up with Atlas" again, since a plugin added mid-session only loads in a new one. Stop setup here until the check passes.

## 0b. Before you start (prerequisites)
Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/doctor.py" --json` and check the connectors with `session_connectors_status` (load it through ToolSearch). Then walk the user through anything missing, one item at a time, in plain words. Items they must do themselves are marked (user).

| Prerequisite | Check | If missing |
|---|---|---|
| Claude desktop app or Claude Code, signed in | They're running this | (user) Sign in with your work account |
| NetSuite SuiteCloud plugin (Oracle) | doctor row "NetSuite SuiteCloud plugin" | Step 0a (required; setup waits for it) |
| Connectors (all optional): your mail and calendar (Outlook or another), chat (Teams or another), Smartsheet, a meeting recorder (Read AI or another), Lucid | `session_connectors_status` | (user) Connect each one you want in Claude's Settings > Connectors. Atlas works without any of them: skills that need a missing connector say so and stop. Skills are written for Outlook, Teams, Smartsheet, Read AI and Lucid; other tools need the skill and `standards/tools.md` edited |
| A workspace folder | Step a | Any local folder, including one inside Dropbox, OneDrive, Google Drive or a git repo. Setup creates it |
| Word processor | doctor row "Word processor" | (user) Install Word or LibreOffice to open the documents Atlas builds |
| Smartsheet IDs | `standards/tools.md` sheet registry | (user) Create your trackers and record their IDs, or skip the tracker skills |
| Technical team only: git, GitHub CLI signed in, GitHub access to your org, client repos cloned in the repos folder | doctor rows "git available", "gh available"; `gh auth status` | (user) `brew install git gh`, then `gh auth login` |

Continue setup even if some items are missing; list the open ones again at the end.

## a. Choose the workspace
The workspace is one ordinary folder that holds standards, client files and team profiles. It does not need to be on any particular cloud service.
1. Ask with AskUserQuestion: use an existing workspace folder (the user types its path), or create a new one at the default `~/Atlas Workspace`, or somewhere else (the user types a path).
2. Confirm the folder exists (create it if the user chose a new one) and is writable.
3. Share it with your team by putting the folder in whatever you already sync or version (a shared drive, a git repo). Atlas never needs more than a path.
4. Ask for the company name only if the user wants to rebrand; point them to `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/rebrand.py" --help`.
5. Ask for the company's production NetSuite account ID (optional). Setup stores it as `own_account` so the NetSuite safety rules treat that account as yours.

## a2. Find the client folders (optional)
Finished documents can be filed into a per-client folder tree. Ask with AskUserQuestion for the path of a folder that holds one subfolder per client (any local or synced folder). If the user has none, skip it: documents are saved under the workspace instead, and doctor shows a WARN, not a FAIL.

## b. Seed or refresh the workspace
Always run:
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/init_workspace.py" --workspace "<path>"`
It copies template files that are missing (a new workspace, or files added in a later Atlas release) and never overwrites anything. Show its summary line.

## c. Profile interview (AskUserQuestion, batched)
If M365 `get_me` is available (ToolSearch), call it to prefill name and email; the user confirms or edits. Ask in rounds:
- **Round 1:** name, email, title. Don't ask for role or technical team: leads set those in `team/roles.md`, and Atlas reads them from there.
- **Round 2:** phone, Bookings URL (optional; blank omits the signature line), manager, direct reports (names, or none).
- **Round 3:** clients (multi-select from `clients/roster.md`; if the roster is empty, ask for slugs and say a lead will add the rest; skip this question and write `clients: []` when `atlas_config.py show` reports the effective role as `admin`, and offer no "none" option to anyone else), employee ID (NetSuite internal ID; blank allowed), timezone (default America/Chicago), works with DevPartner (yes/no), client repos folder (default `~/Repos`).

Do not guess a value. Blank optional fields stay blank.

## d. Write the profile and config
1. Slug = `first-last`, lowercase, hyphens. Write `team/<slug>.md` from `team/_template.md`, filling the frontmatter and keeping the notes line. If the file exists, edit only the changed lines.
2. Run:
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/atlas_config.py" init --workspace "<path>" --profile team/<slug>.md --repos-dir "<repos folder>" --clients-root "<Clients folder>" --own-account "<account id>" --allowed-hosts "<comma-separated hosts>"` (leave off `--clients-root` if it isn't synced yet)
   `--allowed-hosts` is the list `guard_network.py` lets data go to from Bash (`curl`/`wget`/`scp`/`rsync`/`ssh`): the hosts behind the connectors and services you actually use (for example `smartsheet.com`, `graph.microsoft.com`, `github.com`). Anything not on it still works for plain downloads; a command that sends data out to an unlisted host asks first, naming the host. Ask the user for this list, or leave it blank and add hosts later as `doctor` or a denied command names them.
3. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/atlas_config.py" show` and confirm `missing` is empty. Report any missing required field (name, email, clients; admins need no clients) and ask for it.
4. Tell the user their role as `show` reports it (role, technical, architect) and where it came from (`role_source`). For an admin, add that client sections in /today, /teams and dev tickets stay off. If it says they aren't in `team/roles.md`, Atlas treats them as a consultant until a lead adds them; tell them to ask a lead. Never edit `team/roles.md`; only leads change it, in SharePoint.

## e. Dependencies
Check with `command -v`: `python3`, `node`, `soffice` (LibreOffice; also check `/Applications/LibreOffice.app/Contents/MacOS/soffice`), `pdftoppm` (poppler). They build and check Word documents; email, Smartsheet, and recaps work without them.
- If a tool is missing and `brew` is missing, give the user the install command from https://brew.sh to run in Terminal themselves. Never download or pipe a remote script yourself. Resume after they confirm.
- With Homebrew present, ask before each install, one question per tool: `brew install node`, `brew install poppler`, `brew install --cask libreoffice`. Run only the ones they approve.
- Never install anything else, except the SuiteCloud tools in step e2.

## e2. SuiteCloud (SDF) CLI (everyone)
Lets `suitecloud` run in the terminal and lets the dev skills report accurate validation status. Check `command -v suitecloud` and `java -version` (on macOS `/usr/bin/java` is a stub that fails with no JDK, so judge by the exit status, not by the file existing). Node comes from step e.
- **Java missing:** ask first, then `brew install openjdk@21`. Homebrew prints a `sudo ln -s` line to link it into the system Java folder. You cannot run sudo, so show the exact line and have the user run it in Terminal. Re-check `java -version` after they confirm.
- **CLI missing:** ask first, then `npm install -g @oracle/suitecloud-cli`. If npm refuses for permissions, do not use sudo; offer a user-level prefix (`npm config set prefix ~/.npm-global`, add `~/.npm-global/bin` to PATH) and ask before applying it.
- **Verify:** `suitecloud --version` prints a version.
- **No account login.** `suitecloud account:setup` needs NetSuite credentials and is per client. Tell the user it is their step, run in their own terminal when they first deploy. Never type credentials.
- If Homebrew is missing, use the brew.sh instruction from step e. Declining either install is fine; doctor shows a WARN and setup continues.

## f. Technical team
If the effective profile (from `show`) is technical or its role is developer, if the standalone zypheryon-dev plugin is installed (look under `~/.claude/plugins/` for an `zypheryon-dev` folder), tell the user to uninstall it, since Atlas now includes it and both would run the same build gate. Then mention the Forge built into Atlas: `/atlas:forge` turns an approved One-Pager or SDD into SuiteScript, an SDF project, and a deployment package.

## f2. NetSuite SuiteCloud plugin (everyone)
Tell the user what Oracle's plugin adds and how to ask it: field IDs, types, and search support for 272 record types ("what's the field ID for X on a sales order"), permission IDs for SDF roles and deployments, and the SAFE Guide for governance, performance, and security. Its SAFE Guide, OWASP, and upgrade skills load a lot of text, so ask them one specific thing at a time instead of open-ended reviews. Where Oracle's guidance differs from the Zypheryon conventions, the Zypheryon conventions win.

## g. Doctor
Run the doctor skill. Fix nothing silently; explain any FAIL in plain words.

## h. How to use Atlas
Close with this note, adjusted to the role:

1. Open the Atlas Workspace folder in the Claude desktop app (Code tab). Everything works from there.
2. Just ask in plain English. No commands to memorize.
3. Consultants: "recap my 2pm meeting with <client>", "draft a one-pager for the invoice field change", "what is due this week".
4. PMs and leads: "triage the dev board", "prep me for the <client> status meeting", "start a SOW for <client>".
5. Developers: "review my branch", "debug this error", "write the SuiteQL for open invoices by customer". Anything goes to a draft; Atlas never sends email or posts to Teams.

Then ask what to do first, offering two specific items for the role.
