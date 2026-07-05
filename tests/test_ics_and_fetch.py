from jobhunt.fetch import extract_text
from jobhunt.ics import build_ics


def test_ics_structure():
    out = build_ics([
        {"uid": "followup-1", "date": "2026-07-10",
         "summary": "Follow up: Acme — AI Strategist",
         "description": "line1\nline2, with comma"},
    ])
    assert out.startswith("BEGIN:VCALENDAR")
    assert "BEGIN:VEVENT" in out
    assert "DTSTART;VALUE=DATE:20260710" in out
    assert "UID:followup-1@jobhunt" in out
    # escaping
    assert "\\n" in out and "\\," in out
    assert out.rstrip("\r\n").endswith("END:VCALENDAR")


def test_extract_text_strips_chrome():
    html = """
    <html><head><script>var x = 1;</script><style>.a{}</style></head>
    <body>
      <nav>Home About</nav>
      <h1>Senior AI Strategist</h1>
      <p>We   are hiring.</p>


      <p>Requirements: 5+ years.</p>
      <footer>© Acme</footer>
    </body></html>
    """
    text = extract_text(html)
    assert "Senior AI Strategist" in text
    assert "We are hiring." in text
    assert "var x" not in text
    assert "Home About" not in text
    assert "\n\n\n" not in text
