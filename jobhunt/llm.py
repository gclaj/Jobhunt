"""Thin wrapper around the Anthropic SDK.

All calls use adaptive thinking. Structured calls go through
``client.messages.parse`` so responses are validated Pydantic objects.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Type, TypeVar

import anthropic
from pydantic import BaseModel

from . import config

T = TypeVar("T", bound=BaseModel)


@lru_cache(maxsize=1)
def get_client() -> anthropic.Anthropic:
    return anthropic.Anthropic()


def complete(system: str, user: str, max_tokens: int = 8000) -> str:
    """Free-form text completion (cover letters, resume variants)."""
    with get_client().messages.stream(
        model=config.MODEL,
        max_tokens=max_tokens,
        thinking={"type": "adaptive"},
        system=system,
        messages=[{"role": "user", "content": user}],
    ) as stream:
        message = stream.get_final_message()
    return "".join(b.text for b in message.content if b.type == "text").strip()


def parse(system: str, user: str, output_model: Type[T], max_tokens: int = 16000) -> T:
    """Structured completion validated against a Pydantic model."""
    response = get_client().messages.parse(
        model=config.MODEL,
        max_tokens=max_tokens,
        thinking={"type": "adaptive"},
        system=system,
        messages=[{"role": "user", "content": user}],
        output_format=output_model,
    )
    if response.parsed_output is None:
        raise RuntimeError(
            f"Model did not return valid {output_model.__name__} "
            f"(stop_reason={response.stop_reason})"
        )
    return response.parsed_output
