"""Per-task limits on tool calls, spend and wall-clock time."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from .config import Limits


class BudgetExceeded(RuntimeError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass
class Budget:
    limits: Limits
    steps: int = 0
    llm_calls: int = 0
    cost_usd: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    started: float = field(default_factory=time.monotonic)

    @property
    def elapsed_s(self) -> float:
        return time.monotonic() - self.started

    def check(self) -> None:
        if self.steps >= self.limits.max_steps:
            raise BudgetExceeded("max_steps")
        if self.cost_usd >= self.limits.max_cost_usd:
            raise BudgetExceeded("max_cost")
        if self.elapsed_s >= self.limits.timeout_s:
            raise BudgetExceeded("timeout")

    def charge_llm(self, cost: float, input_tokens: int, output_tokens: int) -> None:
        self.llm_calls += 1
        self.cost_usd += cost
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens

    def charge_step(self) -> None:
        self.steps += 1
