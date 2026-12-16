"""Grade a workspace: restore original tests, run the failing tests, run the rest."""
from __future__ import annotations

from dataclasses import dataclass, field

from .sandbox import ExecResult, Sandbox, parse_pytest_command
from .tasks import Task, Workspace


@dataclass
class Grade:
    resolved: bool
    target: ExecResult
    regression: ExecResult | None
    tampered_tests: list[str] = field(default_factory=list)
    patch: str = ""
    changed_files: list[str] = field(default_factory=list)


def run_target(task: Task, ws: Workspace, sandbox: Sandbox, timeout_s: int) -> ExecResult:
    return sandbox.run_pytest(ws.path, parse_pytest_command(task.test_command), timeout_s)


def grade(task: Task, ws: Workspace, sandbox: Sandbox, timeout_s: int = 60) -> Grade:
    """Resolved = the task's failing tests pass AND the original suite still passes.

    The patch is recorded before tests are restored, so tampering stays visible.
    """
    patch = ws.diff()
    changed = ws.changed_files()
    tampered = ws.restore_tests()
    target = run_target(task, ws, sandbox, timeout_s)
    regression = None
    if target.ok:
        regression = sandbox.run_pytest(ws.path, ws.regression_args(), timeout_s)
    resolved = target.ok and regression is not None and regression.ok
    return Grade(resolved, target, regression, tampered, patch, changed)


@dataclass
class Validation:
    task_id: str
    fails_before: bool
    passes_after: bool
    detail: str = ""
    known_failing_fail: bool = True  # tests excluded as environment failures do fail on the base

    @property
    def ok(self) -> bool:
        return self.fails_before and self.passes_after and self.known_failing_fail


def validate_task(task: Task, bench_dir, sandbox: Sandbox, timeout_s: int = 60) -> Validation:
    """A fair task fails in its buggy state and passes once the reference fix is applied."""
    with Workspace(task, bench_dir) as ws:
        before = run_target(task, ws, sandbox, timeout_s)
        known = not task.known_failing or not sandbox.run_pytest(ws.path, task.known_failing, timeout_s).ok
        ws.apply_reference_fix()
        after = grade(task, ws, sandbox, timeout_s)
    detail = "" if after.resolved else (after.regression or after.target).output[-600:]
    if not known:
        detail += "\nknown_failing tests pass on the base; they must not be excluded"
    return Validation(task.id, not before.ok, after.resolved, detail, known)
