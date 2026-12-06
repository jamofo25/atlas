---
name: publish-github
description: "Technical users only. After a Zypheryon Forge package is built, puts the SDF project and scripts on a feature branch in the user's local client repo clone, commits, pushes, and opens a pull request with reviewers they name. Use when a technical user asks to push to GitHub, or accepts the offer at the end of package."
---

# Publish to GitHub (technical role only)

Follow `house-rules` and `session-state`. This is the one place a session may use git, and only because the user is technical and asks for it. Nothing leaves the machine without the single explicit confirmation in step 5.

## Preconditions

- `session.json` role is `technical`, and `atlas_config.py show` confirms technical yes from `team/roles.md`. If either says otherwise, decline in one sentence and point to the handoff note.
- Phase is `generated` or `packaged`, the gate passed, and `zypheryon-selfcheck.pl` and `zypheryon-preflight.pl` are at `E=0`. If not, go back and finish the build first.
- Only the SDF project goes to the repo, plus the solution README from `solution-readme/` in the package (the one extra file; it is committed with the code and never deployed). The Word document and session files never go.
- The pre-PR gate (`pre-pr` skill) must pass on exactly what is being committed. It runs after the files are staged (step 5) and before the commit. If it cannot pass, there is no PR; say what is left.

## 1. Find the repo

Ask for the path to the local clone of the client repo (the repo holds one SDF project per client, per the conventions). Verify it exists. Run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-repo.sh" inspect "<repo>"` and read:

| Output | Action |
|---|---|
| `tree=dirty` | Stop. Ask the user to commit or stash first; never touch their uncommitted work |
| `gh=missing` or `gh=not-authenticated` | Tell them how to fix it (install the GitHub CLI and run its sign-in). You can still branch and commit; the PR step needs `gh` |
| Several `sdf_projects` | Ask which one is this client's |
| None | Stop and ask; do not create a project structure in their repo |

## 2. Names

- Branch: `feature/ZY-####` from the ticket in `session.json`. If there is no ticket, ask for it; do not invent a number. Bug fixes use `bugfix/<short-desc>`, urgent production fixes `hotfix/ZY-####`.
- Commit message: `ZY-####: short imperative summary` (this file's standards reference, section 0.3 item 3).
- PR title: the same line, which must start with the ZY number. The dev board sync finds the Dev Tracker row from the title or branch, and a PR with no ticket fails its check. Branch off `main` (the repo's default branch), never off another feature branch.

## 3. Show what would change

Unzip or locate the package folder (`<session>/package/<name>/`). Run `zypheryon-repo.sh plan "<repo>" "<sdf dir>" "<package folder>"`. Show NEW and CHANGED files in a table. For CHANGED files, show the diff; this is an enhancement and the reviewer will care. Explain any NOTE lines about manifest or deploy files (not overwritten; features and paths must be merged by hand). A README line marked NEW is copied; an existing README is never overwritten, so the developer must refresh it with the `readme` skill before the gate (the gate fails a changed solution whose README did not change).

## 4. Reviewers and PR text

Ask who to tag: GitHub handles for reviewers (and team reviewers if they use them). A reviewer is required: the dev board check fails a PR with none. Do not open the PR until the user names at least one teammate who did not write the code. GitHub emails them when the PR opens. Suggest the standing handles in the conventions file, section 0.9, if any are listed. Never invent handles and never store the answer in the plugin.

Draft the PR body, tables first:

| Part | Content |
|---|---|
| Summary | Requested vs built, two sentences |
| Files | Table of created and changed files |
| Design decisions | The key decisions and rejected alternatives from the interview log |
| README | Path of the solution README and whether it is new, or an existing README left for the developer to refresh with the `readme` skill |
| Deploy notes | Prerequisites (common library version), saved searches to build, parameters to set |
| Rules revision | The "Rules revision" date at the top of the conventions file the gate used |
| Gate result | From `pre-pr`: passed, E/W counts, what it auto-fixed, any remaining W with its reason, spec trace result |
| Not verified | Untested in NetSuite; not validated by SuiteCloud; flags from the handoff |
| Review focus | Functional questions only: behavior, gaps against the spec, volume and failure handling. Standards were enforced by the gate and are not for review. Include any tester findings left open |

No code snippets in the body; no emojis or em dashes; direct and fair tone.

## 5. One confirmation, then act

Show the branch name, the commit message, the file table (and diffs), the reviewers and the full PR text. Ask once with the question tool: "Create the branch, commit, push and open the PR?" with "Yes, do all of it" and "No, change something". Only a clear yes counts.

On yes, in order:

1. `zypheryon-repo.sh stage "<repo>" "<branch>" "<sdf dir>" "<package folder>"` (creates the branch from the default branch and copies files; it rejects a branch name that breaks the conventions file's branch-naming default, section 0.3 item 3).
2. Run the `pre-pr` skill on the repo. It fixes what it finds in the staged files, then records a pass. If it does not pass, stop here: nothing is committed or pushed. Then `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/pre_pr.py" verify "<repo>"` must exit 0; if the files changed after the gate, run the gate again. Put the gate's result block into the PR text and tell the user what it changed. If the gate changed any file, show the new diff and ask once more before committing; the first yes covered the files as shown, not the edits.
3. In the repo: `git add` the copied paths only, then commit with the message above, ending with the attribution line your instructions require.
4. `git push -u origin <branch>`. Never force-push. If the push is rejected, stop and report; do not retry destructively.
5. `gh pr create` with the title, body and `--reviewer` handles. Base is the default branch.
6. Report the PR link and the commit. Record the branch, commit and PR link in `session.json` and the interview log.

If any step fails, stop, say what succeeded and what did not, and leave the repo as it is. Never delete branches, reset, or rewrite history on the user's behalf.

## Afterward

Remind the technical user that CI, SuiteCloud validation, sandbox deployment and UAT are still theirs, and that the code is untested.
