"""The mail before the trip. When it goes out is decided in docs/operations/messages.md."""

from tarsk import bookings, cancellation, clock, timetable

BEFORE_THE_END = clock.hours(12)
WITH_REMINDER = ("passenger", "resident", "vehicle")


def due_at(booking):
    """Twelve hours before free cancellation ends, or None: groups and partners are phoned instead."""
    if bookings.kind_of(booking) not in WITH_REMINDER:
        return None
    return cancellation.free_until(booking) - BEFORE_THE_END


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
