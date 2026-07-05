"""Paths and settings. Everything is rooted at the repo directory so the
tracker, artifacts, and fact base live alongside the code and can be
version-controlled."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("JOBHUNT_HOME", Path(__file__).resolve().parent.parent))

FACTS_DIR = ROOT / "facts"
RUBRIC_PATH = ROOT / "rubric.yaml"
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "tracker.db"
APPLICATIONS_DIR = ROOT / "applications"

MODEL = os.environ.get("JOBHUNT_MODEL", "claude-opus-4-8")

# Fallback if rubric.yaml has no settings.followup_days
DEFAULT_FOLLOWUP_DAYS = [5, 12]
