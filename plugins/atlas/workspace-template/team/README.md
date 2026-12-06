# Team Profiles

One file per person: `team/<first>-<last>.md`. A profile is YAML-style frontmatter of flat `key: value` lines (lists as `[a, b]`), then free notes. Atlas reads it to know who is asking: whose signature goes on a draft, which clients to pull, which skills are open to them, and which timezone to use. The setup skill writes it from an interview; edit it by re-running setup or by hand.

Each person's `~/.atlas/config.json` points at their own profile. Profiles are shared in the workspace so teammates and leads can see client assignments. Keep them to work facts. No credentials.

**Roles aren't in profiles.** Role, technical team, and architect come only from `team/roles.md`. Only leads (the people marked `lead` in that file) can edit it in the shared drive, and Atlas is blocked from changing it. Anyone not listed is treated as a consultant.

## Fields

| Field | Meaning |
|---|---|
| name | Full name. Used in the signature and source tags |
| email | Work email. Also the Submitted By value on dev tickets |
| title | Job title |
| phone | Signature line 2. Optional |
| bookings_url | Signature line 3 ("Book time with <name>"). Optional; the line is omitted when blank |
| manager | Name of the person's manager |
| reports | Names of direct reports, as `[Name One, Name Two]` |
| clients | Slugs from `clients/roster.md` for the clients this person works. Not required when the role in `team/roles.md` is admin; leave it `[]` and client sections stay off |
| employee_id | NetSuite employee internal ID. Used to filter the Utilization sheet |
| timezone | IANA name, such as America/Chicago. Used for calendar days and meeting ranges |
| devpartner | yes or no. Works with the DevPartner offshore team |

## Role gates (from `team/roles.md`)

| Gate | Who | Others get |
|---|---|---|
| devboard (triage) | role pm or lead | "Use dev-ticket to submit; triage is for leads and PMs." |
| Filling SOW and CO pricing | role pm or lead | The price fields stay `PRICING-PROVIDE-BEFORE-SENDING` |
| Merging client repo PRs (a human action) | technical yes | Not allowed |
| Approving a design for build (Red tier, planned) | architect yes, and not the requester | Not allowed |

## Template

```
---
name: Jane Doe
email: jane.doe@meridian-consulting.example
title: Senior Functional Consultant
phone: 214.555.0100
bookings_url: https://...
manager: John Smith
reports: [Name One, Name Two]
clients: [client-one, client-two]
employee_id: 245
timezone: America/Chicago
devpartner: no
---
```

The blank version is `team/_template.md`.
