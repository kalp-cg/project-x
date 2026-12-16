from decimal import Decimal

import pytest

from ledger import CurrencyMismatch, Invoice, Line, Money


def usd(x):
    return Money(Decimal(x), "USD")


def make_invoice():
    inv = Invoice("USD", discount_percent=Decimal("10"), tax_rate=Decimal("0.2"))
    inv.add_line(Line("widget", usd("50.00"), 2))
    return inv


def test_subtotal():
    assert make_invoice().subtotal == usd("100.00")


def test_tax_applies_after_discount():
    inv = make_invoice()
    assert inv.discount == usd("10.00")
    assert inv.tax == usd("18.00")
    assert inv.total == usd("108.00")


def test_invoice_rejects_foreign_currency_line():
    inv = Invoice("EUR")
    with pytest.raises(CurrencyMismatch):
        inv.add_line(Line("widget", usd("1.00")))
