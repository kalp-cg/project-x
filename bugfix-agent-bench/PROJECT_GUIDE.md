# Project guide: bugbench

## What this project is

Two things in one:

1. **An AI agent that fixes bugs.** You give it a bug report (an "issue") and a Python repository.
   It reads the code, changes it, and runs the tests until they pass.
2. **A benchmark that measures the agent.** 30 bug-fix tasks, each with a test that fails because
   of the bug. The agent passes a task only if that test passes **and** the rest of the
   repository's tests still pass.

The point is not "I built an agent" but "I built an agent **and measured it honestly**": pass
rate, cost in dollars, number of tool calls, time taken, and **why** it failed when it failed.

## How we approached it

1. **Benchmark first, agent second.** You can't improve what you can't measure. We wrote 5 small
   Python libraries (text, money, dates, cache, config), each with its own tests. Then we created
   25 bugs by changing one line, one function, or two files. Then we added 5 real bug fixes from
   open-source libraries (more-itertools, boltons, toolz): the agent starts at the commit before the
   fix, with the fix commit's tests. Every task is checked: it must fail before the fix and pass after it.
2. **Keep 6 tasks hidden (holdout).** We never look at them while improving the agent. They run
   once at the end, so the final number is not "tuned to the test".
3. **Make cheating impossible.** Each task runs in a fresh copy of the repo, inside a Docker
   sandbox with no internet. Before grading, the original test files are put back, so an agent
   that edits the tests to pass gains nothing.
4. **Build the agent step by step and compare.** The setups:
   - **A** – one single LLM call, no tools (the baseline)
   - **B** – agent with tools, no planner
   - **C** – agent with a planner
   - **D** – C plus retries when tests fail
   - **E** – D plus guards (blocks repeated identical calls and edits that break Python syntax)
5. **Run several times (seeds) and show uncertainty.** LLMs are random, so every setup runs
   several times; we show the average, the spread, and a 95% confidence interval.
6. **Study the failures.** Every failure gets a label (wrong file, bad edit, looping, ran out of
   budget, misread issue …). Fix the most common cause, run again, report before and after.
7. **Show everything.** Every model call and tool call is saved and visible in the dashboard.

## Flow of one task

```
task → fresh copy of repo with the bug → planner → coder (read/search/edit/run tests)
     → tester → (tests fail? back to coder) → grader → failure label → database → dashboard
```

## Files

### Top level
| File | What it contains |
|---|---|
| `README.md` | Full write-up: architecture diagram, quick start, setups, results table |
| `PROJECT_GUIDE.md` | This file |
| `pyproject.toml` / `uv.lock` | Python dependencies and the `bugbench` command |
| `Makefile` | Short commands: `make test`, `make demo`, `make serve`, `make sandbox` |
| `Dockerfile` | Image for deploying the dashboard |
| `../render.yaml` | Deploy config for Render (repo root, both projects) |
| `../.github/workflows/ci.yml` | Lint, validate and test on every push (repo root, both projects) |
| `runs/bugbench.db` | SQLite database with all stored runs (now: offline demo data) |

### `benchmark/` – the tasks
| File | What it contains |
|---|---|
| `tasks.jsonl` | The 30 tasks: issue text, test command, difficulty, dev/holdout, the bug to inject (or, for real repos, the commit and patches) |
| `patches/*.diff` | For the 5 real-repo tasks: the fix commit's tests (`.test.diff`) and its fix (`.gold.diff`) |
| `repos/textkit` | Text helpers (truncate, slugify, title case) + tests |
| `repos/ledger` | Money helpers (rounding, invoices, allocation) + tests |
| `repos/datewise` | Date helpers (business days, durations) + tests |
| `repos/cachekit` | Caches (LRU, TTL) + tests |
| `repos/confkit` | Config loading (env overrides, type coercion) + tests |
| `Dockerfile` | The sandbox image tests run in (Python 3.12 + pytest) |

### `src/bugbench/` – the code
| File | What it contains |
|---|---|
| `config.py` | Settings from environment variables, and the limits (steps, cost, time) |
| `tasks.py` | Loads tasks; creates the workspace (repo copy + bug + git commit) |
| `sandbox.py` | Runs pytest locally or in Docker (no network, limited memory/CPU, timeout) |
| `grader.py` | Restores test files, runs the failing test, then the full test suite |
| `llm.py` | Claude API client (caching, effort, refusal fallback, cost per call) and a fake scripted model for tests |
| `budget.py` | Stops the agent when it hits max steps, max dollars or the time limit |
| `trace.py` | Records every step (model call, tool call, test run) |
| `tools.py` | The agent's tools: list files, read file, search code, edit file, run tests (+ guards) |
| `agent/prompts.py` | The instructions given to planner, coder and baseline |
| `agent/variants.py` | Defines setups A–E |
| `agent/loop.py` | The tool-use loop: ask model → run tools → send results back |
| `agent/graph.py` | LangGraph graph: planner → coder → tester, with retry edge |
| `agent/baseline.py` | Setup A: one call that returns edits as JSON |
| `failures.py` | Gives each failed run a failure category |
| `runner.py` | Runs one task with one setup from start to grade |
| `experiment.py` | Runs many tasks × setups × models × seeds in parallel; computes statistics |
| `store.py` | SQLite tables: runs, results, steps, holdout log |
| `demo.py` | Offline fake agent so the dashboard can be shown without an API key |
| `mcp_server.py` | The benchmark as an MCP server, so other agents (e.g. Claude Code) can be graded |
| `cli.py` | The `bugbench` command: validate, run, experiment, holdout, report, demo, serve … |
| `api/app.py` | FastAPI: dashboard pages and JSON API |
| `api/templates/*.html` | Dashboard pages: results, runs list, one run's trace, tasks |
| `api/static/style.css` | Styling (three colours: paper, ink, red-orange) |

### `tests/` – offline tests (no API key needed)
| File | What it checks |
|---|---|
| `conftest.py` | Shared setup and a fake "perfect" agent |
| `test_benchmark.py` | Every task fails before the fix and passes after; workspaces are correct |
| `test_tools.py` | Tools stay inside the repo; guards block loops and broken edits |
| `test_agent.py` | Each setup works end to end; retries; limits; loop detection |
| `test_stats_api.py` | Statistics and dashboard pages |
| `test_mcp.py` | The MCP server works and refuses hidden tasks |
| `test_llm.py` | The Claude request is built correctly; costs and refusals handled |
