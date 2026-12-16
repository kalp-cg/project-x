from confkit.redact import redact


def test_top_level_password_hidden():
    assert redact({"password": "hunter2", "port": 8080}) == {"password": "***", "port": 8080}


def test_input_not_modified():
    cfg = {"password": "x"}
    redact(cfg)
    assert cfg == {"password": "x"}
