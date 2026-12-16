"""Tester: writes a regression test, runs the tests, reports. The verdict comes from a real test run."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass

from ..grader import run_agent_tests
from . import prompts
from .base import AgentContext, run_tool_loop


@dataclass
class TestReport:
    passed: bool
    output: str
    report: str


async def test(ctx: AgentContext, write_tests: bool = True) -> TestReport:
    report = ""
    if write_tests:
        messages = [{"role": "user", "content": prompts.task_prompt(ctx.task.issue, ctx.task.agent_test_command)
                     + "\n\nThe coder says they have finished. Test the change."}]
        report = await run_tool_loop(ctx, "tester", prompts.TESTER, messages)
    # The routing decision never trusts a model's word: run the task's tests for real.
    result = await asyncio.to_thread(run_agent_tests, ctx.task, ctx.ws, ctx.sandbox, ctx.limits.test_timeout_s)
    ctx.trace.add("tester", "test", "task_tests", args={"command": ctx.task.agent_test_command},
                  output=result.output[-4000:], is_error=not result.ok, latency_ms=int(result.duration_s * 1000))
    return TestReport(result.ok, result.output[-6000:], report)
