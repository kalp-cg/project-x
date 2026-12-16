"""User-facing money formatting and invoice numbers."""
from .money import Money

SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£", "INR": "₹"}


def format_money(m: Money) -> str:
    """Format an amount for invoices and the UI: symbol, thousands separators, two decimals."""
    sign = "-" if m.amount < 0 else ""
    digits = f"{abs(m.amount):,.2f}"
    symbol = SYMBOLS.get(m.currency)
    if symbol is None:
        return f"{sign}{digits} {m.currency}"
    return f"{sign}{symbol}{digits}"


def invoice_number(year: int, seq: int) -> str:
    """The printed number of the ``seq``-th invoice of ``year``."""
    if seq < 1:
        raise ValueError("the sequence starts at 1")
    return f"INV-{year}-{seq:05d}"
