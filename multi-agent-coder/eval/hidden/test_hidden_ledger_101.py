from decimal import Decimal

from ledger.format import format_money
from ledger.money import Money


def test_minus_goes_before_the_symbol():
    assert format_money(Money(Decimal("-12.5"), "USD")) == "-$12.50"
    assert format_money(Money(Decimal("-1234.5"), "EUR")) == "-€1,234.50"


def test_negative_without_symbol_and_positive_unchanged():
    assert format_money(Money(Decimal("-3"), "CHF")) == "-3.00 CHF"
    assert format_money(Money(Decimal("7"), "GBP")) == "£7.00"
