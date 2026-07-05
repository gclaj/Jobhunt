# Jobhunt — an agentic job-application pipeline

Paste a job posting URL; the system fetches and parses it, scores fit against
your codified rubric (hard gates, weighted dimensions, honest-mismatch flags),
generates a tailored cover letter and resume variant strictly grounded in your
canonical fact base, and writes an entry to a persistent tracker with follow-up
dates that push to Google Calendar.

Built on the Anthropic API (Claude), orchestrated by Claude Code with skill
files, with SQLite for state and Gmail/Calendar MCP for the outreach loop.

```
 URL ──► fetch ──► parse (Claude, structured) ──► score vs rubric.yaml
                                                      │
                              gates fail ─► NO-GO ────┤
                                                      ▼
                     facts/ ──► generate letter + resume variant
                                (grounding check + repair pass)
                                                      │
                                                      ▼
                     SQLite tracker ◄── entry + follow-up dates
                          │
                          └──► Google Calendar (MCP) / .ics export
```

## Setup

```bash
pip install -e ".[dev]"
export ANTHROPIC_API_KEY=sk-ant-...   # or `ant auth login`
```

1. Fill in **`facts/profile.yaml`** and **`facts/resume_master.md`** — this is
   the canonical fact base. Nothing outside it may appear in generated
   materials; the pipeline runs an automated grounding check and lists any
   claim it cannot trace to these files.
2. Tune **`rubric.yaml`** — hard gates (certifications, work authorization,
   experience floors), weighted dimensions, honest-mismatch patterns
   (e.g. the "the posting reads strategic but the org's real bar is deep
   hands-on engineering" flag), and verdict thresholds.
3. Sanity-check: `jobhunt init`

## Usage

```bash
jobhunt apply https://boards.greenhouse.io/...     # full pipeline
jobhunt apply --file posting.txt                   # for JS-rendered/blocked pages
jobhunt score <url>                                # assessment only, no tracking

jobhunt list                                       # tracker overview
jobhunt show 3                                     # fit report + follow-ups
jobhunt status 3 applied                           # lifecycle updates
jobhunt followups                                  # what's due today
jobhunt done 5                                     # close a follow-up
jobhunt ics 3                                      # export follow-ups as .ics
jobhunt export                                     # diffable JSON snapshot
```

Artifacts land in `applications/<date>-<company>-<title>/`:
`posting.json`, `fit_report.md`, `cover_letter.md`, `resume.md`.

### Verdicts

| Verdict | Meaning |
|---|---|
| `apply` | Gates pass, score ≥ apply threshold |
| `stretch` | Gates pass, score in the stretch band — apply with eyes open |
| `skip` | Score below stretch — materials not generated (unless `--force`) |
| `no-go` | A hard gate failed — no score can override it |

## Claude Code integration

Two skills close the loop when this repo runs under Claude Code with Google
Calendar and Gmail MCP connected:

- **`/apply <url>`** — runs the pipeline, relays the fit report honestly,
  creates Calendar events for each follow-up (recording event ids back into
  the tracker), and commits the state.
- **`/followups`** — sweeps due follow-ups: checks Gmail for replies, drafts
  (never sends) follow-up emails, and updates the tracker.

## State & persistence

- `data/tracker.db` — SQLite source of truth (applications + follow-ups).
- `data/tracker.json` — diffable snapshot from `jobhunt export`; commit both
  along with `applications/` so state survives across machines/sessions.

## Tests

```bash
pytest
```

Tests cover the deterministic core (rubric validation, verdict computation,
tracker CRUD, ICS generation, HTML text extraction) and need no API key.
