---
name: help
description: "Show what Atlas can do, organized by role and task. Use on \"help\", \"what can you do\", \"atlas commands\", or when the user seems unsure what to ask."
---

# Atlas Help

Show the user what Atlas can do, organized by what they're trying to accomplish. Read their role from `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/atlas_config.py" show` if config exists; if not, show everything.

## Quick reference

**Just ask in plain English.** You don't need to memorize commands. But if you want the full skill, use `/atlas:<name>`.

### Your day
| What you need | Just say | Skill |
|---|---|---|
| Plan my day | "what's on my plate today" | `/atlas:today` |
| End of day wrap-up | "wrap up my day" | `/atlas:eod` |
| Check my inbox | "what needs my attention" | `/atlas:inbox` |
| Prep for a meeting | "prep me for the 2pm with Acme" | `/atlas:prep` |
| Meeting recap | "recap my call with Acme" | `/atlas:recap` |
| Draft an email | "draft an email to Sarah about the SOW" | `/atlas:email` |
| Team chat summary | "what did I miss in Teams" | `/atlas:teams` |
| My tasks | "what's on my list" | `/atlas:tasks` |

### Client work
| What you need | Just say | Skill |
|---|---|---|
| Statement of Work | "start a SOW for Acme" | `/atlas:sow` |
| Change Order | "draft a change order for the invoice project" | `/atlas:co` |
| Estimate | "estimate the work for Acme's restock project" | `/atlas:estimate` |
| Solution Design Doc | "write an SDD for the custom approval flow" | `/atlas:sdd` |
| One-Pager | "one-pager for the item default enhancement" | `/atlas:onepager` |
| Presentation | "build a deck for the status meeting" | `/atlas:deck` |
| RAIDE log | "update RAIDE for Acme" | `/atlas:raide` |
| Client context | "what do we know about Acme" | `/atlas:client-context` |

### Technical — Build
| What you need | Just say | Skill |
|---|---|---|
| Put an agent on a build | "build me a user event for order defaults" | `/atlas:build` |
| Interactive design + build | "forge the approval flow from the SDD" | `/atlas:forge` |
| Deploy to NetSuite | "deploy to sandbox" | `/atlas:deploy` |
| Write SuiteScript directly | "write a map/reduce for restock updates" | `/atlas:generate-code` |
| SDF project scaffold | "scaffold an SDF project for Acme" | `/atlas:generate-sdf` |

### Technical — Operate
| What you need | Just say | Skill |
|---|---|---|
| Debug an error | "debug this NetSuite error" | `/atlas:debug` |
| SuiteQL query | "query open invoices by customer" | `/atlas:query` |
| Code review | "review my branch" | `/atlas:review` |
| PR review | "review PR 42" | `/atlas:pr-review` |
| Dev ticket | "write a dev ticket for the restock script" | `/atlas:dev-ticket` |
| Dev board triage | "triage the dev board" | `/atlas:devboard` |
| Check script health | "how are our scripts doing in sandbox" | agent: `netsuite-ops` |
| NetSuite admin task | "look up the field ID for X on a sales order" | agent: `netsuite-admin` |

### Management
| What you need | Just say | Skill |
|---|---|---|
| Meeting agenda | "agenda for the Acme kickoff" | `/atlas:agenda` |
| Intake a new project | "intake Acme's new request" | `/atlas:intake` |
| Delegate work | "delegate the SDD to Sarah" | `/atlas:delegate` |
| Client readiness gate | "is Acme ready for UAT" | `/atlas:readiness-gate` |
| SOW review | "review the Acme SOW" | `/atlas:sow-review` |
| Design review | "review the approval flow design" | `/atlas:review-design` |
| Invite to project | "add James to the Acme project" | `/atlas:invite` |
| Interview prep | "prep for a consultant interview" | `/atlas:interview` |

### Housekeeping
| What you need | Just say | Skill |
|---|---|---|
| Health check | "is Atlas healthy" | `/atlas:doctor` |
| Setup / edit profile | "set me up" or "edit my profile" | `/atlas:setup` |
| Log a lesson | "log what we learned about the approval pattern" | `/atlas:lesson` |
| Submit feedback | "Atlas should handle X better" | `/atlas:feedback` |
| Deliver a document | "deliver the SDD to the client folder" | `/atlas:deliver` |
| Publish to GitHub | "publish the deployment package" | `/atlas:publish-github` |

### Mobile / web chat
Atlas works in Claude chat and the mobile app too. Skills that need local files (forge, deliver, review) say "desktop only" and offer the parts that work in chat. Everything else runs as-is with connectors.

After showing the table, ask what the user wants to do first.
