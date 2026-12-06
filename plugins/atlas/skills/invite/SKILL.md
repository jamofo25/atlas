---
name: invite
description: "Create an Outlook calendar invite in the Zypheryon format (Purpose, Agenda, Pre-Work) after the user approves the title, time, invitees and body. Use for \"schedule a meeting,\" \"send an invite,\" \"set up a call with,\" or \"put time on the calendar.\""
argument-hint: "[who, when, what for]"
---

# Invite

Read `~/.atlas/config.json` and the profile it names. If either is missing, stop and tell the user to run setup first. In Claude chat or the mobile app, follow the `mobile` skill: no invites there, offer an email draft instead. Voice: `standards/voice.md`. Every question to the user goes through AskUserQuestion, batched.

This is the only path that creates calendar events. Creating one emails the invite to every invitee at once and cannot be unsent, so nothing is created until the user approves the title, invitees and body.

## Steps

1. **Gather.** From the request, pull the title, date, start and end, invitees, and what the meeting is for. Times use the profile `timezone`; pass an IANA name. If a date, time, length or invitee is missing or ambiguous, ask. Resolve names to addresses with `search_people` and the client contacts. An invitee not in `team/roster.md` or the client contacts is flagged. Never invent an address; when the user says "personal email" and none is on file, ask for it.
2. **Check the calendar.** Search the user's calendar for the slot. Mention a conflict, and an invitee's conflict only if the free/busy lookup shows one. Do not move anything.
3. **Draft the body.** Exactly these sections, in this order, labels bold and the rest plain:
   ```
   <div style="font-family:Aptos,Calibri,sans-serif;font-size:11pt">
   <p><b>Purpose:</b> one or two short sentences</p>
   <p><b>Agenda:</b></p>
   <ul><li>agenda point</li><li>agenda point</li></ul>
   <p><b>Pre-Work:</b> pre-work required, or None</p>
   </div>
   ```
   Keep it short. Do not invent agenda points or pre-work; if the user said "no strict agenda," write a loose, honest agenda from what they said (for example "Confirm access" and "First assignments"). No Teams link or dial-in text: `isOnlineMeeting: true` adds it. No signature. Client-facing invites never carry internal context.
4. **Preview and approve.** Show the user, in chat, the exact title, date and time with timezone, invitees (required or optional), Teams on or off, and the body as plain text with the bullets. Then ask with AskUserQuestion: approve, or change the title, invitees or body. Loop until approved. Approval covers only what was shown; any change after it needs a new preview.
5. **Create.** Call `outlook_create_event` once with `bodyType: "html"`, `isOnlineMeeting: true` unless the user turned it off, and the approved invitees. The plugin hook then asks the user to approve the full event in a permission prompt; that prompt is the final gate. If the hook denies the call, fix what it names (a missing Purpose, Agenda or Pre-Work section) and show the corrected preview again. Never retry a denied call unchanged, never create the event any other way, and never send or edit it afterward.
6. **Report.** One line: created, who was invited, and the Outlook link. If the user declined the prompt, say nothing was created.
7. **Client-facing invites:** end with a verification checklist (invitee addresses, time zone, attendee names, any pre-work you inferred).

## Never
- Delete, update or respond to events; the hook denies those.
- Create an event without the preview approval in step 4 and the permission prompt in step 5.
- Add attendees the user did not approve, including yourself or others "for visibility."
