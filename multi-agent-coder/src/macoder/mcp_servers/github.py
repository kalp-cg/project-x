"""MCP server: read GitHub issues and pull requests; open a PR only with a human approval.

Reads work without a token on public repositories (rate limited); set GITHUB_TOKEN
for private repos and for opening pull requests.
"""
from __future__ import annotations

import json
from pathlib import Path

import httpx
from mcp.server.mcpserver import MCPServer

from ..approval import ApprovalStore
from .errors import expected_errors

API = "https://api.github.com"
READ_TOOLS = ["get_issue", "list_issues", "get_pull_request"]


def build(token: str | None, approvals_db: Path, transport: httpx.BaseTransport | None = None) -> MCPServer:
    server = MCPServer("github", instructions="GitHub issues and pull requests.")
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    client = httpx.Client(base_url=API, headers=headers, timeout=20, transport=transport)
    approvals = ApprovalStore(approvals_db)

    def get(path: str, **params) -> dict | list:
        resp = client.get(path, params=params)
        if resp.status_code >= 400:
            raise ValueError(f"GitHub {resp.status_code}: {resp.text[:300]}")
        return resp.json()

    @server.tool()
    @expected_errors
    def get_issue(repo: str, number: int) -> str:
        """Read one issue: title, body, labels and state. repo is 'owner/name'."""
        i = get(f"/repos/{repo}/issues/{number}")
        return json.dumps({"title": i["title"], "state": i["state"], "body": (i.get("body") or "")[:6000],
                           "labels": [lab["name"] for lab in i.get("labels", [])]})

    @server.tool()
    @expected_errors
    def list_issues(repo: str, state: str = "open", limit: int = 10) -> str:
        """List issues (not pull requests) by most recent."""
        items = get(f"/repos/{repo}/issues", state=state, per_page=min(max(limit, 1), 50))
        return json.dumps([{"number": i["number"], "title": i["title"]} for i in items if "pull_request" not in i])

    @server.tool()
    @expected_errors
    def get_pull_request(repo: str, number: int) -> str:
        """Read a pull request and the files it changed, to learn from similar past fixes."""
        pr = get(f"/repos/{repo}/pulls/{number}")
        files = get(f"/repos/{repo}/pulls/{number}/files", per_page=50)
        return json.dumps({"title": pr["title"], "body": (pr.get("body") or "")[:4000], "merged": pr.get("merged"),
                           "files": [{"file": f["filename"], "patch": (f.get("patch") or "")[:1500]} for f in files]})

    @server.tool()
    @expected_errors
    def open_pull_request(repo: str, head: str, base: str, title: str, body: str, approval_id: str) -> str:
        """Open a pull request. Refused unless approval_id is a human approval for this repo and branch."""
        approvals.consume(approval_id, repo, head)
        if not token:
            raise ValueError("GITHUB_TOKEN is not set")
        resp = client.post(f"/repos/{repo}/pulls", json={"title": title, "head": head, "base": base, "body": body})
        if resp.status_code >= 400:
            raise ValueError(f"GitHub {resp.status_code}: {resp.text[:300]}")
        return json.dumps({"url": resp.json()["html_url"]})

    return server
