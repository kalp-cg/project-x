"""Dashboard (server-rendered) and JSON API over evaluation runs and jobs."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from ..config import settings
from ..eval.run_eval import summarize, task_matrix
from ..failures import CATEGORIES
from ..graph.setups import SETUPS
from ..store import Store
from ..tasks import load_tasks, task_summary

HERE = Path(__file__).parent
app = FastAPI(title="macoder", version="0.1.0")
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")
templates.env.filters["pct"] = lambda x: "–" if x is None else f"{x * 100:.0f}%"
templates.env.filters["usd"] = lambda x: f"${x:.3f}" if x < 1 else f"${x:.2f}"
templates.env.filters["secs"] = lambda x: f"{x:.0f}s" if x >= 10 else f"{x:.1f}s"
templates.env.filters["fromjson"] = lambda s: json.loads(s) if s else None


def store() -> Store:
    return Store(settings().db_path)


def _page(request: Request, name: str, **ctx) -> HTMLResponse:
    return templates.TemplateResponse(request, name, {"setups": SETUPS, "categories": CATEGORIES, **ctx})


def _delta(rows: list[dict], a: str, b: str) -> float | None:
    """Pass-rate difference between two setups on the same model (first model that has both)."""
    by = {(r["setup"], r["model"]): r["pass_rate"] for r in rows}
    for (setup, model), rate in by.items():
        if setup == a and (b, model) in by:
            return rate - by[(b, model)]
    return None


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
    used = sorted({c for r in rows for c in r["failures"]}, key=lambda c: list(CATEGORIES).index(c) if c in CATEGORIES else 99)
    matrix = task_matrix(st, current)
    order = list(SETUPS)
    deltas = {
        "System vs single call": _delta(dev, "full", "single"),
        "Planner": _delta(dev, "full", "no-planner"),
        "Internal RAG": _delta(dev, "full", "no-rag"),
        "Reviewer": _delta(dev, "full", "no-reviewer"),
    }
    return _page(request, "index.html", experiments=experiments, current=current, dev=dev, held=held,
                 used_categories=used, matrix=matrix, cols=sorted({c for v in matrix.values() for c in v},
                                                   key=lambda c: (order.index(c.split(" · ")[0]) if c.split(" · ")[0] in order else 99, c)),
                 max_fail=max((n for r in rows for n in r["failures"].values()), default=1), deltas=deltas)


@app.get("/runs", response_class=HTMLResponse)
def runs(request: Request, experiment: str, setup: str, model: str, failure: str | None = None):
    sql = ("SELECT r.id, r.task_id, r.difficulty, r.split, r.resolved, COALESCE(r.failure_override, r.failure) AS failure,"
           " r.failure_override, r.cost_usd, r.steps, r.latency_s, r.attempts, r.review, r.added_tests, r.citations, ru.seed "
           "FROM results r JOIN runs ru ON ru.id = r.run_id WHERE ru.experiment = ? AND ru.setup = ? AND ru.model = ?")
    params: list = [experiment, setup, model]
    if failure:
        sql += " AND COALESCE(r.failure_override, r.failure) = ?"
        params.append(failure)
    return _page(request, "runs.html", results=store().query(sql + " ORDER BY r.task_id, ru.seed", tuple(params)),
                 experiment=experiment, setup=setup, model=model, failure=failure)


@app.get("/results/{result_id}", response_class=HTMLResponse)
def result_page(request: Request, result_id: int):
    st = store()
    r = st.result(result_id)
    if not r:
        raise HTTPException(404, "no such result")
    steps = st.steps(result_id)
    for s in steps:
        s["args"] = json.loads(s["args"]) if s["args"] else {}
    job = st.query("SELECT * FROM jobs WHERE result_id = ?", (result_id,))
    if job:
        issue = job[0]["task"]
    else:
        tasks = {t.id: t for t in load_tasks(settings().eval_dir, None)}
        issue = task_summary(tasks[r["task_id"]])["issue"] if r["task_id"] in tasks else ""
    return _page(request, "result.html", r=r, steps=steps, issue=issue, job=job[0] if job else None,
                 review=json.loads(r["review"]) if r["review"] else None,
                 cites=json.loads(r["citations"]) if r["citations"] else {"retrieved": [], "cited": []})


@app.get("/jobs", response_class=HTMLResponse)
def jobs_page(request: Request):
    rows = store().query("SELECT j.*, r.resolved, r.cost_usd, r.review FROM jobs j LEFT JOIN results r ON r.id = j.result_id"
                         " ORDER BY j.created_at DESC")
    return _page(request, "jobs.html", jobs=rows)


@app.get("/tasks", response_class=HTMLResponse)
def tasks_page(request: Request):
    return _page(request, "tasks.html", tasks=[task_summary(t) for t in load_tasks(settings().eval_dir, None)])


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
    r = st.result(result_id)
    if not r:
        raise HTTPException(404, "no such result")
    return {**r, "steps": st.steps(result_id)}


@app.get("/api/jobs")
def api_jobs():
    return store().query("SELECT * FROM jobs ORDER BY created_at DESC")


class Label(BaseModel):
    category: str | None


@app.post("/api/results/{result_id}/label")
def api_label(result_id: int, label: Label):
    if not settings().allow_writes:
        raise HTTPException(403, "read-only deployment; set MACODER_ALLOW_WRITES=1")
    if label.category is not None and label.category not in CATEGORIES:
        raise HTTPException(422, f"unknown category; choose from {list(CATEGORIES)}")
    store().relabel(result_id, label.category)
    return {"ok": True}
