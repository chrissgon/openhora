"""Dates and times.

The application never reads the time of the machine in the middle of a rule. The command line makes one ``Clock``
at the start and hands it on, so a test or the desk (after a power cut) can say which moment it is with ``--now``.
All times are the wall time at the hall.
"""

import datetime as dt

from hall.errors import BadInput


class Clock:
    """The moment an action happens."""

    def __init__(self, now=None):
        self.now = now or dt.datetime.now().replace(second=0, microsecond=0)

    @classmethod
    def from_text(cls, text):
        for form in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return cls(dt.datetime.strptime(text, form))
            except ValueError:
                continue
        raise BadInput(f"'{text}' is not a moment; write it as 2026-09-04T18:30")

    @property
    def today(self):
        return self.now.date()

    def stamp(self):
        return self.now.strftime("%Y-%m-%dT%H:%M")


def parse_day(text):
    """'2026-09-04' -> date."""
    try:
        return dt.date.fromisoformat(text)
    except (TypeError, ValueError):
        raise BadInput(f"'{text}' is not a day; write it as 2026-09-04") from None


def parse_month(text):
    """'2026-09' -> (first day, first day of the next month)."""
    try:
        first = dt.date.fromisoformat(f"{text}-01")
    except (TypeError, ValueError):
        raise BadInput(f"'{text}' is not a month; write it as 2026-09") from None
    following = (first + dt.timedelta(days=32)).replace(day=1)
    return first, following


def day_of(stamp):
    """The day of a stored moment such as '2026-09-04T18:30'."""
    return dt.date.fromisoformat(stamp[:10])


def moment(stamp):
    return dt.datetime.strptime(stamp, "%Y-%m-%dT%H:%M")


def add_days(day, count):
    return day + dt.timedelta(days=count)


def days_between(first, last):
    return (last - first).days


def age_on(birth_day, day):
    """Whole years on a given day."""
    years = day.year - birth_day.year
    return years - ((day.month, day.day) < (birth_day.month, birth_day.day))
