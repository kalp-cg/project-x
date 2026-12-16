from decimal import Decimal

import pytest

from ledger import CurrencyMismatch, Money


def test_add_same_currency():
    assert Money(Decimal("1.10"), "usd") + Money(Decimal("2.20"), "USD") == Money(Decimal("3.30"), "USD")


def test_add_mismatch_raises():
    with pytest.raises(CurrencyMismatch):
        Money(Decimal("1"), "USD") + Money(Decimal("1"), "EUR")


def test_multiply_rounds():
    assert (Money(Decimal("0.10"), "USD") * 3).amount == Decimal("0.30")


def test_str():
    assert str(Money(Decimal("5"), "eur")) == "5.00 EUR"
