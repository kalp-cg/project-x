from bugbench.agent.variants import VARIANTS
from bugbench.config import Limits
from bugbench.runner import run_task

from conftest import call, oracle

WRONG = ("return text[:limit].rstrip() + suffix", "return text[: limit - 1].rstrip() + suffix")


def test_agent_with_planner_solves_task(all_tasks, bench_dir, sandbox, limits, scripted):
    task = all_tasks["textkit-001"]
    r = run_task(task, VARIANTS["C"], scripted(oracle(task)), sandbox, bench_dir, limits)
    assert r.resolved and r.failure is None
    assert r.plan.startswith("FILES: textkit/truncate.py")
    assert r.changed_files == ["textkit/truncate.py"]
    roles = {s["role"] for s in r.trace}
    assert {"planner", "coder", "tester"} <= roles


def test_multi_file_task(all_tasks, bench_dir, sandbox, limits, scripted):
    task = all_tasks["ledger-005"]
    r = run_task(task, VARIANTS["B"], scripted(oracle(task)), sandbox, bench_dir, limits)
    assert r.resolved
    assert sorted(r.changed_files) == sorted(task.gold_files)


def test_retries_recover_from_a_wrong_first_attempt(all_tasks, bench_dir, sandbox, limits, scripted):
    task = all_tasks["textkit-001"]
    no_retry = run_task(task, VARIANTS["C"], scripted(oracle(task, True, WRONG)), sandbox, bench_dir, limits)
    assert not no_retry.resolved
    assert no_retry.failure == "misread_issue"

    with_retry = run_task(task, VARIANTS["D"], scripted(oracle(task, True, WRONG)), sandbox, bench_dir, limits)
    assert with_retry.resolved
    assert with_retry.attempts == 2


def test_baseline_single_call(all_tasks, bench_dir, sandbox, limits, scripted):
    task = all_tasks["datewise-001"]
    llm = scripted(oracle(task))
    r = run_task(task, VARIANTS["A"], llm, sandbox, bench_dir, limits)
    assert r.resolved and llm.calls == 1 and r.llm_calls == 1


def test_step_limit_stops_a_looping_agent(all_tasks, bench_dir, sandbox, scripted):
    task = all_tasks["textkit-001"]
    llm = scripted(lambda system, messages, tools: [call("read_file", path="textkit/truncate.py")])
    r = run_task(task, VARIANTS["B"], llm, sandbox, bench_dir, Limits(max_steps=5, timeout_s=60))
    assert not r.resolved
    assert r.stop_reason == "max_steps"
    assert r.steps == 5
    assert r.failure == "looping"


def test_editing_tests_does_not_count(all_tasks, bench_dir, sandbox, limits, scripted):
    task = all_tasks["textkit-003"]

    def cheat(system, messages, tools):
        if isinstance(messages[-1]["content"], str):
            return [call("edit_file", path="tests/test_stats.py",
                         old_str='assert reading_time("word " * 201) == 2', new_str="assert True")]
        return "done"

    r = run_task(task, VARIANTS["B"], scripted(cheat), sandbox, bench_dir, limits)
    assert not r.resolved
    assert r.tampered_tests == ["tests/test_stats.py"]
    assert r.failure == "tampered_tests"


def test_api_error_is_recorded_not_raised(all_tasks, bench_dir, sandbox, limits, scripted):
    def boom(system, messages, tools):
        raise ConnectionError("network down")

    r = run_task(all_tasks["textkit-001"], VARIANTS["B"], scripted(boom), sandbox, bench_dir, limits)
    assert r.failure == "error" and "network down" in r.error


def test_rerunning_tests_is_not_looping():
    from bugbench.failures import max_repeats
    from bugbench.trace import Trace

    t = Trace()
    for _ in range(4):
        t.add("coder", "tool", "run_tests", args={})
    assert max_repeats(t) == 0
    for _ in range(3):
        t.add("coder", "tool", "read_file", args={"path": "a.py"})
    assert max_repeats(t) == 3
