from confkit import load


def test_interpolates_nested_strings():
    cfg = {"paths": {"data": "${ROOT}/data"}}
    assert load(cfg, {"ROOT": "/srv"}) == {"paths": {"data": "/srv/data"}}


def test_env_override_nested_and_typed():
    cfg = {"db": {"port": 5432}, "debug": True, "log_level": "info"}
    env = {"APP_DB__PORT": "5433", "APP_DEBUG": "false", "APP_LOG_LEVEL": "warn"}
    out = load(cfg, env)
    assert out["db"]["port"] == 5433
    assert out["debug"] is False
    assert out["log_level"] == "warn"
