# project-x: coding agents, and an honest way to measure them

Two connected projects, both built with LangGraph, Claude and MCP, and both judged by the same rule:
a task counts as solved only if its failing test passes **and** the rest of the suite still does.

| Folder | What it is |
|---|---|
| [`bugfix-agent-bench/`](bugfix-agent-bench/) | **bugbench**: a bug-fixing agent plus the benchmark that measures it. Sandboxed tasks, a hidden holdout split, five agent setups (single call → planner → retries → guards), confidence intervals, failure categories and a trace dashboard. The benchmark is also an MCP server, so other agents can be graded on it. |
| [`multi-agent-coder/`](multi-agent-coder/) | **macoder**: a planner, coder, tester and reviewer team. Every tool is an MCP server (files, terminal, read-only database, knowledge, GitHub), internal docs are searched with cited sources, and nothing becomes a branch or pull request until a person approves it. Measured with ablations: no planner, no RAG, no reviewer. |

bugbench answers *how good is an agent, and why does it fail*. macoder applies that measurement to a
multi-agent system working on real repositories, with its own 25 tasks whose correct fix is written
only in the team's documents, so the with/without-RAG comparison means something. Each folder has
its own README, quick start and tests, and runs offline (no API key) with `uv sync && uv run pytest -q`.

CI (`.github/workflows/ci.yml`) lints, validates every task and runs both test suites on each push.
`render.yaml` deploys both dashboards.

## Results

Not run yet. Each project's README gets a results table filled in from measured runs only.
