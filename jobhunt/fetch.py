"""Fetch a job posting URL and reduce it to clean text."""

from __future__ import annotations

import re

import httpx
from bs4 import BeautifulSoup

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)

MIN_USEFUL_CHARS = 400


class FetchError(RuntimeError):
    pass


def fetch_posting(url: str) -> str:
    try:
        response = httpx.get(
            url,
            headers={"User-Agent": USER_AGENT, "Accept-Language": "en"},
            follow_redirects=True,
            timeout=30,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise FetchError(
            f"Could not fetch {url}: {exc}\n"
            "Many job boards block scripted access. Save the posting text to a "
            "file and re-run with --file <path>."
        ) from exc

    text = extract_text(response.text)
    if len(text) < MIN_USEFUL_CHARS:
        raise FetchError(
            f"Fetched {url} but extracted only {len(text)} characters — the page "
            "is probably JavaScript-rendered. Save the posting text to a file and "
            "re-run with --file <path>."
        )
    return text


def extract_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav", "svg"]):
        tag.decompose()
    text = soup.get_text("\n")
    # collapse whitespace but keep paragraph structure
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    text = "\n".join(line for line in lines if line)
    return re.sub(r"\n{3,}", "\n\n", text)
