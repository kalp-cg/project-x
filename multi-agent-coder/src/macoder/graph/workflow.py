"""Planner -> Coder -> Tester -> Reviewer, as a LangGraph state graph.

Conditional edges:
  tests fail      -> back to the coder (up to limits.max_test_retries)
  reviewer revise -> back to the coder (up to limits.max_review_rounds)
  any limit hit   -> stop
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from ..agents import prompts
from ..agents.base import AgentContext
from ..agents.coder import code
from ..agents.planner import plan
from ..agents.reviewer import review
from ..agents.tester import test
from ..budget import BudgetExceeded
from .setups import Setup
from .state import TeamState


def build_workflow(ctx: AgentContext, setup: Setup):
    limits = ctx.limits
    task = ctx.task

    async def planner_node(state: TeamState) -> TeamState:
        try:
            return {"plan": await plan(ctx)}
        except BudgetExceeded as exc:
            return {"stop_reason": exc.reason}

    async def coder_node(state: TeamState) -> TeamState:
        attempts = state.get("attempts", 0)
        if attempts == 0:
            instruction = prompts.coder_prompt(task.issue, task.agent_test_command, state.get("plan"))
        elif state.get("review", {}).get("verdict") == "revise" and state.get("tests_passed"):
            instruction = prompts.review_feedback_prompt(state["review"].get("reasons", []))
        else:
            instruction = prompts.tests_failed_prompt(state.get("test_output", ""), state.get("test_rounds", 0) + 1,
                                                      limits.max_test_retries + 1)
        try:
            summary = await code(ctx, instruction)
        except BudgetExceeded as exc:
            return {"stop_reason": exc.reason, "attempts": attempts + 1}
        return {"summary": summary, "attempts": attempts + 1}

    async def tester_node(state: TeamState) -> TeamState:
        try:
            r = await test(ctx, write_tests=True)
        except BudgetExceeded as exc:
            r = await test(ctx, write_tests=False)  # still record the real test result
            return {"stop_reason": exc.reason, "tests_passed": r.passed, "test_output": r.output}
        update: TeamState = {"tests_passed": r.passed, "test_output": r.output, "test_report": r.report}
        if not r.passed:
            update["test_rounds"] = state.get("test_rounds", 0) + 1
        return update

    async def reviewer_node(state: TeamState) -> TeamState:
        try:
            verdict = await review(ctx, state.get("test_report", ""), state.get("tests_passed", False))
        except BudgetExceeded as exc:
            return {"stop_reason": exc.reason}
        update: TeamState = {"review": verdict}
        if verdict["verdict"] == "revise":
            update["review_rounds"] = state.get("review_rounds", 0) + 1
        return update

    def after_planner(state: TeamState) -> str:
        return END if state.get("stop_reason") else "coder"

    def after_coder(state: TeamState) -> str:
        return END if state.get("stop_reason") else "tester"

    def after_tester(state: TeamState) -> str:
        if state.get("stop_reason"):
            return END
        if not state.get("tests_passed"):
            return "coder" if state.get("test_rounds", 0) <= limits.max_test_retries else END
        return "reviewer" if setup.reviewer else END

    def after_reviewer(state: TeamState) -> str:
        if state.get("stop_reason") or state["review"]["verdict"] == "approve":
            return END
        return "coder" if state.get("review_rounds", 0) <= limits.max_review_rounds else END

    g = StateGraph(TeamState)
    g.add_node("coder", coder_node)
    g.add_node("tester", tester_node)
    if setup.planner:
        g.add_node("planner", planner_node)
        g.add_edge(START, "planner")
        g.add_conditional_edges("planner", after_planner, ["coder", END])
    else:
        g.add_edge(START, "coder")
    g.add_conditional_edges("coder", after_coder, ["tester", END])
    g.add_conditional_edges("tester", after_tester, ["coder", "reviewer", END] if setup.reviewer else ["coder", END])
    if setup.reviewer:
        g.add_node("reviewer", reviewer_node)
        g.add_conditional_edges("reviewer", after_reviewer, ["coder", END])
    return g.compile()


def final_stop_reason(state: TeamState, setup: Setup) -> str:
    if state.get("stop_reason"):
        return state["stop_reason"]
    if not state.get("tests_passed"):
        return "tests_failed"
    if setup.reviewer:
        return "approved" if state.get("review", {}).get("verdict") == "approve" else "review_rejected"
    return "tests_passed"


async def run_team(ctx: AgentContext, setup: Setup) -> TeamState:
    state = await build_workflow(ctx, setup).ainvoke({"attempts": 0}, {"recursion_limit": 60})
    state["stop_reason"] = final_stop_reason(state, setup)
    return state
