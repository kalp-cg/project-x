"""The shared graph state. Kept small on purpose: task progress, not conversation history."""
from __future__ import annotations

from typing import TypedDict


class TeamState(TypedDict, total=False):
    plan: str
    attempts: int          # coder turns so far
    test_rounds: int       # failed test runs sent back to the coder
    review_rounds: int     # revise verdicts sent back to the coder
    tests_passed: bool
    test_output: str
    test_report: str
    review: dict           # {"verdict", "reasons", "citations"}
    summary: str
    stop_reason: str       # approved | tests_passed | tests_failed | review_rejected | max_steps | max_cost | timeout
