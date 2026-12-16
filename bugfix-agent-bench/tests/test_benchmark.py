"""The benchmark itself must be fair: fail before the fix, pass after, no shortcuts."""
import pytest

from bugbench.config import settings
from bugbench.grader import run_target, validate_task
from bugbench.tasks import Workspace, load_tasks

TASKS = load_tasks(settings().bench_dir, split=None)


def test_shape():
    assert len(TASKS) == 25
    assert len({t.id for t in TASKS}) == 25
    assert sum(t.split == "holdout" for t in TASKS) == 5
    assert {t.difficulty for t in TASKS} == {"easy", "medium", "hard"}
    for t in TASKS:
        assert t.gold_files and all(e.file in t.gold_files for e in t.bug)
        if t.difficulty == "hard":
            assert len(t.gold_files) >= 2, f"{t.id}: hard tasks span two or more files"


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
def test_fails_before_and_passes_after(task, bench_dir, sandbox):
    v = validate_task(task, bench_dir, sandbox)
    assert v.fails_before, f"{task.id} passes without a fix"
    assert v.passes_after, f"{task.id} still fails with the reference fix:\n{v.detail}"


@pytest.mark.parametrize("task", [t for t in TASKS if len(t.gold_files) > 1], ids=lambda t: t.id)
def test_multi_file_bugs_need_every_file(task, bench_dir, sandbox):
    """Fixing only one of the files must not be enough, or the task is not really 'hard'."""
    src = bench_dir / "repos" / task.repo_name
    for keep_buggy in task.gold_files:
        with Workspace(task, bench_dir) as ws:
            for f in task.gold_files:
                if f != keep_buggy:
                    (ws.path / f).write_text((src / f).read_text())
            assert not run_target(task, ws, sandbox, 60).ok, f"{task.id} passes with {keep_buggy} still buggy"


def test_holdout_issue_text_is_not_leaked_by_public_summary(bench_dir):
    from bugbench.tasks import task_summary
    for t in TASKS:
        if t.split == "holdout":
            assert t.issue not in str(task_summary(t))
