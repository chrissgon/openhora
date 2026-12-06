"""The monthly export for the treasurer."""

from coop.money import format_cents


def monthly_export(payments, year, month):
    """One line per payment of that month: `YYYY-MM-DD;member;amount;source`."""
    return ["%s;%s;%s;%s" % (p.day.isoformat(), p.member, format_cents(p.cents), p.source)
            for p in payments if p.day.year == year and p.day.month == month]
