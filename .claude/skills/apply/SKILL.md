---
name: apply
description: Run the full job-application pipeline on a posting URL — fetch, parse, score against the rubric, generate grounded materials, track, and push follow-up dates to Google Calendar. Use when the user pastes a job posting URL or says "apply to this".
---

# Apply to a job posting

Input: a job posting URL (or pasted posting text) in `$ARGUMENTS` or the conversation.

## Steps

1. **Run the pipeline.** From the repo root:
   ```
   python -m jobhunt.cli apply <url>
   ```
   If the fetch fails (JS-rendered page or bot-blocked), fetch the page content
   yourself with WebFetch, save the posting text to a temp file, and re-run with
   `--file <path>`. If the user pasted the posting text directly, write it to a
   temp file and use `--file`.

2. **Relay the fit report honestly.** Show the verdict, score, gate results,
   and — most importantly — the honest-mismatch flags. Do not soften a `no-go`
   or `skip` verdict. If the verdict is `stretch`, spell out what the user is
   accepting.

3. **If materials were generated**, show the cover letter and note any
   grounding warnings the pipeline printed. The user reviews and edits; never
   present generated materials as send-ready if grounding warnings exist.

4. **Push follow-ups to Google Calendar.** The pipeline printed follow-up ids
   and due dates. For each one, create an all-day event with
   `mcp__Google_Calendar__create_event`:
   - summary: `Follow up: <Company> — <Title>`
   - description: application URL + `jobhunt follow-up #<id>`
   Then record each event id back into the tracker:
   ```
   python -m jobhunt.cli calendar-link <followup_id> <event_id>
   ```
   If Calendar MCP is unavailable, fall back to `python -m jobhunt.cli ics <app_id>`
   and tell the user to import the file.

5. **Commit the state.** Run `python -m jobhunt.cli export`, then commit
   `data/`, `applications/<slug>/` and push, so the tracker survives this
   ephemeral session.

6. **Remind the user**: after they submit, run
   `python -m jobhunt.cli status <app_id> applied`.
