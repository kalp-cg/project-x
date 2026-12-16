from confkit.precedence import resolve


def test_profile_overrides_defaults_and_nested_dicts_merge():
    out = resolve({"db": {"host": "localhost", "port": 5432}}, {"db": {"host": "db"}}, {}, {})
    assert out == {"db": {"host": "db", "port": 5432}}
