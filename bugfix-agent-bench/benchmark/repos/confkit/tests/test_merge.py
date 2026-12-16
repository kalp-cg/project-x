from confkit import deep_merge


def test_nested_merge():
    base = {"db": {"host": "a", "port": 1}, "debug": False}
    out = deep_merge(base, {"db": {"port": 2}})
    assert out == {"db": {"host": "a", "port": 2}, "debug": False}


def test_lists_are_replaced():
    assert deep_merge({"x": [1, 2]}, {"x": [3]}) == {"x": [3]}


def test_inputs_not_mutated():
    base = {"db": {"host": "a"}}
    override = {"db": {"port": 2}}
    out = deep_merge(base, override)
    out["db"]["host"] = "changed"
    assert base == {"db": {"host": "a"}}
    assert override == {"db": {"port": 2}}
