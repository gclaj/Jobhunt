from pathlib import Path

import pytest

from jobhunt.rubric import load_rubric

REPO_RUBRIC = Path(__file__).resolve().parent.parent / "rubric.yaml"


def test_repo_rubric_loads():
    rub = load_rubric(REPO_RUBRIC)
    assert rub.hard_gates, "expected at least one hard gate"
    assert rub.total_weight == 100
    assert rub.thresholds["apply"] > rub.thresholds["stretch"]
    assert all(days > 0 for days in rub.followup_days)


def test_invalid_thresholds_rejected(tmp_path):
    bad = tmp_path / "rubric.yaml"
    bad.write_text(
        """
dimensions:
  - {id: a, name: A, weight: 10, description: x}
thresholds:
  apply: 40
  stretch: 60
"""
    )
    with pytest.raises(ValueError):
        load_rubric(bad)


def test_missing_dimensions_rejected(tmp_path):
    bad = tmp_path / "rubric.yaml"
    bad.write_text("thresholds: {apply: 70, stretch: 50}\n")
    with pytest.raises(ValueError):
        load_rubric(bad)
