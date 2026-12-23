"""Days. The library thinks in whole days: a tool is due on a day, not at an hour."""
from datetime import date, timedelta

from toollib.errors import refuse

_today = None


def set_today(text):
    global _today
    _today = parse(text) if text else None


def today():
    return _today or date.today()


def parse(text):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        refuse("bad_date", f"not a date: {text!r}")


def plus(day, days):
    return day + timedelta(days=days)


def late(due, on=None):
    """Days late: 0 on the due day and before, 1 on the day after."""
    return max(0, ((on or today()) - due).days)


def show(day):
    """17 November 2026, for messages and receipts."""
    return f"{day.day} {day:%B} {day.year}"


def months_later(day, months):
    month = day.month - 1 + months
    year, month = day.year + month // 12, month % 12 + 1
    for last in (day.day, 30, 29, 28):
        try:
            return date(year, month, last)
        except ValueError:
            continue
