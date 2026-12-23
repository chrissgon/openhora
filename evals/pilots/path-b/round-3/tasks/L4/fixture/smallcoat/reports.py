"""Numbers for the yearly meeting and for the notice board. No families in them, only sums."""

from collections import Counter
from datetime import date, timedelta

from . import items, rooms

#: A piece that hangs for longer than this goes to the charity shop, unless somebody objects.
LONG_ON_THE_RAIL_DAYS = 120

#: Below this many cases we write "fewer than 5". In Fenlow everybody knows everybody.
SMALLEST_NUMBER = 5


def month(data, room, year, number):
    """What came and what went in one month."""
    rooms.check_room(room)
    start = f"{year:04d}-{number:02d}"
    of_room = [event for event in data["events"] if event.get("room") == room and event["day"].startswith(start)]
    count = Counter(event["kind"] for event in of_room)
    return {
        "room": room,
        "month": start,
        "came": count["item-came"],
        "taken": count["item-taken"],
        "removed": count["item-removed"],
        "families_joined": count["family-joined"],
        "families_left": count["family-left"],
    }


def stock(data, room):
    """How many pieces hang on the rail, by size. For the question 'what are we short of?'"""
    count = Counter(item["size"] for item in items.on_the_rail(data, room) if item["kind"] != "shoes")
    return dict(sorted(count.items()))


def long_on_the_rail(data, room, today):
    limit = today - timedelta(days=LONG_ON_THE_RAIL_DAYS)
    return [item for item in items.on_the_rail(data, room) if date.fromisoformat(item["came"]) < limit]


def shown(number):
    """For the notice board: small numbers are not shown exactly."""
    return str(number) if number == 0 or number >= SMALLEST_NUMBER else f"fewer than {SMALLEST_NUMBER}"


def board(data, room):
    """The lines for the notice board: what hangs there, by kind."""
    count = Counter(item["kind"] for item in items.on_the_rail(data, room))
    return [f"{kind}: {shown(number)}" for kind, number in sorted(count.items())]
