"""Apiaries and hives. Rules: docs/product/hives.md."""
from skepwise import dates, inspections, queens, treatments
from skepwise.errors import refuse

REASONS = ("dead", "sold", "merged")


def add_apiary(book, name, place=""):
    if not name.strip():
        refuse("bad_name", "an apiary has a name")
    return dict(book.add("apiaries", name=name.strip(), place=place))


def get_apiary(book, number):
    for row in book.apiaries:
        if row["id"] == number:
            return row
    refuse("no_such_apiary", f"no apiary {number}", apiary=number)


def get(book, number):
    for row in book.hives:
        if row["id"] == number:
            return row
    refuse("no_such_hive", f"no hive {number}", hive=number)


def get_open(book, number):
    row = get(book, number)
    if row["closed"]:
        refuse("hive_is_closed", f"{number} was closed on {row['closed']}", hive=number)
    return row


def add(book, name, apiary, day=None):
    get_apiary(book, apiary)
    if not name.strip():
        refuse("bad_name", "a hive has a name")
    if any(h["name"].lower() == name.strip().lower() and not h["closed"] for h in book.hives):
        refuse("name_is_taken", f"there is a hive with the name {name.strip()} already")
    row = book.add("hives", name=name.strip(), apiary=apiary, since=dates.given(day).isoformat())
    return describe(book, row["id"])


def move(book, number, apiary, day=None):
    row = get_open(book, number)
    get_apiary(book, apiary)
    if row["apiary"] == apiary:
        refuse("is_there_already", f"{number} stands in {apiary}", apiary=apiary)
    book.add("moves", hive=number, **{"from": row["apiary"]}, to=apiary, day=dates.given(day).isoformat())
    row["apiary"] = apiary
    book.changed.add("hives")
    return describe(book, number)


def close(book, number, reason, day=None):
    """A hive that has died, was sold or merged. Its records stay (docs/product/records.md)."""
    row = get_open(book, number)
    if reason not in REASONS:
        refuse("bad_reason", f"a hive is closed because it is {', '.join(REASONS)}")
    row["closed"], row["reason"] = dates.given(day).isoformat(), reason
    book.changed.add("hives")
    return describe(book, number)


def apiary_on(book, number, day):
    """Where the hive stood on a day. Bees are moved in the evening: on the day of a move it still belongs to the old place."""
    hive = get(book, number)
    moves = sorted((m for m in book.moves if m["hive"] == number), key=lambda m: m["day"])
    before = [m for m in moves if m["day"] <= day]
    if before:
        return before[-1]["to"]
    return moves[0]["from"] if moves else hive["apiary"]


def active(book):
    return [h for h in book.hives if not h["closed"]]


def describe(book, number):
    row = get(book, number)
    last = inspections.last(book, number)
    return {
        "hive": number,
        "name": row["name"],
        "apiary": row["apiary"],
        "since": row["since"],
        "closed": row["closed"] or None,
        "reason": row["reason"] or None,
        "queen": queens.of_hive(book, number),
        "last_inspection": last["day"] if last else None,
        "honey_from": treatments.blocked_until(book, number),
    }


def listed(book, everything=False):
    return [{"hive": h["id"], "name": h["name"], "apiary": h["apiary"], "closed": h["closed"] or None}
            for h in (book.hives if everything else active(book))]
