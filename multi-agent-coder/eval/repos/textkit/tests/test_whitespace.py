from textkit.whitespace import normalize_whitespace


def test_collapses_spaces_tabs_and_newlines():
    assert normalize_whitespace("  a \t b\n\nc  ") == "a b c"
