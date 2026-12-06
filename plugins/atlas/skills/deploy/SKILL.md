---
name: deploy
description: "Deploy an SDF project to a NetSuite account. Validates the project, confirms every detail with the user, then runs the SuiteCloud deploy steps. Use on \"deploy to sandbox\", \"push to NetSuite\", \"deploy the project\"."
argument-hint: "[project path] [account]"
---

# Deploy

Deploy an SDF project to a NetSuite account using the SuiteCloud CLI. Every step confirms before executing.

## Prerequisites
- SuiteCloud CLI installed (`suitecloud --version`)
- Java available (`java -version`)
- An authenticated account (`suitecloud account:setup` — the user does this themselves, Atlas never types credentials)
- The project has passed offline preflight (`zypheryon-preflight.pl`)

If any prerequisite is missing, say what's needed and stop. Run `/atlas:doctor` if unsure.

## 1. Identify the project
Find the SDF project to deploy:
- User provides a path → use it
- A recent `/atlas:build` or `/atlas:forge` output → use the build folder
- Look in `~/Atlas Workspace/builds/` for recent builds

Confirm the project path with the user.

## 2. Check the account
Read `~/.atlas/config.json` for the user's role and permitted accounts. Apply the Atlas NetSuite policy:
- **Sandbox accounts**: leads and technical team can deploy
- **Zypheryon production**: leads only
- **Client production**: nobody deploys through Atlas; tell them to use their client's deployment process
- **Unknown account**: ask the user to identify it

Show the target account and get explicit confirmation.

## 3. Validate
Run SuiteCloud validation first:
```bash
cd "<project path>" && suitecloud project:validate
```
If validation fails, show the errors and stop. Do not deploy an invalid project.

## 4. Pre-deploy checklist
Show the user:
- Target account name
- Scripts being deployed (from manifest.xml)
- Deployment statuses (RELEASED, TESTING, NOTSCHEDULED)
- Custom objects being created or updated
- Audience roles (from deploy.xml)

Ask: "Deploy these to [account]?" Wait for yes.

## 5. Deploy
```bash
cd "<project path>" && suitecloud project:deploy
```
Stream the output. If it fails:
- Show the error clearly
- Common fixes: missing dependencies, role permissions, feature not enabled
- Never retry automatically

## 6. Post-deploy
- Log the deployment in the client's `decisions.md`: date, who deployed, what was deployed, target account
- If the project has scheduled scripts, remind the user to set the schedule in NetSuite
- If deployments are set to TESTING, remind the user to switch to RELEASED after validation
- Offer to run a quick SuiteQL query to verify the scripts are deployed

## Rules
- Never deploy without explicit confirmation
- Never store or type credentials
- Never deploy to a client production account
- Always validate before deploying
- Log every deployment
