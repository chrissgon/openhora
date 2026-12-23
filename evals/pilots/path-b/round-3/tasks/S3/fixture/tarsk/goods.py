"""Goods that can burn or leak: gas bottles, petrol, paint. The master of the ship has to know in time."""

from tarsk import bookings, clock, config, timetable
from tarsk.errors import NotAllowed, TooLate

KINDS = ("gas", "petrol", "paint", "batteries")


def announce(store, moment, reference, kind, kilos):
    """At least 24 hours before the departure, because of the harbour's own rules (docs/operations/dangerous-goods.md)."""
    booking = bookings.get(store, reference)
    if kind not in KINDS:
        raise NotAllowed("We do not carry this.")
    notice = clock.hours(config.rules()["dangerous_goods"]["notice_hours"])
    if timetable.departure(booking["sailing"]) - moment < notice:
        raise TooLate("Dangerous goods have to be announced at least 24 hours before the departure.")
    entry = {"reference": booking["reference"], "sailing": booking["sailing"], "kind": kind, "kilos": kilos, "at": clock.stamp(moment)}
    store.data["goods"].append(entry)
    return entry
