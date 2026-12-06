---
name: package
description: "Final step of a Zypheryon Forge session. Re-checks the gate, runs every check, assembles the SDF project and the branded document, and zips them into the user's Downloads folder as Zypheryon - [Client] - [Feature] Package.zip. Use after generate-docs, and again for revisions."
---

# Package

Follow `house-rules` and `session-state`. Never use git here; pushing to a client repo is a separate step in `publish-github`.

## 1. Re-check everything

1. `perl "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-session.pl" gate "<session>"` must print `GATE PASS`.
2. `zypheryon-selfcheck.pl` on `build/sdf-project/src/FileCabinet`: `E=0`.
3. `zypheryon-preflight.pl` on `build/sdf-project`: `E=0`.
4. `zypheryon-textcheck.pl` on `build/package-spec.md`: `E=0`.
5. The `.docx` exists and was built from the current spec (rebuild if the spec changed).
6. The solution README exists at `build/readme/<Feature Name>/README.md` and `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon_readme_scan.py" check "<that file>" --repo "<session>/build/sdf-project"` reports no errors. `find "<session>/build/sdf-project/src" -name "*.md"` prints nothing: a README never goes inside the deployable project.

If anything fails, fix it or send the user back to the right skill. Do not package a failing build.

## 2. Assemble

Create `<session>/package/Zypheryon - <Client> - <Feature> Package/` and copy in:

| Item | From |
|---|---|
| `sdf-project/` | `build/sdf-project/` (everything, including `src/` and `suitecloud.config.js`) |
| `Zypheryon - <Client> - <Feature> Deployment Package.docx` | `build/` |
| `solution-readme/<Feature Name>/README.md` | `build/readme/<Feature Name>/README.md` (beside `sdf-project/`, never inside it, so deploying the project never uploads it to NetSuite) |

Nothing else goes in the zip: no session files, no source documents, no project.json.

## 3. Zip into Downloads

Get the Downloads folder from `zypheryon-env.sh` (`downloads=`). Name: `Zypheryon - <Client> - <Feature> Package.zip` (`standards/doc-naming.md`). If that file already exists in Downloads, show the user its modified date and ask before replacing it; never add `v2` to the name and never overwrite without a yes.

Run `perl "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-zip.pl" create "<package folder>" "<downloads>/<name>.zip" --require "Zypheryon - <Client> - <Feature> Deployment Package.docx" --require sdf-project/src/manifest.xml --require sdf-project/src/deploy.xml --require "solution-readme/<Feature Name>/README.md"`. It rejects non-ASCII names and verifies the archive. Then run `zypheryon-zip.pl list` and show the structure to the user.

## 3b. Copy the document to the client folder

If Atlas is set up (`~/.atlas/config.json` has `clients_root`) and the client is in `clients/roster.md`, save `Zypheryon - <Client> - <Feature> Deployment Package.docx` to the client's shared drive project folder with the deliver skill (type Dev package). The zip stays in Downloads. If the client or project folder can't be resolved, say so and skip this step; never block packaging on it.

## 4. Summary

Set `phase` to `packaged`. Give a short, tight summary:

- The zip path and what is inside (one line per item), plus the shared drive path of the package document if step 3b saved it.
- Counts: scripts, custom objects, test cases. The solution README path, and that it goes to GitHub with the code but never to NetSuite.
- Status lines, stated plainly: all code is untested and has not run in NetSuite; SuiteCloud validation was not run (offline preflight only); documentation-derived XML shapes are unvalidated; self-check items left as not verified.
- Flags the technical team must see first.
- Next steps in two lists: **Functional team does** (hand the zip to the technical team; deliver sections 1 to 5 to the client only after removing sections 6 and 7) and **Technical team does** (code review, GitHub on branch `feature/ZY-####`, validate and deploy to sandbox, run UAT, release).

## Technical users: offer GitHub

If `session.json` role is `technical`, end the summary by offering to push the SDF project to their client repo and open a PR (`publish-github` skill). Do nothing unless they say yes. Functional users are not offered this.

## Revisions

`/atlas:forge-resume` reopens a packaged session. Apply the change through `readiness-gate` (clear approval for the affected items), regenerate only what changed, update Document Control, and package again under the same name after the replace approval above. Record the new version and change in Document Control and the interview log.
