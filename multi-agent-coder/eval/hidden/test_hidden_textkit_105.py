from textkit.whitespace import normalize_whitespace


def test_non_breaking_spaces_are_kept():
    assert normalize_whitespace("Only  10\u00a0€ today ") == "Only 10\u00a0€ today"
    assert normalize_whitespace("a\u00a0\u00a0b") == "a\u00a0\u00a0b"
