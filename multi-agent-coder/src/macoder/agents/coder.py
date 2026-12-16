"""Coder: edits the source code. Its conversation persists across retries and review rounds."""
from __future__ import annotations

from . import prompts
from .base import AgentContext, run_tool_loop


async def code(ctx: AgentContext, instruction: str) -> str:
    ctx.coder_messages.append({"role": "user", "content": instruction})
    system = prompts.CODER if ctx.use_docs else prompts.CODER_NO_DOCS
    return await run_tool_loop(ctx, "coder", system, ctx.coder_messages)
