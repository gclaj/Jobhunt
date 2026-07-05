"""Parse raw posting text into a structured JobPosting via Claude."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel

from . import llm

PARSE_SYSTEM = """You extract structured data from job postings.
Rules:
- Extract only what the posting states; never infer or embellish.
- Separate genuine requirements ("must", "required", "X+ years") from
  nice-to-haves ("preferred", "bonus", "a plus").
- Under required_credentials list only certifications/licenses/clearances the
  posting makes mandatory, not preferred ones.
- If a field is absent, use null or an empty list."""


class JobPosting(BaseModel):
    company: str
    title: str
    location: Optional[str] = None
    remote_policy: Optional[str] = None
    employment_type: Optional[str] = None
    salary_range: Optional[str] = None
    summary: str
    responsibilities: List[str] = []
    requirements: List[str] = []
    nice_to_haves: List[str] = []
    required_credentials: List[str] = []
    keywords: List[str] = []
    application_deadline: Optional[str] = None


def parse_posting(raw_text: str, url: str) -> JobPosting:
    user = f"Source URL: {url}\n\nJob posting text:\n\n{raw_text[:60000]}"
    return llm.parse(PARSE_SYSTEM, user, JobPosting)
