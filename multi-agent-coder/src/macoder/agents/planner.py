"""Planner: reads the task, consults the project rules, and splits the work into owned steps."""
from __future__ import annotations

from . import prompts
from .base import AgentContext, run_tool_loop


async def plan(ctx: AgentContext) -> str:
    system = prompts.PLANNER if ctx.use_docs else prompts.PLANNER_NO_DOCS
    messages = [{"role": "user", "content": prompts.task_prompt(ctx.task.issue, ctx.task.agent_test_command)}]
    return await run_tool_loop(ctx, "planner", system, messages)
