"""An MCP server that turns the benchmark into tools, so any MCP client can be graded on it.

Point Claude Code, Claude Desktop or your own agent at it:

    claude mcp add bugbench -- uv --directory /path/to/bugfix-agent-bench run bugbench-mcp

The client calls ``start_task``, works with the sandboxed repo tools, then calls
``submit`` to be graded exactly like the built-in agent. Holdout tasks are refused.
"""
from __future__ import annotations

import json
import uuid

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from .config import settings
from .grader import grade
from .sandbox import get_sandbox
from .tasks import Workspace, load_tasks
from .tools import ToolBox

server = MCPServer(
    "bugbench",
    instructions=(
        "A bug-fixing benchmark. Call list_tasks, then start_task to get a workspace id and an issue. "
        "Use the file tools with that workspace id to fix the bug, run_tests to check, and submit to be graded."
    ),
)
_open: dict[str, ToolBox] = {}


def _box(workspace_id: str) -> ToolBox:
    if workspace_id not in _open:
        raise ToolError(f"unknown workspace {workspace_id!r}; call start_task first")
    return _open[workspace_id]


def _run(workspace_id: str, tool: str, **args) -> str:
    out, is_error = _box(workspace_id).call(tool, {k: v for k, v in args.items() if v is not None})
    if is_error:
        raise ToolError(out)  # ToolError text reaches the client; other exceptions are hidden by MCP
    return out


@server.tool()
def list_tasks() -> str:
    """List the dev-split tasks: id, difficulty and issue text."""
    tasks = load_tasks(settings().bench_dir, "dev")
    return json.dumps([{"id": t.id, "difficulty": t.difficulty, "issue": t.issue} for t in tasks], indent=1)


@server.tool()
def start_task(task_id: str) -> str:
    """Create a fresh workspace for a dev task. Returns the workspace id, the issue and the test command."""
    s = settings()
    try:
        (task,) = load_tasks(s.bench_dir, None, ids=[task_id])
    except KeyError as exc:
        raise ToolError(str(exc)) from exc
    if task.split != "dev":
        raise ToolError("holdout tasks are not available over MCP")
    ws = Workspace(task, s.bench_dir)
    workspace_id = uuid.uuid4().hex[:10]
    _open[workspace_id] = ToolBox(ws, get_sandbox(s.sandbox, s.docker_image), task)
    return json.dumps({"workspace_id": workspace_id, "issue": task.issue, "test_command": task.test_command})


@server.tool()
def list_files(workspace_id: str, path: str = ".") -> str:
    """List files in the task repository."""
    return _run(workspace_id, "list_files", path=path)


@server.tool()
def read_file(workspace_id: str, path: str, start_line: int = 1, end_line: int | None = None) -> str:
    """Read a file with line numbers."""
    return _run(workspace_id, "read_file", path=path, start_line=start_line, end_line=end_line)


@server.tool()
def search_code(workspace_id: str, pattern: str, glob: str = "*.py") -> str:
    """Regex search over the repository."""
    return _run(workspace_id, "search_code", pattern=pattern, glob=glob)


@server.tool()
def edit_file(workspace_id: str, path: str, old_str: str, new_str: str) -> str:
    """Replace old_str (exactly once) with new_str. Empty old_str creates a new file."""
    return _run(workspace_id, "edit_file", path=path, old_str=old_str, new_str=new_str)


@server.tool()
def run_tests(workspace_id: str, target: str | None = None) -> str:
    """Run the task's failing tests, or a given test file / node id, in the sandbox."""
    return _run(workspace_id, "run_tests", target=target)


@server.tool()
def submit(workspace_id: str) -> str:
    """Grade the workspace (original tests restored first) and close it."""
    box = _open.pop(workspace_id, None) or _box(workspace_id)
    try:
        g = grade(box.task, box.ws, box.sandbox)
        return json.dumps({"resolved": g.resolved, "changed_files": g.changed_files,
                           "tampered_tests": g.tampered_tests, "test_output": g.target.output[-2000:]})
    finally:
        box.ws.cleanup()


def main() -> None:
    server.run("stdio")


if __name__ == "__main__":
    main()
