from decimal import Decimal

from ledger.fees import apply_credit
from ledger.money import Money


def usd(x):
    return Money(Decimal(x), "USD")


def test_credit_larger_than_invoice_stays_on_account():
    assert apply_credit(usd("30"), usd("50")) == (usd("0"), usd("20"))


def test_exact_credit():
    assert apply_credit(usd("30"), usd("30")) == (usd("0"), usd("0"))
