"""Invoices: discount first, then tax on the discounted subtotal."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from .money import CurrencyMismatch, Money


@dataclass(frozen=True)
class Line:
    description: str
    unit_price: Money
    quantity: int = 1

    @property
    def total(self) -> Money:
        return self.unit_price * self.quantity


@dataclass
class Invoice:
    currency: str
    discount_percent: Decimal = Decimal("0")
    tax_rate: Decimal = Decimal("0")
    lines: list[Line] = field(default_factory=list)

    def add_line(self, line: Line) -> None:
        if line.unit_price.currency != self.currency.upper():
            raise CurrencyMismatch(
                f"line in {line.unit_price.currency}, invoice in {self.currency}"
            )
        self.lines.append(line)

    @property
    def subtotal(self) -> Money:
        total = Money.zero(self.currency)
        for line in self.lines:
            total = total + line.total
        return total

    @property
    def discount(self) -> Money:
        return self.subtotal * (Decimal(self.discount_percent) / 100)

    @property
    def tax(self) -> Money:
        taxable = self.subtotal - self.discount
        return taxable * Decimal(self.tax_rate)

    @property
    def total(self) -> Money:
        return self.subtotal - self.discount + self.tax
