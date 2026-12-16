"""Command line: `macoder --help`."""
from __future__ import annotations

import asyncio
import functools
import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.table import Table

from .config import Limits, settings
from .eval.run_eval import run_eval, summarize
from .failures import CATEGORIES
from .graph.setups import SETUPS, parse_setups
from .llm import LLM, make_llm
from .runner import TaskResult, run_task
from .sandbox.runner import get_sandbox
from .store import Store
from .tasks import Task, load_tasks

app = typer.Typer(add_completion=False, no_args_is_help=True,
                  help="Multi-agent coding assistant: planner, coder, tester, reviewer + MCP tools + internal RAG.")
console = Console()


def _store() -> Store:
    return Store(settings().db_path)


def _sandbox(kind: Optional[str] = None):
    s = settings()
    return get_sandbox(kind or s.sandbox, s.docker_image)


def _limits(max_steps: int, max_cost: float, timeout: int) -> Limits:
    return Limits(max_steps=max_steps, max_cost_usd=max_cost, timeout_s=timeout)


def _factory(effort: Optional[str]):
    s = settings()

    @functools.cache
    def build(model: str) -> LLM:
        return make_llm(model, effort=effort or s.effort, fallbacks=s.fallbacks)

    return lambda model, task, seed: build(model)


def _line(r: TaskResult) -> None:
    mark = "[bold]PASS[/]" if r.resolved else f"[red]FAIL[/] ({r.failure})"
    review = (r.review or {}).get("verdict", "-")
    console.print(f"{r.task_id:<14} {mark:<32} review={review:<8} ${r.cost_usd:.4f} {r.steps:>3} steps {r.latency_s:>6.1f}s")


def _ensure_knowledge() -> None:
    s = settings()
    if s.rag_backend == "bm25" and not s.rag_db.exists():
        from .rag.ingest import ingest_eval_knowledge
        counts = ingest_eval_knowledge(s.rag_db, s.eval_dir / "knowledge")
        console.print(f"[dim]Indexed internal docs: {counts}[/]")


# --- knowledge ----------------------------------------------------------------

@app.command()
def ingest(
    directory: Optional[Path] = typer.Option(None, "--dir", help="Folder of .md/.txt docs. Default: eval/knowledge/*"),
    collection: Optional[str] = typer.Option(None, help="Collection name (required with --dir)."),
) -> None:
    """Index project documents (guidelines, architecture, past PRs) for the agents' search_docs tool."""
    s = settings()
    if directory is None:
        from .rag.ingest import ingest_eval_knowledge
        console.print(ingest_eval_knowledge(s.rag_db, s.eval_dir / "knowledge"))
        return
    if not collection:
        raise typer.BadParameter("--collection is required with --dir")
    if s.rag_backend == "pgvector":
        from .rag.ingest import load_dir
        from .rag.pgvector_store import PgVectorRetriever
        n = PgVectorRetriever.from_env().ingest(collection, load_dir(collection, directory))
    else:
        from .rag.ingest import ingest as do_ingest
        n = do_ingest(s.rag_db, collection, directory)
    console.print(f"{collection}: {n} chunks")


@app.command()
def ask(query: str, collection: str = typer.Option("shared", help="Comma-separated collections.")) -> None:
    """Search the internal docs the way the agents do, and print passages with their sources."""
    from .rag.retrieve import format_passages, get_retriever

    _ensure_knowledge()
    s = settings()
    console.print(format_passages(get_retriever(s.rag_backend, s.rag_db).search(query, collection.split(","), 4)))


# --- a real repository ----------------------------------------------------------

@app.command()
def run(
    task: Optional[str] = typer.Argument(None, help='What to do, e.g. "Fix the login bug and add tests".'),
    repo: Path = typer.Option(Path("."), help="Local git repository to work on (its HEAD is cloned)."),
    github_repo: Optional[str] = typer.Option(None, "--github", help="owner/name, for reading issues and opening a PR."),
    issue: Optional[int] = typer.Option(None, help="Take the task from this GitHub issue number."),
    test_command: str = typer.Option("pytest -q", help="How the team runs the tests."),
    collections: str = typer.Option("shared", help="Knowledge collections to search (see `macoder ingest`)."),
    setup: str = typer.Option("full"), model: Optional[str] = None, effort: Optional[str] = None,
    max_steps: int = 50, max_cost: float = 1.5, timeout: int = 900,
) -> None:
    """Let the team work on a repository. Nothing leaves your machine until you `macoder approve` it."""
    from .jobs import RepoWorkspace, adhoc_task, fetch_issue, new_job_id

    s = settings()
    if not task and not issue:
        raise typer.BadParameter("give a task, or --github owner/name --issue N")
    if issue and not github_repo:
        raise typer.BadParameter("--issue needs --github owner/name")
    if issue:
        data = json.loads(asyncio.run(fetch_issue(github_repo, issue, s.github_token, s.db_path)))
        task = f"{task or ''}\n\nGitHub issue #{issue}: {data['title']}\n\n{data['body']}".strip()
    _ensure_knowledge()
    job_id = new_job_id()
    t = adhoc_task(job_id, task, test_command)
    try:
        ws = RepoWorkspace(repo)
    except RuntimeError as exc:
        console.print(f"[red]{repo} must be a git repository with at least one commit.[/]\n{exc}")
        raise typer.Exit(2)
    try:
        llm = make_llm(model or s.model, effort=effort or s.effort, fallbacks=s.fallbacks)
        console.print(f"[dim]job {job_id}: working on a clone of {ws.repo_path} @ {ws.base_commit[:10]}[/]")
        result = asyncio.run(run_task(t, SETUPS[setup], llm, _sandbox(), s.eval_dir, _limits(max_steps, max_cost, timeout),
                                      s, ws=ws, collections=collections.split(","), github_repo=github_repo))
    finally:
        ws.cleanup()
    store = _store()
    run_id = f"jobs/{job_id}"
    store.create_run(run_id, "jobs", setup, model or s.model, 0, "job", _sandbox().name, {"repo": str(repo)})
    rid = store.save_result(run_id, result.row(), result.trace)
    status = "awaiting_approval" if result.patch and result.resolved else "needs_work"
    store.create_job(job_id, rid, str(ws.repo_path), github_repo, ws.base_commit, task, status)
    _show_job(job_id)


def _show_job(job_id: str) -> None:
    store = _store()
    job = store.job(job_id)
    if not job:
        raise typer.BadParameter(f"no job {job_id}")
    r = store.result(job["result_id"])
    review = json.loads(r["review"]) if r["review"] else {}
    cites = json.loads(r["citations"]) if r["citations"] else {}
    console.rule(f"job {job_id} · {job['status']}")
    if r["error"]:
        console.print(f"[red]The run failed:[/] {r['error']}", markup=True, highlight=False)
        if any(w in r["error"].lower() for w in ("api_key", "auth", "credential", "401")):
            console.print("Sign in first:  ant auth login   # or set ANTHROPIC_API_KEY")
    console.print(Markdown(f"**Task**\n\n{job['task']}\n\n**Plan**\n\n```\n{r['plan'] or '(no planner)'}\n```"))
    console.print(f"[bold]Tests[/]: {'pass' if 'PASSED' in (r['test_output'] or '') or r['resolved'] else 'see output'}"
                  f"   [bold]Review[/]: {review.get('verdict', '-')}   [bold]Cost[/]: ${r['cost_usd']:.3f}"
                  f"   [bold]Tool calls[/]: {r['steps']}")
    for reason in review.get("reasons", []):
        console.print(f"  - {reason}")
    if cites.get("cited") or cites.get("retrieved"):
        console.print("[bold]Sources[/]: " + "; ".join(cites.get("cited") or cites.get("retrieved")))
    console.print(r["patch"] or "(no changes)", markup=False, highlight=False)
    if job["status"] == "awaiting_approval":
        console.print(f"\nApprove with [bold]macoder approve {job_id}[/] (add --open-pr to push and open a PR).")


@app.command()
def jobs() -> None:
    """List jobs on real repositories and their approval status."""
    table = Table("job", "status", "repo", "branch / PR", "task")
    for j in _store().query("SELECT * FROM jobs ORDER BY created_at DESC"):
        table.add_row(j["id"], j["status"], j["github_repo"] or Path(j["repo_path"]).name,
                      j["pr_url"] or j["branch"] or "-", j["task"][:60])
    console.print(table)


@app.command()
def show(job_id: str) -> None:
    """Show a job: plan, tests, review, sources and the patch."""
    _show_job(job_id)


@app.command()
def approve(
    job_id: str,
    open_pr: bool = typer.Option(False, help="Also push the branch and open a pull request."),
    base: str = typer.Option("main", help="Base branch for the PR."),
) -> None:
    """Human approval: read the change, confirm, and get a branch (and optionally a PR)."""
    from .jobs import create_branch, open_pull_request, pr_body

    s = settings()
    store = _store()
    _show_job(job_id)
    job = store.job(job_id)
    if job["status"] not in ("awaiting_approval", "needs_work"):
        console.print(f"Job is {job['status']}; nothing to approve.")
        raise typer.Exit(1)
    r = store.result(job["result_id"])
    if not r["patch"]:
        console.print("The job produced no changes.")
        raise typer.Exit(1)
    if job["status"] == "needs_work":
        console.print("[red]The tests did not pass or the reviewer did not approve.[/]")
    if not typer.confirm("Create a branch with this change?", default=False):
        raise typer.Exit(1)
    branch = f"macoder/{job_id}"
    title = job["task"].strip().splitlines()[0][:72]
    create_branch(Path(job["repo_path"]), job["base_commit"], r["patch"], f"{title}\n\n{r['summary'] or ''}", branch)
    store.update_job(job_id, status="branch_created", branch=branch)
    console.print(f"Branch [bold]{branch}[/] created in {job['repo_path']} (your working tree is untouched).")
    if open_pr:
        if not job["github_repo"]:
            console.print("No --github repo was given for this job; push the branch yourself.")
            raise typer.Exit(1)
        if not typer.confirm(f"Push {branch} and open a PR on {job['github_repo']}?", default=False):
            raise typer.Exit(0)
        url = asyncio.run(open_pull_request(Path(job["repo_path"]), job["github_repo"], branch, base, title,
                                            pr_body(r), f"jobs/{job_id}", r["patch"], s.github_token, s.db_path))
        store.update_job(job_id, status="pr_opened", pr_url=url)
        console.print(f"Opened {url}")


@app.command()
def reject(job_id: str) -> None:
    """Mark a job as rejected."""
    _store().update_job(job_id, status="rejected")
    console.print("rejected")


# --- evaluation -------------------------------------------------------------------

@app.command()
def tasks(split: str = typer.Option("all", help="dev | holdout | all")) -> None:
    """List the evaluation tasks (holdout issue text stays hidden)."""
    table = Table("id", "difficulty", "split", "files", "issue")
    for t in load_tasks(settings().eval_dir, None if split == "all" else split):
        table.add_row(t.id, t.difficulty, t.split, str(len(t.gold_files)),
                      t.issue[:80] if t.split == "dev" else "[dim](hidden: holdout)[/]")
    console.print(table)


@app.command()
def validate(sandbox: Optional[str] = typer.Option(None)) -> None:
    """Check every task fails before the fix and passes after it."""
    from .grader import validate_task

    s = settings()
    sb = _sandbox(sandbox)
    bad = 0
    for t in load_tasks(s.eval_dir, None):
        v = validate_task(t, s.eval_dir, sb)
        bad += not v.ok
        console.print(f"{t.id:<14} {'ok' if v.ok else '[red]BROKEN[/]'}")
    if bad:
        raise typer.Exit(1)


@app.command()
def setups() -> None:
    """Show the five evaluation setups."""
    for st in SETUPS.values():
        console.print(f"[bold]{st.key:<12}[/] {st.description}")


@app.command(name="eval")
def eval_cmd(
    name: str = typer.Option(..., help="Label, e.g. 'week5'."),
    setup: str = typer.Option("single,no-planner,full,no-rag,no-reviewer"),
    model: Optional[str] = typer.Option(None, help="Comma-separated models."),
    seeds: int = 3, task_id: list[str] = typer.Option(None, "--task"), effort: Optional[str] = None,
    workers: int = 4, sandbox: Optional[str] = None, max_steps: int = 50, max_cost: float = 1.5, timeout: int = 900,
) -> None:
    """Run setups x models x seeds on the dev split."""
    s = settings()
    task_list = load_tasks(s.eval_dir, "dev", ids=task_id or None)
    if any(t.split == "holdout" for t in task_list):
        console.print("[red]Holdout tasks only run through `macoder holdout`.[/]")
        raise typer.Exit(2)
    _batch(name, task_list, setup, model, seeds, effort, workers, sandbox, max_steps, max_cost, timeout)


@app.command()
def holdout(
    name: str = typer.Option(...), setup: str = "full", model: Optional[str] = None, seeds: int = 3,
    effort: Optional[str] = None, workers: int = 4, sandbox: Optional[str] = None,
    force: bool = typer.Option(False, help="Run again although a holdout run exists."),
    max_steps: int = 50, max_cost: float = 1.5, timeout: int = 900,
) -> None:
    """The final, once-only run on the held-out tasks."""
    store = _store()
    prev = store.holdout_runs()
    if prev and not force:
        console.print(f"[red]Holdout already ran ({prev[-1]['experiment']}, {prev[-1]['ran_at']}). Use --force.[/]")
        raise typer.Exit(2)
    store.log_holdout(name)
    _batch(name, load_tasks(settings().eval_dir, "holdout"), setup, model, seeds, effort, workers, sandbox,
           max_steps, max_cost, timeout)


def _batch(name, task_list: list[Task], setup, model, seeds, effort, workers, sandbox, max_steps, max_cost, timeout):
    s = settings()
    _ensure_knowledge()
    models = [m.strip() for m in (model or s.model).split(",") if m.strip()]
    chosen = parse_setups(setup)
    console.print(f"[bold]{name}[/]: {len(task_list)} tasks x {len(chosen)} setups x {len(models)} models x {seeds} seeds")
    asyncio.run(run_eval(name, task_list, chosen, models, seeds, _store(), _sandbox(sandbox), s,
                         _limits(max_steps, max_cost, timeout), _factory(effort), workers,
                         on_result=lambda run_id, r: _line(r)))
    report(experiment=name, markdown=False)


@app.command()
def demo(seeds: int = 2, workers: int = 6) -> None:
    """Fill the dashboard with an OFFLINE scripted run (no API key; the numbers are meaningless)."""
    from .demo import demo_llm

    s = settings()
    _ensure_knowledge()
    for st in parse_setups("single,no-planner,full,no-rag,no-reviewer"):
        asyncio.run(run_eval("demo-scripted", load_tasks(s.eval_dir, "dev"), [st], ["claude-opus-5-5"], seeds,
                             _store(), get_sandbox("local", s.docker_image), s, Limits(max_steps=30),
                             lambda model, task, seed, k=st.key: demo_llm(task, seed, k), workers))
    console.print("Stored experiment [bold]demo-scripted[/]. Run `macoder serve`.")


@app.command()
def report(experiment: Optional[str] = typer.Option(None), markdown: bool = False) -> None:
    """Results across setups: pass rate (mean ± sd, 95% CI), cost, steps, latency, review and citation rates."""
    rows = summarize(_store(), experiment)
    if not rows:
        console.print("No results yet.")
        return
    if markdown:
        print("| Setup | Model | Split | Pass rate | 95% CI | Cost/task | Steps | Latency | Tests added | Cited docs | Top failure |")
        print("|---|---|---|---|---|---|---|---|---|---|---|")
        for r in rows:
            print(f"| {r['setup']} | {r['model']} | {r['split']} | {r['pass_rate']:.0%} ± {r['pass_rate_std']:.0%} | "
                  f"{r['ci_low']:.0%}–{r['ci_high']:.0%} | ${r['cost_per_task']:.3f} | {r['steps_per_task']:.1f} | "
                  f"{r['latency_per_task']:.0f}s | {r['tests_added_rate']:.0%} | {r['cited_rate']:.0%} | "
                  f"{next(iter(r['failures']), '-')} |")
        return
    table = Table("experiment", "setup", "model", "split", "n", "pass rate", "95% CI", "$/task", "steps", "latency", "tests+", "cited")
    for r in rows:
        table.add_row(r["experiment"], r["setup"], r["model"], r["split"], str(r["results"]),
                      f"{r['pass_rate']:.0%} ± {r['pass_rate_std']:.0%}", f"{r['ci_low']:.0%}–{r['ci_high']:.0%}",
                      f"{r['cost_per_task']:.3f}", f"{r['steps_per_task']:.1f}", f"{r['latency_per_task']:.0f}s",
                      f"{r['tests_added_rate']:.0%}", f"{r['cited_rate']:.0%}")
    console.print(table)


@app.command()
def relabel(result_id: int, category: str) -> None:
    """Override the automatic failure category of a result ('clear' removes the override)."""
    if category != "clear" and category not in CATEGORIES:
        console.print(f"Choose from: {', '.join(CATEGORIES)}")
        raise typer.Exit(2)
    _store().relabel(result_id, None if category == "clear" else category)


@app.command()
def bullet(experiment: str = typer.Option(...), baseline: str = "single", best: str = "full") -> None:
    """Draft a resume bullet from measured numbers only."""
    rows = {(r["setup"], r["model"]): r for r in summarize(_store(), experiment)}
    pair = next(((rows[k], rows[(best, k[1])]) for k in rows if k[0] == baseline and (best, k[1]) in rows), None)
    if not pair:
        console.print(f"Need '{baseline}' and '{best}' results for the same model in '{experiment}'.")
        raise typer.Exit(1)
    a, b = pair
    console.print(
        "Built a multi-agent coding assistant (LangGraph planner, coder, tester, reviewer) with MCP tools "
        f"(GitHub, terminal, database) and internal RAG; evaluated on a {a['results'] // max(a['seeds'], 1)}-task "
        f"benchmark, raising pass rate from {a['pass_rate']:.0%} (single-call baseline) to {b['pass_rate']:.0%} "
        f"at ${b['cost_per_task']:.2f} per task on {b['model']}.")


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Dashboard + JSON API."""
    import uvicorn

    uvicorn.run("macoder.api.main:app", host=host, port=port)


if __name__ == "__main__":
    app()
