import json
from datetime import date, timedelta

from jobhunt import tracker


def make_conn(tmp_path):
    return tracker.connect(tmp_path / "tracker.db")


def add_app(conn, **overrides):
    kwargs = dict(
        company="Acme", title="AI Strategist", url="https://example.com/job",
        slug="2026-07-05-acme-ai-strategist", verdict="apply", score=82.5,
        posting_json="{}", fit_report_md="# report",
    )
    kwargs.update(overrides)
    return tracker.add_application(conn, **kwargs)


def test_add_and_get(tmp_path):
    conn = make_conn(tmp_path)
    app_id = add_app(conn)
    row = tracker.get_application(conn, app_id)
    assert row["company"] == "Acme"
    assert row["status"] == "assessed"


def test_status_lifecycle(tmp_path):
    conn = make_conn(tmp_path)
    app_id = add_app(conn)
    tracker.set_status(conn, app_id, "applied")
    assert tracker.get_application(conn, app_id)["status"] == "applied"
    assert len(tracker.list_applications(conn, "applied")) == 1
    assert tracker.list_applications(conn, "rejected") == []


def test_followups_due_filter(tmp_path):
    conn = make_conn(tmp_path)
    app_id = add_app(conn)
    start = date.today() - timedelta(days=10)
    created = tracker.schedule_followups(conn, app_id, [5, 12], start=start)
    assert len(created) == 2

    due = tracker.list_followups(conn)  # due_only=True
    assert len(due) == 1  # +5 is past due, +12 is in the future
    assert due[0]["due_date"] == (start + timedelta(days=5)).isoformat()

    tracker.mark_followup_done(conn, due[0]["id"])
    assert tracker.list_followups(conn) == []


def test_calendar_link_and_export(tmp_path):
    conn = make_conn(tmp_path)
    app_id = add_app(conn)
    (fid, _), = tracker.schedule_followups(conn, app_id, [7])
    tracker.set_calendar_event(conn, fid, "gcal-event-123")

    data = json.loads(tracker.export_json(conn))
    assert data["followups"][0]["calendar_event_id"] == "gcal-event-123"
    # bulky fields are excluded from the diffable export
    assert "posting_json" not in data["applications"][0]
