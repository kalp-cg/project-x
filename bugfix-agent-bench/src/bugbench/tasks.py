"""Benchmark tasks and the throwaway git workspaces the agent works in.

A task is one JSON line in ``benchmark/tasks.jsonl``. Two sources are supported:

* ``repo: "bench/<name>"``: a small repo vendored in ``benchmark/repos/<name>``.
  The task's ``bug`` edits are applied to the clean code to create the buggy
  state; the reference fix is the same edits reversed.
* ``repo: "owner/name"`` with ``base_commit``: a real GitHub repo. The commit
  before the fix is checked out, ``test_patch`` adds the tests from the fix
  commit, and ``gold_patch`` (optional) is the real fix used by ``validate``.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

BASE_TAG = "bugbench-base"
_TEST_PATH = re.compile(r"(^|/)(tests?/|test_[^/]*\.py$|[^/]*_test\.py$|conftest\.py$)")


class BugEdit(BaseModel):
    file: str
    find: str
    replace: str


class Task(BaseModel):
    id: str
    repo: str
    base_commit: str | None = None
    issue: str
    test_command: str
    difficulty: Literal["easy", "medium", "hard"]
    split: Literal["dev", "holdout"]
    bug: list[BugEdit] = Field(default_factory=list)
    gold_files: list[str] = Field(default_factory=list)
    test_patch: str | None = None
    gold_patch: str | None = None
    # Tests that fail in the sandbox whatever the patch (e.g. they need the package pip-installed).
    # They are left out of the regression run; ``validate`` checks they really fail on the base.
    known_failing: list[str] = Field(default_factory=list)

    @property
    def is_vendored(self) -> bool:
        return self.repo.startswith("bench/")

    @property
    def repo_name(self) -> str:
        return self.repo.split("/", 1)[1]


def load_tasks(
    bench_dir: Path,
    split: str | None = "dev",
    ids: list[str] | None = None,
) -> list[Task]:
    """Load tasks. ``split=None`` means all splits; asking for ids ignores split."""
    tasks = []
    for line in (bench_dir / "tasks.jsonl").read_text().splitlines():
        if line.strip():
            tasks.append(Task.model_validate_json(line))
    if ids:
        wanted = set(ids)
        found = [t for t in tasks if t.id in wanted]
        missing = wanted - {t.id for t in found}
        if missing:
            raise KeyError(f"unknown task ids: {sorted(missing)}")
        return found
    if split:
        tasks = [t for t in tasks if t.split == split]
    return tasks


def is_test_path(path: str) -> bool:
    return bool(_TEST_PATH.search(path))


def _git(cwd: Path, *args: str, check: bool = True) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=False,
        env={"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "PATH": "/usr/bin:/bin:/usr/local/bin",
             "GIT_AUTHOR_NAME": "bugbench", "GIT_AUTHOR_EMAIL": "bench@localhost",
             "GIT_COMMITTER_NAME": "bugbench", "GIT_COMMITTER_EMAIL": "bench@localhost"},
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout


def apply_edits(root: Path, edits: list[BugEdit]) -> None:
    """Apply find/replace edits; each ``find`` must occur exactly once."""
    for edit in edits:
        path = root / edit.file
        text = path.read_text()
        count = text.count(edit.find)
        if count != 1:
            raise ValueError(f"{edit.file}: expected the snippet once, found {count} times")
        path.write_text(text.replace(edit.find, edit.replace, 1))


class Workspace:
    """A temporary git checkout of a task in its buggy state.

    The buggy state is committed and tagged, so ``diff()`` is exactly the
    agent's change and ``restore_tests()`` can undo any edits to test files.
    """

    def __init__(self, task: Task, bench_dir: Path, root: Path | None = None) -> None:
        self.task = task
        self.bench_dir = bench_dir
        self._owns_tmp = root is None
        self.path = Path(root or tempfile.mkdtemp(prefix=f"bugbench-{task.id}-"))
        self._build()

    # -- construction -------------------------------------------------------
    def _build(self) -> None:
        task = self.task
        if task.is_vendored:
            src = self.bench_dir / "repos" / task.repo_name
            shutil.copytree(src, self.path, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
            apply_edits(self.path, task.bug)
            _git(self.path, "init", "-q")
        else:
            if not task.base_commit:
                raise ValueError(f"{task.id}: git tasks need base_commit")
            cache = _repo_cache(task.repo)
            _git(self.path.parent, "clone", "-q", "--no-checkout", str(cache), str(self.path))
            _git(self.path, "checkout", "-q", task.base_commit)
            if task.test_patch:
                _git(self.path, "apply", str(self.bench_dir / task.test_patch))
            shutil.rmtree(self.path / ".git")
            _git(self.path, "init", "-q")
        _git(self.path, "add", "-A")
        _git(self.path, "commit", "-q", "-m", "buggy base", "--no-gpg-sign")
        _git(self.path, "tag", BASE_TAG)

    # -- inspection ---------------------------------------------------------
    def protected_test_files(self) -> list[str]:
        files = _git(self.path, "ls-tree", "-r", "--name-only", BASE_TAG).splitlines()
        return [f for f in files if is_test_path(f)]

    def regression_args(self) -> list[str]:
        """pytest arguments for the full original suite: its test modules, minus known failures."""
        mods = [f for f in self.protected_test_files() if re.search(r"(^|/)(test_[^/]*|[^/]*_test)\.py$", f)]
        return mods + [arg for node in self.task.known_failing for arg in ("--deselect", node)]

    def changed_files(self) -> list[str]:
        _git(self.path, "add", "-A")
        out = _git(self.path, "diff", "--cached", "--name-only", BASE_TAG)
        return [f for f in out.splitlines() if f]

    def diff(self) -> str:
        _git(self.path, "add", "-A")
        return _git(self.path, "diff", "--cached", BASE_TAG, "--", ".", ":(exclude)*.pyc")

    # -- grading helpers ----------------------------------------------------
    def restore_tests(self) -> list[str]:
        """Put every original test file back. Returns the ones that had been changed."""
        protected = set(self.protected_test_files())
        touched = [f for f in self.changed_files() if f in protected]
        if touched:
            _git(self.path, "checkout", BASE_TAG, "--", *touched)
        return touched

    def reset_file(self, path: str) -> None:
        """Put one file back to its state in the buggy base commit."""
        _git(self.path, "checkout", BASE_TAG, "--", path)

    def apply_reference_fix(self) -> None:
        if self.task.is_vendored:
            src = self.bench_dir / "repos" / self.task.repo_name
            for edit in self.task.bug:
                shutil.copyfile(src / edit.file, self.path / edit.file)
        elif self.task.gold_patch:
            _git(self.path, "apply", str(self.bench_dir / self.task.gold_patch))
        else:
            raise ValueError(f"{self.task.id}: no reference fix available")

    def cleanup(self) -> None:
        if self._owns_tmp:
            shutil.rmtree(self.path, ignore_errors=True)

    def __enter__(self) -> Workspace:
        return self

    def __exit__(self, *exc: object) -> None:
        self.cleanup()


def _repo_cache(repo: str) -> Path:
    """A local mirror of a GitHub repo, cloned once and reused."""
    cache = Path.home() / ".cache" / "bugbench" / "repos" / repo.replace("/", "__")
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        _git(cache.parent, "clone", "-q", "--mirror", f"https://github.com/{repo}.git", str(cache))
    return cache


def task_summary(task: Task) -> dict:
    """Task fields that are safe to show publicly (holdout issue text is hidden)."""
    data = json.loads(task.model_dump_json(include={"id", "repo", "difficulty", "split", "gold_files"}))
    data["issue"] = task.issue if task.split == "dev" else "(hidden: holdout task)"
    return data
