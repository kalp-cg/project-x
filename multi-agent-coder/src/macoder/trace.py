"""An in-memory record of everything the agent did, persisted after the run."""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Step:
    idx: int
    role: str            # planner | coder | tester | reviewer | baseline | system
    kind: str            # llm | tool | test | note
    name: str
    args: dict[str, Any] = field(default_factory=dict)
    output: str = ""
    is_error: bool = False
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    model: str = ""
    server: str = ""     # MCP server that ran the tool
    ts: float = field(default_factory=time.time)


class Trace:
    def __init__(self) -> None:
        self.steps: list[Step] = []

    def add(self, role: str, kind: str, name: str, **fields: Any) -> Step:
        step = Step(idx=len(self.steps), role=role, kind=kind, name=name, **fields)
        self.steps.append(step)
        return step

    def tool_calls(self) -> list[Step]:
        return [s for s in self.steps if s.kind == "tool"]

    def as_dicts(self) -> list[dict[str, Any]]:
        return [asdict(s) for s in self.steps]
