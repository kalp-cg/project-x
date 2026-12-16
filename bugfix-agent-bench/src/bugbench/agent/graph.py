"""The planner -> coder -> tester graph, built with LangGraph.

Shared state stays small (plan, attempts, test result, stop reason). The coder's
conversation lives in the context object so a retry continues where it left off.
"""
from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from ..budget import BudgetExceeded
from ..grader import run_target
from ..tools import ALL_TOOLS, READ_ONLY
from . import prompts
from .loop import AgentContext, run_tool_loop


class AgentState(TypedDict, total=False):
    plan: str
    attempts: int
    test_passed: bool
    test_output: str
    stop_reason: str
    summary: str


def build_graph(ctx: AgentContext):
    task, variant = ctx.task, ctx.variant

    def planner(state: AgentState) -> AgentState:
        messages = [{"role": "user", "content": prompts.issue_prompt(task.issue, task.test_command)}]
        try:
            return {"plan": run_tool_loop(ctx, "planner", prompts.PLANNER, messages, READ_ONLY)}
        except BudgetExceeded as exc:
            return {"stop_reason": exc.reason}

    def coder(state: AgentState) -> AgentState:
        attempts = state.get("attempts", 0)
        if not ctx.coder_messages:
            content = prompts.coder_prompt(task.issue, task.test_command, state.get("plan"))
        else:
            content = prompts.retry_prompt(state.get("test_output", ""), attempts + 1, variant.max_retries + 1)
        ctx.coder_messages.append({"role": "user", "content": content})
        try:
            summary = run_tool_loop(ctx, "coder", prompts.CODER, ctx.coder_messages, ALL_TOOLS)
        except BudgetExceeded as exc:
            return {"stop_reason": exc.reason, "attempts": attempts + 1}
        return {"summary": summary, "attempts": attempts + 1}

    def tester(state: AgentState) -> AgentState:
        result = run_target(task, ctx.toolbox.ws, ctx.toolbox.sandbox, ctx.toolbox.test_timeout_s)
        ctx.trace.add("tester", "test", "run_tests", args={"command": task.test_command},
                      output=result.output[-4000:], is_error=not result.ok,
                      latency_ms=int(result.duration_s * 1000))
        return {"test_passed": result.ok, "test_output": result.output[-6000:]}

    def after_planner(state: AgentState) -> str:
        return END if state.get("stop_reason") else "coder"

    def after_coder(state: AgentState) -> str:
        return END if state.get("stop_reason") else "tester"

    def after_tester(state: AgentState) -> str:
        if state.get("test_passed"):
            return END
        if state.get("attempts", 0) <= variant.max_retries:
            return "coder"
        return END

    g = StateGraph(AgentState)
    g.add_node("coder", coder)
    g.add_node("tester", tester)
    if variant.planner:
        g.add_node("planner", planner)
        g.add_edge(START, "planner")
        g.add_conditional_edges("planner", after_planner, ["coder", END])
    else:
        g.add_edge(START, "coder")
    g.add_conditional_edges("coder", after_coder, ["tester", END])
    g.add_conditional_edges("tester", after_tester, ["coder", END])
    return g.compile()


def run_agent(ctx: AgentContext) -> AgentState:
    state = build_graph(ctx).invoke({"attempts": 0}, {"recursion_limit": 50})
    if not state.get("stop_reason"):
        state["stop_reason"] = "tests_passed" if state.get("test_passed") else "tests_failed"
    return state
