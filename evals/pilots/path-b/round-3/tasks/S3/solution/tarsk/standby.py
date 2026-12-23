"""The standby list: people who would like a seat on a ship that is full. The rule is in docs/product/standby.md."""

from tarsk import bookings, clock, config, timetable
from tarsk.errors import NotAllowed, TooLate


def opens_at(sailing):
    """The end of free cancellation for passengers (decision 0009). From this moment on seats that come back are offered
    to the list, one after the other. Before it, whoever is quicker may book them."""
    return timetable.departure(sailing) - clock.hours(config.rules()["cancellation"]["free_hours"])


def join(store, moment, sailing, name, phone, people):
    trip = timetable.find(sailing)
    if trip["departure"] <= moment:
        raise TooLate("This ship has left.")
    if not 1 <= people <= 6:
        raise NotAllowed("The standby list is for one to six people.")
    entry = {"sailing": sailing, "name": name, "phone": phone, "people": people, "since": clock.stamp(moment), "state": "waiting"}
    store.data["standby"].append(entry)
    return {**entry, "opens_at": clock.stamp(opens_at(sailing))}


def offers(store, moment, sailing):
    """Whom to phone now. Empty before the list opens. Nobody is skipped because of a larger party behind them."""
    if moment < opens_at(sailing) or moment >= timetable.departure(sailing):
        return []
    free = bookings.seats_left(store, sailing)
    found = []
    for entry in store.data["standby"]:
        if entry["sailing"] != sailing or entry["state"] != "waiting":
            continue
        if entry["people"] > free:
            continue
        free -= entry["people"]
        found.append(entry)
    return found
