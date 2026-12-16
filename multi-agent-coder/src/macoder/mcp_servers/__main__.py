"""Run one MCP server over stdio.

    macoder-mcp workspace --root PATH
    macoder-mcp terminal --root PATH [--test-command "pytest -q"]
    macoder-mcp knowledge --collections ledger,shared
    macoder-mcp database --db PATH
    macoder-mcp github
"""
from __future__ import annotations

import argparse
from pathlib import Path

from ..config import settings


def make_server(argv: list[str] | None = None):
    p = argparse.ArgumentParser(prog="macoder-mcp")
    p.add_argument("kind", choices=["workspace", "terminal", "knowledge", "database", "github"])
    p.add_argument("--root", type=Path)
    p.add_argument("--test-command", default="pytest -q")
    p.add_argument("--collections", default="shared")
    p.add_argument("--db", type=Path)
    p.add_argument("--no-syntax-guard", action="store_true")
    a = p.parse_args(argv)
    s = settings()
    if a.kind == "workspace":
        from .workspace import build
        return build(a.root, syntax_guard=not a.no_syntax_guard)
    if a.kind == "terminal":
        from ..sandbox.runner import get_sandbox
        from .terminal import build
        return build(a.root, get_sandbox(s.sandbox, s.docker_image), a.test_command)
    if a.kind == "knowledge":
        from ..rag.retrieve import get_retriever
        from .knowledge import build
        return build(get_retriever(s.rag_backend, s.rag_db), a.collections.split(","))
    if a.kind == "database":
        from .database import build
        return build(a.db or Path(s.app_db or "app.db"))
    from .github import build
    return build(s.github_token, s.db_path)


def main() -> None:
    make_server().run("stdio")


if __name__ == "__main__":
    main()
