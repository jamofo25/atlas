---
name: deliver
description: "Save a finished deliverable (SDD, one-pager, SOW, CO, process flow PNG, dev deployment package document, deck) into the client's shared drive folder under General / Clients. Used by the sdd, onepager, sow, co, estimate, flow, package, and deck skills, or when the user says \"save this to the client folder\" or \"put it in the shared drive\"."
---

# Deliver

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. If the config has no `clients_root`, keep the file in `~/.atlas/work/` and tell the user to rerun setup so Atlas can find the synced Clients folder.

Working files (`data.json`, drafts, renders) stay in `~/.atlas/work/<slug>/<project>/`. Only the finished file goes to shared drive. All paths below are relative to the Clients root unless stated otherwise.

## 1. Client folder
Read the `shared drive folder` row in `clients/<slug>/client.md`. If it's blank, run:
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deliver.py" find --client "<client name from roster>" --json`
Confirm the match with the user through AskUserQuestion (show the folder name). If nothing matches, show the closest names it prints and ask. Record the answer in `client.md` through the client-context rules.

## 2. Project folder
Read the `shared drive folder` row in the project's `project.md`. If it's blank, run `deliver.py find --client "<client folder>" --query "<project number or key words>" --json`.
- **One clear match:** confirm it with the user.
- **Several matches:** AskUserQuestion with the top candidates.
- **None:** ask the user for the path. Most projects sit under a Phase One or Managed Services folder, sometimes inside `Projects` (for example `Projects/02 - Phase One` or `Projects/Managed Services/0012 - <project>`), then the project folder. Search with one or two distinctive words (a project number or name), not a long phrase.

Record the answer in `project.md`.

## 3. Document subfolder
Read the `Document folders` table in `project.md` for this document type (SDD, One-pager, SOW, CO, Estimate, Flow, Dev package, Deck). If it's blank, list the project folder's existing subfolders and propose the best fit:

| Type | Best-fit subfolder |
|---|---|
| SDD and flow | a Design subfolder |
| One-pager | Design or Requirements |
| SOW and CO | a Contracts subfolder inside the project |
| Estimate | a Contracts or SOW subfolder (for example `01 - Contracts`) |
| Dev package | Build or Development |
| Deck | a Presentations or Meetings subfolder |

Use the project folder itself when nothing fits. Confirm with the user and record it.

## 4. New folders
Never create a folder without the user's yes. If the target folder doesn't exist, ask through AskUserQuestion: "Create `<path>` in <client>'s shared drive folder?" Only on a yes, add `--create-dir` to the place command. The Atlas hook asks once more as a backstop.

## 5. Save
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deliver.py" place --src "<file>" --dest-dir "<folder>" --name "<standard file name>" --slug <slug>`
- The file name comes from `standards/doc-naming.md` (`Zypheryon - <Client> - <Project> <Type>.<ext>`). Never add a date or `v2`. `WARN name` lines mean the name breaks the standard; fix it and save again.
- It never overwrites silently. Standard output is the path actually saved; warnings go to standard error.
- **Exit 2:** a secret was found, or the file couldn't be read to scan for one. Fix it and rebuild; never retry as is.
- **Exit 3:** the folder is missing; go back to step 4.
- **Exit 6:** a file with that name is already in the folder and nothing was written. The comparison on standard output shows the current shared drive file's modified date and size and the lines that differ. People edit these files by hand, so treat the existing file as the latest version. Show the user what the new file would remove, and ask through AskUserQuestion whether to replace it. If they want the other person's edits kept, read the current file, carry them into the new one, rebuild, and run place again. Only after a yes rerun the same command with `--replace`. Then record the revision (step 6).
- **Exit 1:** the source file is missing; rebuild it. **Exit 4:** the folder is outside the Clients root, or `--name` contains a path; fix the arguments. **Exit 5:** no Clients root is configured; rerun setup.
- **WARN lines on standard error** (voice or internal overlap): fix them and save again, or show them to the user.
- Never move, rename, or delete anything in a client folder.

## 6. Record
Add the saved path (relative to the Clients root) to the project's `Artifacts` table in `project.md`, with the version, date and a one-line change note, and tell the user where the file is in one line. For an SDD or a Deployment Package document the version also goes in its Document Control table (date, author, version, change reference) before saving; on a replace, the change reference names what changed, including any edits by others that were carried over or dropped.
