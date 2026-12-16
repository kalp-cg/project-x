"""MCP server: run tests, linters and read-only git commands inside the sandbox, with time limits.

Commands are parsed into argv (no shell) and must start with an allowed prefix.
"""
from __future__ import annotations

import shlex
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from ..sandbox.runner import Sandbox, parse_pytest_command
from .errors import expected_errors

ALLOWED = {
    ("pytest",): lambda rest: ["python", "-m", "pytest", "-p", "no:cacheprovider", "--color=no", *rest],
    ("ruff", "check"): lambda rest: ["ruff", "check", "--no-cache", *rest],
    ("git", "diff"): lambda rest: ["git", "--no-pager", "diff", *rest],
    ("git", "status"): lambda rest: ["git", "status", "--short", *rest],
}


def to_argv(command: str) -> list[str]:
    parts = shlex.split(command)
    for prefix, build in ALLOWED.items():
        if tuple(parts[: len(prefix)]) == prefix:
            rest = parts[len(prefix):]
            for arg in rest:
                if arg.startswith("/") or ".." in arg.split("::")[0].split("/") or arg.startswith("--output"):
                    raise ValueError(f"argument not allowed: {arg}")
            return build(rest)
    allowed = ", ".join(" ".join(p) for p in ALLOWED)
    raise ValueError(f"command not allowed. Allowed commands start with: {allowed}")


def build(root: Path, sandbox: Sandbox, test_command: str = "pytest -q", timeout_s: int = 60) -> MCPServer:
    server = MCPServer("terminal", instructions="Run tests and linters in an isolated sandbox.")
    root = Path(root)

    def _format(result) -> str:
        status = "PASSED" if result.ok else ("TIMED OUT" if result.timed_out else "FAILED")
        return f"{status} (exit {result.exit_code}, {result.duration_s:.1f}s)\n{result.output}"

    @server.tool()
    @expected_errors
    def run_tests(target: str | None = None) -> str:
        """Run pytest. No target runs the task's tests; a target is a test file or node id."""
        args = parse_pytest_command(f"pytest -q {target}" if target else test_command)
        return _format(sandbox.run_pytest(root, args, timeout_s))

    @server.tool()
    @expected_errors
    def run_command(command: str) -> str:
        """Run an allowed command: pytest ..., ruff check ..., git diff ..., git status."""
        return _format(sandbox.run(root, to_argv(command), timeout_s))

    return server
