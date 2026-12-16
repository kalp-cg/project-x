"""Week labels for sprint dashboards."""
from datetime import date


def week_label(d: date) -> str:
    """Label like '2026-W51' for the week containing ``d``."""
    year, week, _ = d.isocalendar()
    return f"{year}-W{week:02d}"
