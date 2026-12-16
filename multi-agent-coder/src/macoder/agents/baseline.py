"""Baseline setup: a single LLM call, no tools. The model sees the task and the repo's files."""
from __future__ import annotations

import asyncio
import json
import re

from ..grader import run_agent_tests
from ..mcp_servers.workspace import Files
from . import prompts
from .base import AgentContext

CONTEXT_CHARS = 80_000
EDIT_SCHEMA = {
    "type": "object",
    "properties": {
        "explanation": {"type": "string"},
        "edits": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "old_str": {"type": "string"},
                    "new_str": {"type": "string"},
                },
                "required": ["path", "old_str", "new_str"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["explanation", "edits"],
    "additionalProperties": False,
}


def select_files(ctx: AgentContext) -> list[tuple[str, str]]:
    """Python files ranked by how many identifiers they share with the issue, within a size budget."""
    words = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", ctx.task.issue.lower()))
    scored = []
    files = Files(ctx.ws.path)
    for path in files.walk(files.root):
        if path.suffix != ".py":
            continue
        rel = str(path.relative_to(files.root))
        text = path.read_text(errors="replace")
        score = len(words & set(re.findall(r"[a-z_][a-z0-9_]{2,}", text.lower())))
        scored.append((score, rel, text))
    scored.sort(key=lambda x: (-x[0], x[1]))
    chosen, used = [], 0
    for _, rel, text in scored:
        if used + len(text) > CONTEXT_CHARS:
            continue
        chosen.append((rel, text))
        used += len(text)
    return chosen


async def run_baseline(ctx: AgentContext) -> dict:
    files = select_files(ctx)
    listing = "\n\n".join(f'<file path="{rel}">\n{text}\n</file>' for rel, text in files)
    user = prompts.task_prompt(ctx.task.issue, ctx.task.agent_test_command) + f"\n\n<repository>\n{listing}\n</repository>"
    ctx.budget.check()
    resp = await ctx.llm.complete(prompts.BASELINE, [{"role": "user", "content": user}], output_schema=EDIT_SCHEMA)
    ctx.budget.charge_llm(resp.cost, resp.usage.input_tokens + resp.usage.cache_read_tokens
                          + resp.usage.cache_write_tokens, resp.usage.output_tokens)
    ctx.trace.add("baseline", "llm", "message", output=resp.text[:3000],
                  input_tokens=resp.usage.input_tokens, output_tokens=resp.usage.output_tokens,
                  cost_usd=resp.cost, latency_ms=int(resp.latency_s * 1000), model=resp.model)
    try:
        data = json.loads(resp.text)
    except json.JSONDecodeError:
        ctx.trace.add("baseline", "note", "invalid_json", output=resp.text[:500], is_error=True)
        return {"stop_reason": "tests_failed", "summary": ""}
    for edit in data.get("edits", []):
        out, is_error = await ctx.hub.call("edit_file", edit)
        ctx.budget.charge_step()
        ctx.trace.add("baseline", "tool", "edit_file", args=edit, output=out, is_error=is_error)
    result = await asyncio.to_thread(run_agent_tests, ctx.task, ctx.ws, ctx.sandbox, ctx.limits.test_timeout_s)
    ctx.trace.add("tester", "test", "run_tests", args={"command": ctx.task.agent_test_command},
                  output=result.output[-4000:], is_error=not result.ok, latency_ms=int(result.duration_s * 1000))
    return {"stop_reason": "tests_passed" if result.ok else "tests_failed",
            "summary": data.get("explanation", ""), "test_passed": result.ok, "attempts": 1}
