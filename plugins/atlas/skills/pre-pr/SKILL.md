---
name: pre-pr
description: "Author-side gate before any pull request on a client repo branch (hand-written, DevPartner, intern, or Launchpad output). Checks what the branch adds against the Meridian conventions with the self-check, SDF preflight, a full standards review and the spec trace, fixes what it finds, then records a pass. publish-github requires it. Use for /pre-pr, \"ready for a PR\", \"check my branch before I push\", or before any PR."
argument-hint: "[repo path]"
---

# Pre-PR gate (technical users)

Goal: a reviewer opening the PR should only have functional questions. Everything a reviewer would otherwise comment on (standards, naming, headers, error handling, hard-coded IDs, SDF objects, style) is caught and fixed here first.

Read `~/.atlas/config.json` and the profile it names; `atlas_config.py show` must confirm technical yes. If either is missing, stop and point to setup. Every question stands on its own (`standards/voice.md`, Asking questions). Never commit, push, merge or open a PR from this skill. Edits go to the working tree of a feature branch only.

`PP="${CLAUDE_PLUGIN_ROOT}/scripts/pre_pr.py"`

## 1. Find the branch

Repo path from the argument, else the current folder, else `repos_dir`; if it is not obvious, ask. Never guess a path.

`python3 "$PP" scan "<repo>"` prints JSON: branch, base, files changed, the rules revision, and the NEW findings only (a rule counts when the changed file has more hits than at the base commit, so legacy code you did not touch is never reported).

| Result | Action |
|---|---|
| Error: protected branch | Stop. Offer to create `feature/MRD-####` (ask for the ticket; never invent a number; bug fixes use `bugfix/<desc>`) |
| No changed files | Say so and stop |
| Findings | Continue |

A dirty tree is fine here; the gate checks the working tree.

**As-is imports.** If the scan reports E findings, ask once before fixing anything: "Is any of this code an unchanged import of what is already live in production?" Options: "No, it is new or changed code (Recommended)" and "Yes, all of it is an as-is import". Rewriting live production code in an import PR changes what is deployed, so it is never auto-fixed.
- Yes, all of it: run `scan` and `record` with `--as-is`, skip the review and fix loop, and in the result block write "As-is import of live production code. Standards were not applied; findings are listed for information." The PR is then reviewed for functional fit only.
- Only some files are imports: stop and ask the user to split them into separate branches. The gate is per branch and a mixed branch cannot honestly pass as either.
- This is the user's statement, recorded in the PR body. Never choose it yourself.

**README check.** The scan also reports `source: readme` findings for every solution folder the branch touches (code, or a script object that points at its files). Every touched solution needs a `README.md` that passes the checker and changed in this branch.

| Rule | Meaning | Fix |
|---|---|---|
| README-MISSING (E) | The solution has no README | Run the `readme` skill for that solution, or for Launchpad output the README step in `generate-readme` |
| README-STALE (E) | Solution code changed, README did not | Refresh the README with the `readme` skill. If the behavior did not change (for example a typo or a log message), ask the user once, standalone: "Did the behavior of [solution] change?" with "Yes, update the README" and "No, the behavior is unchanged". Only a clear No lets you re-run `scan` and `record` with `--readme-ok "[solution]"`; put the statement in the PR body. Never choose it yourself |
| README-CHECK (E or W) | Missing section or field, bad Status, deploy-objects list does not match the solution, voice or secret hit | Fix the README. The deploy list must name every script file and object in the solution |

The README is a GitHub file only. It never goes in a deploy list and never to NetSuite; deploys come from a scratch project (`scratch` skill).

## 2. Review in parallel (one message)

- `code-reviewer` in author-gate mode: repo path, base branch, the scan JSON path, the conventions file's absolute path (`${CLAUDE_PLUGIN_ROOT}/conventions/meridian-suitescript-conventions.md`), and the client slug. It returns JSON findings with severity Blocker, Fix or Nit.
- Spec trace, only when a spec can be found. Take the MRD id from the branch name, then use the same lookup as `pr-review` step 2 (Dev Tracker row, then the project folder SDD or one-pager, then ask once). Save `git diff <base>` to a work file and run `spec-reader` then `spec-tracer` on it. No spec: say "No spec found for MRD-####" and continue.

## 3. Fix loop (at most 3 rounds)

1. Fix every scan finding with severity E and every reviewer Blocker or Fix. Fix Nits and W findings when the change is mechanical. Change only what the finding names; never reformat or rewrite untouched code.
2. Do not auto-fix a functional gap from the spec trace (a requirement missing or contradicted, or an undocumented change). Put each one to the user with the question tool, batched, with options: fix it now (say how), "Intended, note it in the PR", or "Out of scope". What they answer goes into the PR body as fact.
3. A fix that needs a design decision (new parameter, new script type, different data model) is also a question, not a guess.
4. After each round, run `python3 "$PP" scan "<repo>"` (with `--readme-ok` if the user stated a README unchanged) again and re-run `code-reviewer` on the changed files only. Stop when E=0 and no Blocker or Fix remains, or after round 3.

W findings that remain need a stated reason, which goes in the PR body.

## 4. Record the result

`python3 "$PP" record "<repo>" --reviewer-open <N>` (add `--readme-ok "[solution]"` only for a README the user confirmed unchanged) where N is the count of unresolved Blocker and Fix findings. It exits 0 only when E=0 and N=0, and stores a fingerprint of the changed files, so any edit afterward invalidates the pass.

If it fails after round 3, say plainly what is left and why, and stop. Do not mark anything passed by hand.

## 5. Report

One short paragraph, then this block (ready to paste into the PR body; publish-github inserts it itself):

| Part | Content |
|---|---|
| Rules revision | `rules_revision` from the scan |
| Files checked | Count and names |
| Gate result | Passed, with E/W counts |
| Auto-fixed | One line per fix: file, rule, what changed |
| Remaining W | Finding and the reason it stays |
| Spec trace | Covered, noted as intended, or "No spec found" |
| README | Per touched solution: new, refreshed, or unchanged with the user's stated reason |
| Not verified | Nothing has run in NetSuite; no SuiteCloud validation; sandbox UAT (re-run and a bad-data record) is the author's |

Show the diff summary. Then offer the next step: commit with the message `MRD-####: short imperative summary` (show the diff and message first; commit only on a yes), then `publish-github` for Launchpad output or push the feature branch and open the PR for hand-written work. Name a reviewer (a teammate who did not write the code) when the PR opens; the dev board check fails a PR with none. Review the PR text with the user before anything leaves the machine.

This is an offline gate. It is not SuiteCloud validation and the code has not run in NetSuite.
