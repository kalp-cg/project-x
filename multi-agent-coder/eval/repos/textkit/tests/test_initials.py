from textkit.initials import initials


def test_simple_names():
    assert initials("Ada Lovelace") == "AL"


def test_hyphenated_and_limit():
    assert initials("Mary-Jane Watson") == "MJW"
    assert initials("Anna Maria Lisa Berg") == "AML"
