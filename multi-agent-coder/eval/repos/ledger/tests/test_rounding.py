from decimal import Decimal

import pytest

from ledger import allocate, round_money


def test_round_half_up():
    assert round_money(Decimal("2.345")) == Decimal("2.35")
    assert round_money(Decimal("2.335")) == Decimal("2.34")
    assert round_money(Decimal("0.005")) == Decimal("0.01")


def test_allocate_sums_exactly():
    parts = allocate(Decimal("100.00"), [1, 1, 1])
    assert sum(parts) == Decimal("100.00")
    assert parts == [Decimal("33.34"), Decimal("33.33"), Decimal("33.33")]


def test_allocate_uneven_ratios():
    parts = allocate(Decimal("0.05"), [3, 7])
    assert sum(parts) == Decimal("0.05")


def test_allocate_rejects_bad_ratios():
    with pytest.raises(ValueError):
        allocate(Decimal("1"), [])
