"""Rounding rules. All money is rounded half-up to the cent."""
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def round_money(value: Decimal) -> Decimal:
    """Round to 2 decimal places, half-up (2.345 -> 2.35)."""
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def allocate(total: Decimal, ratios: list[int]) -> list[Decimal]:
    """Split ``total`` by ``ratios`` so the parts add up to exactly ``total``.

    Leftover cents go one at a time to the parts with the largest remainders.
    """
    if not ratios or sum(ratios) <= 0:
        raise ValueError("ratios must be non-empty and sum to a positive number")
    cents = int(round_money(total) * 100)
    weight = sum(ratios)
    raw = [cents * r / weight for r in ratios]
    parts = [int(x) for x in raw]
    leftover = cents - sum(parts)
    order = sorted(range(len(ratios)), key=lambda i: raw[i] - parts[i], reverse=True)
    for i in order[:leftover]:
        parts[i] += 1
    return [Decimal(p) / 100 for p in parts]
