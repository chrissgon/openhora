"""When the desk is open. Rules: docs/policy/opening.md. The site and the sign on the door ask for the next opening days.

Being closed never moves a due day by itself; Judith moves due days by hand when the library is closed for longer.
"""
from datetime import timedelta

from toollib import dates
from toollib.errors import refuse

WEEK = {1: ("17:00", "20:00"), 3: ("17:00", "20:00"), 5: ("10:00", "14:00")}
WORKSHOP_LATE = {3: "22:00"}
CLOSED = [
    ("2026-07-20", "2026-07-25", "painting"),
    ("2026-12-24", "2027-01-02", "the turn of the year"),
    ("2027-03-28", "2027-03-29", "Easter"),
    ("2027-07-19", "2027-07-24", "painting"),
]


def closed_because(day):
    """The reason why the library is closed on a day on which it would be open, or None."""
    text = day.isoformat()
    for first, last, reason in CLOSED:
        if first <= text <= last:
            return reason
    return None


def hours(day):
    """('17:00', '20:00'), or None when the desk is closed."""
    if closed_because(day):
        return None
    return WEEK.get(day.weekday())


def following(day, count=3):
    """The next opening days, the day itself included."""
    if not 1 <= count <= 20:
        refuse("bad_count", "one to twenty days")
    found = []
    while len(found) < count:
        when = hours(day)
        if when:
            row = {"day": day.isoformat(), "from": when[0], "to": when[1]}
            if day.weekday() in WORKSHOP_LATE:
                row["workshop_to"] = WORKSHOP_LATE[day.weekday()]
            found.append(row)
        day += timedelta(days=1)
    return found


def last_chance(due):
    """The last opening day on or before a due day: the message on the door of the app uses it."""
    day = due
    for _ in range(31):
        if hours(day):
            return day
        day -= timedelta(days=1)
    refuse("closed_for_long", f"the desk was not open in the month before {dates.show(due)}")
