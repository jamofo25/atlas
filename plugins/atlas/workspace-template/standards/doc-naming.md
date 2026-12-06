# Document naming and versions

One naming pattern for every deliverable Atlas saves. Skills and format files point here; `deliver.py place` checks a name against it and prints WARN lines when it doesn't conform.

## Pattern

`Zypheryon - <Client> - <Project> <Type>.<ext>`

- Client and Project are the real names in Title Case with spaces: never a slug, never hyphenated, never a client code.
- The only dashes in the name are the two separators, after "Zypheryon" and after the client name.
- No dates and no version suffix (`v2`, `v3`) in the name. One name for the life of the document.
- Internal decks use "Internal" in the client position.

| Type | Name example |
|---|---|
| SDD | `Zypheryon - Acme Industries - Order Sync SDD.docx` |
| SOW | `Zypheryon - Acme Industries - Order Sync SOW.docx` |
| CO | `Zypheryon - Acme Industries - Order Sync CO.docx` |
| One Pager | `Zypheryon - Acme Industries - Order Sync One Pager.docx` |
| Estimate | `Zypheryon - Acme Industries - Order Sync Estimate.xlsx` |
| Deployment Package (document) | `Zypheryon - Acme Industries - Order Sync Deployment Package.docx` |
| Package (zip in Downloads) | `Zypheryon - Acme Industries - Order Sync Package.zip` |
| Deck | `Zypheryon - Acme Industries - Quarterly Review Deck.pptx` |
| Flow (PNG) | `Zypheryon - Acme Industries - Order Sync Flow.png` |
| Draft | the final name with ` Draft` before the extension, kept in `~/.atlas/work/`, never saved to the shared drive |

## Versions live in the document, not the name

| Document | Where the version and change are recorded |
|---|---|
| SDD | Document Control table (section 7): date, author, version, change reference. Add a row on every revision |
| Deployment Package document | Document Control table (section 8). Same rule |
| SOW, CO, One Pager, Estimate, Deck, Flow | The project's `project.md` `Artifacts` table: path, version, date, one-line change |

Version numbers climb by one for each saved revision (1.0, 1.1, or 2.0 for a major change; the author's call).

## Saving over an existing file

People edit these files by hand in the shared drive, so whatever is already in the folder counts as the latest version, and possibly someone else's unmerged work.

1. `deliver.py place` never overwrites a taken name. It exits with code 6 and prints the current file's modified date, size, and the differing lines (text files) or just date and size (xlsx, png, pptx).
2. Show that comparison to the user, calling out which lines the new file would remove. Get explicit approval through AskUserQuestion before going further.
3. If the user wants the other person's edits preserved, read the current file, carry those edits into the new one, rebuild it, and compare again.
4. Only after a clear yes, rerun with `--replace`.
5. Add the Document Control row (SDD, Deployment Package) or the `Artifacts` row (everything else), naming what changed.
6. If the text is identical to what's already there, write nothing.

Never rename, move, or delete anything inside a client folder.
