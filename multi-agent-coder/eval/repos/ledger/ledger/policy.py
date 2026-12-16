"""Billing policy numbers. Change them here only."""
from decimal import Decimal

LATE_FEE_GRACE_DAYS = 5
LATE_FEE_RATE = Decimal("0.015")  # per started 30-day period
LATE_FEE_CAP = Decimal("0.10")  # of the invoice total
