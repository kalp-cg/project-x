from confkit.sizes import parse_size


def test_binary_units():
    assert parse_size("1KB") == 1024
    assert parse_size("10MB") == 10 * 1024 * 1024
    assert parse_size("2 gb") == 2 * 1024**3
