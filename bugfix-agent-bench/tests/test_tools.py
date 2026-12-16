import pytest

from bugbench.tasks import Workspace
from bugbench.tools import ToolBox


@pytest.fixture
def box(all_tasks, bench_dir, sandbox):
    task = all_tasks["textkit-001"]
    with Workspace(task, bench_dir) as ws:
        yield ToolBox(ws, sandbox, task)


def test_paths_cannot_escape_the_workspace(box):
    for path in ["../outside.py", "/etc/passwd", "textkit/../../x", ".git/config"]:
        out, err = box.call("read_file", {"path": path})
        assert err, path


def test_edit_requires_a_unique_match(box):
    out, err = box.call("edit_file", {"path": "textkit/truncate.py", "old_str": "nope", "new_str": "x"})
    assert err and "not found" in out
    out, err = box.call("edit_file", {"path": "textkit/truncate.py", "old_str": "suffix", "new_str": "x"})
    assert err and "occurs" in out


def test_edit_and_create(box):
    out, err = box.call("edit_file", {"path": "textkit/truncate.py",
                                      "old_str": 'suffix: str = "…"', "new_str": 'suffix: str = "..."'})
    assert not err and 'suffix: str = "..."' in out
    out, err = box.call("edit_file", {"path": "textkit/new.py", "old_str": "", "new_str": "X = 1\n"})
    assert not err and (box.root / "textkit/new.py").read_text() == "X = 1\n"


def test_syntax_guard_rejects_broken_python(all_tasks, bench_dir, sandbox):
    task = all_tasks["textkit-001"]
    with Workspace(task, bench_dir) as ws:
        box = ToolBox(ws, sandbox, task, syntax_guard=True)
        out, err = box.call("edit_file", {"path": "textkit/truncate.py", "old_str": "def truncate(",
                                          "new_str": "def truncate(("})
        assert err and "SyntaxError" in out
        assert "def truncate((" not in (ws.path / "textkit/truncate.py").read_text()


def test_loop_guard_blocks_the_third_identical_call(all_tasks, bench_dir, sandbox):
    task = all_tasks["textkit-001"]
    with Workspace(task, bench_dir) as ws:
        box = ToolBox(ws, sandbox, task, loop_guard=True)
        results = [box.call("list_files", {}) for _ in range(3)]
        assert [err for _, err in results] == [False, False, True]


def test_search_and_list(box):
    assert "textkit/truncate.py" in box.call("list_files", {})[0]
    out, err = box.call("search_code", {"pattern": r"def truncate\("})
    assert not err and out.startswith("textkit/truncate.py:")


def test_run_tests_rejects_shell_injection(box):
    out, err = box.call("run_tests", {"target": "tests/test_truncate.py; rm -rf /"})
    assert err
    out, err = box.call("run_tests", {})
    assert not err and out.startswith("FAILED")
