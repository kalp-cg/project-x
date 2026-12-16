"""Currency conversion with a simple rate table."""
from decimal import Decimal

from .money import Money


def convert(money: Money, to: str, rates: dict[str, Decimal]) -> Money:
    """Convert ``money`` into currency ``to``.

    ``rates`` maps ``"FROM/TO"`` to how many TO one FROM buys. If only the
    reverse pair is known, its inverse is used.
    """
    to = to.upper()
    if money.currency == to:
        return money
    direct = f"{money.currency}/{to}"
    reverse = f"{to}/{money.currency}"
    if direct in rates:
        return Money(money.amount * Decimal(rates[direct]), to)
    if reverse in rates:
        return Money(money.amount / Decimal(rates[reverse]), to)
    raise KeyError(f"no rate for {direct}")
