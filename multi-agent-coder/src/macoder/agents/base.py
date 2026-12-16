"""Shared agent machinery: the context every agent sees and the async tool loop."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from ..budget import Budget
from ..config import Limits
from ..hub import ToolHub
from ..llm import LLM
from ..sandbox.runner import Sandbox, clip
from ..tasks import Task, Workspace
from ..trace import Trace

MAX_TOOL_RESULT = 12000

READ = ["list_files", "read_file", "search_code"]
DOCS = ["search_docs"]
GITHUB = ["get_issue", "get_pull_request"]
DATABASE = ["list_tables", "describe_table", "query"]
ROLE_TOOLS = {
    "planner": READ + DOCS + GITHUB + DATABASE,
    "coder": READ + ["edit_file", "run_tests", "run_command"] + DOCS + DATABASE,
    "tester": READ + ["edit_file", "run_tests", "run_command"] + DOCS,
    "reviewer": READ + ["run_command"] + DOCS,
}


@dataclass
class AgentContext:
    task: Task
    ws: Workspace
    llm: LLM
    hub: ToolHub
    sandbox: Sandbox
    budget: Budget
    trace: Trace
    limits: Limits
    use_docs: bool = True
    coder_messages: list[dict[str, Any]] = field(default_factory=list)

    def tools_for(self, role: str) -> list[str]:
        names = ROLE_TOOLS[role]
        return [n for n in names if self.use_docs or n not in DOCS]


async def run_tool_loop(ctx: AgentContext, role: str, system: str, messages: list[dict[str, Any]],
                        output_schema: dict | None = None) -> str:
    """Model call -> tool calls -> results -> repeat, until the model answers without tools.

    Raises BudgetExceeded when a limit is hit.
    """
    allowed = ctx.tools_for(role)
    tools = ctx.hub.schemas(allowed)
    while True:
        ctx.budget.check()
        resp = await ctx.llm.complete(system, messages, tools, output_schema=output_schema)
        tokens_in = resp.usage.input_tokens + resp.usage.cache_read_tokens + resp.usage.cache_write_tokens
        ctx.budget.charge_llm(resp.cost, tokens_in, resp.usage.output_tokens)
        ctx.trace.add(role, "llm", "message", output=clip(resp.text, 3000), input_tokens=tokens_in,
                      output_tokens=resp.usage.output_tokens, cost_usd=resp.cost,
                      latency_ms=int(resp.latency_s * 1000), model=resp.model,
                      args={"stop_reason": resp.stop_reason, "cache_read": resp.usage.cache_read_tokens})
        messages.append({"role": "assistant", "content": resp.content})
        if not resp.tool_calls:
            return resp.text
        results = []
        for call in resp.tool_calls:
            if call.name not in allowed:
                out, is_error, ms = f"tool not available to the {role}: {call.name}", True, 0
            else:
                ctx.budget.check()
                start = time.monotonic()
                out, is_error = await ctx.hub.call(call.name, call.input)
                ms = int((time.monotonic() - start) * 1000)
                ctx.budget.charge_step()
            ctx.trace.add(role, "tool", call.name, args=call.input, output=clip(out, 4000), is_error=is_error,
                          latency_ms=ms, server=ctx.hub.server_of(call.name))
            results.append({"type": "tool_result", "tool_use_id": call.id,
                            "content": clip(out, MAX_TOOL_RESULT), "is_error": is_error})
        messages.append({"role": "user", "content": results})
