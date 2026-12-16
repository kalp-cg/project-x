"""An offline, scripted team for previewing the dashboard without an API key.

It drives the real system (MCP servers, RAG, sandbox, grader) but its choices are
dice rolls, so its numbers say nothing about any model. Stored as experiment 'demo-scripted'.
"""
from __future__ import annotations

import itertools
import json
import random
import re

from .agents import prompts
from .llm import LLMResponse, ScriptedLLM, ToolCall, Usage
from .tasks import Task

_ids = itertools.count()
SKILL = {"single": 0.40, "no-planner": 0.55, "full": 0.72, "no-rag": 0.60, "no-reviewer": 0.66}


def _call(name: str, **args) -> ToolCall:
    return ToolCall(f"toolu_demo_{next(_ids)}", name, args)


def demo_llm(task: Task, seed: int, setup: str) -> ScriptedLLM:
    rng = random.Random(f"{task.id}:{seed}:{setup}")
    outcome = rng.choices(["solve", "wrong_file", "partial", "no_patch"],
                          weights=[SKILL[setup], 0.15, 0.12 if len(task.bug) > 1 else 0.0, 0.08])[0]
    revise_first = rng.random() < 0.3
    fixes = [{"path": b.file, "old_str": b.replace, "new_str": b.find} for b in task.bug]
    if outcome == "partial":
        fixes = fixes[:1]

    def respond(content):
        usage = Usage(input_tokens=rng.randint(1200, 5000), output_tokens=rng.randint(100, 800),
                      cache_read_tokens=rng.randint(0, 4000))
        if isinstance(content, str):
            return LLMResponse([{"type": "text", "text": content}], content, [], "end_turn", usage,
                               "claude-opus-5-5", rng.uniform(1.5, 7))
        blocks = [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.input} for c in content]
        return LLMResponse(blocks, "", list(content), "tool_use", usage, "claude-opus-5-5", rng.uniform(1.5, 7))

    def policy(system, messages, tools):
        names = {t["name"] for t in tools or []}
        turns = sum(1 for m in messages if m["role"] == "assistant")
        last = messages[-1]["content"]
        if system == prompts.BASELINE:
            return respond(json.dumps({"explanation": "demo", "edits": fixes if outcome in ("solve", "partial") else []}))
        if system in (prompts.PLANNER, prompts.PLANNER_NO_DOCS):
            if turns == 0:
                return respond([_call("search_docs", query=task.issue[:100])] if "search_docs" in names
                               else [_call("list_files")])
            if turns == 1:
                return respond([_call("read_file", path=task.gold_files[0])])
            src = re.findall(r"source: ([^\n]+)", messages[2]["content"][0]["content"]) if len(messages) > 2 else []
            cite = f" [{src[0]}]" if src else ""
            return respond(f"FILES: {', '.join(task.gold_files)}\nCAUSE: (demo)\nSTEPS: 1. coder: fix 2. tester: regression test\nRULES: see guidelines{cite}")
        if system in (prompts.CODER, prompts.CODER_NO_DOCS):
            if isinstance(last, str):
                if last.startswith(("The task's tests still fail", "The reviewer asked")):
                    return respond("Addressed the feedback.")
                if outcome == "no_patch":
                    return respond("I could not reproduce the problem.")
                if outcome == "wrong_file":
                    return respond([_call("edit_file", path=f"{task.repo_name}/_notes.py", old_str="", new_str="# notes\n")])
                return respond([_call("read_file", path=task.gold_files[0])])
            done = [b.get("name") for m in messages if m["role"] == "assistant" and isinstance(m["content"], list)
                    for b in m["content"] if isinstance(b, dict)]
            if "edit_file" not in done and outcome in ("solve", "partial"):
                return respond([_call("edit_file", **f) for f in fixes])
            if "run_tests" not in done:
                return respond([_call("run_tests")])
            return respond("Fixed the bug as described.")
        if system == prompts.TESTER:
            if turns == 0:
                path = f"tests/test_regression_{task.id.replace('-', '_')}_{next(_ids)}.py"
                return respond([_call("edit_file", path=path, old_str="", new_str="def test_regression():\n    assert True\n")])
            if turns == 1:
                return respond([_call("run_tests")])
            return respond("Added a regression test and ran the task tests.")
        if system in (prompts.REVIEWER, prompts.REVIEWER_NO_DOCS):
            nonlocal revise_first
            verdict = "revise" if revise_first else "approve"
            revise_first = False
            return respond(json.dumps({"verdict": verdict, "reasons": ["(demo) checked against the guidelines"],
                                       "citations": ["GUIDELINES.md"]}))
        return respond("ok")

    return ScriptedLLM(policy)
