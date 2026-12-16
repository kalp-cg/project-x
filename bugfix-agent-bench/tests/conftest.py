"""Shared fixtures: a scripted 'model' that behaves like a competent agent, offline and free."""
from __future__ import annotations

import itertools
import json

import pytest

from bugbench.agent import prompts
from bugbench.config import Limits, settings
from bugbench.llm import ScriptedLLM, ToolCall
from bugbench.sandbox import LocalSandbox
from bugbench.tasks import load_tasks

_ids = itertools.count()


def call(name: str, **args) -> ToolCall:
    return ToolCall(f"toolu_{next(_ids)}", name, args)


def _last_user(messages):
    return messages[-1]["content"]


def _last_tool_names(messages):
    """Names of the tool calls answered by the latest tool_result message."""
    if len(messages) < 2 or not isinstance(messages[-1]["content"], list):
        return []
    return [b["name"] for b in messages[-2]["content"] if isinstance(b, dict) and b.get("type") == "tool_use"]


def oracle(task, wrong_first: bool = False, wrong_edit: tuple[str, str] | None = None):
    """A policy that plans, applies the reference fix (reversed bug edits), runs tests and stops.

    With ``wrong_first`` its first attempt applies ``wrong_edit`` instead.
    """
    def policy(system, messages, tools):
        if system == prompts.BASELINE:
            edits = [{"path": b.file, "old_str": b.replace, "new_str": b.find} for b in task.bug]
            return json.dumps({"explanation": "reference fix", "edits": edits})
        if system == prompts.PLANNER:
            if len(messages) == 1:
                return [call("list_files")]
            return f"FILES: {', '.join(task.gold_files)}\nCAUSE: see issue\nFIX: revert the bug"
        last = _last_user(messages)
        if isinstance(last, str):  # a fresh instruction: first try or a retry
            is_retry = "still fail" in last
            if wrong_first:
                path, (old, new) = task.bug[0].file, wrong_edit
                if is_retry:  # undo our own wrong edit, this time correctly
                    return [call("edit_file", path=path, old_str=new, new_str=task.bug[0].find)]
                return [call("edit_file", path=path, old_str=old, new_str=new)]
            return [call("edit_file", path=b.file, old_str=b.replace, new_str=b.find) for b in task.bug]
        names = _last_tool_names(messages)
        if "edit_file" in names:
            return [call("run_tests")]
        return "Applied the fix."
    return policy


@pytest.fixture(scope="session")
def bench_dir():
    return settings().bench_dir


@pytest.fixture(scope="session")
def all_tasks(bench_dir):
    return {t.id: t for t in load_tasks(bench_dir, split=None)}


@pytest.fixture
def sandbox():
    return LocalSandbox()


@pytest.fixture
def limits():
    return Limits(max_steps=20, max_cost_usd=1.0, timeout_s=120, test_timeout_s=60)


@pytest.fixture
def scripted():
    return lambda policy: ScriptedLLM(policy)
