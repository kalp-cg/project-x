from decimal import Decimal

from ledger import Money, convert

RATES = {"USD/EUR": Decimal("0.5")}


def test_direct_rate():
    assert convert(Money(Decimal("10"), "USD"), "EUR", RATES) == Money(Decimal("5"), "EUR")


def test_inverse_rate():
    assert convert(Money(Decimal("5"), "EUR"), "USD", RATES) == Money(Decimal("10"), "USD")


def test_same_currency_is_noop():
    m = Money(Decimal("3"), "USD")
    assert convert(m, "usd", RATES) is m
