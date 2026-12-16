from textkit.constants import IRREGULAR_PLURALS
from textkit.plural import pluralize


def test_zero_is_plural():
    assert pluralize(0, "item") == "0 items"
    assert pluralize(0, "person") == "0 people"


def test_person_plural_comes_from_the_shared_list():
    assert pluralize(3, "person") == "3 people"
    assert IRREGULAR_PLURALS["person"] == "people"
