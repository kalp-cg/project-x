import pytest

from confkit import coerce_like, to_bool, to_list


def test_to_bool_case_insensitive():
    assert to_bool("TRUE") is True
    assert to_bool(" Off ") is False


def test_to_bool_rejects_garbage():
    with pytest.raises(ValueError):
        to_bool("maybe")


def test_to_list_drops_empty_items():
    assert to_list("a, b ,,c,") == ["a", "b", "c"]


def test_coerce_like():
    assert coerce_like(1, "5") == 5
    assert coerce_like(1.0, "2.5") == 2.5
    assert coerce_like(True, "false") is False
    assert coerce_like(["x"], "a,b") == ["a", "b"]
