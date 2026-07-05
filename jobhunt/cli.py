"""jobhunt CLI — the agentic application pipeline.

    jobhunt apply <url>              full pipeline: fetch -> parse -> score ->
                                     generate materials -> track + follow-ups
    jobhunt score <url>              fetch/parse/score only (no tracker entry)
    jobhunt list [--status X]        tracker overview
    jobhunt show <id>                one application in detail
    jobhunt status <id> <status>     update status (applied, interviewing, ...)
    jobhunt followups [--all]        due (or all) follow-ups
    jobhunt done <followup_id>       mark a follow-up complete
    jobhunt calendar-link <fid> <event_id>   record the GCal event id for a follow-up
    jobhunt ics [<app_id>]           write follow-ups as an .ics file
    jobhunt export                   diffable JSON snapshot of the tracker
    jobhunt init                     sanity-check setup (facts, rubric, db)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

from . import config, facts, fetch, ics, tracker
from .rubric import load_rubric


def _slugify(*parts: str) -> str:
    text = "-".join(parts).lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return f"{date.today().isoformat()}-{text[:60]}"


def _read_posting(args) -> tuple[str, str]:
    """Returns (raw_text, url)."""
    if args.file:
        return Path(args.file).read_text(), args.url or f"file://{args.file}"
    if not args.url:
        sys.exit("Provide a URL or --file <path>.")
    return fetch.fetch_posting(args.url), args.url


def _score_pipeline(args):
    """Shared fetch -> parse -> score stage. Returns (posting, report, rubric, fact_base)."""
    from .parse import parse_posting
    from .score import assess, compute_verdict

    rub = load_rubric()
    fact_base = facts.load_fact_base()
    todo = fact_base.count("TODO")
    if todo:
        print(f"⚠️  fact base still contains {todo} TODO placeholders — "
              "scoring and generation will be unreliable until they're filled in.")

    print(f"Fetching posting…")
    raw, url = _read_posting(args)
    print(f"Parsing ({len(raw)} chars)…")
    posting = parse_posting(raw, url)
    print(f"Scoring {posting.title} @ {posting.company} against rubric…")
    assessment = assess(posting, rub, fact_base)
    report = compute_verdict(assessment, rub)
    return posting, report, rub, fact_base, url


def cmd_score(args):
    from .score import render_report

    posting, report, _, _, _ = _score_pipeline(args)
    print("\n" + render_report(posting, report))


def cmd_apply(args):
    from .generate import generate_cover_letter, generate_resume
    from .score import render_report

    posting, report, rub, fact_base, url = _score_pipeline(args)
    report_md = render_report(posting, report)
    print("\n" + report_md)

    slug = _slugify(posting.company, posting.title)
    out_dir = config.APPLICATIONS_DIR / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "posting.json").write_text(posting.model_dump_json(indent=2))
    (out_dir / "fit_report.md").write_text(report_md)

    generated = False
    if report.verdict in ("apply", "stretch") or args.force:
        print("Generating cover letter (with grounding check)…")
        letter, letter_grounding = generate_cover_letter(posting, report, fact_base)
        (out_dir / "cover_letter.md").write_text(letter + "\n")

        print("Generating resume variant (with grounding check)…")
        resume, resume_grounding = generate_resume(posting, report, fact_base)
        (out_dir / "resume.md").write_text(resume + "\n")
        generated = True

        for name, grounding in (("cover letter", letter_grounding),
                                ("resume", resume_grounding)):
            if grounding.ungrounded:
                print(f"\n🚨 {name}: claims STILL ungrounded after repair — review before sending:")
                for claim in grounding.ungrounded:
                    print(f"   - {claim.claim} ({claim.note})")
    else:
        print(f"Verdict is '{report.verdict}' — skipping material generation "
              "(re-run with --force to generate anyway).")

    conn = tracker.connect()
    app_id = tracker.add_application(
        conn,
        company=posting.company,
        title=posting.title,
        url=url,
        slug=slug,
        verdict=report.verdict,
        score=report.score,
        posting_json=posting.model_dump_json(),
        fit_report_md=report_md,
        notes=args.notes or "",
    )
    followups = tracker.schedule_followups(conn, app_id, rub.followup_days)

    print(f"\n📋 Tracked as application #{app_id} ({slug})")
    print(f"   Artifacts: {out_dir}/")
    for fid, due in followups:
        print(f"   Follow-up #{fid} due {due}")
    if generated:
        print("\nNext steps:")
        print(f"   1. Review {out_dir}/cover_letter.md and resume.md")
        print(f"   2. After submitting: jobhunt status {app_id} applied")
        print(f"   3. Push follow-ups to Google Calendar (apply skill does this), "
              f"or: jobhunt ics {app_id}")


def cmd_list(args):
    conn = tracker.connect()
    rows = tracker.list_applications(conn, args.status)
    if not rows:
        print("No applications tracked yet.")
        return
    print(f"{'id':>4}  {'status':<12} {'verdict':<8} {'score':>5}  company / title")
    for r in rows:
        print(f"{r['id']:>4}  {r['status']:<12} {r['verdict'] or '-':<8} "
              f"{r['score'] if r['score'] is not None else '':>5}  "
              f"{r['company']} — {r['title']}")


def cmd_show(args):
    conn = tracker.connect()
    row = tracker.get_application(conn, args.id)
    print(f"#{row['id']} {row['company']} — {row['title']}")
    print(f"status: {row['status']}   verdict: {row['verdict']}   score: {row['score']}")
    print(f"url: {row['url']}")
    print(f"created: {row['created_at']}   artifacts: applications/{row['slug']}/")
    if row["notes"]:
        print(f"notes: {row['notes']}")
    fups = tracker.list_followups(conn, due_only=False, application_id=args.id)
    for f in fups:
        state = "done" if f["done"] else "open"
        cal = f" (gcal: {f['calendar_event_id']})" if f["calendar_event_id"] else ""
        print(f"  follow-up #{f['id']}: {f['due_date']} [{state}]{cal}")
    print("\n" + (row["fit_report_md"] or ""))


def cmd_status(args):
    conn = tracker.connect()
    tracker.get_application(conn, args.id)  # raises if missing
    tracker.set_status(conn, args.id, args.new_status)
    print(f"#{args.id} -> {args.new_status}")


def cmd_followups(args):
    conn = tracker.connect()
    rows = tracker.list_followups(conn, due_only=not args.all)
    if not rows:
        print("Nothing due." if not args.all else "No follow-ups.")
        return
    for f in rows:
        state = "done" if f["done"] else "open"
        print(f"#{f['id']:>3} due {f['due_date']} [{state}] — "
              f"{f['company']} / {f['title']} (app status: {f['app_status']})")


def cmd_done(args):
    conn = tracker.connect()
    tracker.mark_followup_done(conn, args.followup_id)
    print(f"Follow-up #{args.followup_id} marked done.")


def cmd_calendar_link(args):
    conn = tracker.connect()
    tracker.set_calendar_event(conn, args.followup_id, args.event_id)
    print(f"Follow-up #{args.followup_id} linked to calendar event {args.event_id}.")


def cmd_ics(args):
    conn = tracker.connect()
    rows = tracker.list_followups(conn, due_only=False, application_id=args.id)
    rows = [r for r in rows if not r["done"]]
    if not rows:
        print("No open follow-ups to export.")
        return
    events = [
        {
            "uid": f"followup-{r['id']}",
            "date": r["due_date"],
            "summary": f"Follow up: {r['company']} — {r['title']}",
            "description": f"jobhunt follow-up #{r['id']} (application status: {r['app_status']})",
        }
        for r in rows
    ]
    out = config.DATA_DIR / ("followups.ics" if args.id is None else f"followups-app{args.id}.ics")
    out.write_text(ics.build_ics(events))
    print(f"Wrote {len(events)} event(s) to {out}")


def cmd_export(args):
    conn = tracker.connect()
    out = config.DATA_DIR / "tracker.json"
    out.write_text(tracker.export_json(conn) + "\n")
    print(f"Wrote {out}")


def cmd_init(args):
    problems = []
    try:
        rub = load_rubric()
        print(f"✅ rubric: {len(rub.hard_gates)} gates, {len(rub.dimensions)} dimensions "
              f"(weights sum {rub.total_weight}), follow-ups at +{rub.followup_days} days")
    except Exception as exc:
        problems.append(f"rubric: {exc}")
    try:
        todo = facts.placeholder_count()
        if todo:
            print(f"⚠️  fact base: {todo} TODO placeholders remain — fill in facts/ before real use")
        else:
            print("✅ fact base: no placeholders")
    except Exception as exc:
        problems.append(f"facts: {exc}")
    tracker.connect()
    print(f"✅ tracker db: {config.DB_PATH}")
    import os
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("⚠️  ANTHROPIC_API_KEY not set — the SDK will fall back to other "
              "credentials (ant auth profile) if configured.")
    for p in problems:
        print(f"❌ {p}")
    sys.exit(1 if problems else 0)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="jobhunt", description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("apply", help="full pipeline: score, generate, track")
    p.add_argument("url", nargs="?", help="job posting URL")
    p.add_argument("--file", help="read posting text from a file instead of fetching")
    p.add_argument("--notes", help="free-form note stored with the tracker entry")
    p.add_argument("--force", action="store_true",
                   help="generate materials even on skip/no-go verdicts")
    p.set_defaults(func=cmd_apply)

    p = sub.add_parser("score", help="score only, no tracker entry")
    p.add_argument("url", nargs="?")
    p.add_argument("--file")
    p.set_defaults(func=cmd_score)

    p = sub.add_parser("list", help="list tracked applications")
    p.add_argument("--status", choices=tracker.STATUSES)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", help="show one application")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("status", help="update an application's status")
    p.add_argument("id", type=int)
    p.add_argument("new_status", choices=tracker.STATUSES)
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("followups", help="list due follow-ups")
    p.add_argument("--all", action="store_true", help="include future and done items")
    p.set_defaults(func=cmd_followups)

    p = sub.add_parser("done", help="mark a follow-up complete")
    p.add_argument("followup_id", type=int)
    p.set_defaults(func=cmd_done)

    p = sub.add_parser("calendar-link", help="record a Google Calendar event id")
    p.add_argument("followup_id", type=int)
    p.add_argument("event_id")
    p.set_defaults(func=cmd_calendar_link)

    p = sub.add_parser("ics", help="export open follow-ups as .ics")
    p.add_argument("id", type=int, nargs="?", help="limit to one application")
    p.set_defaults(func=cmd_ics)

    p = sub.add_parser("export", help="diffable JSON snapshot of the tracker")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("init", help="sanity-check rubric, facts, db, credentials")
    p.set_defaults(func=cmd_init)

    args = parser.parse_args(argv)
    try:
        args.func(args)
    except fetch.FetchError as exc:
        sys.exit(f"❌ {exc}")
    except KeyError as exc:
        sys.exit(f"❌ {exc}")


if __name__ == "__main__":
    main()
