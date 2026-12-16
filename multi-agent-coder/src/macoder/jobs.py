"""Run the team on a real repository, then hand the result to a person.

Flow: clone the repo's HEAD into a temp dir -> team works there -> result stored
as a job awaiting approval -> `macoder approve` shows the diff, review and
citations and asks a person -> the commit lands on a new branch in the repo
(the working tree is never touched) -> optionally pushed and opened as a PR
through the GitHub MCP server, which checks the approval itself.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
import uuid
from pathlib import Path

from .approval import ApprovalStore
from .hub import ServerSpec, ToolHub
from .mcp_servers import github
from .tasks import BASE_TAG, Task, Workspace, _git


class RepoWorkspace(Workspace):
    """A throwaway clone of a local repository at its current HEAD (uncommitted changes are not included)."""

    def __init__(self, repo_path: Path) -> None:
        self.repo_path = Path(repo_path).resolve()
        self.base_commit = _git(self.repo_path, "rev-parse", "HEAD").strip()
        self._owns_tmp = True
        self.path = Path(tempfile.mkdtemp(prefix="macoder-job-"))
        _git(self.path.parent, "clone", "-q", "--no-hardlinks", str(self.repo_path), str(self.path))
        _git(self.path, "checkout", "-q", self.base_commit)
        _git(self.path, "tag", BASE_TAG)


def adhoc_task(job_id: str, text: str, test_command: str) -> Task:
    return Task(id=f"job-{job_id}", repo="local/repo", issue=text, test_command=test_command,
                difficulty="medium", split="dev")


def new_job_id() -> str:
    return uuid.uuid4().hex[:8]


async def fetch_issue(repo: str, number: int, token: str | None, approvals_db: Path) -> str:
    spec = ServerSpec("github", lambda: github.build(token, approvals_db), ["github"], expose=github.READ_TOOLS)
    async with ToolHub([spec]) as hub:
        out, is_error = await hub.call("get_issue", {"repo": repo, "number": number})
    if is_error:
        raise RuntimeError(out)
    return out


def create_branch(repo_path: Path, base_commit: str, patch: str, message: str, branch: str) -> None:
    """Commit the patch on ``branch`` in the user's repo without touching their working tree."""
    with tempfile.TemporaryDirectory(prefix="macoder-apply-") as tmp:
        clone = Path(tmp) / "repo"
        _git(Path(tmp), "clone", "-q", "--no-hardlinks", str(repo_path), str(clone))
        _git(clone, "checkout", "-q", base_commit)
        subprocess.run(["git", "apply", "--index", "-"], cwd=clone, input=patch, text=True, check=True,
                       capture_output=True)
        _git(clone, "commit", "-q", "--no-gpg-sign", "-m", message)
        subprocess.run(["git", "fetch", "-q", str(clone), f"HEAD:refs/heads/{branch}"], cwd=repo_path, check=True,
                       capture_output=True, text=True)


async def open_pull_request(repo_path: Path, github_repo: str, branch: str, base: str, title: str, body: str,
                            run_id: str, patch: str, token: str | None, approvals_db: Path) -> str:
    """Record the human approval, push the branch with the user's git credentials, open the PR over MCP."""
    approval_id = ApprovalStore(approvals_db).approve(run_id, patch, github_repo, branch)
    subprocess.run(["git", "push", "-q", "origin", branch], cwd=repo_path, check=True, capture_output=True, text=True)
    spec = ServerSpec("github", lambda: github.build(token, approvals_db), ["github"])
    async with ToolHub([spec]) as hub:
        out, is_error = await hub.call("open_pull_request", {"repo": github_repo, "head": branch, "base": base,
                                                             "title": title, "body": body, "approval_id": approval_id})
    if is_error:
        raise RuntimeError(out)
    return json.loads(out)["url"]


def pr_body(result: dict) -> str:
    """Pull request text: what changed, how it was checked, and where the rules came from."""
    review = json.loads(result["review"]) if result.get("review") else {}
    cites = (json.loads(result["citations"]) if result.get("citations") else {}).get("cited", [])
    lines = [result.get("summary") or "", "", "## Plan", "", result.get("plan") or "(no planner)", "",
             "## Review", "", f"Verdict: **{review.get('verdict', 'n/a')}**"]
    lines += [f"- {r}" for r in review.get("reasons", [])]
    if cites:
        lines += ["", "## Sources", ""] + [f"- {c}" for c in cites]
    lines += ["", "_Prepared by macoder's planner, coder, tester and reviewer agents; approved by a person._"]
    return "\n".join(lines)
