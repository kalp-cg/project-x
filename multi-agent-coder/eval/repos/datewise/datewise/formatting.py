"""Dates as customers read them."""
from datetime import date

_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def format_date(d: date) -> str:
    """Date for emails and the UI."""
    return f"{d.day} {_MONTHS[d.month - 1]} {d.year}"
