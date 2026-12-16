# bugbench: a bug-fixing agent and the benchmark that measures it

An AI agent that fixes bugs in Python repositories, and a 30-task benchmark that measures how
well it does: pass rate, cost, tool calls, latency and **why it failed**. Every task runs in
an isolated sandbox, every step is traced, and the dashboard shows all of it.

```
bugbench experiment --name week3 --variant A,B,C,D,E --model claude-opus-5-5,claude-sonnet-5-5 --seeds 3
```

## Architecture

```mermaid
flowchart LR
    subgraph Benchmark
        T[tasks.jsonl<br/>30 tasks, 6 held out] --> W[Workspace<br/>buggy repo in a temp git checkout]
    end
    subgraph Agent [LangGraph agent]
        P[Planner<br/>read-only tools] --> C[Coder<br/>read, search, edit, run tests]
        C --> TE[Tester<br/>runs the failing tests]
        TE -- fail, retries left --> C
    end
    W --> P
    C <--> S[(Sandbox<br/>Docker, no network)]
    TE <--> S
    TE --> G[Grader<br/>restore tests, run target + full suite]
    G --> F[Failure classifier]
    F --> DB[(SQLite<br/>runs, results, steps)]
    DB --> API[FastAPI + dashboard]
```

| Piece | What it does | Where |
|---|---|---|
| Benchmark | 25 tasks over 5 small libraries (text, money, dates, caching, config): 10 easy (one line), 10 medium (one function), 5 hard (two files). Plus 5 real bug fixes from more-itertools, boltons and toolz (2 easy, 3 medium). 6 held out. | `benchmark/` |
| Workspace | Copies the repo, injects the bug, commits it as the base, so the agent's patch is an exact `git diff`. | `tasks.py` |
| Sandbox | Docker with `--network none`, 1 GB RAM, 1 CPU, 256 pids, all capabilities dropped. Local fallback for machines without Docker. | `sandbox.py` |
| Grader | Restores the original tests (so editing tests can't game the score), runs the failing tests, then the full original suite. | `grader.py` |
| Agent | LangGraph state graph. Planner → Coder → Tester, with test feedback looping back to the coder. | `agent/graph.py` |
| Tools | `list_files`, `read_file`, `search_code`, `edit_file`, `run_tests`; all paths confined to the workspace. | `tools.py` |
| Limits | Max tool calls, max dollars, wall-clock timeout, per-test timeout. | `budget.py` |
| Tracing | Every model call (tokens, cost, latency, model that answered) and tool call, stored per step. | `trace.py`, `store.py` |
| Failure analysis | Sorts each failure: looping, ran out of budget, no patch, tampered tests, wrong file, bad edit, partial fix, misread issue. | `failures.py` |
| MCP server | The benchmark as MCP tools, so Claude Code or any MCP agent can be graded on it too. | `mcp_server.py` |
| Dashboard | Results table with confidence intervals, failure heat map, task × setup matrix, full trace per task. | `api/` |

## Quick start

```bash
uv sync                                   # Python 3.12, installs everything
uv run bugbench validate                  # every task must fail before the fix and pass after
uv run pytest -q                          # 61 offline tests, no API key needed
uv run bugbench demo && uv run bugbench serve   # offline scripted run → http://127.0.0.1:8000
```

To run the real agent you need Claude API access:

```bash
ant auth login            # browser sign-in to the Claude Console, or: export ANTHROPIC_API_KEY=...
make sandbox              # build the Docker sandbox image (Docker must be running)
uv run bugbench run textkit-001 --variant D           # one task, full trace printed
uv run bugbench experiment --name first --seeds 3      # A,B,C,D on the dev split
uv run bugbench report --markdown                     # table for this README
```

Without Docker running, `--sandbox auto` (the default) falls back to the local sandbox and prints a warning.

## The experiment setups

| Key | Setup | What it shows |
|---|---|---|
| A | Single LLM call, no tools. Gets the issue and the repo's files, answers with edits. | The baseline. |
| B | Agent: coder with tools, then one test run. | Whether tools help. |
| C | Agent + planner. | Whether planning helps. |
| D | Agent + planner + up to 2 test-feedback retries. | Whether feedback loops help. |
| E | D + syntax guard on edits + repeated-call guard. | The "fix the top failure causes" step: before (D) and after (E). |

Run each setup several times (`--seeds 3`); agents are noisy. The report gives the mean, the
standard deviation across seeds, and a 95% Wilson interval on the pooled pass rate.

## Results

**No results yet.** Fill this in with `bugbench report --markdown` after you run experiments with a
real model. Only put numbers here that you measured.

| Setup | Model | Split | Pass rate | 95% CI | Cost/task | Steps | Latency | Top failure |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

Held-out result (run once, at the end, with `bugbench holdout`): _not run yet_.

## How the benchmark stays fair

- **Fail before, pass after.** `bugbench validate` (and the test suite) checks every task against its reference fix. Hard tasks are also checked to fail when only one of their files is fixed.
- **No gaming the tests.** Test files are restored from the base commit before grading. A patch that only edits tests is recorded as `tampered_tests`.
- **No regressions.** A task counts as solved only if the target tests pass *and* the original suite still passes.
- **Held-out tasks stay held out.** `experiment` and `run` refuse holdout tasks. `bugbench holdout` runs them, logs the run, and refuses a second run without `--force`. The dashboard and MCP server hide holdout issue text.
- **One model per number.** Claude's server-side refusal fallback is enabled, and each step records which model answered, so a fallback is visible instead of silently mixing models.

## Task format

```json
{
  "id": "ledger-003",
  "repo": "bench/ledger",
  "base_commit": null,
  "issue": "Customers with a discount are overcharged tax...",
  "test_command": "pytest -q tests/test_invoice.py::test_tax_applies_after_discount",
  "difficulty": "medium",
  "split": "dev",
  "bug": [{"file": "ledger/invoice.py", "find": "...", "replace": "..."}],
  "gold_files": ["ledger/invoice.py"]
}
```

Real GitHub repos use the same record: `"repo": "owner/name"`, `"base_commit": "<sha before the fix>"`,
`"test_patch": "patches/<id>.test.diff"` (the tests from the fix commit) and `"gold_patch"` (the real
fix, used by `validate`). The repo is mirrored once into `~/.cache/bugbench`, so the first run needs
network access. `"known_failing"` lists tests that fail in the sandbox whatever the patch (for example,
toolz's version test needs the package pip-installed). They are left out of the regression run, and
`validate` checks that they really do fail on the buggy base.

### The five real tasks

Each comes from a merged bug-fix commit. The agent starts at the commit before the fix, with the
fix commit's tests applied; the issue text is a plain description of the symptom, written for this
benchmark.

| Task | Upstream fix | Bug |
|---|---|---|
| `more-itertools-001` | [more-itertools@71e070b](https://github.com/more-itertools/more-itertools/commit/71e070b) | `all_unique` ignores a falsy key function |
| `boltons-001` | [boltons@766b554](https://github.com/mahmoud/boltons/commit/766b554) | `bytes2human(1024)` returns `'1024B'` |
| `boltons-002` (holdout) | [boltons@1e61524](https://github.com/mahmoud/boltons/commit/1e61524) | `singularize('glass')` returns `'glas'` |
| `boltons-003` | [boltons@a1ea103](https://github.com/mahmoud/boltons/commit/a1ea103) | `addlist` loses values given as an iterator |
| `toolz-001` | [toolz@d2eba03](https://github.com/pytoolz/toolz/commit/d2eba03) | `interpose(x, [])` raises `StopIteration` |

The patches in `benchmark/patches/` are taken from those projects (more-itertools: MIT; boltons and
toolz: BSD-3-Clause) and keep their licences. The upstream `boltons-003` fix also patches a fallback
copy of the class in `urlutils.py`, which only runs when that file is used on its own, so the task is
graded on `dictutils.py` alone.

## Failure categories

| Category | Meaning |
|---|---|
| looping | Repeated the same tool call 3+ times (re-running the tests does not count). |
| ran_out_of_budget | Hit the step, cost or time limit. |
| no_patch | Finished without changing source code. |
| tampered_tests | Only changed tests (restored before grading). |
| wrong_file | Changed files the real fix doesn't touch. |
| bad_edit | Broke the code: syntax/import errors, or other tests now fail. |
| partial_fix | Fixed some of the files a multi-file bug needs. |
| misread_issue | Edited the right place, code runs, behaviour still wrong. |
| error | API or infrastructure error. |

The classifier is a set of explainable rules over the trace and the grade. Spot-check it in the
dashboard and correct a label with `bugbench relabel <result_id> <category>`; the report uses your label.

## Grading another agent through MCP

```bash
claude mcp add bugbench -- uv --directory /path/to/bugfix-agent-bench run bugbench-mcp
```

The client gets `list_tasks`, `start_task`, the sandboxed file tools, `run_tests` and `submit`, and is graded with the same grader as the built-in agent.

## Deploy

The dashboard only reads the SQLite file, so it deploys as one container:

1. Run your experiments; results land in `runs/bugbench.db`.
2. Commit that file (the image copies `runs/`).
3. Render: New → Blueprint → this repo (`render.yaml` at the repo root deploys both dashboards). Railway or Fly: deploy the `Dockerfile` in this folder.

Writes (relabelling from the API) are off unless `BUGBENCH_ALLOW_WRITES=1`.

## Configuration

| Variable | Default | |
|---|---|---|
| `BUGBENCH_MODEL` | `claude-opus-5-5` | Model for `run`/`experiment` when `--model` is not given. |
| `BUGBENCH_EFFORT` | `medium` | `low` … `max`. Effort is a real cost/quality lever; sweep it. |
| `BUGBENCH_SANDBOX` | `auto` | `docker`, `local` or `auto`. |
| `BUGBENCH_DB` | `runs/bugbench.db` | Results database. |
| `BUGBENCH_FALLBACKS` | `1` | Server-side refusal fallback; `0` turns it off. |

## What I would do next

- Grow the real-repository set from 5 tasks to most of the benchmark (~100 tasks), including real multi-file fixes.
- Report cost per *solved* task alongside cost per task; it is the number that decides if an agent is practical.
- An LLM judge for patch quality beyond pass/fail, checked against a hand-labelled sample for bias.
- At 10,000 tasks: a job queue instead of a thread pool, Postgres instead of SQLite, pre-built per-repo images, and the Message Batches API for the single-call baseline at half the price.

## Project layout

```
benchmark/      tasks.jsonl, five vendored repos, sandbox Dockerfile
src/bugbench/   agent/ (graph, baseline, prompts, variants), tools, sandbox, grader,
                failures, experiment, store, mcp_server, api/ (FastAPI + templates), cli
tests/          61 offline tests with a scripted model
```
