import json
import shutil
import subprocess

import anyio

from macoder.config import settings
from macoder.graph.setups import SETUPS
from macoder.jobs import RepoWorkspace, adhoc_task, create_branch, pr_body
from macoder.runner import run_task
from macoder.tasks import apply_edits

from conftest import team


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd,
                          capture_output=True, text=True, check=True).stdout


def test_job_on_a_real_repo_then_branch_on_approval(tmp_path, all_tasks, sandbox, limits, scripted):
    s = settings()
    bench = all_tasks["textkit-001"]
    repo = tmp_path / "myrepo"
    shutil.copytree(s.eval_dir / "repos" / "textkit", repo)
    apply_edits(repo, bench.bug)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "init")

    task = adhoc_task("t1", "Fix the truncate bug and add tests: " + bench.issue, "pytest -q tests/test_truncate.py")
    ws = RepoWorkspace(repo)
    try:
        r = anyio.run(lambda: run_task(task, SETUPS["full"], scripted(team(bench)), sandbox, s.eval_dir, limits, s,
                                       ws=ws, collections=["textkit", "shared"]))
    finally:
        ws.cleanup()
    assert r.resolved and r.stop_reason == "approved"
    assert "textkit/truncate.py" in r.patch and "tests/test_regression_" in r.patch, "the PR includes the new test"

    before = (repo / "textkit/truncate.py").read_text()
    create_branch(repo, ws.base_commit, r.patch, "Fix truncate", "macoder/t1")
    assert "macoder/t1" in git(repo, "branch", "--list")
    assert git(repo, "status", "--porcelain") == "", "working tree untouched"
    assert (repo / "textkit/truncate.py").read_text() == before
    shown = git(repo, "show", "macoder/t1:textkit/truncate.py")
    assert "limit - len(suffix)" in shown

    body = pr_body({"summary": r.summary, "plan": r.plan, "review": json.dumps(r.review),
                    "citations": json.dumps(r.citations)})
    assert "## Review" in body and "approve" in body and "## Sources" in body
