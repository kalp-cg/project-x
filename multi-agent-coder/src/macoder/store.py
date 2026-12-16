"""SQLite storage for runs, per-task results, step traces and ad-hoc jobs."""
from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id          TEXT PRIMARY KEY,
    experiment  TEXT NOT NULL,
    setup       TEXT NOT NULL,
    model       TEXT NOT NULL,
    seed        INTEGER NOT NULL,
    split       TEXT NOT NULL,
    sandbox     TEXT NOT NULL,
    config      TEXT NOT NULL,
    started_at  TEXT NOT NULL DEFAULT (datetime('now')),
    finished_at TEXT
);
CREATE TABLE IF NOT EXISTS results (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id            TEXT NOT NULL REFERENCES runs(id),
    task_id           TEXT NOT NULL,
    difficulty        TEXT NOT NULL,
    split             TEXT NOT NULL,
    resolved          INTEGER NOT NULL,
    failure           TEXT,
    failure_override  TEXT,
    stop_reason       TEXT,
    attempts          INTEGER,
    cost_usd          REAL NOT NULL,
    steps             INTEGER NOT NULL,
    llm_calls         INTEGER NOT NULL,
    input_tokens      INTEGER NOT NULL,
    output_tokens     INTEGER NOT NULL,
    latency_s         REAL NOT NULL,
    plan              TEXT,
    summary           TEXT,
    patch             TEXT,
    changed_files     TEXT,
    tampered_tests    TEXT,
    test_output       TEXT,
    regression_output TEXT,
    error             TEXT,
    served_models     TEXT,
    review            TEXT,
    review_rounds     INTEGER,
    test_rounds       INTEGER,
    added_tests       TEXT,
    citations         TEXT,
    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS steps (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id     INTEGER NOT NULL REFERENCES results(id),
    idx           INTEGER NOT NULL,
    role          TEXT NOT NULL,
    kind          TEXT NOT NULL,
    name          TEXT NOT NULL,
    args          TEXT,
    output        TEXT,
    is_error      INTEGER NOT NULL,
    input_tokens  INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    cost_usd      REAL NOT NULL,
    latency_ms    INTEGER NOT NULL,
    model         TEXT,
    server        TEXT,
    ts            REAL
);
CREATE TABLE IF NOT EXISTS jobs (
    id          TEXT PRIMARY KEY,
    result_id   INTEGER REFERENCES results(id),
    repo_path   TEXT NOT NULL,
    github_repo TEXT,
    base_commit TEXT NOT NULL,
    task        TEXT NOT NULL,
    status      TEXT NOT NULL,
    branch      TEXT,
    pr_url      TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS holdout_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    experiment TEXT NOT NULL,
    ran_at     TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_results_run ON results(run_id);
CREATE INDEX IF NOT EXISTS idx_steps_result ON steps(result_id);
"""


class Store:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA foreign_keys=ON")
        try:
            yield db
            db.commit()
        finally:
            db.close()

    # -- writes -------------------------------------------------------------
    def create_run(self, run_id: str, experiment: str, setup: str, model: str, seed: int,
                   split: str, sandbox: str, config: dict[str, Any]) -> None:
        with self.connect() as db:
            db.execute(
                "INSERT INTO runs (id, experiment, setup, model, seed, split, sandbox, config) VALUES (?,?,?,?,?,?,?,?)",
                (run_id, experiment, setup, model, seed, split, sandbox, json.dumps(config)),
            )

    def finish_run(self, run_id: str) -> None:
        with self.connect() as db:
            db.execute("UPDATE runs SET finished_at = datetime('now') WHERE id = ?", (run_id,))

    def save_result(self, run_id: str, r: dict[str, Any], steps: list[dict[str, Any]]) -> int:
        cols = [
            "task_id", "difficulty", "split", "resolved", "failure", "stop_reason", "attempts", "cost_usd",
            "steps", "llm_calls", "input_tokens", "output_tokens", "latency_s", "plan", "summary", "patch",
            "changed_files", "tampered_tests", "test_output", "regression_output", "error", "served_models",
            "review", "review_rounds", "test_rounds", "added_tests", "citations",
        ]
        values = [json.dumps(r[c]) if isinstance(r.get(c), (list, dict)) else r.get(c) for c in cols]
        with self.connect() as db:
            cur = db.execute(
                f"INSERT INTO results (run_id, {', '.join(cols)}) VALUES (?, {', '.join('?' * len(cols))})",
                [run_id, *values],
            )
            result_id = cur.lastrowid
            db.executemany(
                "INSERT INTO steps (result_id, idx, role, kind, name, args, output, is_error, input_tokens,"
                " output_tokens, cost_usd, latency_ms, model, server, ts) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [(result_id, s["idx"], s["role"], s["kind"], s["name"], json.dumps(s["args"], default=str),
                  s["output"], int(s["is_error"]), s["input_tokens"], s["output_tokens"], s["cost_usd"],
                  s["latency_ms"], s["model"], s.get("server", ""), s["ts"]) for s in steps],
            )
        return int(result_id)

    def relabel(self, result_id: int, category: str | None) -> None:
        with self.connect() as db:
            db.execute("UPDATE results SET failure_override = ? WHERE id = ?", (category, result_id))

    def log_holdout(self, experiment: str) -> None:
        with self.connect() as db:
            db.execute("INSERT INTO holdout_log (experiment) VALUES (?)", (experiment,))

    # -- reads --------------------------------------------------------------
    def query(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        with self.connect() as db:
            return [dict(row) for row in db.execute(sql, params).fetchall()]

    def holdout_runs(self) -> list[dict[str, Any]]:
        return self.query("SELECT * FROM holdout_log ORDER BY id")

    def experiments(self) -> list[dict[str, Any]]:
        return self.query(
            "SELECT experiment, MIN(started_at) AS started_at, MAX(split) AS split, COUNT(DISTINCT id) AS runs "
            "FROM runs WHERE experiment != 'jobs' GROUP BY experiment ORDER BY started_at DESC"
        )

    def result(self, result_id: int) -> dict[str, Any] | None:
        rows = self.query(
            "SELECT r.*, ru.experiment, ru.setup, ru.model, ru.seed FROM results r JOIN runs ru ON ru.id = r.run_id "
            "WHERE r.id = ?", (result_id,))
        return rows[0] if rows else None

    def create_job(self, job_id: str, result_id: int, repo_path: str, github_repo: str | None,
                   base_commit: str, task: str, status: str) -> None:
        with self.connect() as db:
            db.execute("INSERT INTO jobs (id, result_id, repo_path, github_repo, base_commit, task, status)"
                       " VALUES (?,?,?,?,?,?,?)", (job_id, result_id, repo_path, github_repo, base_commit, task, status))

    def update_job(self, job_id: str, **fields: Any) -> None:
        sets = ", ".join(f"{k} = ?" for k in fields)
        with self.connect() as db:
            db.execute(f"UPDATE jobs SET {sets} WHERE id = ?", (*fields.values(), job_id))

    def job(self, job_id: str) -> dict[str, Any] | None:
        rows = self.query("SELECT * FROM jobs WHERE id = ?", (job_id,))
        return rows[0] if rows else None

    def steps(self, result_id: int) -> list[dict[str, Any]]:
        return self.query("SELECT * FROM steps WHERE result_id = ? ORDER BY idx", (result_id,))
