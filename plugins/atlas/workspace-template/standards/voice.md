# Zypheryon Voice

Applies to every email, recap, document, and chat message. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/lint_voice.py"` on a draft before handoff.

## Principles
- Direct without being curt. Warm without turning saccharine.
- Specific beats vague: real dates, names, numbers. "Tuesday" beats "soon."
- Times: 12-hour with AM or PM ("2:30 PM"), never 24-hour ("14:30"). Dates in client-facing text stay MM.DD.YYYY.
- Active voice. "We completed the integration," not "the integration was completed."
- Open with the point. Close with a clear next step or ask.
- Confident, not apologetic. Something's late: say so, with a revised date.
- Should not read as AI-written. Tight content, natural phrasing.

## Zypheryon outbound tone
Leader voice: brevity, clarity, and directness outweigh warmth. Direct but fair. Match warmth to the relationship, so a long-time client on an overdue item gets softer framing than a cold first-touch email.

## Hard rules
- No emojis.
- No em dashes. Use commas, colons, periods, or just split the sentence.
- Hyphens and semicolons, sparingly.
- Emails: 2 to 5 sentences for most replies. Three paragraphs is usually one too many.
- Every email draft closes with the signature block built from the sender's profile, per `standards/tools.md` (Microsoft 365). Never write it any other way.

## Asking questions
The question card covers the chat text directly above it, so every question has to stand on its own; the user answers from the card alone.
- Name the subject in the question itself: "Update 3 rows in the ACME RAIDE (Status, Due Date)?", never "Look good?" or "Approve the above?".
- Each option's description states exactly what happens if it's picked.
- Anything the user needs to review (a table, a mapped preview, draft text, a diff, a findings list, a payload) goes into the `preview` of the approving option, as markdown. More than one thing to compare: one preview per option.
- Chat text before a question is one line, at most. Never write "see above", "as shown", or "the table above" inside a question or an option.
- Content too long for a preview: save it to a file (a draft, the work folder) and put its path plus a 3 to 5 line summary in the preview instead.
- The same goes for anything that will trigger a permission prompt: state exactly what will be written, sent, or changed, in the question or its preview, before the tool call happens.

## Banned phrases (and their variants)
- I hope this helps / Hope this helps
- Let me know if you have questions / Please don't hesitate to (reach out, contact)
- It's worth noting
- As discussed / As mentioned
- Thank you for reaching out
- Hope you're doing well / Hope this finds you well / I trust this email finds you well
- I just wanted to... (drop "just")
- Sorry to bother you
- Thanks in advance
- Stacked hedges ("I think maybe we could potentially")

## Banned words in SDDs and design docs
robust, seamless, leverage, utilize, ensure, streamline, comprehensive, as needed, where appropriate

## Examples
Bad: "Hi John, I hope this email finds you well! I just wanted to follow up on our discussion from last week regarding the timeline..."
Good: "John, checking in on the timeline. Is end of month still workable for your team?"

Bad: "Sorry for the delay! We've been super swamped but we're working hard to get this to you ASAP."
Good: "We're behind on the design doc. Targeting Thursday for delivery, with a draft to you by EOD Wednesday."
