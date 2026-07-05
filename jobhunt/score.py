"""Score a parsed posting against the rubric and fact base.

The model produces per-gate verdicts, per-dimension scores, and honest-mismatch
flags with evidence. The final verdict is computed deterministically in Python
so a gate failure can never be argued away by a high weighted score.
"""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel

from . import llm
from .parse import JobPosting
from .rubric import Rubric

SCORE_SYSTEM_TEMPLATE = """You are a rigorously honest job-fit assessor working
for the candidate. Your job is to protect their time: a flattering assessment
that leads to a doomed application is a failure.

Assess the posting strictly against the rubric and the candidate fact base
below. Rules:
- Every gate verdict, dimension score, and mismatch flag must cite concrete
  evidence from the posting and/or fact base.
- Use UNKNOWN for gates when the posting is genuinely ambiguous — do not guess
  in the candidate's favor.
- Score dimensions 0-10 on demonstrated evidence in the fact base, not on
  plausibility.
- Apply the honest_mismatches guidance seriously: name structural problems a
  hopeful read would gloss over.
- Score every dimension defined in the rubric, using its exact id.

<rubric>
{rubric}
</rubric>

<fact_base>
{facts}
</fact_base>"""


class GateResult(BaseModel):
    gate_id: str
    status: Literal["pass", "fail", "unknown"]
    evidence: str


class DimensionScore(BaseModel):
    dimension_id: str
    score: int  # 0-10
    rationale: str


class MismatchFlag(BaseModel):
    pattern_id: Optional[str] = None
    issue: str
    severity: Literal["low", "medium", "high"]
    recommendation: str


class FitAssessment(BaseModel):
    gates: List[GateResult]
    dimensions: List[DimensionScore]
    mismatches: List[MismatchFlag]
    angle: str  # the strongest honest pitch angle, if applying
    open_questions: List[str]


class FitReport(BaseModel):
    assessment: FitAssessment
    score: float  # 0-100 weighted
    verdict: Literal["apply", "stretch", "skip", "no-go"]
    verdict_reason: str


def assess(posting: JobPosting, rubric: Rubric, fact_base: str) -> FitAssessment:
    system = SCORE_SYSTEM_TEMPLATE.format(rubric=rubric.raw_yaml, facts=fact_base)
    user = "Assess this posting:\n\n" + posting.model_dump_json(indent=2)
    return llm.parse(system, user, FitAssessment)


def compute_verdict(assessment: FitAssessment, rubric: Rubric) -> FitReport:
    weights = {d["id"]: d["weight"] for d in rubric.dimensions}
    scored_weight = sum(weights.get(d.dimension_id, 0) for d in assessment.dimensions)
    if scored_weight <= 0:
        raise ValueError("Assessment scored no known rubric dimensions")
    weighted = sum(
        min(max(d.score, 0), 10) * weights.get(d.dimension_id, 0)
        for d in assessment.dimensions
    )
    score = round(weighted / scored_weight * 10, 1)

    failed = [g for g in assessment.gates if g.status == "fail"]
    unknown = [g for g in assessment.gates if g.status == "unknown"]

    if failed:
        verdict = "no-go"
        reason = "Hard gate failed: " + "; ".join(
            f"{g.gate_id} ({g.evidence})" for g in failed
        )
    elif score >= rubric.thresholds["apply"]:
        verdict = "apply"
        reason = f"Score {score} >= apply threshold {rubric.thresholds['apply']}"
    elif score >= rubric.thresholds["stretch"]:
        verdict = "stretch"
        reason = f"Score {score} in stretch band (>= {rubric.thresholds['stretch']})"
    else:
        verdict = "skip"
        reason = f"Score {score} below stretch threshold {rubric.thresholds['stretch']}"

    if unknown and verdict != "no-go":
        reason += ". Unresolved gates: " + ", ".join(g.gate_id for g in unknown)

    return FitReport(
        assessment=assessment, score=score, verdict=verdict, verdict_reason=reason
    )


def render_report(posting: JobPosting, report: FitReport) -> str:
    a = report.assessment
    lines = [
        f"# Fit report — {posting.title} @ {posting.company}",
        "",
        f"**Verdict: {report.verdict.upper()}** — score {report.score}/100",
        "",
        report.verdict_reason,
        "",
        "## Hard gates",
        "",
    ]
    for g in a.gates:
        icon = {"pass": "✅", "fail": "❌", "unknown": "❓"}[g.status]
        lines.append(f"- {icon} `{g.gate_id}`: {g.evidence}")
    lines += ["", "## Dimensions", ""]
    for d in a.dimensions:
        lines.append(f"- `{d.dimension_id}`: **{d.score}/10** — {d.rationale}")
    if a.mismatches:
        lines += ["", "## Honest mismatches", ""]
        for m in a.mismatches:
            tag = f" ({m.pattern_id})" if m.pattern_id else ""
            lines.append(
                f"- **{m.severity.upper()}**{tag}: {m.issue}\n"
                f"  - Recommendation: {m.recommendation}"
            )
    lines += ["", "## Strongest honest angle", "", a.angle]
    if a.open_questions:
        lines += ["", "## Open questions", ""]
        lines += [f"- {q}" for q in a.open_questions]
    return "\n".join(lines) + "\n"
