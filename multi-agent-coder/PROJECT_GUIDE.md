# Project guide: macoder

## What this project is

A **team of AI agents that works like a small software team**. You give it a task such as
"Fix the rounding bug and add tests" and a repository:

- **Planner** – reads the code and the team's documents, writes a short plan
- **Coder** – changes the code and runs the tests
- **Tester** – writes a new regression test and checks that all tests pass
- **Reviewer** – checks the change against the project's rules and says "approve" or "revise"

If tests fail → back to the coder. If the reviewer says revise → back to the coder.
At the end **a human approves** before anything becomes a branch or a GitHub pull request.

## How we approached it

1. **Tools through MCP.** The agents don't touch files or the terminal directly. Every tool lives
   in a separate MCP server (files, terminal, database, knowledge, GitHub). This keeps the agents
   simple and the tools safe and reusable.
2. **Safety first.**
   - Terminal: only `pytest`, `ruff check`, `git diff`, `git status`, inside Docker, no internet, with a time limit.
   - Database: read-only; every write is refused.
   - GitHub: opening a PR needs a one-time human approval; the agents can't even see that tool.
   - Files: the agents can't leave the repository folder or touch `.git`.
   - A tool error goes back to the agent as a message; it never crashes the run.
3. **Internal knowledge (RAG).** Real teams have rules the code doesn't show ("tax is applied
   after the discount"). We split the guidelines, handbook and past PRs by heading, so every
   search result has a source like `GUIDELINES.md § Invoices`. The agents cite these sources and
   the dashboard shows them.
4. **Small state.** The LangGraph state keeps only the plan, short summaries and counters, not
   whole conversations, so it stays cheap.
5. **Measure it.** 25 bug-fix tasks of its own (5 held out until the end). The issues describe
   symptoms only; the right fix is written in the team docs, and the grading test is hidden from
   the agents, so RAG has to matter. Five setups compared:
   - `single` – one LLM call (baseline)
   - `no-planner` – without the planner
   - `full` – everything (main result)
   - `no-rag` – without the documents
   - `no-reviewer` – without the reviewer

   For each: pass rate, cost, steps, time, failure reasons, tests added, sources cited.
6. **Real repositories.** `macoder run` works on a throwaway copy of your repo. `macoder approve`
   shows the diff, review and sources, asks you, then creates a branch (and optionally a PR).

## Flow of one task

```
task → planner (+ search docs) → coder → tester ─ tests fail ─→ coder
                                            └─ pass → reviewer ─ revise ─→ coder
                                                        └─ approve → job → human approves → branch / PR
```

## Files

### Top level
| File | What it contains |
|---|---|
| `README.md` | Full write-up: architecture diagram, how to run, setups, config |
| `PROJECT_GUIDE.md` | This file |
| `pyproject.toml` / `uv.lock` | Python dependencies and the `macoder` command |
| `Makefile` | Short commands: `make test`, `make demo`, `make serve`, `make sandbox` |
| `Dockerfile` | Deploying the dashboard (`../render.yaml` at the repo root) |
| `../.github/workflows/ci.yml` | Lint, validate and test on every push (repo root, both projects) |
| `runs/macoder.db` | All stored runs and jobs (now: offline demo data) |
| `runs/knowledge.db` | The search index of the documents (rebuilt automatically) |

### `eval/` – tasks and documents
| File | What it contains |
|---|---|
| `tasks.jsonl` | The 25 tasks: symptom-only issue, the bug to inject, the hidden grading test |
| `hidden/test_hidden_*.py` | One grading test per task; copied in only when grading, never shown to the agents |
| `repos/*` | The five small libraries (bugbench's, plus five modules each that only these tasks use) with their visible tests |
| `knowledge/shared/ENGINEERING.md` | Team-wide rules: always add a regression test, no new dependencies, review checklist |
| `knowledge/<repo>/GUIDELINES.md` | Rules for each library (e.g. rounding, title case) |
| `knowledge/<repo>/PR-*.md` | A past pull request with its discussion |

### `src/macoder/` – the code
| File | What it contains |
|---|---|
| `config.py` | Settings from environment variables, and the limits |
| `tasks.py` | Loads tasks; creates the workspace (repo copy + bug + git commit) |
| `grader.py` | Restores test files, runs the task test and the full suite |
| `budget.py` / `trace.py` | Step/cost/time limits; record of every step |
| `failures.py` | Gives each failed run a failure category |
| `llm.py` | Async Claude API client (caching, effort, refusal fallback, cost) + fake model for tests |
| `hub.py` | Connects to all MCP servers, sends each tool call to the right one, turns errors into messages |
| `approval.py` | Stores human approvals (one-time use, tied to repo and branch) |
| `runner.py` | Runs one task with one setup: workspace → MCP servers → team → grade → citations |
| `jobs.py` | Real repositories: clone, create branch after approval, push, open PR, PR text |
| `store.py` | SQLite tables: runs, results, steps, jobs, holdout log |
| `demo.py` | Offline fake team so the dashboard can be shown without an API key |
| `cli.py` | The `macoder` command: run, approve, jobs, ingest, ask, eval, holdout, report, demo, serve … |
| `agents/prompts.py` | Instructions for planner, coder, tester, reviewer, baseline |
| `agents/base.py` | Shared tool-use loop and which tools each role may use |
| `agents/planner.py` | Planner agent |
| `agents/coder.py` | Coder agent (keeps its conversation across retries) |
| `agents/tester.py` | Tester agent + a fixed test run that decides pass/fail |
| `agents/reviewer.py` | Reviewer agent; returns a JSON verdict with reasons and citations |
| `agents/baseline.py` | The `single` setup: one call that returns edits |
| `graph/state.py` | The small shared state of the workflow |
| `graph/setups.py` | The five setups |
| `graph/workflow.py` | LangGraph graph with the two loops (tests fail, reviewer revise) |
| `mcp_servers/workspace.py` | MCP server: list, read, search, edit files (+ syntax check) |
| `mcp_servers/terminal.py` | MCP server: run tests and allowed commands in the sandbox |
| `mcp_servers/database.py` | MCP server: read-only SQL on a test database |
| `mcp_servers/knowledge.py` | MCP server: search the documents, results with sources |
| `mcp_servers/github.py` | MCP server: read issues/PRs; open PR only with approval |
| `mcp_servers/errors.py` | Makes sure tool error messages reach the agent |
| `mcp_servers/__main__.py` | Starts any server as a separate process (`macoder-mcp`) |
| `rag/ingest.py` | Splits documents by heading and stores them |
| `rag/retrieve.py` | BM25 keyword search and result formatting |
| `rag/pgvector_store.py` | Optional: embeddings in Postgres/pgvector (not tested yet) |
| `sandbox/runner.py` | Runs commands locally or in Docker with limits |
| `sandbox/Dockerfile` | The sandbox image (Python, git, pytest, ruff) |
| `eval/run_eval.py` | Runs tasks × setups × models × seeds in parallel; statistics |
| `api/main.py` | FastAPI: dashboard pages and JSON API |
| `api/templates/*.html` | Pages: results, runs, one run (plan, patch, review, sources, trace), jobs, tasks |
| `api/static/style.css` | Styling (same three colours as bugbench) |

### `tests/` – offline tests (no API key needed)
| File | What it checks |
|---|---|
| `conftest.py` | Shared setup and a fake team that behaves correctly |
| `test_team.py` | Every setup end to end; both loops; citations; loop detection; grading tests stay hidden |
| `test_mcp_servers.py` | Path limits, command allowlist, read-only database, PR approval gate, stdio servers |
| `test_rag.py` | Chunk sources, search finds the right rule, collections stay separate |
| `test_jobs.py` | Real repo flow: run, then branch on approval without touching your files |
| `test_api.py` | Statistics and dashboard pages; hidden task text stays hidden |
| `test_llm.py` | The Claude request is built correctly; refusals handled |
