from textkit.plural import pluralize


def test_regular_plurals():
    assert pluralize(1, "item") == "1 item"
    assert pluralize(2, "item") == "2 items"
    assert pluralize(3, "box") == "3 boxes"


def test_irregular_plural():
    assert pluralize(2, "child") == "2 children"
