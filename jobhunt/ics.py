"""Export follow-ups as iCalendar all-day events (fallback / complement to the
Google Calendar MCP push done by the Claude Code apply skill)."""

from __future__ import annotations

from datetime import date, datetime


def build_ics(events: list[dict]) -> str:
    """events: [{"uid": str, "date": "YYYY-MM-DD", "summary": str, "description": str}]"""
    stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//jobhunt//application follow-ups//EN",
        "CALSCALE:GREGORIAN",
    ]
    for ev in events:
        day = date.fromisoformat(ev["date"])
        lines += [
            "BEGIN:VEVENT",
            f"UID:{ev['uid']}@jobhunt",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{day.strftime('%Y%m%d')}",
            f"SUMMARY:{_escape(ev['summary'])}",
            f"DESCRIPTION:{_escape(ev.get('description', ''))}",
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            "DESCRIPTION:Follow up",
            "TRIGGER:PT9H",
            "END:VALARM",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def _escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    )
