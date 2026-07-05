"""Load the canonical fact base."""

from __future__ import annotations

from pathlib import Path

from . import config


class FactBaseError(RuntimeError):
    pass


def load_fact_base(facts_dir: Path | None = None) -> str:
    """Concatenate every fact file into one context block."""
    facts_dir = facts_dir or config.FACTS_DIR
    parts = []
    for path in sorted(facts_dir.glob("*")):
        if path.name == "README.md" or path.is_dir():
            continue
        if path.suffix in (".yaml", ".yml", ".md", ".txt"):
            parts.append(f"===== {path.name} =====\n{path.read_text().strip()}")
    if not parts:
        raise FactBaseError(f"No fact files found in {facts_dir}")
    return "\n\n".join(parts)


def placeholder_count(facts_dir: Path | None = None) -> int:
    """How many TODO placeholders remain in the fact base."""
    return load_fact_base(facts_dir).count("TODO")
