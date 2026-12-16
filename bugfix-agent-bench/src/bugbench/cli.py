"""Command line: `bugbench --help`."""
from __future__ import annotations

import functools
import sys
import threading
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from .agent.variants import VARIANTS, parse_variants
from .config import Limits, settings
from .experiment import run_experiment, summarize
from .failures import CATEGORIES
from .grader import validate_task
from .llm import LLM, make_llm
from .runner import TaskResult, run_task
from .sandbox import get_sandbox
from .store import Store
from .tasks import Task, load_tasks

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Bug-fixing agent + benchmark.")
console = Console()


def _store() -> Store:
    return Store(settings().db_path)


def _sandbox(kind: Optional[str]):
    s = settings()
    return get_sandbox(kind or s.sandbox, s.docker_image)


def _limits(max_steps: int, max_cost: float, timeout: int) -> Limits:
    return Limits(max_steps=max_steps, max_cost_usd=max_cost, timeout_s=timeout)


def _claude_factory(effort: str):
    s = settings()
    lock = threading.Lock()

    @functools.cache
    def build(model: str) -> LLM:
        return make_llm(model, effort=effort, fallbacks=s.fallbacks)

    def factory(model: str, task: Task, seed: int) -> LLM:
        with lock:
            return build(model)

    return factory


def _print_result(r: TaskResult) -> None:
    mark = "[bold]PASS[/]" if r.resolved else f"[red]FAIL[/] ({r.failure})"
    console.print(f"{r.task_id:<14} {mark:<34} ${r.cost_usd:.4f}  {r.steps:>3} steps  {r.latency_s:>6.1f}s")


@app.command()
def tasks(split: str = typer.Option("all", help="dev | holdout | all")) -> None:
    """List benchmark tasks. Holdout issue text stays hidden."""
    table = Table("id", "difficulty", "split", "files", "issue", show_lines=False)
    for t in load_tasks(settings().bench_dir, None if split == "all" else split):
        issue = t.issue if t.split == "dev" else "[dim](hidden: holdout)[/]"
        table.add_row(t.id, t.difficulty, t.split, str(len(t.gold_files)), issue[:80])
    console.print(table)


@app.command()
def validate(
    task_id: list[str] = typer.Option(None, "--task", help="Only these tasks."),
    sandbox: Optional[str] = typer.Option(None, help="auto | docker | local"),
) -> None:
    """Check the benchmark: every task must fail before the fix and pass after it."""
    s = settings()
    sb = _sandbox(sandbox)
    bad = 0
    for t in load_tasks(s.bench_dir, None, ids=task_id or None):
        v = validate_task(t, s.bench_dir, sb)
        bad += not v.ok
        status = "ok" if v.ok else f"[red]BROKEN[/] fails_before={v.fails_before} passes_after={v.passes_after}"
        console.print(f"{t.id:<14} {status}")
        if v.detail:
            console.print(v.detail, style="dim")
    if bad:
        raise typer.Exit(1)
    console.print("[bold]All tasks are valid.[/]")


@app.command()
def run(
    task_id: str,
    variant: str = typer.Option("D", help="A-E, see `bugbench variants`"),
    model: str = typer.Option(None, help="Defaults to $BUGBENCH_MODEL or claude-opus-5-5."),
    effort: str = typer.Option(None, help="low | medium | high | xhigh | max"),
    sandbox: Optional[str] = typer.Option(None),
    max_steps: int = 40, max_cost: float = 1.0, timeout: int = 600,
    show_trace: bool = typer.Option(True, help="Print every step."),
) -> None:
    """Run one task once and print the trace. Nothing is saved."""
    s = settings()
    (task,) = load_tasks(s.bench_dir, None, ids=[task_id])
    if task.split == "holdout":
        console.print("[red]Refusing to run a holdout task while developing. Use `bugbench holdout`.[/]")
        raise typer.Exit(2)
    llm = make_llm(model or s.default_model, effort=effort or s.effort, fallbacks=s.fallbacks)
    r = run_task(task, VARIANTS[variant.upper()], llm, _sandbox(sandbox), s.bench_dir,
                 _limits(max_steps, max_cost, timeout))
    if show_trace:
        for st in r.trace:
            head = f"[{st['role']}] {st['kind']}:{st['name']}"
            if st["kind"] == "tool":
                console.print(f"{head} {st['args']}", style="bold" if not st["is_error"] else "red")
            console.print(f"{head if st['kind'] != 'tool' else ''}\n{st['output'][:800]}".strip(), style="dim")
    console.rule()
    console.print(r.patch or "(no patch)")
    _print_result(r)


@app.command()
def variants() -> None:
    """Show the experiment setups."""
    for v in VARIANTS.values():
        console.print(f"[bold]{v.key}[/]  {v.name:<24} {v.description}")


@app.command()
def experiment(
    name: str = typer.Option(..., help="A label for this batch, e.g. 'week3-baseline'."),
    variant: str = typer.Option("A,B,C,D", help="Comma-separated setups."),
    model: str = typer.Option(None, help="Comma-separated models."),
    seeds: int = typer.Option(3, help="Repeats per setup; agents are noisy."),
    task_id: list[str] = typer.Option(None, "--task", help="Only these dev tasks."),
    effort: str = typer.Option(None),
    workers: int = typer.Option(4, help="Tasks in parallel."),
    sandbox: Optional[str] = typer.Option(None),
    max_steps: int = 40, max_cost: float = 1.0, timeout: int = 600,
) -> None:
    """Run setups x models x seeds on the DEV split and store everything."""
    s = settings()
    task_list = load_tasks(s.bench_dir, "dev", ids=task_id or None)
    if any(t.split == "holdout" for t in task_list):
        console.print("[red]Holdout tasks can only be run with `bugbench holdout`.[/]")
        raise typer.Exit(2)
    _run_batch(name, task_list, variant, model, seeds, effort, workers, sandbox, max_steps, max_cost, timeout)


@app.command()
def holdout(
    name: str = typer.Option(..., help="Label for the final run."),
    variant: str = typer.Option("D"), model: str = typer.Option(None), seeds: int = 3,
    effort: str = typer.Option(None), workers: int = 4, sandbox: Optional[str] = typer.Option(None),
    force: bool = typer.Option(False, help="Run again even though a holdout run exists."),
    max_steps: int = 40, max_cost: float = 1.0, timeout: int = 600,
) -> None:
    """The final, once-only run on the 5 held-out tasks. Every run is logged."""
    s = settings()
    store = _store()
    previous = store.holdout_runs()
    if previous and not force:
        console.print(f"[red]Holdout was already run ({previous[-1]['experiment']} at {previous[-1]['ran_at']}).[/]")
        console.print("Re-running it after looking at the results leaks information. Use --force if you must.")
        raise typer.Exit(2)
    store.log_holdout(name)
    _run_batch(name, load_tasks(s.bench_dir, "holdout"), variant, model, seeds, effort, workers, sandbox,
               max_steps, max_cost, timeout)


def _run_batch(name, task_list, variant, model, seeds, effort, workers, sandbox, max_steps, max_cost, timeout):
    s = settings()
    models = [m.strip() for m in (model or s.default_model).split(",") if m.strip()]
    chosen = parse_variants(variant)
    total = len(task_list) * len(chosen) * len(models) * seeds
    console.print(f"[bold]{name}[/]: {len(task_list)} tasks x {len(chosen)} setups x {len(models)} models x "
                  f"{seeds} seeds = {total} task runs")
    store = _store()
    run_experiment(name, task_list, chosen, models, seeds, store, _sandbox(sandbox), s.bench_dir,
                   _limits(max_steps, max_cost, timeout), _claude_factory(effort or s.effort), workers,
                   on_result=lambda run_id, r: _print_result(r))
    report(experiment=name, markdown=False)


@app.command()
def demo(seeds: int = 2, workers: int = 4) -> None:
    """Fill the dashboard with an OFFLINE scripted run (no API key, numbers are meaningless)."""
    from .demo import demo_llm

    s = settings()
    skill = {"A": 0.35, "B": 0.5, "C": 0.6, "D": 0.7, "E": 0.75}
    store = _store()
    offline = [t for t in load_tasks(s.bench_dir, "dev") if t.is_vendored]  # real-repo tasks need a clone
    for v in parse_variants("A,B,C,D,E"):
        run_experiment("demo-scripted", offline, [v], ["claude-opus-5-5"], seeds,
                       store, get_sandbox("local", s.docker_image), s.bench_dir, Limits(max_steps=20),
                       lambda model, task, seed, v=v: demo_llm(task, seed, skill[v.key]), workers)
    console.print("Stored experiment [bold]demo-scripted[/]. Run `bugbench serve` to look at it.")


@app.command()
def report(
    experiment: Optional[str] = typer.Option(None, help="Defaults to all experiments."),
    markdown: bool = typer.Option(False, help="Print a Markdown table for the README."),
) -> None:
    """Results table: pass rate (mean ± sd over seeds, 95% CI), cost, steps, latency."""
    rows = summarize(_store(), experiment)
    if not rows:
        console.print("No results yet.")
        return
    if markdown:
        print("| Setup | Model | Split | Pass rate | 95% CI | Cost/task | Steps | Latency | Top failure |")
        print("|---|---|---|---|---|---|---|---|---|")
        for r in rows:
            top = next(iter(r["failures"]), "-")
            print(f"| {r['variant']} {r['variant_name']} | {r['model']} | {r['split']} | "
                  f"{r['pass_rate']:.0%} ± {r['pass_rate_std']:.0%} | {r['ci_low']:.0%}–{r['ci_high']:.0%} | "
                  f"${r['cost_per_task']:.3f} | {r['steps_per_task']:.1f} | {r['latency_per_task']:.0f}s | {top} |")
        return
    table = Table("experiment", "setup", "model", "split", "n", "pass rate", "95% CI", "$/task", "steps", "latency",
                  "top failures")
    for r in rows:
        fails = ", ".join(f"{k} {v}" for k, v in list(r["failures"].items())[:2])
        table.add_row(r["experiment"], f"{r['variant']} {r['variant_name']}", r["model"], r["split"],
                      str(r["results"]), f"{r['pass_rate']:.0%} ± {r['pass_rate_std']:.0%}",
                      f"{r['ci_low']:.0%}–{r['ci_high']:.0%}", f"{r['cost_per_task']:.3f}",
                      f"{r['steps_per_task']:.1f}", f"{r['latency_per_task']:.0f}s", fails)
    console.print(table)


@app.command()
def relabel(result_id: int, category: str = typer.Argument(..., help="A category, or 'clear'.")) -> None:
    """Override the automatic failure category of one result after reading its trace."""
    if category != "clear" and category not in CATEGORIES:
        console.print(f"Unknown category. Choose from: {', '.join(CATEGORIES)}")
        raise typer.Exit(2)
    _store().relabel(result_id, None if category == "clear" else category)
    console.print("saved")


@app.command()
def bullet(
    experiment: str = typer.Option(..., help="Experiment holding the baseline and your best setup."),
    baseline: str = "A", best: str = "D",
) -> None:
    """Draft a resume bullet from numbers you measured (nothing is invented)."""
    rows = {(r["variant"], r["model"]): r for r in summarize(_store(), experiment)}
    pairs = [(rows[k], rows.get((best, k[1]))) for k in rows if k[0] == baseline]
    pairs = [(a, b) for a, b in pairs if b]
    if not pairs:
        console.print(f"Need results for setups {baseline} and {best} with the same model in '{experiment}'.")
        raise typer.Exit(1)
    a, b = pairs[0]
    n_tasks = a["results"] // max(a["seeds"], 1)
    console.print(
        f"Built a LangGraph planner/coder/tester agent and a {n_tasks}-task Dockerized bug-fix benchmark; "
        f"raised pass rate from {a['pass_rate']:.0%} (single-call baseline) to {b['pass_rate']:.0%} "
        f"on {a['model']} at ${b['cost_per_task']:.2f} per task, averaged over {b['seeds']} runs."
    )


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start the dashboard and JSON API."""
    import uvicorn

    uvicorn.run("bugbench.api.app:app", host=host, port=port)


if __name__ == "__main__":
    sys.exit(app())
