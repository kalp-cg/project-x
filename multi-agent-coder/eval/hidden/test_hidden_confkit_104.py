from confkit.precedence import resolve


def test_documented_precedence():
    out = resolve({"port": 1, "host": "d", "log": "d", "x": "d"}, {"host": "p", "log": "p", "x": "p"},
                  {"log": "e", "x": "e"}, {"x": "c"})
    assert out == {"port": 1, "host": "p", "log": "e", "x": "c"}
