"""A scripted, offline 'model' for previewing the dashboard without an API key.

It drives the real harness (workspaces, tools, sandbox, grader, classifier) but
its decisions are dice rolls, so its numbers say nothing about any real model.
Results are stored under an experiment whose name starts with ``demo-``.
"""
from __future__ import annotations

import itertools
import json
import random

from .agent import prompts
from .llm import LLMResponse, ScriptedLLM, ToolCall, Usage
from .tasks import Task

_ids = itertools.count()


def _call(name: str, **args) -> ToolCall:
    return ToolCall(f"toolu_demo_{next(_ids)}", name, args)


def demo_llm(task: Task, seed: int, skill: float) -> ScriptedLLM:
    rng = random.Random(f"{task.id}:{seed}:{skill}")
    outcome = rng.choices(
        ["solve", "wrong_file", "loop", "partial", "no_patch"],
        weights=[skill, 0.12, 0.08, 0.10 if len(task.bug) > 1 else 0.0, 0.06],
    )[0]
    fixes = [{"path": b.file, "old_str": b.replace, "new_str": b.find} for b in task.bug]
    if outcome == "partial":
        fixes = fixes[:1]

    def respond(content: str | list[ToolCall]) -> LLMResponse:
        usage = Usage(input_tokens=rng.randint(900, 4000), output_tokens=rng.randint(80, 700),
                      cache_read_tokens=rng.randint(0, 3000))
        if isinstance(content, str):
            return LLMResponse([{"type": "text", "text": content}], content, [], "end_turn", usage,
                               "claude-opus-5-5", rng.uniform(1.5, 6))
        blocks = [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.input} for c in content]
        return LLMResponse(blocks, "", list(content), "tool_use", usage, "claude-opus-5-5", rng.uniform(1.5, 6))

    def policy(system, messages, tools):
        if system == prompts.BASELINE:
            edits = fixes if outcome in ("solve", "partial") else []
            return respond(json.dumps({"explanation": "demo", "edits": edits}))
        turns = sum(1 for m in messages if m["role"] == "assistant")
        if system == prompts.PLANNER:
            if turns == 0:
                return respond([_call("list_files")])
            if turns == 1:
                return respond([_call("read_file", path=task.gold_files[0])])
            return respond(f"FILES: {', '.join(task.gold_files)}\nCAUSE: (demo)\nFIX: (demo)")
        if outcome == "loop":
            return respond([_call("search_code", pattern=task.id.split("-")[0])])
        if turns == 0:
            return respond([_call("read_file", path=task.gold_files[0])])
        last = messages[-1]["content"]
        if isinstance(last, str) and turns > 0 and "still fail" in last:
            return respond("Could not find a better fix.")
        if turns == 1:
            if outcome == "wrong_file":
                notes = f"{task.repo_name}/_debug_notes.py"
                return respond([_call("edit_file", path=notes, old_str="", new_str="# investigated\n")])
            if outcome == "no_patch":
                return respond("I could not reproduce the problem.")
            return respond([_call("edit_file", **f) for f in fixes])
        if turns == 2:
            return respond([_call("run_tests")])
        return respond("Fixed the bug as described.")

    return ScriptedLLM(policy)
