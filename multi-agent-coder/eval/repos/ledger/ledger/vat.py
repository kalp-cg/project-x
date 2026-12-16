"""VAT rates by product category."""
from decimal import Decimal

STANDARD_RATE = Decimal("0.20")
REDUCED_RATES = {
    "books": Decimal("0.05"),
    "energy": Decimal("0.05"),
    "food": Decimal("0"),
    "childrens_clothing": Decimal("0"),
}


def vat_rate(category: str) -> Decimal:
    """VAT rate for a product category; categories not listed pay the standard rate."""
    return REDUCED_RATES.get(category.strip().lower(), STANDARD_RATE)
