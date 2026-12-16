from decimal import Decimal

from ledger import policy
from ledger.fees import late_fee
from ledger.money import Money


def usd(x):
    return Money(Decimal(x), "USD")


def test_fee_is_capped():
    assert late_fee(usd("1000"), 730) == usd("100.00")
    assert late_fee(usd("1000"), 180) == usd("90.00")


def test_cap_lives_in_policy():
    assert policy.LATE_FEE_CAP == Decimal("0.10")
