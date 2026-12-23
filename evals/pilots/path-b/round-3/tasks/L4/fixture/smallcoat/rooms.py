"""The three swap rooms: when they are open, and when they are not after all."""

from datetime import date, timedelta

from .errors import NotThere

MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY, SATURDAY, SUNDAY = range(7)
DAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

ROOMS = {
    "millgate": {"name": "Millgate", "days": (TUESDAY, THURSDAY, SATURDAY), "opens": "10:00", "closes": "16:00"},
    "quayside": {"name": "Quayside", "days": (WEDNESDAY, SATURDAY), "opens": "14:00", "closes": "18:00"},
    "fenlow": {"name": "Fenlow", "days": (FRIDAY,), "opens": "15:00", "closes": "19:00"},
}

#: Days on which a room is closed although it is one of its days. "all" holds for each room.
CLOSED = {
    "all": {
        date(2026, 1, 1), date(2026, 4, 3), date(2026, 4, 4), date(2026, 5, 1), date(2026, 5, 14),
        date(2026, 12, 24), date(2026, 12, 25), date(2026, 12, 26), date(2026, 12, 31),
    },
    "millgate": {date(2026, 3, 10), date(2026, 3, 12), date(2026, 3, 14)},  # The floor is being laid.
    "quayside": {date(2026, 7, 25)},  # The harbour festival. Nobody gets through.
    "fenlow": set(),
}


def check_room(room):
    if room not in ROOMS:
        raise NotThere("room", room)
    return room


def is_open(room, day):
    """Is the room open on this day at all?"""
    check_room(room)
    return day.weekday() in ROOMS[room]["days"] and day not in CLOSED["all"] and day not in CLOSED[room]


def next_open_day(room, day):
    """The first open day after `day`. The day itself does not count."""
    current = day + timedelta(days=1)
    for _ in range(366):
        if is_open(room, current):
            return current
        current += timedelta(days=1)
    raise RuntimeError(f"{room} is closed for a whole year")


def open_days(room, first, last):
    """All open days from `first` to `last`, both included."""
    count = (last - first).days + 1
    return [day for day in (first + timedelta(days=n) for n in range(max(0, count))) if is_open(room, day)]


def described(room):
    """'Tuesday, Thursday and Saturday, 10:00 to 16:00'"""
    entry = ROOMS[check_room(room)]
    names = [DAY_NAMES[day] for day in entry["days"]]
    days = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return f"{days}, {entry['opens']} to {entry['closes']}"
