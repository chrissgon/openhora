"""Days. A beekeeper thinks in days, so the book has no hours."""
from datetime import date, timedelta

from skepwise.errors import refuse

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
        refuse("bad_date", f"not a date: {text!r}; write it like 2026-06-30")


def given(text):
    """The day that somebody typed, or today. A record about tomorrow is a slip and is refused."""
    day = parse(text) if text else today()
    if day > today():
        refuse("day_in_the_future", f"{day} has not come yet", day=day.isoformat())
    return day


def plus(day, days):
    return day + timedelta(days=days)


def between(first, last):
    """Days from one day to another: 0 on the same day, 1 to the next."""
    return (last - first).days


def show(day):
    """30 June 2026, for labels and texts."""
    return f"{day.day} {day:%B} {day.year}"
