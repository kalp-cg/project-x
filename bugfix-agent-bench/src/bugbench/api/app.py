"""Dashboard (server-rendered HTML) and a small JSON API over the results database."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from ..agent.variants import VARIANTS
from ..config import settings
from ..experiment import summarize, task_matrix
from ..failures import CATEGORIES
from ..store import Store
from ..tasks import load_tasks, task_summary

HERE = Path(__file__).parent
app = FastAPI(title="bugbench", version="0.1.0")
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")
templates.env.filters["pct"] = lambda x: "–" if x is None else f"{x * 100:.0f}%"
templates.env.filters["usd"] = lambda x: f"${x:.3f}" if x < 1 else f"${x:.2f}"
templates.env.filters["secs"] = lambda x: f"{x:.0f}s" if x >= 10 else f"{x:.1f}s"
templates.env.filters["fromjson"] = lambda s: json.loads(s) if s else None


def store() -> Store:
    return Store(settings().db_path)


def _page(request: Request, name: str, **ctx) -> HTMLResponse:
    return templates.TemplateResponse(request, name, {"variants": VARIANTS, "categories": CATEGORIES, **ctx})


# --- pages ------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
def index(request: Request, experiment: str | None = None):
    st = store()
    experiments = st.experiments()
    if not experiments:
        return _page(request, "empty.html")
    current = experiment or experiments[0]["experiment"]
    rows = summarize(st, current)
    dev = [r for r in rows if r["split"] == "dev"]
    held = [r for r in rows if r["split"] == "holdout"]
    used = sorted({c for r in rows for c in r["failures"]}, key=list(CATEGORIES).index)
    matrix = task_matrix(st, current)
    setups = sorted({s for cols in matrix.values() for s in cols})
    max_fail = max((n for r in rows for n in r["failures"].values()), default=1)
    return _page(request, "index.html", experiments=experiments, current=current, dev=dev, held=held,
                 used_categories=used, matrix=matrix, setups=setups, max_fail=max_fail,
                 holdout_log=st.holdout_runs())


@app.get("/runs", response_class=HTMLResponse)
def runs(request: Request, experiment: str, variant: str, model: str, failure: str | None = None):
    sql = ("SELECT r.id, r.task_id, r.difficulty, r.split, r.resolved, COALESCE(r.failure_override, r.failure) AS failure,"
           " r.failure_override, r.cost_usd, r.steps, r.latency_s, r.attempts, ru.seed "
           "FROM results r JOIN runs ru ON ru.id = r.run_id WHERE ru.experiment = ? AND ru.variant = ? AND ru.model = ?")
    params: list = [experiment, variant, model]
    if failure:
        sql += " AND COALESCE(r.failure_override, r.failure) = ?"
        params.append(failure)
    results = store().query(sql + " ORDER BY r.task_id, ru.seed", tuple(params))
    return _page(request, "runs.html", results=results, experiment=experiment, variant=variant, model=model,
                 failure=failure)


@app.get("/results/{result_id}", response_class=HTMLResponse)
def result_page(request: Request, result_id: int):
    st = store()
    result = st.result(result_id)
    if not result:
        raise HTTPException(404, "no such result")
    tasks = {t.id: t for t in load_tasks(settings().bench_dir, None)}
    task = tasks.get(result["task_id"])
    steps = st.steps(result_id)
    for s in steps:
        s["args"] = json.loads(s["args"]) if s["args"] else {}
    return _page(request, "result.html", r=result, steps=steps, task=task,
                 issue=task_summary(task)["issue"] if task else "", allow_writes=settings().allow_writes)


@app.get("/tasks", response_class=HTMLResponse)
def tasks_page(request: Request):
    tasks = [task_summary(t) for t in load_tasks(settings().bench_dir, None)]
    return _page(request, "tasks.html", tasks=tasks)


# --- JSON API ---------------------------------------------------------------

@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/experiments")
def api_experiments():
    return store().experiments()


@app.get("/api/summary")
def api_summary(experiment: str | None = None, split: str | None = None):
    return summarize(store(), experiment, split)


@app.get("/api/results/{result_id}")
def api_result(result_id: int):
    st = store()
    result = st.result(result_id)
    if not result:
        raise HTTPException(404, "no such result")
    return {**result, "steps": st.steps(result_id)}


@app.get("/api/tasks")
def api_tasks():
    return [task_summary(t) for t in load_tasks(settings().bench_dir, None)]


class Label(BaseModel):
    category: str | None


@app.post("/api/results/{result_id}/label")
def api_label(result_id: int, label: Label):
    if not settings().allow_writes:
        raise HTTPException(403, "read-only deployment; set BUGBENCH_ALLOW_WRITES=1")
    if label.category is not None and label.category not in CATEGORIES:
        raise HTTPException(422, f"unknown category; choose from {list(CATEGORIES)}")
    store().relabel(result_id, label.category)
    return {"ok": True}
