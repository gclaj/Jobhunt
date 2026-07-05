"""Persistent application tracker (SQLite), with follow-up scheduling."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable, Optional

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    company TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT,
    slug TEXT,
    status TEXT NOT NULL DEFAULT 'assessed',
    verdict TEXT,
    score REAL,
    posting_json TEXT,
    fit_report_md TEXT,
    notes TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS followups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL REFERENCES applications(id),
    due_date TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'follow-up',
    done INTEGER NOT NULL DEFAULT 0,
    calendar_event_id TEXT
);
"""

# status lifecycle (free-form, but these are the expected values)
STATUSES = [
    "assessed",     # scored, materials maybe generated, not yet sent
    "applied",      # application submitted
    "interviewing",
    "offer",
    "rejected",
    "withdrawn",
    "skipped",      # decided not to apply
]


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    db_path = db_path or config.DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def add_application(
    conn: sqlite3.Connection,
    *,
    company: str,
    title: str,
    url: str,
    slug: str,
    verdict: str,
    score: float,
    posting_json: str,
    fit_report_md: str,
    notes: str = "",
) -> int:
    cur = conn.execute(
        """INSERT INTO applications
           (created_at, company, title, url, slug, status, verdict, score,
            posting_json, fit_report_md, notes)
           VALUES (?, ?, ?, ?, ?, 'assessed', ?, ?, ?, ?, ?)""",
        (
            datetime.now().isoformat(timespec="seconds"),
            company, title, url, slug, verdict, score,
            posting_json, fit_report_md, notes,
        ),
    )
    conn.commit()
    return cur.lastrowid


def schedule_followups(
    conn: sqlite3.Connection,
    application_id: int,
    days: Iterable[int],
    start: Optional[date] = None,
) -> list[tuple[int, str]]:
    """Create follow-up rows offset from `start` (default today).
    Returns [(followup_id, due_date_iso), ...]."""
    start = start or date.today()
    created = []
    for offset in days:
        due = (start + timedelta(days=offset)).isoformat()
        cur = conn.execute(
            "INSERT INTO followups (application_id, due_date) VALUES (?, ?)",
            (application_id, due),
        )
        created.append((cur.lastrowid, due))
    conn.commit()
    return created


def set_status(conn: sqlite3.Connection, application_id: int, status: str) -> None:
    conn.execute(
        "UPDATE applications SET status = ? WHERE id = ?", (status, application_id)
    )
    conn.commit()


def get_application(conn: sqlite3.Connection, application_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM applications WHERE id = ?", (application_id,)
    ).fetchone()
    if row is None:
        raise KeyError(f"No application with id {application_id}")
    return row


def list_applications(
    conn: sqlite3.Connection, status: Optional[str] = None
) -> list[sqlite3.Row]:
    if status:
        return conn.execute(
            "SELECT * FROM applications WHERE status = ? ORDER BY id DESC", (status,)
        ).fetchall()
    return conn.execute("SELECT * FROM applications ORDER BY id DESC").fetchall()


def list_followups(
    conn: sqlite3.Connection, *, due_only: bool = True, application_id: Optional[int] = None
) -> list[sqlite3.Row]:
    query = """SELECT f.*, a.company, a.title, a.status AS app_status
               FROM followups f JOIN applications a ON a.id = f.application_id
               WHERE 1=1"""
    params: list = []
    if due_only:
        query += " AND f.done = 0 AND f.due_date <= ?"
        params.append(date.today().isoformat())
    if application_id is not None:
        query += " AND f.application_id = ?"
        params.append(application_id)
    query += " ORDER BY f.due_date"
    return conn.execute(query, params).fetchall()


def mark_followup_done(conn: sqlite3.Connection, followup_id: int) -> None:
    conn.execute("UPDATE followups SET done = 1 WHERE id = ?", (followup_id,))
    conn.commit()


def set_calendar_event(
    conn: sqlite3.Connection, followup_id: int, event_id: str
) -> None:
    conn.execute(
        "UPDATE followups SET calendar_event_id = ? WHERE id = ?",
        (event_id, followup_id),
    )
    conn.commit()


def export_json(conn: sqlite3.Connection) -> str:
    """Diffable JSON snapshot of the whole tracker (for committing to git)."""
    apps = [dict(r) for r in conn.execute("SELECT * FROM applications ORDER BY id")]
    followups = [dict(r) for r in conn.execute("SELECT * FROM followups ORDER BY id")]
    for app in apps:
        app.pop("posting_json", None)
        app.pop("fit_report_md", None)
    return json.dumps({"applications": apps, "followups": followups}, indent=2)
