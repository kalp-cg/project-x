"""Monthly subscription billing dates."""
from datetime import date

from .months import add_months


def billing_dates(anchor: date, count: int) -> list[date]:
    """The first ``count`` billing dates of a monthly subscription that started on ``anchor``."""
    return [add_months(anchor, i) for i in range(count)]
