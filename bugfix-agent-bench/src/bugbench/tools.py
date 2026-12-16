"""The agent's tools. Every path is confined to the task workspace."""
from __future__ import annotations

import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any

from .sandbox import Sandbox, parse_pytest_command
from .tasks import Task, Workspace

_SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "node_modules"}
_NODE_ID = re.compile(r"^[\w./-]+(::[\w\[\]./-]+)*$")
MAX_READ_LINES = 400
MAX_HITS = 60


class ToolError(Exception):
    pass


SPECS: dict[str, dict[str, Any]] = {
    "list_files": {
        "name": "list_files",
        "description": "List files in the repository (or under a sub-directory). Returns one relative path per line.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Directory relative to the repo root. Default: root."}},
            "additionalProperties": False,
        },
    },
    "read_file": {
        "name": "read_file",
        "description": f"Read a text file with line numbers. At most {MAX_READ_LINES} lines per call; use start_line to page.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "start_line": {"type": "integer", "minimum": 1},
                "end_line": {"type": "integer", "minimum": 1},
            },
            "required": ["path"],
            "additionalProperties": False,
        },
    },
    "search_code": {
        "name": "search_code",
        "description": "Search file contents with a Python regular expression. Returns path:line: text for each match.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pattern": {"type": "string"},
                "glob": {"type": "string", "description": "Filename glob such as '*.py'. Default '*.py'."},
            },
            "required": ["pattern"],
            "additionalProperties": False,
        },
    },
    "edit_file": {
        "name": "edit_file",
        "description": (
            "Replace old_str with new_str in a file. old_str must match the file exactly (whitespace included) "
            "and occur exactly once; include surrounding lines to make it unique. "
            "To create a new file, pass an empty old_str and the full content as new_str."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "old_str": {"type": "string"},
                "new_str": {"type": "string"},
            },
            "required": ["path", "old_str", "new_str"],
            "additionalProperties": False,
        },
    },
    "run_tests": {
        "name": "run_tests",
        "description": (
            "Run pytest in the sandbox. With no target, runs the tests named in the task. "
            "target may be a test file or node id, e.g. tests/test_x.py::test_y."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"target": {"type": "string"}},
            "additionalProperties": False,
        },
    },
}

READ_ONLY = ["list_files", "read_file", "search_code"]
ALL_TOOLS = READ_ONLY + ["edit_file", "run_tests"]


class ToolBox:
    def __init__(
        self,
        ws: Workspace,
        sandbox: Sandbox,
        task: Task,
        test_timeout_s: int = 60,
        syntax_guard: bool = False,
        loop_guard: bool = False,
    ) -> None:
        self.ws = ws
        self.root = ws.path.resolve()
        self.sandbox = sandbox
        self.task = task
        self.test_timeout_s = test_timeout_s
        self.syntax_guard = syntax_guard
        self.loop_guard = loop_guard
        self.seen: Counter[str] = Counter()

    @staticmethod
    def schemas(names: list[str]) -> list[dict[str, Any]]:
        return [SPECS[n] for n in names]

    def call(self, name: str, args: dict[str, Any]) -> tuple[str, bool]:
        """Run a tool. Errors come back as (message, True) and never raise."""
        signature = name + json.dumps(args, sort_keys=True)
        self.seen[signature] += 1
        if self.loop_guard and self.seen[signature] > 2 and name != "run_tests":
            return ("You have made this exact call twice already and the result has not changed. "
                    "Use what you learned, or try a different approach.", True)
        try:
            handler = getattr(self, f"_{name}")
        except AttributeError:
            return f"unknown tool: {name}", True
        try:
            return handler(**args), False
        except ToolError as exc:
            return str(exc), True
        except TypeError as exc:
            return f"bad arguments for {name}: {exc}", True
        except (OSError, UnicodeDecodeError) as exc:
            return f"{type(exc).__name__}: {exc}", True

    # -- helpers ------------------------------------------------------------
    def _resolve(self, rel: str) -> Path:
        path = (self.root / rel).resolve()
        if path != self.root and self.root not in path.parents:
            raise ToolError(f"path is outside the repository: {rel}")
        if ".git" in path.relative_to(self.root).parts:
            raise ToolError("the .git directory is off limits")
        return path

    def _walk(self, base: Path):
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS)
            for fn in sorted(filenames):
                if not fn.endswith(".pyc"):
                    yield Path(dirpath) / fn

    # -- tools --------------------------------------------------------------
    def _list_files(self, path: str = ".") -> str:
        base = self._resolve(path)
        if not base.is_dir():
            raise ToolError(f"not a directory: {path}")
        files = [str(p.relative_to(self.root)) for p in self._walk(base)]
        if len(files) > 400:
            return "\n".join(files[:400]) + f"\n... {len(files) - 400} more"
        return "\n".join(files) or "(empty)"

    def _read_file(self, path: str, start_line: int = 1, end_line: int | None = None) -> str:
        target = self._resolve(path)
        if not target.is_file():
            raise ToolError(f"no such file: {path}")
        lines = target.read_text().splitlines()
        start = max(1, start_line)
        end = min(len(lines), end_line or len(lines), start + MAX_READ_LINES - 1)
        body = "\n".join(f"{i:4d}| {lines[i - 1]}" for i in range(start, end + 1))
        more = f"\n... {len(lines) - end} more lines (use start_line={end + 1})" if end < len(lines) else ""
        return (body or "(empty file)") + more

    def _search_code(self, pattern: str, glob: str = "*.py") -> str:
        try:
            rx = re.compile(pattern)
        except re.error:
            rx = re.compile(re.escape(pattern))
        hits = []
        for p in self._walk(self.root):
            if not p.match(glob):
                continue
            try:
                text = p.read_text()
            except UnicodeDecodeError:
                continue
            for i, line in enumerate(text.splitlines(), 1):
                if rx.search(line):
                    hits.append(f"{p.relative_to(self.root)}:{i}: {line.strip()}")
                    if len(hits) >= MAX_HITS:
                        return "\n".join(hits) + "\n... (more matches cut)"
        return "\n".join(hits) or "no matches"

    def _edit_file(self, path: str, old_str: str, new_str: str) -> str:
        target = self._resolve(path)
        if old_str == "":
            if target.exists():
                raise ToolError(f"{path} already exists; pass old_str to edit it")
            target.parent.mkdir(parents=True, exist_ok=True)
            new_text = new_str
        else:
            if not target.is_file():
                raise ToolError(f"no such file: {path}")
            text = target.read_text()
            count = text.count(old_str)
            if count == 0:
                raise ToolError("old_str not found. Read the file again and copy the text exactly.")
            if count > 1:
                raise ToolError(f"old_str occurs {count} times; include more surrounding lines.")
            new_text = text.replace(old_str, new_str, 1)
        if self.syntax_guard and target.suffix == ".py":
            try:
                compile(new_text, path, "exec")
            except SyntaxError as exc:
                raise ToolError(f"edit rejected, it would leave a SyntaxError: {exc.msg} (line {exc.lineno})")
        target.write_text(new_text)
        return f"edited {path}\n" + _context(new_text, new_str)

    def _run_tests(self, target: str | None = None) -> str:
        if target:
            for part in target.split():
                if not _NODE_ID.match(part):
                    raise ToolError(f"invalid test target: {part}")
            args = parse_pytest_command(["pytest", "-q", *target.split()])
        else:
            args = parse_pytest_command(self.task.test_command)
        result = self.sandbox.run_pytest(self.ws.path, args, self.test_timeout_s)
        status = "PASSED" if result.ok else ("TIMED OUT" if result.timed_out else "FAILED")
        return f"{status} (exit {result.exit_code})\n{result.output}"


def _context(text: str, snippet: str, around: int = 3) -> str:
    """A few numbered lines around the edited region, so the model can check its work."""
    lines = text.splitlines()
    idx = text.find(snippet) if snippet else 0
    line_no = text.count("\n", 0, max(idx, 0))
    span = snippet.count("\n") + 1
    lo, hi = max(0, line_no - around), min(len(lines), line_no + span + around)
    return "\n".join(f"{i + 1:4d}| {lines[i]}" for i in range(lo, hi))
