"""Run setups x models x seeds over a task split, and summarize the results."""
from __future__ import annotations

import math
import statistics
import uuid
from collections import Counter, defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .agent.variants import VARIANTS, Variant
from .config import Limits
from .llm import LLM
from .runner import TaskResult, run_task
from .sandbox import Sandbox
from .store import Store
from .tasks import Task

LLMFactory = Callable[[str, Task, int], LLM]  # (model, task, seed) -> LLM


def run_experiment(
    name: str,
    tasks: list[Task],
    variants: list[Variant],
    models: list[str],
    seeds: int,
    store: Store,
    sandbox: Sandbox,
    bench_dir: Path,
    limits: Limits,
    llm_factory: LLMFactory,
    workers: int = 4,
    on_result: Callable[[str, TaskResult], None] | None = None,
) -> list[str]:
    """Every (setup, model, seed) becomes one run; tasks inside run in parallel."""
    split = ",".join(sorted({t.split for t in tasks}))
    jobs: list[tuple[str, Variant, str, int, Task]] = []
    run_ids = []
    for variant in variants:
        for model in models:
            for seed in range(seeds):
                run_id = f"{name}/{variant.key}/{model}/s{seed}/{uuid.uuid4().hex[:6]}"
                store.create_run(run_id, name, variant.key, model, seed, split, sandbox.name,
                                 {"variant": asdict(variant), "limits": asdict(limits)})
                run_ids.append(run_id)
                jobs.extend((run_id, variant, model, seed, t) for t in tasks)

    def work(job: tuple[str, Variant, str, int, Task]) -> tuple[str, TaskResult]:
        run_id, variant, model, seed, task = job
        return run_id, run_task(task, variant, llm_factory(model, task, seed), sandbox, bench_dir, limits)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = [pool.submit(work, job) for job in jobs]
        for fut in as_completed(futures):
            run_id, result = fut.result()
            store.save_result(run_id, result.row(), result.trace)
            if on_result:
                on_result(run_id, result)
    for run_id in run_ids:
        store.finish_run(run_id)
    return run_ids


# --- statistics -------------------------------------------------------------

def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a pass rate; honest with small n."""
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def summarize(store: Store, experiment: str | None = None, split: str | None = None) -> list[dict[str, Any]]:
    """One row per (experiment, setup, model): mean and spread across seeds."""
    where, params = [], []
    if experiment:
        where.append("ru.experiment = ?")
        params.append(experiment)
    if split:
        where.append("r.split = ?")
        params.append(split)
    sql = (
        "SELECT ru.experiment, ru.variant, ru.model, ru.seed, ru.id AS run_id, r.resolved, r.cost_usd, r.steps,"
        " r.latency_s, r.difficulty, r.split, COALESCE(r.failure_override, r.failure) AS failure "
        "FROM results r JOIN runs ru ON ru.id = r.run_id"
        + (" WHERE " + " AND ".join(where) if where else "")
    )
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for row in store.query(sql, tuple(params)):
        groups[(row["experiment"], row["variant"], row["model"], row["split"])].append(row)

    out = []
    for (exp, variant, model, sp), rows in sorted(groups.items()):
        per_run: dict[str, list[int]] = defaultdict(list)
        for r in rows:
            per_run[r["run_id"]].append(r["resolved"])
        rates = [sum(v) / len(v) for v in per_run.values()]
        solved = sum(r["resolved"] for r in rows)
        lo, hi = wilson(solved, len(rows))
        by_diff = defaultdict(list)
        for r in rows:
            by_diff[r["difficulty"]].append(r["resolved"])
        out.append({
            "experiment": exp, "variant": variant,
            "variant_name": VARIANTS[variant].name if variant in VARIANTS else variant,
            "model": model, "split": sp, "seeds": len(per_run), "results": len(rows),
            "pass_rate": statistics.mean(rates), "pass_rate_std": statistics.pstdev(rates) if len(rates) > 1 else 0.0,
            "ci_low": lo, "ci_high": hi,
            "cost_per_task": statistics.mean(r["cost_usd"] for r in rows),
            "steps_per_task": statistics.mean(r["steps"] for r in rows),
            "latency_per_task": statistics.mean(r["latency_s"] for r in rows),
            "by_difficulty": {d: sum(v) / len(v) for d, v in sorted(by_diff.items())},
            "failures": dict(Counter(r["failure"] for r in rows if r["failure"]).most_common()),
        })
    return out


def task_matrix(store: Store, experiment: str) -> dict[str, dict[str, float]]:
    """task -> setup -> share of seeds that solved it. Shows which tasks are flaky."""
    rows = store.query(
        "SELECT r.task_id, ru.variant || ' · ' || ru.model AS setup, AVG(r.resolved) AS rate "
        "FROM results r JOIN runs ru ON ru.id = r.run_id WHERE ru.experiment = ? GROUP BY r.task_id, setup",
        (experiment,),
    )
    matrix: dict[str, dict[str, float]] = defaultdict(dict)
    for row in rows:
        matrix[row["task_id"]][row["setup"]] = row["rate"]
    return dict(sorted(matrix.items()))
