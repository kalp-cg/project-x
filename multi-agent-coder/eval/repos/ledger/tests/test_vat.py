from decimal import Decimal

from ledger.vat import vat_rate


def test_standard_rate_for_unlisted_categories():
    assert vat_rate("electronics") == Decimal("0.20")


def test_zero_rated_food():
    assert vat_rate(" Food ") == Decimal("0")
