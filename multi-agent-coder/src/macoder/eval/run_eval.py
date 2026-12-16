"""Evaluation: setups x models x seeds over a task split, run concurrently, then summarized."""
from __future__ import annotations

import asyncio
import math
import statistics
import uuid
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from ..config import Limits, Settings
from ..graph.setups import SETUPS, Setup
from ..llm import LLM
from ..runner import TaskResult, run_task
from ..sandbox.runner import Sandbox
from ..store import Store
from ..tasks import Task

LLMFactory = Callable[[str, Task, int], LLM]


async def run_eval(name: str, tasks: list[Task], setups: list[Setup], models: list[str], seeds: int,
                   store: Store, sandbox: Sandbox, s: Settings, limits: Limits, llm_factory: LLMFactory,
                   workers: int = 4, on_result: Callable[[str, TaskResult], None] | None = None) -> list[str]:
    split = ",".join(sorted({t.split for t in tasks}))
    jobs, run_ids = [], []
    for setup in setups:
        for model in models:
            for seed in range(seeds):
                run_id = f"{name}/{setup.key}/{model}/s{seed}/{uuid.uuid4().hex[:6]}"
                store.create_run(run_id, name, setup.key, model, seed, split, sandbox.name,
                                 {"setup": asdict(setup), "limits": asdict(limits)})
                run_ids.append(run_id)
                jobs += [(run_id, setup, model, seed, t) for t in tasks]

    gate = asyncio.Semaphore(max(1, workers))

    async def work(job) -> None:
        run_id, setup, model, seed, task = job
        async with gate:
            result = await run_task(task, setup, llm_factory(model, task, seed), sandbox, s.eval_dir, limits, s)
        await asyncio.to_thread(store.save_result, run_id, result.row(), result.trace)
        if on_result:
            on_result(run_id, result)

    await asyncio.gather(*(work(j) for j in jobs))
    for run_id in run_ids:
        store.finish_run(run_id)
    return run_ids


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def summarize(store: Store, experiment: str | None = None, split: str | None = None) -> list[dict[str, Any]]:
    where, params = ["ru.experiment != 'jobs'"], []
    if experiment:
        where.append("ru.experiment = ?")
        params.append(experiment)
    if split:
        where.append("r.split = ?")
        params.append(split)
    rows = store.query(
        "SELECT ru.experiment, ru.setup, ru.model, ru.id AS run_id, r.resolved, r.cost_usd, r.steps, r.latency_s,"
        " r.difficulty, r.split, COALESCE(r.failure_override, r.failure) AS failure, r.review, r.added_tests, r.citations "
        "FROM results r JOIN runs ru ON ru.id = r.run_id WHERE " + " AND ".join(where), tuple(params))
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        groups[(row["experiment"], row["setup"], row["model"], row["split"])].append(row)
    order = list(SETUPS)
    out = []
    for (exp, setup, model, sp), rs in sorted(groups.items(), key=lambda kv: (kv[0][0], order.index(kv[0][1])
                                                                              if kv[0][1] in order else 99, kv[0][2])):
        per_run: dict[str, list[int]] = defaultdict(list)
        for r in rs:
            per_run[r["run_id"]].append(r["resolved"])
        rates = [sum(v) / len(v) for v in per_run.values()]
        lo, hi = wilson(sum(r["resolved"] for r in rs), len(rs))
        by_diff = defaultdict(list)
        for r in rs:
            by_diff[r["difficulty"]].append(r["resolved"])
        reviewed = [r for r in rs if r["review"]]
        out.append({
            "experiment": exp, "setup": setup, "model": model, "split": sp,
            "description": SETUPS[setup].description if setup in SETUPS else "",
            "seeds": len(per_run), "results": len(rs),
            "pass_rate": statistics.mean(rates), "pass_rate_std": statistics.pstdev(rates) if len(rates) > 1 else 0.0,
            "ci_low": lo, "ci_high": hi,
            "cost_per_task": statistics.mean(r["cost_usd"] for r in rs),
            "steps_per_task": statistics.mean(r["steps"] for r in rs),
            "latency_per_task": statistics.mean(r["latency_s"] for r in rs),
            "by_difficulty": {d: sum(v) / len(v) for d, v in sorted(by_diff.items())},
            "failures": dict(Counter(r["failure"] for r in rs if r["failure"]).most_common()),
            "tests_added_rate": statistics.mean(1 if (r["added_tests"] or "[]") != "[]" else 0 for r in rs),
            "cited_rate": statistics.mean(1 if '"cited": ["' in (r["citations"] or "") else 0 for r in rs),
            "approve_rate": (statistics.mean(1 if '"approve"' in r["review"] else 0 for r in reviewed)
                             if reviewed else None),
        })
    return out


def task_matrix(store: Store, experiment: str) -> dict[str, dict[str, float]]:
    rows = store.query(
        "SELECT r.task_id, ru.setup || ' · ' || ru.model AS col, AVG(r.resolved) AS rate "
        "FROM results r JOIN runs ru ON ru.id = r.run_id WHERE ru.experiment = ? GROUP BY r.task_id, col",
        (experiment,))
    matrix: dict[str, dict[str, float]] = defaultdict(dict)
    for row in rows:
        matrix[row["task_id"]][row["col"]] = row["rate"]
    return dict(sorted(matrix.items()))
