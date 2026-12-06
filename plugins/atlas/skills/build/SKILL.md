---
name: build
description: "Dispatch an agent to build a NetSuite customization. Give it a description, a ticket, or a spec doc and it produces SuiteScript, an SDF project, and a deployment package autonomously. Use on \"build me a ...\", \"put an agent on ...\", \"create a script for ...\", or when you want to hand off a build task."
argument-hint: "[description or path to spec]"
---

# Build

Dispatch a `netsuite-builder` agent to produce a complete NetSuite customization. This is the autonomous version of `/atlas:forge` — it builds without stopping at every gate.

## When to use this vs Forge
| Use `/atlas:build` | Use `/atlas:forge` |
|---|---|
| You know what you want and want it built | You want to design interactively |
| Quick prototypes and spikes | Production builds with full interview |
| Putting an agent on a ticket | Walking through requirements with a PM |
| "Build me an X" | "Let's figure out how to solve X" |

## 1. Gather the brief

From the user's request, assemble what the agent needs:
- **What to build**: plain English description, or path to a .docx spec, or both
- **Client and project**: if mentioned, resolve through `clients/roster.md`
- **Repo path**: if mentioned, or from `~/.atlas/config.json` repos_dir
- **Constraints**: specific script types, record types, field IDs, existing searches

If the request is clear enough to build from (at minimum: what records, what trigger, what logic), proceed. If not, ask one round of clarifying questions, batched.

## 2. Set up the build folder

Create a timestamped build folder:
```
mkdir -p ~/Atlas\ Workspace/builds/YYYY-MM-DD-<slug>
```

## 3. Launch the agent

Launch one `netsuite-builder` agent with the full brief. The agent runs autonomously — it designs, builds, verifies, and reports back.

```
Agent({
  subagent_type: "netsuite-builder",
  name: "build-<slug>",
  description: "Build <what>",
  prompt: "<the full brief with paths, constraints, and spec text>"
})
```

## 4. When it returns

Show the user:
1. The summary (what was built)
2. The scripts table
3. Key decisions made
4. Open questions and anything not verified
5. The deploy steps

Then offer:
- "Review the code" → run the `code-reviewer` agent on the output
- "Deliver to the client folder" → `/atlas:deliver`
- "Push to the repo" → `/atlas:publish-github`
- "Build another" → take the next ticket

## Rules
- The agent never deploys. It produces files. A human deploys.
- The agent never connects to NetSuite. It builds offline.
- Everything it produces is marked untested.
- If the user asks to "build and deploy", build first, then walk them through deployment as a separate step with confirmation.
