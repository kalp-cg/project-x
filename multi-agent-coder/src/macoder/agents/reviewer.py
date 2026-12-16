"""Reviewer: checks the patch against the task, the project rules and the test results."""
from __future__ import annotations

import json

from . import prompts
from .base import AgentContext, run_tool_loop


async def review(ctx: AgentContext, test_report: str, tests_passed: bool) -> dict:
    system = prompts.REVIEWER if ctx.use_docs else prompts.REVIEWER_NO_DOCS
    messages = [{"role": "user", "content": prompts.review_prompt(ctx.task.issue, ctx.ws.diff(), test_report, tests_passed)}]
    text = await run_tool_loop(ctx, "reviewer", system, messages, output_schema=prompts.REVIEW_SCHEMA)
    try:
        verdict = json.loads(text)
        if verdict.get("verdict") not in ("approve", "revise"):
            raise ValueError
    except (json.JSONDecodeError, ValueError, AttributeError):
        verdict = {"verdict": "revise", "reasons": ["Reviewer output was not valid JSON."], "citations": []}
    return verdict
