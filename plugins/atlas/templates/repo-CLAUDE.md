# [Client] NetSuite Repo

Client context lives in the Atlas Workspace under `clients/[slug]/` (path is `workspace` in `~/.atlas/config.json`). Read `client.md` and `decisions.md` there before design-affecting changes.
Coding standards: the Atlas plugin's `conventions/meridian-suitescript-conventions.md` (section 0 decisions win). Run `/atlas:pre-pr` before opening any pull request. Copy the plugin's `templates/pull_request_template.md` to `.github/pull_request_template.md` in this repo.

## Account conventions
- Script ID prefix: customscript_mrd_
- File naming: mrd_[type]_[feature].js
- SuiteScript version: 2.1
- Shared libraries in this repo:
- Account quirks (custom forms, subsidiaries, OneWorld, features enabled):

## Do not touch
-
