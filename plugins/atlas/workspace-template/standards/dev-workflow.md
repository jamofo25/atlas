# Dev Workflow

## Repos
- Location: the `repos_dir` in the user's `~/.atlas/config.json` (default `~/Repos`) is the default clone folder; a clone can live anywhere, and commit, push, and PR work run from any repo. The workspace itself is a synced shared-drive folder, not a git repo, and never holds client code.
- One git repo per client, each an SDF project. The path lives in that client's `client.md` (Tool IDs table, "Repo" row).
- Every client repo should carry its own `CLAUDE.md`, built from the plugin's `templates/repo-CLAUDE.md` (client conventions, script prefixes, account quirks). Propose it; a technical team member approves it before it's committed.

## What Claude can do
| Allowed | Not allowed |
|---|---|
| Read any client repo | Merge, rebase onto shared branches, force anything |
| Create feature branches | Commit to main, master, develop, or release branches (hook-enforced) |
| Push feature, hotfix, and bugfix branches to origin | Push main, master, develop, or release branches; force or delete pushes; `--all`/`--mirror` (hook-enforced) |
| Edit files and commit on feature branches | Run the `suitecloud` CLI unless you're a lead (Meridian or sandbox accounts) or on the technical team (sandbox accounts only); deploys always ask first |
| Run local lint, unit tests, static analysis | `git reset --hard`, deleting branches, rewriting history |

Claude may push a feature branch once its commit has been shown and approved. A technical team member (technical: yes in `team/roles.md`) handles merges and anything touching a protected branch. A technical team member or an outside dev partner handles deploys.

PR reviews: technical team members review pull requests with `/pr-review`. The review stays functional: correctness, gaps against the spec, performance, and approach. Naming, headers, and style are caught before the PR opens, by the pre-PR gate (`/atlas:pre-pr`, required by publish-github), not by the reviewer. Atlas reads the PR plus its SDD or one-pager, checks the work against the spec, and posts only the comments and verdict (request changes, comment, or approve) the reviewer chooses, after a yes in chat and a permission prompt. Atlas never merges, closes, edits, or pushes to a PR; merging stays a human action in GitHub. Anything in the PR the spec doesn't cover gets flagged as a gap.

## Conventions (updated 2026-10-06)
- Branch: `feature/MRD-####` for new work, `hotfix/MRD-####`, `bugfix/<short-desc>` (the conventions file's branch-naming default, section 0.3 item 3). `INV-####` and `feature/cleanup` are legacy patterns.
- Commit and PR title: `MRD-####: short imperative summary` (a ticket-number prefix, not a conventional-commit type). No emojis, no em dashes.
- Before any commit: show the user the diff summary and the proposed message.
- Mid-ticket checkout, or a dirty working tree: stop and ask. Default offer: commit the work in progress on its branch, check out `main`, create the new branch.
- Client repo missing from `repos_dir`: ask the user for their clone's local path. No clone anywhere yet: ask for the clone URL and clone it into `repos_dir`. Never guess a path or URL.

## Every code task
1. Read `standards/coding-standards.md`, the repo's own `CLAUDE.md`, the client's `client.md`, and whatever's relevant in `knowledge/`.
2. Check `git status` and the current branch. On a protected branch, create a feature branch first.
3. Do the work, then self-review with the review skill before showing the user.
4. Never put credentials, account IDs, or tokens in code or in a commit.

## Solution READMEs
- Every solution folder under `src/FileCabinet/SuiteScripts/Meridian` in a client repo carries a `README.md` (template: the plugin's `templates/docs/solution-readme.md`). It names the owner and backup, what the solution does and why, its scripts and deployments, data objects, dependencies, client-specific quirks, known limits, and a `deploy-objects` list.
- Any PR touching a solution updates that README. The pre-PR gate fails a touched solution whose README is missing, stale, or doesn't pass the checker. Leaving a README unchanged is allowed only when the developer states the behavior didn't change, and that statement goes in the PR body.
- New work built through the Launchpad ships with its README (`generate-readme`). Existing solutions get theirs written or refreshed with the `readme` skill (`/atlas:readme`).
- READMEs are committed to GitHub and are never deployed into NetSuite.

## Deploying: scratch SDF projects
- The client repo's single SDF project is the source of truth. Work on the feature branch inside it; don't keep a hand-built one-off project around and copy it in later.
- To validate or deploy, build a disposable, scoped project from the repo with the `scratch` skill (`meridian_scratch_sdf.py`). It copies only the files and objects listed in the solution's `deploy-objects`, never a README, and it lives outside the repo. Deploy from that folder, then delete it.
- Never deploy the whole client project. The NetSuite policy hook refuses a whole-project deploy while READMEs are sitting in the project's File Cabinet.
- Production deploys run from main: build with `--prod` from a clean clone of the default branch, level with origin. Keep the SOP's file comparison step and the 24-hour monitoring window.

## Dev board sync and gates
- The PR title opens with the ticket number: `MRD-####: short summary`. The `dev-automation` GitHub action (meridian-consulting/dev-automation, invoked from `.github/workflows/dev-board-sync.yml` in each client repo) matches the Dev Tracker row from the title or branch name. A PR with no ticket fails its `ticket-sync` check.
- The sync fills PR Link, PR Approved (an approving review from someone other than the author), Merged to Main, and Reviewer, and moves a ticket from In Development to Internal Review once a PR opens. Nobody edits those columns by hand.
- Board gate automations (every Type except Investigation): moving a ticket to Internal Review needs a PR Link, to Client Review needs PR Approved, and to Closed needs Merged to Main. Otherwise the board reverts the status and emails the assignee. Moving a ticket to Client Review stays a manual step.
