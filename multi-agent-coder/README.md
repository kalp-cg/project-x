# macoder: a multi-agent coding assistant

Give it a task ("Fix the login bug and add tests") and a repository. A **planner** reads the code
and the team's own documents, a **coder** makes the change, a **tester** writes a regression test
and runs the suite, and a **reviewer** checks the diff against the project's guidelines. Failing
tests and rejected reviews go back to the coder. Nothing leaves your machine until a person
approves it; then it becomes a branch and, if you ask, a pull request.

Every tool reaches the agents through **MCP servers**, every answer that uses internal docs
**cites its source**, and the whole system is **measured**: five setups on a 25-task benchmark,
with pass rate, cost, steps, latency and failure categories.

```
macoder run "Fix the rounding bug and add tests" --repo ~/code/ledger --github me/ledger
macoder approve 3f9c2a1e --open-pr
```

## Architecture

```mermaid
flowchart LR
    U[Task or GitHub issue] --> P
    subgraph Team [LangGraph workflow]
        P[Planner<br/>read + search docs] --> C[Coder<br/>edit + run tests]
        C --> T[Tester<br/>writes regression test]
        T -- tests fail --> C
        T -- tests pass --> R[Reviewer<br/>structured verdict]
        R -- revise --> C
    end
    subgraph MCP [MCP servers]
        WS[workspace<br/>files]
        TM[terminal<br/>Docker sandbox, allowlist]
        KN[knowledge<br/>RAG with sources]
        DB[database<br/>read-only]
        GH[github<br/>read; PR only with approval]
    end
    Team <--> MCP
    R -- approve --> J[(Job awaiting approval)]
    J -- person says yes --> B[Branch → PR]
    Team --> TR[(Trace: every call, tool, test)]
    TR --> D[FastAPI dashboard]
```

| Piece | What it does | Where |
|---|---|---|
| Agents | Planner, coder, tester, reviewer. Each has its own prompt and only the tools it needs (the planner and reviewer cannot edit). | `agents/` |
| Workflow | LangGraph state graph with two loops: tests fail → coder, reviewer says revise → coder. State holds summaries and counters, not transcripts. | `graph/` |
| MCP servers | Five real MCP servers. In-process by default; `MACODER_MCP_TRANSPORT=stdio` runs each one as a subprocess. | `mcp_servers/`, `hub.py` |
| Terminal | Runs only `pytest`, `ruff check`, `git diff`, `git status`, inside Docker with no network, 1 GB, 1 CPU, all capabilities dropped, a time limit. | `mcp_servers/terminal.py`, `sandbox/` |
| Database | SQLite opened read-only, `query_only` on, and an authorizer that refuses every write, `ATTACH` and `PRAGMA` change. For test data. | `mcp_servers/database.py` |
| GitHub | Read issues and PRs. `open_pull_request` needs a single-use approval id that matches the repo and branch; the agents never see this tool. | `mcp_servers/github.py`, `approval.py` |
| Internal RAG | Guidelines, engineering handbook, past PRs, API notes: chunked by heading so every passage has a source like `GUIDELINES.md § Rounding`. BM25 in SQLite by default; pgvector + Voyage embeddings optional. | `rag/` |
| Guardrails | Paths confined to the workspace, `.git` blocked, syntax check before an edit lands, command allowlist, step / dollar / time limits, test files restored before grading. | throughout |
| Errors | A failing tool comes back to the model as an error result with its message; it never crashes the run. API failures are recorded per task and the evaluation goes on. | `hub.py`, `runner.py` |
| Evaluation | 25 tasks of its own (13 easy, 10 medium, 2 two-file), 5 held out, whose correct fix is written only in the team docs; grading tests hidden from the agents. Five setups, several seeds, Wilson intervals, failure categories. | `eval/`, `failures.py` |
| Dashboard | Setup comparison with ablation deltas, failure heat map, task × setup matrix, and per run: plan, patch, review, tests added, sources, full trace with the MCP server of every call. | `api/` |

## Quick start

```bash
uv sync                                         # Python 3.12
uv run macoder validate                         # every task fails before the fix and passes after
uv run pytest -q                                # 29 offline tests, no API key needed
uv run macoder demo && uv run macoder serve     # offline scripted run → http://127.0.0.1:8000
```

The demo drives the real system (MCP servers, RAG, sandbox, grader) with a scripted team whose
choices are dice rolls. Its numbers say nothing about any model and the dashboard labels them so.

To run the real team you need Claude API access:

```bash
ant auth login            # browser sign-in to the Claude Console, or: export ANTHROPIC_API_KEY=...
make sandbox              # build the Docker image the terminal server uses (Docker must be running)
uv run macoder eval --name first --seeds 3                 # all five setups on the dev split
uv run macoder report --markdown
```

Without Docker running, the sandbox falls back to local subprocesses and prints a warning.

## Working on your own repository

```bash
macoder ingest --dir ~/code/ledger/docs --collection ledger      # your guidelines, ADRs, past PRs
macoder run "Fix the rounding bug and add tests" --repo ~/code/ledger --collections ledger,shared \
            --test-command "pytest -q tests/test_rounding.py"
macoder run --github me/ledger --issue 42 --repo ~/code/ledger   # task taken from a GitHub issue
macoder jobs                                                     # what is waiting for you
macoder approve <job>             # shows plan, tests, review, sources, diff; asks before doing anything
macoder approve <job> --open-pr   # also pushes the branch and opens the PR (GITHUB_TOKEN needed)
```

The team works on a throwaway clone of your `HEAD`, so uncommitted changes are neither seen nor
touched. Approving commits the patch to a new branch `macoder/<job>` in your repository without
changing your working tree. Opening a PR asks a second time and goes through the GitHub MCP
server, which checks the approval itself.

## The five setups

| Setup | What runs | Question it answers |
|---|---|---|
| `single` | One LLM call with the task and the relevant files, no tools | Baseline |
| `no-planner` | Coder, tester, reviewer | Does planning help? |
| `full` | Planner, coder, tester, reviewer, MCP tools, internal RAG | Main result |
| `no-rag` | Full system without internal documents | Does RAG help? |
| `no-reviewer` | Full system without the reviewer | Does review catch real errors? |

Every setup gets the same tasks, limits, model and seeds. The holdout split runs once, through
`macoder holdout`, which refuses a second run without `--force`, and its results are shown apart.

## Results

No results yet: the real evaluation needs API access, and no number here is made up. After
`macoder eval`, paste the output of `macoder report --markdown` here. `macoder bullet` drafts a
resume line from the measured numbers only.

## Tasks that need the team's documents

The 25 tasks are written so that the `no-rag` setup measures something. Each issue describes a
symptom the way a colleague would ("refund lines print as `$-12.50`", "a 9.8 MB upload is
rejected although the limit is 10MB") and asks for a fix plus a test. More than one fix looks
reasonable from the issue; only the team's documents say which one is right:

- `eval/knowledge/shared/ENGINEERING.md`: the engineering handbook shared by all repos
  (personal-data masking, date style, review checklist).
- `eval/knowledge/<repo>/GUIDELINES.md`: each library's rules (negative amounts are written
  `-$12.50`, KB/MB are binary, fiscal years are named after the year they start in…).
- `eval/knowledge/<repo>/PR-*.md`: past pull requests whose discussion settled a rule.

The test that grades a task lives in `eval/hidden/` and is copied into the workspace only for
grading, as SWE-bench does. While working, the team runs the visible suite, which passes on the
buggy code, plus whatever regression test the tester writes. So the expected behaviour cannot be
read off a failing test; it has to come from the issue and the docs. `macoder validate` checks
that every task fails before its reference fix and passes after it, and the test suite checks
that the grading test is never in the workspace.

The five libraries are the same as in bugbench, but the code under test is not: each library has
five extra modules (formatting, fees, masking, fiscal periods, cache keys, `.env` parsing, …)
that only these tasks touch.

## Failure categories

`looping` (the same tool call three or more times; re-running tests does not count),
`ran_out_of_budget`, `no_patch`, `tampered_tests`, `wrong_file`, `bad_edit`, `partial_fix`,
`misread_issue`, `error`. They are assigned by rules over the trace and the grade; `macoder relabel`
overrides one by hand and the dashboard shows the override.

## Deploy

The dashboard only reads the results database. Run the evaluation locally, commit
`runs/macoder.db`, and deploy the Dockerfile (`render.yaml` at the repo root deploys both dashboards; Railway and Fly work the
same way). Writes through the API are off unless `MACODER_ALLOW_WRITES=1`.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `MACODER_MODEL` | `claude-opus-5-5` | Model for every agent |
| `MACODER_EFFORT` | `medium` | Effort level |
| `MACODER_FALLBACKS` | `1` | Server-side refusal fallback (the dashboard flags runs answered by another model) |
| `MACODER_SANDBOX` | `auto` | `docker`, `local` or `auto` |
| `MACODER_MCP_TRANSPORT` | `memory` | `stdio` runs every MCP server as its own process |
| `MACODER_RAG_BACKEND` | `bm25` | `pgvector` uses `DATABASE_URL` and Voyage embeddings (`uv sync --extra pgvector`) |
| `MACODER_APP_DB` | unset | A SQLite file exposed read-only to the agents through the database server |
| `GITHUB_TOKEN` | unset | For the GitHub server |
| `MACODER_DB`, `MACODER_RAG_DB`, `MACODER_EVAL_DIR` | `runs/…`, `eval/` | Paths |

## Project layout

```
src/macoder/
  agents/        planner, coder, tester, reviewer, single-call baseline, prompts
  graph/         LangGraph workflow, state, the five setups
  mcp_servers/   workspace, terminal, database, knowledge, github
  rag/           chunking, BM25 store, pgvector store
  sandbox/       Docker and local runners, sandbox Dockerfile
  eval/          concurrent evaluation, summaries, confidence intervals
  api/           FastAPI dashboard and JSON API
  hub.py         MCP client side: routes tool calls, turns errors into results
  runner.py      one task, one setup: workspace → servers → team → grade
  jobs.py        real repositories, approval, branch, pull request
eval/            tasks.jsonl, the five libraries, the knowledge base
tests/           offline tests: MCP servers, RAG, team loops, jobs, API, Claude client
```

## What I would do next

- Run the evaluation on two models and three seeds, then fix the top two failure categories and
  report before and after, as the bugbench project does.
- Add the Browser MCP server (Playwright) for front-end tasks.
- Use real repositories' past PRs as tasks, with their CONTRIBUTING files as the knowledge base.
