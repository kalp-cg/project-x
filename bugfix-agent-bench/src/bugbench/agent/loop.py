"""The tool-calling loop shared by every LLM node."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from ..budget import Budget
from ..llm import LLM
from ..sandbox import clip
from ..tasks import Task
from ..tools import ToolBox
from ..trace import Trace
from .variants import Variant

MAX_TOOL_RESULT = 12000


@dataclass
class AgentContext:
    task: Task
    llm: LLM
    toolbox: ToolBox
    budget: Budget
    trace: Trace
    variant: Variant
    coder_messages: list[dict[str, Any]] = field(default_factory=list)


def run_tool_loop(ctx: AgentContext, role: str, system: str, messages: list[dict[str, Any]], tool_names: list[str]) -> str:
    """Call the model, run the tools it asks for, repeat until it answers without tools.

    Raises BudgetExceeded when a limit is hit; the caller decides what that means.
    """
    tools = ctx.toolbox.schemas(tool_names)
    while True:
        ctx.budget.check()
        resp = ctx.llm.complete(system, messages, tools)
        ctx.budget.charge_llm(resp.cost, resp.usage.input_tokens + resp.usage.cache_read_tokens
                              + resp.usage.cache_write_tokens, resp.usage.output_tokens)
        ctx.trace.add(role, "llm", "message", output=clip(resp.text, 3000),
                      input_tokens=resp.usage.input_tokens + resp.usage.cache_read_tokens + resp.usage.cache_write_tokens,
                      output_tokens=resp.usage.output_tokens, cost_usd=resp.cost,
                      latency_ms=int(resp.latency_s * 1000), model=resp.model,
                      args={"stop_reason": resp.stop_reason, "cache_read": resp.usage.cache_read_tokens})
        messages.append({"role": "assistant", "content": resp.content})
        if not resp.tool_calls:
            return resp.text

        results = []
        for call in resp.tool_calls:
            if call.name not in tool_names:
                out, is_error, ms = f"tool not available to the {role}: {call.name}", True, 0
            else:
                ctx.budget.check()
                start = time.monotonic()
                out, is_error = ctx.toolbox.call(call.name, call.input)
                ms = int((time.monotonic() - start) * 1000)
                ctx.budget.charge_step()
            ctx.trace.add(role, "tool", call.name, args=call.input, output=clip(out, 4000),
                          is_error=is_error, latency_ms=ms)
            results.append({"type": "tool_result", "tool_use_id": call.id,
                            "content": clip(out, MAX_TOOL_RESULT), "is_error": is_error})
        messages.append({"role": "user", "content": results})
