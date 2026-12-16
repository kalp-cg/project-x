"""Grade a workspace: restore original tests, run the failing tests, run the rest."""
from __future__ import annotations

from dataclasses import dataclass, field

from .sandbox.runner import ExecResult, Sandbox, parse_pytest_command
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


def run_agent_tests(task: Task, ws: Workspace, sandbox: Sandbox, timeout_s: int) -> ExecResult:
    """The tests the team can see: the task's tests, or for hidden-test tasks the visible suite."""
    return sandbox.run_pytest(ws.path, parse_pytest_command(task.agent_test_command), timeout_s)


def grade(task: Task, ws: Workspace, sandbox: Sandbox, timeout_s: int = 60) -> Grade:
    """Resolved = the task's failing tests pass AND the original suite still passes.

    The patch is recorded before tests are restored, so tampering stays visible.
    """
    patch = ws.diff()
    changed = ws.changed_files()
    tampered = ws.restore_tests()
    ws.install_hidden_tests()
    target = run_target(task, ws, sandbox, timeout_s)
    regression = None
    if target.ok:
        regression = sandbox.run_pytest(ws.path, ws.protected_test_files(), timeout_s)
    resolved = target.ok and regression is not None and regression.ok
    return Grade(resolved, target, regression, tampered, patch, changed)


@dataclass
class Validation:
    task_id: str
    fails_before: bool
    passes_after: bool
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.fails_before and self.passes_after


def validate_task(task: Task, eval_dir, sandbox: Sandbox, timeout_s: int = 60) -> Validation:
    """A fair task fails in its buggy state and passes once the reference fix is applied."""
    with Workspace(task, eval_dir) as ws:
        ws.install_hidden_tests()
        before = run_target(task, ws, sandbox, timeout_s)
        ws.apply_reference_fix()
        after = grade(task, ws, sandbox, timeout_s)
    detail = "" if after.resolved else (after.regression or after.target).output[-600:]
    return Validation(task.id, not before.ok, after.resolved, detail)
