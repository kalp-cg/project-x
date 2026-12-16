import anyio

from macoder.config import settings
from macoder.graph.setups import SETUPS
from macoder.runner import run_task

from conftest import team

# A wrong first fix for ledger-101 that the visible suite catches (it breaks positive amounts).
WRONG = ('return f"{symbol}{sign}{digits}"', 'return f"{sign}{digits}{symbol}"')


def run(task, setup, llm, sandbox, limits):
    s = settings()
    return anyio.run(lambda: run_task(task, SETUPS[setup], llm, sandbox, s.eval_dir, limits, s))


def test_full_team_fixes_task_with_citations(all_tasks, sandbox, limits, scripted):
    task = all_tasks["ledger-101"]
    r = run(task, "full", scripted(team(task)), sandbox, limits)
    assert r.resolved and r.failure is None
    assert r.stop_reason == "approved"
    assert r.review["verdict"] == "approve"
    assert any(f.startswith("tests/test_regression_") for f in r.added_tests)
    assert any("GUIDELINES.md" in src for src in r.citations["retrieved"])
    assert r.citations["cited"], "the plan cites a retrieved source"
    roles = [s["role"] for s in r.trace]
    assert roles.index("planner") < roles.index("coder") < roles.index("tester") < roles.index("reviewer")
    servers = {s["server"] for s in r.trace if s["kind"] == "tool"}
    assert {"knowledge", "workspace", "terminal"} <= servers


def test_rag_retrieves_the_relevant_rule(all_tasks, sandbox, limits, scripted):
    task = all_tasks["ledger-101"]
    r = run(task, "full", scripted(team(task)), sandbox, limits)
    search = next(s for s in r.trace if s["name"] == "search_docs")
    assert "before the symbol" in search["output"]


def test_no_rag_setup_has_no_docs_tool(all_tasks, sandbox, limits, scripted):
    task = all_tasks["ledger-101"]
    r = run(task, "no-rag", scripted(team(task)), sandbox, limits)
    assert r.resolved
    assert not any(s["name"] == "search_docs" for s in r.trace)
    assert r.citations == {"retrieved": [], "cited": []}


def test_reviewer_revise_sends_work_back_to_coder(all_tasks, sandbox, limits, scripted):
    task = all_tasks["textkit-101"]
    r = run(task, "full", scripted(team(task, verdicts=["revise", "approve"])), sandbox, limits)
    assert r.resolved and r.review_rounds == 1 and r.review["verdict"] == "approve"
    assert r.attempts == 2


def test_failed_tests_loop_back_to_coder(all_tasks, sandbox, limits, scripted):
    task = all_tasks["ledger-101"]
    r = run(task, "no-reviewer", scripted(team(task, coder_wrong_first=WRONG)), sandbox, limits)
    assert r.resolved and r.test_rounds == 1 and r.attempts == 2
    assert not any(s["role"] == "reviewer" for s in r.trace)


def test_no_planner_and_baseline(all_tasks, sandbox, limits, scripted):
    task = all_tasks["datewise-104"]
    r = run(task, "no-planner", scripted(team(task)), sandbox, limits)
    assert r.resolved and not r.plan
    llm = scripted(team(task))
    b = run(task, "single", llm, sandbox, limits)
    assert b.resolved and llm.calls == 1


def test_reviewer_sees_the_diff(all_tasks, sandbox, limits, scripted):
    task = all_tasks["cachekit-103"]
    seen = []
    run(task, "full", scripted(team(task, reviewer_sees=seen)), sandbox, limits)
    assert "<diff>" in seen[0] and "if lookups else 0.0" in seen[0]


def test_hidden_tests_stay_hidden_until_grading(all_tasks, sandbox, limits):
    from macoder.grader import grade
    from macoder.tasks import Workspace

    task = all_tasks["ledger-101"]
    assert task.hidden_tests and task.agent_test_command == "pytest -q"
    with Workspace(task, settings().eval_dir) as ws:
        assert not list(ws.path.rglob("test_hidden_*")), "the team never sees the grading test"
        assert not grade(task, ws, sandbox).resolved, "the visible suite passing is not enough"
    with Workspace(task, settings().eval_dir) as ws:
        ws.apply_reference_fix()
        assert grade(task, ws, sandbox).resolved


def test_rerunning_tests_is_not_looping():
    from macoder.failures import max_repeats
    from macoder.trace import Trace

    t = Trace()
    for _ in range(4):
        t.add("coder", "tool", "run_tests", args={})
    assert max_repeats(t) == 0
    for _ in range(3):
        t.add("coder", "tool", "read_file", args={"path": "a.py"})
    assert max_repeats(t) == 3
