"""Texts for the board in each room, ready to print. Greta wrote the sentences, the program fills in the days.

What hangs on the board can be read by everybody. So nothing here knows a family.
"""

from datetime import timedelta

from . import reports, rooms, sizes

#: Closed days hang there at least this long before.
WARN_DAYS = 21

#: A size of which fewer pieces than this hang on the rail is "short".
SHORT = 8

ANIMALS = {74: "hedgehog", 80: "duck", 86: "goose", 92: "badger", 98: "sheep", 104: "deer", 110: "donkey", 116: "horse"}


def long_day(day):
    """'Saturday 14 March'. The year does not stand there: the notice does not hang for that long."""
    return f"{rooms.DAY_NAMES[day.weekday()]} {day.day} {day:%B}"


def closed_days(room, today, days=WARN_DAYS):
    """Days in the near future on which the room would usually be open, and is not."""
    rooms.check_room(room)
    usual = rooms.ROOMS[room]["days"]
    coming = (today + timedelta(days=n) for n in range(1, days + 1))
    return [day for day in coming if day.weekday() in usual and not rooms.is_open(room, day)]


def closed_notice(room, today):
    """The text about closed days, or '' if there are none."""
    days = closed_days(room, today)
    if not days:
        return ""
    name = rooms.ROOMS[room]["name"]
    listed = "\n".join(f"    {long_day(day)}" for day in days)
    again = rooms.next_open_day(room, days[-1])
    return (
        f"{name} is closed on\n\n{listed}\n\n"
        f"We are there again on {long_day(again)}.\n"
        "The other rooms are open as usual, and your buttons hold there too."
    )


def short_sizes(data, room):
    """Sizes from 74 to 116 of which little hangs there. Outside of these it is always little."""
    stock = reports.stock(data, room)
    return [size for size in ANIMALS if stock.get(size, 0) < SHORT]


def short_notice(data, room):
    """'We are short of ...', or '' if there is enough of everything."""
    found = short_sizes(data, room)
    if not found:
        return ""
    if len(found) > 4:
        return "We are short of nearly everything between 74 and 116.\nIf you have something in your cupboard, bring it."
    listed = "\n".join(f"    {size}, the {ANIMALS[size]}" for size in found)
    return f"We are short of\n\n{listed}\n\nIf you have something in your cupboard, bring it."


def month_notice(data, room, year, number):
    """The month in numbers, for the first opening day of the next month."""
    sums = reports.month(data, room, year, number)
    left = sums["came"] - sums["taken"]
    lines = [
        f"{sums['came']} pieces came in.",
        f"{sums['taken']} pieces have found a child.",
    ]
    if left > 0:
        lines.append("There is something left on the rail.")
    return "\n".join(lines)


def size_signs():
    """The signs over the rail: size, height, animal."""
    signs = []
    for size, animal in ANIMALS.items():
        smallest = sizes.SIZES[sizes.SIZES.index(size) - 1] + 1
        signs.append(f"{size}\nthe {animal}\nfor children from {smallest} to {size} centimetres")
    return signs
