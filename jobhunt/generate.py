"""Generate a tailored cover letter and resume variant, grounded in the fact
base, with an automated fabrication check and one repair pass."""

from __future__ import annotations

from typing import List, Literal

from pydantic import BaseModel

from . import llm
from .parse import JobPosting
from .score import FitReport

GROUNDING_RULES = """Grounding rules (non-negotiable):
- Every factual claim about the candidate (roles, numbers, skills, projects,
  certifications, outcomes) must come from the fact base verbatim or as a
  faithful paraphrase.
- If the fact base lacks material for a point, leave the point out. Never
  approximate, round up, or invent.
- Do not claim enthusiasm for things the fact base contradicts."""

LETTER_SYSTEM = """You write sharp, honest, specific cover letters for the
candidate described in the fact base below. Voice: direct, concrete, zero
boilerplate ("I am excited to apply" is banned). Length: 250-350 words.
Structure: hook tied to the specific company/role, 2-3 evidence-backed reasons
the candidate fits, an honest acknowledgment of any real gap (framed with the
fit report's recommendation), and a plain closing.

Where relevant to the role, the candidate's own agentic pipeline (see
ai_artifacts in the fact base) is a legitimate proof point for AI-adoption
credibility — use it when the fit report's angle calls for it.

{grounding}

<fact_base>
{facts}
</fact_base>"""

RESUME_SYSTEM = """You produce a tailored one-to-two-page resume variant in
Markdown for the candidate. You may ONLY select, reorder, and lightly rephrase
content from the master resume and fact base below — tailor emphasis to the
role by choosing which bullets lead. Keep all numbers exactly as written. Keep
the standard sections (Summary, Experience, Certifications, Education) plus any
section from the master resume that helps this application.

{grounding}

<fact_base>
{facts}
</fact_base>"""

VERIFY_SYSTEM = """You are a fact-checker. Compare the document against the
fact base. Extract every substantive factual claim about the candidate and
mark whether the fact base supports it. A claim is UNGROUNDED if it states or
implies something about the candidate's history, skills, credentials, or
numbers that the fact base does not contain. Stylistic phrasing and claims
about the company/role (not the candidate) are exempt.

<fact_base>
{facts}
</fact_base>"""


class Claim(BaseModel):
    claim: str
    status: Literal["grounded", "ungrounded"]
    note: str


class GroundingReport(BaseModel):
    claims: List[Claim]

    @property
    def ungrounded(self) -> List[Claim]:
        return [c for c in self.claims if c.status == "ungrounded"]


def _context(posting: JobPosting, report: FitReport) -> str:
    return (
        "Job posting:\n" + posting.model_dump_json(indent=2) + "\n\n"
        "Fit report (use the angle and mismatch recommendations):\n"
        + report.model_dump_json(indent=2)
    )


def _verify(document: str, fact_base: str) -> GroundingReport:
    return llm.parse(
        VERIFY_SYSTEM.format(facts=fact_base),
        "Document to check:\n\n" + document,
        GroundingReport,
    )


def _generate_checked(system: str, user: str, fact_base: str) -> tuple[str, GroundingReport]:
    """Generate, verify grounding, repair once if needed."""
    document = llm.complete(system, user)
    grounding = _verify(document, fact_base)
    if grounding.ungrounded:
        repair_user = (
            user
            + "\n\nYour previous draft contained claims the fact base does not "
            "support. Rewrite it without them (drop or replace with grounded "
            "material):\n"
            + "\n".join(f"- {c.claim}: {c.note}" for c in grounding.ungrounded)
            + "\n\nPrevious draft:\n\n"
            + document
        )
        document = llm.complete(system, repair_user)
        grounding = _verify(document, fact_base)
    return document, grounding


def generate_cover_letter(
    posting: JobPosting, report: FitReport, fact_base: str
) -> tuple[str, GroundingReport]:
    system = LETTER_SYSTEM.format(grounding=GROUNDING_RULES, facts=fact_base)
    return _generate_checked(system, "Write the cover letter.\n\n" + _context(posting, report), fact_base)


def generate_resume(
    posting: JobPosting, report: FitReport, fact_base: str
) -> tuple[str, GroundingReport]:
    system = RESUME_SYSTEM.format(grounding=GROUNDING_RULES, facts=fact_base)
    return _generate_checked(system, "Produce the tailored resume variant.\n\n" + _context(posting, report), fact_base)
