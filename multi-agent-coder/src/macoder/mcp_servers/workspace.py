"""MCP server: read, search and edit files in one task workspace. Paths cannot leave it."""
from __future__ import annotations

import os
import re
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from .errors import expected_errors

_SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "node_modules"}
MAX_READ_LINES = 400
MAX_HITS = 60


class Files:
    """The file operations, separate from MCP so they are easy to test."""

    def __init__(self, root: Path, syntax_guard: bool = True) -> None:
        self.root = Path(root).resolve()
        self.syntax_guard = syntax_guard

    def resolve(self, rel: str) -> Path:
        path = (self.root / rel).resolve()
        if path != self.root and self.root not in path.parents:
            raise ValueError(f"path is outside the repository: {rel}")
        if ".git" in path.relative_to(self.root).parts:
            raise ValueError("the .git directory is off limits")
        return path

    def walk(self, base: Path):
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS)
            for fn in sorted(filenames):
                if not fn.endswith(".pyc"):
                    yield Path(dirpath) / fn

    def list_files(self, path: str = ".") -> str:
        base = self.resolve(path)
        if not base.is_dir():
            raise ValueError(f"not a directory: {path}")
        files = [str(p.relative_to(self.root)) for p in self.walk(base)]
        extra = f"\n... {len(files) - 400} more" if len(files) > 400 else ""
        return "\n".join(files[:400]) + extra or "(empty)"

    def read_file(self, path: str, start_line: int = 1, end_line: int | None = None) -> str:
        target = self.resolve(path)
        if not target.is_file():
            raise ValueError(f"no such file: {path}")
        lines = target.read_text().splitlines()
        start = max(1, start_line)
        end = min(len(lines), end_line or len(lines), start + MAX_READ_LINES - 1)
        body = "\n".join(f"{i:4d}| {lines[i - 1]}" for i in range(start, end + 1))
        more = f"\n... {len(lines) - end} more lines (use start_line={end + 1})" if end < len(lines) else ""
        return (body or "(empty file)") + more

    def search_code(self, pattern: str, glob: str = "*.py") -> str:
        try:
            rx = re.compile(pattern)
        except re.error:
            rx = re.compile(re.escape(pattern))
        hits = []
        for p in self.walk(self.root):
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

    def edit_file(self, path: str, old_str: str, new_str: str) -> str:
        target = self.resolve(path)
        if old_str == "":
            if target.exists():
                raise ValueError(f"{path} already exists; pass old_str to edit it")
            target.parent.mkdir(parents=True, exist_ok=True)
            new_text = new_str
        else:
            if not target.is_file():
                raise ValueError(f"no such file: {path}")
            text = target.read_text()
            count = text.count(old_str)
            if count == 0:
                raise ValueError("old_str not found. Read the file again and copy the text exactly.")
            if count > 1:
                raise ValueError(f"old_str occurs {count} times; include more surrounding lines.")
            new_text = text.replace(old_str, new_str, 1)
        if self.syntax_guard and target.suffix == ".py":
            try:
                compile(new_text, path, "exec")
            except SyntaxError as exc:
                raise ValueError(f"edit rejected, it would leave a SyntaxError: {exc.msg} (line {exc.lineno})")
        target.write_text(new_text)
        return f"edited {path}\n" + _context(new_text, new_str)


def _context(text: str, snippet: str, around: int = 3) -> str:
    lines = text.splitlines()
    idx = text.find(snippet) if snippet else 0
    line_no = text.count("\n", 0, max(idx, 0))
    lo, hi = max(0, line_no - around), min(len(lines), line_no + snippet.count("\n") + 1 + around)
    return "\n".join(f"{i + 1:4d}| {lines[i]}" for i in range(lo, hi))


def build(root: Path, syntax_guard: bool = True) -> MCPServer:
    files = Files(root, syntax_guard)
    server = MCPServer("workspace", instructions="Files of the repository being fixed.")

    @server.tool()
    @expected_errors
    def list_files(path: str = ".") -> str:
        """List files in the repository (or a sub-directory), one relative path per line."""
        return files.list_files(path)

    @server.tool()
    @expected_errors
    def read_file(path: str, start_line: int = 1, end_line: int | None = None) -> str:
        """Read a text file with line numbers, at most 400 lines per call; page with start_line."""
        return files.read_file(path, start_line, end_line)

    @server.tool()
    @expected_errors
    def search_code(pattern: str, glob: str = "*.py") -> str:
        """Search file contents with a Python regex. Returns path:line: text per match."""
        return files.search_code(pattern, glob)

    @server.tool()
    @expected_errors
    def edit_file(path: str, old_str: str, new_str: str) -> str:
        """Replace old_str (copied exactly, occurring once) with new_str. Empty old_str creates a new file.
        Edits that would leave a Python syntax error are rejected."""
        return files.edit_file(path, old_str, new_str)

    return server
