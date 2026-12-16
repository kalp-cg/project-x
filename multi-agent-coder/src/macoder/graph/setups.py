"""The five setups from the evaluation plan."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Setup:
    key: str
    description: str
    single_call: bool = False
    planner: bool = True
    rag: bool = True
    reviewer: bool = True


SETUPS: dict[str, Setup] = {
    s.key: s
    for s in [
        Setup("single", "One LLM call with the task and repo files, no tools. The baseline.", single_call=True,
              planner=False, rag=False, reviewer=False),
        Setup("no-planner", "Coder, tester and reviewer; no planner. Does planning help?", planner=False),
        Setup("full", "Planner, coder, tester and reviewer, with MCP tools and internal RAG. The main result."),
        Setup("no-rag", "Full system without the internal documents. Does RAG help?", rag=False),
        Setup("no-reviewer", "Full system without the reviewer. Does review catch real errors?", reviewer=False),
    ]
}


def parse_setups(spec: str) -> list[Setup]:
    keys = [k.strip() for k in spec.split(",") if k.strip()]
    unknown = [k for k in keys if k not in SETUPS]
    if unknown:
        raise ValueError(f"unknown setups {unknown}; choose from {', '.join(SETUPS)}")
    return [SETUPS[k] for k in keys]
