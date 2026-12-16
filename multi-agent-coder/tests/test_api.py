import anyio
import pytest
from fastapi.testclient import TestClient

from macoder.config import Limits, settings
from macoder.demo import demo_llm
from macoder.eval.run_eval import run_eval, summarize, wilson
from macoder.graph.setups import parse_setups
from macoder.sandbox.runner import LocalSandbox
from macoder.store import Store
from macoder.tasks import load_tasks


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    path = tmp_path_factory.mktemp("api") / "m.db"
    mp = pytest.MonkeyPatch()
    mp.setenv("MACODER_DB", str(path))
    s = settings()
    tasks = load_tasks(s.eval_dir, "dev", ids=["textkit-101", "ledger-101"])
    store = Store(path)
    for st in parse_setups("single,full"):
        anyio.run(lambda: run_eval("demo-scripted", tasks, [st], ["claude-opus-5-5"], 1, store, LocalSandbox(), s,
                                   Limits(max_steps=30), lambda m, t, seed, k=st.key: demo_llm(t, seed, k), 2))
    yield path
    mp.undo()


def test_summary_has_every_setup_and_metric(db):
    rows = summarize(Store(db), "demo-scripted")
    assert [r["setup"] for r in rows] == ["single", "full"]
    for key in ("pass_rate", "ci_low", "cost_per_task", "steps_per_task", "latency_per_task", "failures",
                "tests_added_rate", "cited_rate"):
        assert key in rows[0]


def test_pages_render(db):
    from macoder.api.main import app

    c = TestClient(app)
    rid = Store(db).query("SELECT id FROM results LIMIT 1")[0]["id"]
    for url in ["/", "/runs?experiment=demo-scripted&setup=full&model=claude-opus-5-5", f"/results/{rid}",
                "/jobs", "/tasks", "/api/summary", "/api/experiments", f"/api/results/{rid}", "/api/jobs"]:
        assert c.get(url).status_code == 200, url
    assert c.get("/results/99999").status_code == 404
    assert c.post(f"/api/results/{rid}/label", json={"category": "bad_edit"}).status_code == 403


def test_holdout_issue_text_is_hidden(db):
    from macoder.api.main import app

    page = TestClient(app).get("/tasks").text
    held = load_tasks(settings().eval_dir, "holdout")[0]
    assert held.id in page and held.issue[:40] not in page


def test_wilson():
    lo, hi = wilson(7, 10)
    assert 0.39 < lo < 0.41 and 0.88 < hi < 0.90
    assert wilson(0, 0) == (0.0, 0.0)
