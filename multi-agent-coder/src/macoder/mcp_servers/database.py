"""MCP server: inspect a SQLite database read-only, to understand data bugs.

Three layers keep it read-only: the file is opened with mode=ro, the connection
sets query_only, and an authorizer allows nothing but reads. Use test data only.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from .errors import expected_errors

MAX_ROWS = 50
_ALLOWED_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}


def _authorizer(action, arg1, arg2, db_name, source):
    if action == sqlite3.SQLITE_PRAGMA and arg1 in ("table_info", "table_list"):
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_OK if action in _ALLOWED_ACTIONS else sqlite3.SQLITE_DENY


def connect_readonly(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)
    db.execute("PRAGMA query_only = ON")
    db.set_authorizer(_authorizer)
    return db


def build(db_path: Path) -> MCPServer:
    server = MCPServer("database", instructions="Read-only access to the application's test database.")

    def run(sql: str, params: tuple = ()) -> list[dict]:
        db = connect_readonly(db_path)
        try:
            cur = db.execute(sql, params)
            cols = [c[0] for c in cur.description or []]
            return [dict(zip(cols, row)) for row in cur.fetchmany(MAX_ROWS)]
        finally:
            db.close()

    @server.tool()
    @expected_errors
    def list_tables() -> str:
        """List the tables in the database."""
        return json.dumps([r["name"] for r in run("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")])

    @server.tool()
    @expected_errors
    def describe_table(table: str) -> str:
        """Columns and types of one table."""
        if not table.replace("_", "").isalnum():
            raise ValueError("invalid table name")
        return json.dumps(run(f"PRAGMA table_info({table})"), default=str)

    @server.tool()
    @expected_errors
    def query(sql: str) -> str:
        """Run a read-only SELECT. At most 50 rows come back."""
        try:
            return json.dumps(run(sql), default=str)
        except sqlite3.DatabaseError as exc:
            raise ValueError(f"query refused or failed: {exc}") from exc

    return server
