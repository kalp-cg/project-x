from decimal import Decimal

import pytest

from ledger.format import format_money, invoice_number
from ledger.money import Money


def test_format_positive_amounts():
    assert format_money(Money(Decimal("1234.5"), "USD")) == "$1,234.50"
    assert format_money(Money(Decimal("0"), "EUR")) == "€0.00"


def test_format_currency_without_symbol():
    assert format_money(Money(Decimal("12"), "CHF")) == "12.00 CHF"


def test_invoice_number_large_sequence():
    assert invoice_number(2026, 12345) == "INV-2026-12345"


def test_invoice_sequence_starts_at_one():
    with pytest.raises(ValueError):
        invoice_number(2026, 0)
