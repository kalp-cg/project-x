"""A scripted team that behaves like competent agents; lets the whole system run offline."""
from __future__ import annotations

import itertools
import json
import re

import pytest

from macoder.agents import prompts
from macoder.config import Limits, settings
from macoder.llm import ScriptedLLM, ToolCall
from macoder.rag.ingest import ingest_eval_knowledge
from macoder.sandbox.runner import LocalSandbox
from macoder.tasks import load_tasks

_ids = itertools.count()


def call(name, **args):
    return ToolCall(f"toolu_{next(_ids)}", name, args)


def _turns(messages):
    return sum(1 for m in messages if m["role"] == "assistant")


def _last_tools(messages):
    if len(messages) < 2 or not isinstance(messages[-1]["content"], list):
        return []
    return [b["name"] for b in messages[-2]["content"] if isinstance(b, dict) and b.get("type") == "tool_use"]


def _last_result(messages):
    content = messages[-1]["content"]
    return content[0]["content"] if isinstance(content, list) and content else ""


def team(task, verdicts=("approve",), coder_wrong_first=None, reviewer_sees=None):
    """Scripted planner/coder/tester/reviewer. ``verdicts`` are the reviewer's answers in order."""
    verdicts = list(verdicts)

    def policy(system, messages, tools):
        names = {t["name"] for t in tools or []}
        if system == prompts.BASELINE:
            return json.dumps({"explanation": "fix", "edits": [
                {"path": b.file, "old_str": b.replace, "new_str": b.find} for b in task.bug]})
        if system in (prompts.PLANNER, prompts.PLANNER_NO_DOCS):
            if _turns(messages) == 0:
                return [call("search_docs", query=task.issue[:120])] if "search_docs" in names else [call("list_files")]
            sources = re.findall(r"source: (.+)", _last_result(messages))
            cite = f" [{sources[0]}]" if sources else ""
            return f"FILES: {', '.join(task.gold_files)}\nCAUSE: see task\nSTEPS: 1. coder: fix 2. tester: test\nRULES: follow the guidelines{cite}"
        if system in (prompts.CODER, prompts.CODER_NO_DOCS):
            last = messages[-1]["content"]
            if isinstance(last, str):
                if coder_wrong_first and "still fail" not in last and "reviewer" not in last:
                    old, new = coder_wrong_first
                    return [call("edit_file", path=task.bug[0].file, old_str=old, new_str=new)]
                if coder_wrong_first and "still fail" in last:
                    return [call("edit_file", path=task.bug[0].file, old_str=coder_wrong_first[1], new_str=task.bug[0].find)]
                if "reviewer" in last:
                    return "Addressed the review."
                return [call("edit_file", path=b.file, old_str=b.replace, new_str=b.find) for b in task.bug]
            if "edit_file" in _last_tools(messages):
                return [call("run_tests")]
            return "Fixed the root cause."
        if system == prompts.TESTER:
            t = _turns(messages)
            if t == 0:
                return [call("edit_file", path=f"tests/test_regression_{task.id.replace('-', '_')}.py", old_str="",
                             new_str="def test_regression():\n    assert True\n")]
            if t == 1:
                return [call("run_tests")]
            return "Added tests/test_regression; task tests pass."
        if system in (prompts.REVIEWER, prompts.REVIEWER_NO_DOCS):
            if reviewer_sees is not None:
                reviewer_sees.append(messages[0]["content"])
            v = verdicts.pop(0) if verdicts else "approve"
            return json.dumps({"verdict": v, "reasons": ["looks right"] if v == "approve" else ["add a docstring"],
                               "citations": ["GUIDELINES.md"]})
        raise AssertionError(f"unexpected system prompt: {system[:60]}")

    return policy


@pytest.fixture(scope="session", autouse=True)
def knowledge_db(tmp_path_factory):
    db = tmp_path_factory.mktemp("rag") / "knowledge.db"
    ingest_eval_knowledge(db, settings().eval_dir / "knowledge")
    mp = pytest.MonkeyPatch()
    mp.setenv("MACODER_RAG_DB", str(db))
    mp.setenv("MACODER_SANDBOX", "local")
    yield db
    mp.undo()


@pytest.fixture(scope="session")
def all_tasks():
    return {t.id: t for t in load_tasks(settings().eval_dir, split=None)}


@pytest.fixture
def sandbox():
    return LocalSandbox()


@pytest.fixture
def limits():
    return Limits(max_steps=30, max_cost_usd=1.0, timeout_s=120)


@pytest.fixture
def scripted():
    return lambda policy: ScriptedLLM(policy)
