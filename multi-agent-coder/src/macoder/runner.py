"""Run one task with one setup: workspace, MCP servers, the team, grading, failure category."""
from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .agents.base import AgentContext
from .agents.baseline import run_baseline
from .budget import Budget
from .config import Limits, Settings
from .failures import classify
from .grader import grade, run_target
from .graph.setups import Setup
from .graph.workflow import run_team
from .hub import ServerSpec, ToolHub
from .llm import LLM
from .mcp_servers import database, github, knowledge, terminal, workspace
from .rag.retrieve import get_retriever
from .sandbox.runner import Sandbox
from .tasks import Task, Workspace, is_test_path
from .trace import Trace

_SOURCE = re.compile(r"^\[\d+\] source: (.+)$", re.MULTILINE)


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
    review: dict | None = None
    review_rounds: int = 0
    test_rounds: int = 0
    added_tests: list[str] = field(default_factory=list)
    citations: dict = field(default_factory=dict)   # {"retrieved": [...], "cited": [...]}
    trace: list[dict[str, Any]] = field(default_factory=list)

    def row(self) -> dict[str, Any]:
        data = dict(self.__dict__)
        data.pop("trace")
        data["resolved"] = int(self.resolved)
        return data


def server_specs(ws: Workspace, task: Task, sandbox: Sandbox, s: Settings, rag: bool,
                 collections: list[str], github_repo: str | None = None) -> list[ServerSpec]:
    root = str(ws.path)
    specs = [
        ServerSpec("workspace", lambda: workspace.build(ws.path), ["workspace", "--root", root]),
        ServerSpec("terminal", lambda: terminal.build(ws.path, sandbox, task.agent_test_command),
                   ["terminal", "--root", root, "--test-command", task.agent_test_command]),
    ]
    if rag:
        specs.append(ServerSpec("knowledge", lambda: knowledge.build(get_retriever(s.rag_backend, s.rag_db), collections),
                                ["knowledge", "--collections", ",".join(collections)]))
    if s.app_db:
        specs.append(ServerSpec("database", lambda: database.build(Path(s.app_db)), ["database", "--db", s.app_db]))
    if github_repo:
        # Agents only ever see the read tools. Opening a PR happens after human approval, outside the team.
        specs.append(ServerSpec("github", lambda: github.build(s.github_token, s.db_path), ["github"],
                                expose=github.READ_TOOLS,
                                env={"GITHUB_TOKEN": s.github_token} if s.github_token else {}))
    return specs


def citations_from(trace: Trace, texts: list[str], review: dict | None) -> dict:
    retrieved: list[str] = []
    for step in trace.steps:
        if step.kind == "tool" and step.name == "search_docs":
            retrieved += [src for src in _SOURCE.findall(step.output) if src not in retrieved]
    blob = "\n".join(texts) + "\n" + "\n".join((review or {}).get("citations", []))
    cited = [src for src in retrieved if src in blob]  # exact "file § section" only; a bare file name is too loose
    return {"retrieved": retrieved, "cited": cited}


async def run_task(task: Task, setup: Setup, llm: LLM, sandbox: Sandbox, eval_dir: Path, limits: Limits,
                   s: Settings, ws: Workspace | None = None, collections: list[str] | None = None,
                   github_repo: str | None = None) -> TaskResult:
    """Run the team on a benchmark task (graded) or on a real repository (``ws`` given, not graded)."""
    trace, budget = Trace(), Budget(limits)
    benchmark = ws is None
    ws = ws or await asyncio.to_thread(Workspace, task, eval_dir)
    collections = collections or ([task.repo_name, "shared"] if task.is_vendored else ["shared"])
    error, state = None, {}
    try:
        async with ToolHub(server_specs(ws, task, sandbox, s, setup.rag, collections, github_repo), s.mcp_transport) as hub:
            ctx = AgentContext(task, ws, llm, hub, sandbox, budget, trace, limits, use_docs=setup.rag)
            state = await (run_baseline(ctx) if setup.single_call else run_team(ctx, setup))
    except Exception as exc:  # API or infrastructure failure: record it, keep the experiment going
        error = f"{type(exc).__name__}: {exc}"
        state = {"stop_reason": "error"}
        trace.add("system", "note", "error", output=error, is_error=True)
    latency = budget.elapsed_s
    try:
        changed = ws.changed_files()
        added_tests = [f for f in changed if is_test_path(f)]
        if benchmark:
            g = await asyncio.to_thread(grade, task, ws, sandbox, limits.test_timeout_s)
            resolved, patch, test_out = g.resolved, g.patch, g.target.output
            regression = g.regression.output if g.regression else ""
            failure = classify(task, g, trace, state.get("stop_reason", "tests_failed"), error)
            tampered = [f for f in g.tampered_tests if f not in added_tests]
        else:
            patch = ws.diff()
            target = await asyncio.to_thread(run_target, task, ws, sandbox, limits.test_timeout_s)
            resolved = target.ok and state.get("stop_reason") in ("approved", "tests_passed")
            test_out, regression, failure, tampered = target.output, "", None if resolved else "not_approved", []
    finally:
        if benchmark:
            ws.cleanup()
    review = state.get("review")
    return TaskResult(
        task_id=task.id, difficulty=task.difficulty, split=task.split, resolved=resolved, failure=failure,
        stop_reason=state.get("stop_reason", "tests_failed"), attempts=state.get("attempts", 0),
        cost_usd=round(budget.cost_usd, 6), steps=budget.steps, llm_calls=budget.llm_calls,
        input_tokens=budget.input_tokens, output_tokens=budget.output_tokens, latency_s=round(latency, 2),
        plan=state.get("plan", ""), summary=state.get("summary", ""), patch=patch, changed_files=changed,
        tampered_tests=tampered, test_output=test_out, regression_output=regression, error=error,
        served_models=sorted({st.model for st in trace.steps if st.model}), review=review,
        review_rounds=state.get("review_rounds", 0), test_rounds=state.get("test_rounds", 0),
        added_tests=added_tests,
        citations=citations_from(trace, [state.get("plan", ""), state.get("summary", ""), state.get("test_report", "")], review),
        trace=trace.as_dicts(),
    )
