from pathlib import Path

from jobhunt.rubric import load_rubric
from jobhunt.score import DimensionScore, FitAssessment, GateResult, compute_verdict

RUBRIC = load_rubric(Path(__file__).resolve().parent.parent / "rubric.yaml")


def make_assessment(gate_status="pass", scores=None):
    scores = scores if scores is not None else {d["id"]: 8 for d in RUBRIC.dimensions}
    return FitAssessment(
        gates=[
            GateResult(gate_id=g["id"], status=gate_status, evidence="test")
            for g in RUBRIC.hard_gates
        ],
        dimensions=[
            DimensionScore(dimension_id=k, score=v, rationale="test")
            for k, v in scores.items()
        ],
        mismatches=[],
        angle="test angle",
        open_questions=[],
    )


def test_gate_failure_forces_no_go_despite_high_score():
    assessment = make_assessment(gate_status="fail",
                                 scores={d["id"]: 10 for d in RUBRIC.dimensions})
    report = compute_verdict(assessment, RUBRIC)
    assert report.verdict == "no-go"
    assert report.score == 100.0


def test_high_score_apply():
    report = compute_verdict(make_assessment(), RUBRIC)
    assert report.score == 80.0
    assert report.verdict == "apply"


def test_mid_score_stretch():
    scores = {d["id"]: 6 for d in RUBRIC.dimensions}
    report = compute_verdict(make_assessment(scores=scores), RUBRIC)
    assert report.verdict == "stretch"


def test_low_score_skip():
    scores = {d["id"]: 3 for d in RUBRIC.dimensions}
    report = compute_verdict(make_assessment(scores=scores), RUBRIC)
    assert report.verdict == "skip"


def test_unknown_gates_noted_but_not_blocking():
    report = compute_verdict(make_assessment(gate_status="unknown"), RUBRIC)
    assert report.verdict == "apply"
    assert "Unresolved gates" in report.verdict_reason
