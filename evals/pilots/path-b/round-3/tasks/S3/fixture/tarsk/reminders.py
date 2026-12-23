"""The mail before the trip. When it goes out is decided in docs/operations/messages.md."""

from datetime import timedelta

from tarsk import bookings, clock, timetable

BEFORE_DEPARTURE = {
    "passenger": timedelta(hours=36),
    "resident": timedelta(hours=36),
    "vehicle": timedelta(hours=84),
}


def due_at(booking):
    """The moment from which the reminder may go out, or None: groups and partners are phoned instead."""
    before = BEFORE_DEPARTURE.get(bookings.kind_of(booking))
    return None if before is None else timetable.departure(booking["sailing"]) - before


def due(store, moment):
    """The references of all bookings whose reminder is due and has not been sent. Who books after that moment gets
    none: the confirmation is not old enough to be forgotten."""
    found = []
    for reference, booking in sorted(store.bookings().items()):
        if booking["state"] != "booked" or reference in store.data["sent"]:
            continue
        start = due_at(booking)
        if start is None or clock.parse(booking["booked_at"]) > start:
            continue
        if start <= moment < timetable.departure(booking["sailing"]):
            found.append(reference)
    return found


def mark(store, references):
    store.data["sent"].extend(r for r in references if r not in store.data["sent"])
