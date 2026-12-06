---
name: generate-sdf
description: "Builds the deployable SuiteCloud SDF project (manifest, deploy file, object XML for every script, deployment, parameter, custom record, field and list) from an approved Zypheryon Forge design, then runs the offline preflight. Use after generate-code."
---

# Generate the SDF project

Follow `house-rules` and `session-state`. Confirm `zypheryon-session.pl gate` prints `GATE PASS` first.

## Layout

```
<session>/build/sdf-project/
  suitecloud.config.js           (from templates/sdf/project)
  .gitignore                     (from templates/sdf/project/gitignore.txt)
  src/
    manifest.xml
    deploy.xml
    Objects/                     one XML per object, file name = scriptid + .xml
    FileCabinet/SuiteScripts/Zypheryon/<Feature Name>/...   (the scripts from generate-code)
```

There is no `project.json`; it holds a user's account login and is created by the technical team.

## Rules

- Copy from `${CLAUDE_PLUGIN_ROOT}/templates/sdf/` and read its `README.md` first. Replace every `{{TOKEN}}` and delete every `DELETE:` marker comment; real exports contain no comments.
- One object per file. Script ID equals the file name. IDs are lowercase letters, digits and underscores, within the length limits in conventions section 0.6. Reject and shorten; never truncate silently.
- Booleans are `T` and `F`. Enumerations upper case. References `[scriptid=...]`; file references `[/SuiteScripts/Zypheryon/<Feature Name>/zy_x.js]`.
- Script record name `ZY | <Readable Name> <TYPE>`, at most 40 characters. Description one sentence.
- Parameters: one `scriptcustomfield` per parameter (fragment in `templates/sdf/scripts/scriptcustomfields.xml`), ID `custscript_zy_<abbrev>_<purpose>`. Every parameter the JS reads must be declared, and the reverse. Saved search parameters are `SELECT` with record type `-119`. Secrets are never stored as values; use an API Secret ID parameter.
- Deployments from the interview: status by type (UE, client, Suitelet, RESTlet, workflow action: `RELEASED`, or `TESTING` when the user wants a soft launch; Map/Reduce and Scheduled: `NOTSCHEDULED` or `SCHEDULED` with a recurrence block), `loglevel` `AUDIT`, execute-as role as decided, audience roles left empty with the role list written in the deployment plan. Never write `[ACCOUNT_SPECIFIC_VALUE]` or internal IDs.
- A client script that is only attached by a User Event through `form.clientScriptModulePath` has no script object.
- Custom records, lists and fields on standard records come from the matching templates. The field-on-standard-record shapes are documentation-derived (no real export existed); record that in the handoff flags.
- Manifest: `SERVERSIDESCRIPTING` always, plus the features other objects need. Project name is the ZY ticket (or the client code and slug if unassigned).
- **Never generate saved search XML.** Oracle documents the definition as an opaque system-generated blob. The deployment plan carries the written spec instead.

## Preflight until clean

Run `perl "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-preflight.pl" "<session>/build/sdf-project"`. Fix every `E`. Review every `W` and keep a note of any left in place. Re-run until `E=0`.

## Independent review (big builds only)

If the `delegate` skill chose agents, run its section 4 now: launch the `zypheryon-tester` on the finished scripts and SDF project, triage its findings, and re-run the preflight and self-check after any fix. Small builds skip this.

## Be honest about validation

Run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon-env.sh"` and read `suitecloud=`. SuiteCloud CLI validation needs an account login, Java and Node, so it cannot run here even when the CLI is installed. Report "not validated by SuiteCloud; offline preflight only" in the handoff, and tell the technical team to run validation as the first deploy step.

## Next

Continue with `generate-readme`. The README is written outside this SDF project and must never be added to `src/FileCabinet`.
