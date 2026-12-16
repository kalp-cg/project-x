"""Run one task with one setup, grade it, and return a flat result plus its trace."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .agent.baseline import run_baseline
from .agent.graph import run_agent
from .agent.loop import AgentContext
from .agent.variants import Variant
from .budget import Budget
from .config import Limits
from .failures import classify
from .grader import grade
from .llm import LLM
from .sandbox import Sandbox
from .tasks import Task, Workspace
from .tools import ToolBox
from .trace import Trace


@dataclass
class TaskResult:
    task_id: str
    difficulty: str
    split: str
    resolved: bool
    failure: str | None
    stop_reason: str
    attempts: int
    cost_usd: float
    steps: int
    llm_calls: int
    input_tokens: int
    output_tokens: int
    latency_s: float
    plan: str = ""
    summary: str = ""
    patch: str = ""
    changed_files: list[str] = field(default_factory=list)
    tampered_tests: list[str] = field(default_factory=list)
    test_output: str = ""
    regression_output: str = ""
    error: str | None = None
    served_models: list[str] = field(default_factory=list)
    trace: list[dict[str, Any]] = field(default_factory=list)

    def row(self) -> dict[str, Any]:
        data = dict(self.__dict__)
        data.pop("trace")
        data["resolved"] = int(self.resolved)
        return data


def run_task(task: Task, variant: Variant, llm: LLM, sandbox: Sandbox, bench_dir: Path, limits: Limits) -> TaskResult:
    trace = Trace()
    budget = Budget(limits)
    with Workspace(task, bench_dir) as ws:
        toolbox = ToolBox(ws, sandbox, task, limits.test_timeout_s,
                          syntax_guard=variant.guards, loop_guard=variant.guards)
        ctx = AgentContext(task, llm, toolbox, budget, trace, variant)
        error = None
        try:
            state = run_baseline(ctx) if variant.single_call else run_agent(ctx)
        except Exception as exc:  # an API or infra failure must not kill a whole experiment
            error = f"{type(exc).__name__}: {exc}"
            state = {"stop_reason": "error"}
            trace.add("system", "note", "error", output=error, is_error=True)
        latency = budget.elapsed_s
        g = grade(task, ws, sandbox, limits.test_timeout_s)
    stop_reason = state.get("stop_reason", "tests_failed")
    return TaskResult(
        task_id=task.id, difficulty=task.difficulty, split=task.split,
        resolved=g.resolved, failure=classify(task, g, trace, stop_reason, error),
        stop_reason=stop_reason, attempts=state.get("attempts", 0),
        cost_usd=round(budget.cost_usd, 6), steps=budget.steps, llm_calls=budget.llm_calls,
        input_tokens=budget.input_tokens, output_tokens=budget.output_tokens, latency_s=round(latency, 2),
        plan=state.get("plan", ""), summary=state.get("summary", ""), patch=g.patch,
        changed_files=g.changed_files, tampered_tests=g.tampered_tests,
        test_output=g.target.output, regression_output=g.regression.output if g.regression else "",
        error=error, served_models=sorted({s.model for s in trace.steps if s.model}),
        trace=trace.as_dicts(),
    )
