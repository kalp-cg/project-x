"""The experiment setups from the project plan, plus one with the failure fixes switched on."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Variant:
    key: str
    name: str
    description: str
    single_call: bool = False
    planner: bool = False
    max_retries: int = 0
    guards: bool = False   # syntax guard on edits + repeated-call guard


VARIANTS: dict[str, Variant] = {
    v.key: v
    for v in [
        Variant("A", "single-call", "One LLM call with the issue and repo files, no tools.", single_call=True),
        Variant("B", "agent", "Coder with tools, then one test run. No planner."),
        Variant("C", "agent+planner", "Planner, coder, then one test run.", planner=True),
        Variant("D", "agent+planner+retries", "Planner, coder, and up to 2 test-feedback retries.",
                planner=True, max_retries=2),
        Variant("E", "D+guards", "D plus a syntax check on edits and a repeated-call guard.",
                planner=True, max_retries=2, guards=True),
    ]
}


def parse_variants(spec: str) -> list[Variant]:
    keys = [k.strip().upper() for k in spec.split(",") if k.strip()]
    unknown = [k for k in keys if k not in VARIANTS]
    if unknown:
        raise ValueError(f"unknown variants {unknown}; choose from {', '.join(VARIANTS)}")
    return [VARIANTS[k] for k in keys]
