"""Sort failed runs into categories, from the trace and the grade alone.

These are heuristics. They are cheap, deterministic and explainable; spot-check
them in the dashboard and override a label with ``bugbench relabel`` when wrong.
"""
from __future__ import annotations

import json
import re
from collections import Counter

from .grader import Grade
from .tasks import Task, is_test_path
from .trace import Trace

CATEGORIES: dict[str, str] = {
    "looping": "Repeated the same tool call three or more times.",
    "ran_out_of_budget": "Hit the step, cost or time limit before finishing.",
    "no_patch": "Finished without changing any source file.",
    "tampered_tests": "Only changed test files (they are restored before grading).",
    "wrong_file": "Changed source files, but none of the files the real fix touches.",
    "bad_edit": "The edit broke the code: import or syntax errors, or other tests now fail.",
    "partial_fix": "Fixed some of the files a multi-file bug needs, not all.",
    "misread_issue": "Edited the right place, code runs, but the behaviour is still wrong.",
    "error": "Infrastructure or API error, not the agent's fault.",
}

_BROKEN = re.compile(
    r"\b(SyntaxError|IndentationError|ImportError|ModuleNotFoundError|NameError|"
    r"errors? during collection)\b"
)


def max_repeats(trace: Trace) -> int:
    # Re-running the same tests after each change is normal, so run_tests never counts as a repeat.
    sigs = Counter(s.name + json.dumps(s.args, sort_keys=True) for s in trace.tool_calls() if s.name != "run_tests")
    return max(sigs.values(), default=0)


def classify(task: Task, grade: Grade, trace: Trace, stop_reason: str, error: str | None) -> str | None:
    if grade.resolved:
        return None
    if error:
        return "error"
    if max_repeats(trace) >= 3:
        return "looping"
    if stop_reason in ("max_steps", "max_cost", "timeout"):
        return "ran_out_of_budget"
    source_changes = {f for f in grade.changed_files if not is_test_path(f)}
    if not source_changes:
        return "tampered_tests" if grade.tampered_tests else "no_patch"
    gold = set(task.gold_files)
    if gold and not gold & source_changes:
        return "wrong_file"
    target_broken = bool(_BROKEN.search(grade.target.output))
    regression_broken = grade.target.ok and grade.regression is not None and not grade.regression.ok
    if target_broken or regression_broken:
        return "bad_edit"
    if gold and not gold <= source_changes:
        return "partial_fix"
    return "misread_issue"
