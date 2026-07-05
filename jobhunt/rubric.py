"""Load and validate rubric.yaml."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List

import yaml

from . import config


@dataclass
class Rubric:
    hard_gates: List[dict]
    dimensions: List[dict]
    honest_mismatches: dict
    thresholds: dict
    settings: dict = field(default_factory=dict)
    raw_yaml: str = ""

    @property
    def total_weight(self) -> float:
        return sum(d["weight"] for d in self.dimensions)

    @property
    def followup_days(self) -> List[int]:
        return list(self.settings.get("followup_days", config.DEFAULT_FOLLOWUP_DAYS))


def load_rubric(path: Path | None = None) -> Rubric:
    path = path or config.RUBRIC_PATH
    raw = path.read_text()
    data = yaml.safe_load(raw)
    rubric = Rubric(
        hard_gates=data.get("hard_gates", []),
        dimensions=data.get("dimensions", []),
        honest_mismatches=data.get("honest_mismatches", {}),
        thresholds=data.get("thresholds", {}),
        settings=data.get("settings", {}),
        raw_yaml=raw,
    )
    if not rubric.dimensions:
        raise ValueError(f"{path}: rubric has no dimensions")
    if rubric.total_weight <= 0:
        raise ValueError(f"{path}: dimension weights must sum to a positive number")
    for key in ("apply", "stretch"):
        if key not in rubric.thresholds:
            raise ValueError(f"{path}: thresholds.{key} missing")
    if rubric.thresholds["apply"] <= rubric.thresholds["stretch"]:
        raise ValueError(f"{path}: thresholds.apply must exceed thresholds.stretch")
    return rubric
