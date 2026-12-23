"""How many pieces of an item are free on given days.

A piece is taken from the first to the last day of a rental that is booked or out. A piece that is late stays taken
until it comes back. Retired pieces are taken out of ``data/gear-catalogue.csv`` by the safety officer, not here.
"""

from hall.clock import add_days, parse_day
from hall.errors import NoStock

TAKES_STOCK = ("booked", "out")


def last_day(rental):
    return add_days(parse_day(rental["start"]), rental["days"] - 1)


def taken(store, code, day):
    count = 0
    for rental in store["rentals"].values():
        if rental["status"] not in TAKES_STOCK or code not in rental["items"]:
            continue
        if parse_day(rental["start"]) <= day and (day <= last_day(rental) or rental["status"] == "out"):
            count += 1
    return count


def free(store, item, start, days):
    """The lowest number of free pieces over the days."""
    return min(item.pieces - taken(store, item.code, add_days(start, n)) for n in range(days))


def require_free(store, items, start, days):
    for item in items:
        if free(store, item, start, days) < 1:
            raise NoStock(f"{item.name}: nothing is free for these days", item=item.code)
