from fastapi.testclient import TestClient

from bugbench.agent.variants import VARIANTS
from bugbench.experiment import run_experiment, summarize, wilson
from bugbench.store import Store

from conftest import oracle


def test_wilson_interval():
    lo, hi = wilson(10, 20)
    assert 0.29 < lo < 0.30 and 0.70 < hi < 0.71
    assert wilson(0, 0) == (0.0, 0.0)


def test_experiment_summary_and_dashboard(tmp_path, monkeypatch, all_tasks, bench_dir, sandbox, limits, scripted):
    db = tmp_path / "t.db"
    monkeypatch.setenv("BUGBENCH_DB", str(db))
    store = Store(db)
    tasks = [all_tasks["textkit-001"], all_tasks["datewise-001"]]
    run_experiment("unit", tasks, [VARIANTS["A"], VARIANTS["C"]], ["scripted"], 2, store, sandbox, bench_dir,
                   limits, lambda model, task, seed: scripted(oracle(task)), workers=2)
    rows = summarize(store, "unit")
    assert len(rows) == 2
    for row in rows:
        assert row["pass_rate"] == 1.0 and row["seeds"] == 2 and row["results"] == 4

    from bugbench.api.app import app
    client = TestClient(app)
    page = client.get("/")
    assert page.status_code == 200 and "agent+planner" in page.text
    rid = store.query("SELECT id FROM results LIMIT 1")[0]["id"]
    assert client.get(f"/results/{rid}").status_code == 200
    assert client.get("/api/summary?experiment=unit").json()[0]["pass_rate"] == 1.0
    assert client.post(f"/api/results/{rid}/label", json={"category": "wrong_file"}).status_code == 403
    tasks_page = client.get("/tasks").text
    assert "hidden: holdout" in tasks_page
