# SDF object templates

Templates the `generate-sdf` skill copies and fills. Tokens look like `{{TOKEN}}`. Every token must be replaced and every `<!-- DELETE ... -->` marker removed before a file is written to the SDF project. Real exports contain no XML comments.

## Verification status of each shape

| Template | Basis | Status |
|---|---|---|
| usereventscript, clientscript, suitelet, customlist, customrecordtype | Real Zypheryon exports (deployed to sandbox in the source repo) | Real |
| mapreducescript, restlet | Real Zypheryon exports recovered from git history | Real |
| scheduledscript, workflowactionscript | Real exports from vendor bundles, not Zypheryon-authored | Real shape, not Zypheryon-authored |
| scriptcustomfield (parameters) | Real exports: TEXT, TEXTAREA, CLOBTEXT, INTEGER, SELECT (record, list, saved search) | Real; CHECKBOX and DATE parameters use the custom-record field shape (not seen on a script) |
| entity, transaction body, transaction column, item, CRM fields | Oracle documentation only | Documentation-derived; no real export existed. The handoff must flag them as unvalidated shapes |
| savedsearch | Never generated | Oracle documents the definition as an opaque generated blob; the deployment package carries a written spec instead |

## Rules baked into every template

| Rule | Detail |
|---|---|
| IDs | Lowercase letters, digits, underscores. Script ID equals the XML file name without `.xml`. Length limits are in the conventions file, section 0.6. |
| Booleans | `T` and `F`, never true or false. |
| Order | Child elements alphabetical; complex children (`scriptcustomfields`, `scriptdeployments`, `customrecordcustomfields`, `customvalues`) last. |
| References | `[scriptid=customrecord_x]`, `[scriptid=customlist_x.1]`, `[/SuiteScripts/Zypheryon/<Feature Name>/zy_x.js]`. |
| Log level | `AUDIT` (decision 10). |
| Audience | Never write `[ACCOUNT_SPECIFIC_VALUE]` or internal IDs. Leave role fields empty and list roles in the deployment plan. |
| Kill switch | Deployment status is the only switch (decision 8). |
| Encoding | UTF-8, no byte order mark, LF line endings, ASCII only. |

## Tokens

| Token | Meaning |
|---|---|
| `{{SCRIPT_ID}}` | Full script ID, for example `customscript_zy_ue_abc_order_default` |
| `{{SCRIPT_NAME}}` | Record name in the form `ZY | <Readable Name> <TYPE>`, max 40 characters |
| `{{DESCRIPTION}}` | One sentence, max 999 characters |
| `{{FEATURE_FOLDER}}` | Title Case folder under `SuiteScripts/Zypheryon/` |
| `{{SCRIPT_FILE}}` | The `.js` file name |
| `{{DEPLOY_ID}}` | Full deployment ID, `customdeploy_zy_...`, max 40 characters |
| `{{RECORD_TYPE}}` | Upper-case SDF record type enum without underscores, for example `SALESORDER` |
| `{{TITLE}}` | Deployment title |
| `{{STATUS}}` | RELEASED, TESTING, SCHEDULED or NOTSCHEDULED, per script type |
| `{{RUN_AS_ROLE}}` | Execute-as role from the interview, or empty |
| `{{PARAM_ID}}`, `{{PARAM_LABEL}}`, `{{PARAM_HELP}}` | Script parameter details |
