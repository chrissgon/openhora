"""The time, in one place, so that a test or a repeated day can set it.

Times are the shop's local time without a zone: there is one shop, in one town. They are kept as ISO text, which sorts
in the right order in SQLite.
"""
import calendar
from datetime import date, datetime, timedelta

from shop.errors import refuse

_fixed = None


def fix(text):
    """Set the clock: '2026-11-10T14:00' or '2026-11-10' (noon). None gives the real time back."""
    global _fixed
    if text is None:
        _fixed = None
        return
    try:
        _fixed = datetime.fromisoformat(text)
    except ValueError:
        refuse("bad_time", f"not a time: {text!r}")
    if len(text) == 10:
        _fixed = _fixed.replace(hour=12)


def now():
    return _fixed or datetime.now().replace(microsecond=0)


def stamp():
    """The time as it is stored."""
    return now().isoformat(timespec="seconds")


def today():
    return now().date()


def day(text):
    """'2026-11-10' -> date."""
    try:
        return date.fromisoformat(text)
    except ValueError:
        refuse("bad_date", f"not a date: {text!r}")


def days_since(stamp_text):
    """Whole calendar days between a stored time and today."""
    return (today() - datetime.fromisoformat(stamp_text).date()).days


def add_days(day_, count):
    return day_ + timedelta(days=count)


def add_months(day_, count):
    """The same day `count` months later, or the last day of that month when it has no such day."""
    month = day_.month - 1 + count
    year, month = day_.year + month // 12, month % 12 + 1
    return date(year, month, min(day_.day, calendar.monthrange(year, month)[1]))
