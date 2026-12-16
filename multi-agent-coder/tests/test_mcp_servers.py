import json
import sqlite3

import anyio
import httpx
import pytest
from mcp.client.client import Client

from macoder.approval import ApprovalStore
from macoder.config import settings
from macoder.hub import ServerSpec, ToolHub
from macoder.mcp_servers import database, github, terminal, workspace
from macoder.tasks import Workspace


def call(server, name, args):
    async def go():
        async with Client(server) as c:
            return await c.call_tool(name, args)
    res = anyio.run(go)
    return "".join(getattr(x, "text", "") for x in res.content), res.is_error


@pytest.fixture
def ws(all_tasks):
    with Workspace(all_tasks["textkit-101"], settings().eval_dir) as w:
        yield w


def test_workspace_confines_paths(ws):
    srv = workspace.build(ws.path)
    for bad in ["../x.py", "/etc/passwd", ".git/config"]:
        assert call(srv, "read_file", {"path": bad})[1]
    out, err = call(srv, "read_file", {"path": "textkit/truncate.py"})
    assert not err and "def truncate" in out


def test_workspace_syntax_guard(ws):
    out, err = call(workspace.build(ws.path), "edit_file",
                    {"path": "textkit/truncate.py", "old_str": "def truncate(", "new_str": "def truncate(("})
    assert err and "SyntaxError" in out


def test_terminal_allowlist(ws, sandbox):
    srv = terminal.build(ws.path, sandbox, "pytest -q tests/test_mask.py")
    for bad in ["rm -rf /", "pytest; rm -rf /", "python -c 'print(1)'", "git push", "pytest /etc", "curl x"]:
        assert call(srv, "run_command", {"command": bad})[1], bad
    out, err = call(srv, "run_tests", {})
    assert not err and out.startswith("PASSED")  # visible tests pass; the grading test is hidden
    out, err = call(srv, "run_command", {"command": "git status"})
    assert not err


def test_database_is_read_only(tmp_path):
    path = tmp_path / "app.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE users (id INTEGER, email TEXT)")
        db.execute("INSERT INTO users VALUES (1, 'a@test'), (2, 'b@test')")
    srv = database.build(path)
    assert json.loads(call(srv, "list_tables", {})[0]) == ["users"]
    assert len(json.loads(call(srv, "query", {"sql": "SELECT * FROM users"})[0])) == 2
    for sql in ["DELETE FROM users", "INSERT INTO users VALUES (3, 'c')", "DROP TABLE users",
                "UPDATE users SET email = 'x'", "ATTACH DATABASE 'x.db' AS x", "PRAGMA writable_schema = 1"]:
        assert call(srv, "query", {"sql": sql})[1], sql
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 2


def test_github_pr_needs_a_matching_unused_approval(tmp_path):
    opened = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            opened.append(json.loads(request.content))
            return httpx.Response(201, json={"html_url": "https://github.com/o/r/pull/9"})
        return httpx.Response(200, json={"title": "Bug", "state": "open", "body": "it breaks", "labels": []})

    db = tmp_path / "m.db"
    srv = github.build("token", db, transport=httpx.MockTransport(handler))
    args = {"repo": "o/r", "head": "macoder/abc", "base": "main", "title": "t", "body": "b"}

    out, err = call(srv, "open_pull_request", {**args, "approval_id": "made-up"})
    assert err and "approve" in out and not opened

    approval = ApprovalStore(db).approve("run1", "diff", "o/r", "macoder/other-branch")
    assert call(srv, "open_pull_request", {**args, "approval_id": approval})[1]

    approval = ApprovalStore(db).approve("run1", "diff", "o/r", "macoder/abc")
    out, err = call(srv, "open_pull_request", {**args, "approval_id": approval})
    assert not err and "pull/9" in out and len(opened) == 1
    assert call(srv, "open_pull_request", {**args, "approval_id": approval})[1], "approvals are single use"

    assert json.loads(call(srv, "get_issue", {"repo": "o/r", "number": 1})[0])["title"] == "Bug"


def test_agents_never_see_the_pr_tool(tmp_path):
    spec = ServerSpec("github", lambda: github.build(None, tmp_path / "m.db"), ["github"], expose=github.READ_TOOLS)

    async def go():
        async with ToolHub([spec]) as hub:
            return hub.names
    assert "open_pull_request" not in anyio.run(go)


def test_stdio_transport_runs_servers_as_subprocesses(ws, monkeypatch):
    monkeypatch.setenv("MACODER_SANDBOX", "local")
    specs = [ServerSpec("workspace", None, ["workspace", "--root", str(ws.path)])]

    async def go():
        async with ToolHub(specs, transport="stdio") as hub:
            return await hub.call("list_files", {"path": "textkit"}), await hub.call("nope", {})
    (out, err), (_, missing_err) = anyio.run(go)
    assert not err and "textkit/truncate.py" in out
    assert missing_err
