"""Another ship instead of the booked one. The rule is in docs/product/changes.md."""

from datetime import timedelta

from tarsk import bookings, clock, config, fares, timetable
from tarsk.errors import NoRoom, NotAllowed, TooLate

LAST_CHANGE = timedelta(hours=24)
LAST_CHANGE_VEHICLE = timedelta(hours=72)


def last_change(booking):
    """How long before the departure a booking can still be moved."""
    kind = bookings.kind_of(booking)
    if kind == "partner":
        return clock.hours(config.partner(booking["partner"])["free_hours"])
    if kind == "group":
        return timedelta(days=config.rules()["groups"]["free_days"])
    if kind == "vehicle":
        return LAST_CHANGE_VEHICLE
    return LAST_CHANGE


def change(store, moment, reference, sailing):
    """Moves a booking to another sailing of the same route. It costs nothing; a dearer fare is not asked for."""
    booking = bookings.get(store, reference)
    if booking["state"] != "booked":
        raise NotAllowed("This booking cannot be changed any more.")
    if timetable.departure(booking["sailing"]) - moment < last_change(booking):
        raise TooLate("It is too late to change this trip. You can cancel it or use it as it is.")
    trip = timetable.find(sailing)
    if trip["route"] != timetable.find(booking["sailing"])["route"]:
        raise NotAllowed("A trip can only be moved to a ship of the same route.")
    if trip["departure"] <= moment:
        raise TooLate("This ship has left.")
    if sailing in store.data["stopped_sailings"]:
        raise NotAllowed("This sailing does not take place.")
    if bookings.seats_left(store, sailing) < bookings.people(booking):
        raise NoRoom("There are not enough seats left on this ship.")
    if booking["vehicle"] in fares.VEHICLES and bookings.car_places_left(store, sailing) < 1:
        raise NoRoom("The car deck is full.")
    booking["changes"].append({"at": clock.stamp(moment), "from": booking["sailing"], "to": sailing})
    booking["sailing"] = sailing
    return booking
