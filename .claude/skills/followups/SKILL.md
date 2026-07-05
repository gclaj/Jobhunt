---
name: followups
description: Sweep due application follow-ups — check for replies in Gmail, draft follow-up emails, and close the loop in the tracker. Use when the user asks "what's due", "any follow-ups", or on a scheduled check-in.
---

# Follow-up sweep

## Steps

1. **List what's due:**
   ```
   python -m jobhunt.cli followups
   ```
   If nothing is due, say so and stop.

2. **For each due follow-up**, check whether the company already replied:
   use `mcp__Gmail__search_threads` with the company name / recruiter domain
   over the period since the application date (`python -m jobhunt.cli show <app_id>`
   has the dates and URL).
   - **Reply exists** → summarize it to the user, suggest the status update
     (`interviewing`, `rejected`, …), and mark the follow-up done:
     `python -m jobhunt.cli done <followup_id>`.
   - **No reply** → draft a short, polite follow-up email with
     `mcp__Gmail__create_draft` (never send — drafts only). Keep it to 3-4
     sentences: reference the role and date applied, one line of added signal
     (grounded in `facts/` only), and a soft ask. Tell the user the draft is
     ready, then mark the follow-up done once they confirm they've sent it.

3. **Update the tracker** with any status changes the user confirms, run
   `python -m jobhunt.cli export`, and commit `data/` so state persists.
