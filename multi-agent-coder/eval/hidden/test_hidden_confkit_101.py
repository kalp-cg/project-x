from confkit.redact import redact


def test_nested_secrets_are_hidden():
    cfg = {"db": {"host": "db", "password": "p"}, "stripe": {"api_key": "k"},
           "auth": {"Refresh_Token": "t"}, "port": 8080}
    assert redact(cfg) == {"db": {"host": "db", "password": "***"}, "stripe": {"api_key": "***"},
                           "auth": {"Refresh_Token": "***"}, "port": 8080}
