from decimal import Decimal

from ledger.vat import vat_rate


def test_books_reduced_rate():
    assert vat_rate("books") == Decimal("0.05")
    assert vat_rate("Books") == Decimal("0.05")
