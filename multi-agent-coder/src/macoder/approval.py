"""Human approval before anything leaves the machine.

An approval is a row a person creates from the CLI after reading the diff, the
review and the citations. It is bound to one run, one patch hash, one repo and
one branch, and it can be used once. The GitHub MCP server checks it itself, so
an agent cannot talk its way past the gate.
"""
from __future__ import annotations

import getpass
import hashlib
import sqlite3
import uuid
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS approvals (
    id          TEXT PRIMARY KEY,
    run_id      TEXT NOT NULL,
    patch_sha   TEXT NOT NULL,
    repo        TEXT NOT NULL,
    head        TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    approved_at TEXT NOT NULL DEFAULT (datetime('now')),
    used_at     TEXT
);
"""


def patch_sha(patch: str) -> str:
    return hashlib.sha256(patch.encode()).hexdigest()


class ApprovalStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as db:
            db.executescript(SCHEMA)

    def approve(self, run_id: str, patch: str, repo: str, head: str) -> str:
        approval_id = uuid.uuid4().hex
        with sqlite3.connect(self.db_path) as db:
            db.execute(
                "INSERT INTO approvals (id, run_id, patch_sha, repo, head, approved_by) VALUES (?,?,?,?,?,?)",
                (approval_id, run_id, patch_sha(patch), repo, head, getpass.getuser()),
            )
        return approval_id

    def consume(self, approval_id: str, repo: str, head: str) -> dict:
        """Check the approval matches this PR and has not been used; then mark it used."""
        with sqlite3.connect(self.db_path) as db:
            db.row_factory = sqlite3.Row
            row = db.execute("SELECT * FROM approvals WHERE id = ?", (approval_id,)).fetchone()
            if row is None:
                raise PermissionError("no such approval: a person must approve with `macoder approve`")
            if row["used_at"]:
                raise PermissionError("this approval was already used")
            if (row["repo"], row["head"]) != (repo, head):
                raise PermissionError("approval was given for a different repository or branch")
            db.execute("UPDATE approvals SET used_at = datetime('now') WHERE id = ?", (approval_id,))
            return dict(row)
