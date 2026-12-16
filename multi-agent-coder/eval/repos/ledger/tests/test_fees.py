from decimal import Decimal

from ledger.fees import apply_credit, late_fee
from ledger.money import Money


def usd(x):
    return Money(Decimal(x), "USD")


def test_no_fee_within_grace_period():
    assert late_fee(usd("1000"), 5) == usd("0")


def test_fee_per_started_period():
    assert late_fee(usd("1000"), 10) == usd("15.00")
    assert late_fee(usd("1000"), 31) == usd("30.00")


def test_credit_smaller_than_invoice():
    assert apply_credit(usd("30"), usd("10")) == (usd("20"), usd("0"))
