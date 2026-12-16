"""Late fees and store credit."""
from .money import Money
from .policy import LATE_FEE_CAP, LATE_FEE_GRACE_DAYS, LATE_FEE_RATE


def late_fee(total: Money, days_late: int) -> Money:
    """Fee for paying an invoice of ``total`` ``days_late`` days after it was due."""
    if days_late <= LATE_FEE_GRACE_DAYS:
        return Money.zero(total.currency)
    periods = -(-days_late // 30)  # every started 30-day period counts
    fee = total * (LATE_FEE_RATE * periods)
    return min(fee, total * LATE_FEE_CAP, key=lambda m: m.amount)


def apply_credit(total: Money, credit: Money) -> tuple[Money, Money]:
    """Apply store credit to an invoice. Returns (amount due, credit left on the account)."""
    used = min(total, credit, key=lambda m: m.amount)
    return total - used, credit - used
