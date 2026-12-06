---
name: review
description: "Review NetSuite SuiteScript, SDF objects, or a git diff against Meridian coding standards. Use for \"review this script,\" \"check this PR/branch,\" or before any commit Claude makes."
argument-hint: "[client] [details]"
---
# Code Review

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app (no local files), follow the `mobile` skill instead. Every question you ask stands on its own (`standards/voice.md`, Asking questions): what the user must review goes in the question, never "see above".
Reading goes to the `code-reviewer` agent; you reason over its table.

A GitHub pull request (a PR link, `repo#n`, or "review my PRs") goes to `pr-review` instead: it adds the spec check and posts the review. This skill stays for local branches and diffs.

1. Resolve the client and repo path (`client.md`, Repo row). Check `repos_dir` in `~/.atlas/config.json` first. Not there: ask the user for the local path of their clone; no clone at all: ask for the clone URL. Never guess.
2. Read `standards/dev-workflow.md` and the repo `CLAUDE.md`. Note the branch and `git status` (read-only). Dirty or mid-ticket checkout: stop and ask. Default offer: commit WIP on its branch, checkout main, create the new branch.
3. Delegate to `code-reviewer` with the repo, branch or diff range, and any SDD or ticket. Baseline is the Meridian SuiteScript conventions file (`${CLAUDE_PLUGIN_ROOT}/conventions/meridian-suitescript-conventions.md`, pass its absolute path to the agent), section 10.4 pre-handoff checklist.
4. Add your own pass on correctness against the requirement and script type fit (SDD Section 4 gate), and a native-first pass per `standards/native-first.md`: flag code that duplicates a native feature or a no-code tool as Fix (Blocker if it rebuilds a native record), with the native alternative as the suggested change.
5. Output: table Line / Severity (Blocker, Fix, Nit) / Finding / Section / Suggested change. Every finding cites a conventions section number. One-line verdict. Offer to apply fixes on a feature branch (`feature/MRD-####`, `hotfix/MRD-####`, `bugfix/<desc>`; commits `MRD-####: summary`; show diff and message before committing).

Link MRD-#### to its Meridian Development Tracker row (Row ID MRD.####) when the ticket is relevant to the finding.

Merging a client repo PR is a human action, for technical team members only (technical yes in `team/roles.md`). Never merge.
