"""Counting mites, and what to do about the number. Rules: docs/product/mites.md; the limits are in config/limits.json."""
from skepwise import dates, hives
from skepwise.errors import refuse
from skepwise.settings import LIMITS


def limit_per_day(day):
    for part in LIMITS["mites_per_day"]:
        if day.month in part["months"]:
            return part["treat_from"]


def advice(value, limit):
    if value >= limit:
        return "treat"
    return "watch" if value >= limit * LIMITS["watch_from_share"] else "none"


def add_board(book, hive, mites, first, last=None):
    """The board under the hive: how many mites fell while it was in."""
    hives.get_open(book, hive)
    first, last = dates.given(first), dates.given(last)
    if last <= first:
        refuse("bad_days", "a board stays in for at least one day")
    if mites < 0:
        refuse("bad_count", "a number of mites is not less than zero")
    return describe(book.add("mites", hive=hive, kind="board", first_day=first.isoformat(), last_day=last.isoformat(), mites=mites))


def add_wash(book, hive, mites, bees, day=None):
    """The sample with washed bees: mites per hundred bees."""
    hives.get_open(book, hive)
    day = dates.given(day)
    if bees < 100:
        refuse("too_few_bees", "a sample has at least 100 bees", bees=bees)
    if not 0 <= mites <= bees:
        refuse("bad_count", "between zero mites and one for each bee")
    return describe(book.add("mites", hive=hive, kind="wash", first_day=day.isoformat(), last_day=day.isoformat(), mites=mites,
                             bees=bees))


def describe(row):
    first, last = dates.parse(row["first_day"]), dates.parse(row["last_day"])
    answer = {"count": row["id"], "hive": row["hive"], "kind": row["kind"], "first_day": row["first_day"], "last_day": row["last_day"],
              "mites": int(row["mites"])}
    if row["kind"] == "board":
        days = dates.between(first, last) + 1
        value, limit = round(int(row["mites"]) / days, 1), limit_per_day(last)
        answer["per_day"] = value
    else:
        value, limit = round(100 * int(row["mites"]) / int(row["bees"]), 1), LIMITS["mites_percent"]["treat_from"]
        answer["percent"] = value
    return {**answer, "limit": limit, "advice": advice(value, limit)}


def listed(book, hive):
    hives.get(book, hive)
    return [describe(r) for r in book.of_hive("mites", hive)]
