"""Bookings: who sails when. One booking is one sailing; a return trip is two bookings (docs/product/bookings.md)."""

from tarsk import clock, config, fares, timetable
from tarsk.errors import NoRoom, NotAllowed, NotFound, TooLate


def get(store, reference):
    booking = store.bookings().get(reference.upper().strip())
    if booking is None:
        raise NotFound(f"There is no booking {reference}.")
    return booking


def on_sailing(store, sailing):
    return [b for b in store.bookings().values() if b["sailing"] == sailing and b["state"] in ("booked", "sailed")]


def people(booking):
    return booking["adults"] + booking["children"]


def seats_left(store, sailing):
    ship = timetable.find(sailing)
    return ship["seats"] - sum(people(b) for b in on_sailing(store, sailing))


def car_places_left(store, sailing):
    ship = timetable.find(sailing)
    return ship["car_places"] - sum(1 for b in on_sailing(store, sailing) if b["vehicle"])


def kind_of(booking):
    """Which rule for cancellations a booking falls under. The order matters: a signed contract comes before
    everything else, then the group, then the vehicle, then the resident (docs/product/cancellation.md)."""
    if booking["partner"]:
        return "partner"
    if booking["group"]:
        return "group"
    if booking["vehicle"]:
        return "vehicle"
    if booking["resident"]:
        return "resident"
    return "passenger"


def book(store, moment, sailing, name, email, adults=0, children=0, bikes=0, dogs=0, vehicle=None, resident=False, partner=None):
    trip = timetable.find(sailing)
    if trip["departure"] <= moment:
        raise TooLate("This ship has left.")
    if sailing in store.data["stopped_sailings"]:
        raise NotAllowed("This sailing does not take place.")
    if partner and config.partner(partner) is None:
        raise NotFound(f"There is no contract with {partner}.")
    if vehicle and resident is False and fares.is_group(adults, children):
        raise NotAllowed("A group books its vehicle separately.")
    if seats_left(store, sailing) < adults + children:
        raise NoRoom("There are not enough seats left. We can put you on the standby list.")
    if vehicle and car_places_left(store, sailing) < 1:
        raise NoRoom("The car deck is full.")
    lines = fares.price(trip["route"], adults, children, bikes, dogs, vehicle, resident)
    reference = store.reference()
    booking = {
        "reference": reference,
        "sailing": sailing,
        "name": name,
        "email": email,
        "adults": adults,
        "children": children,
        "bikes": bikes,
        "dogs": dogs,
        "vehicle": vehicle,
        "resident": bool(resident),
        "partner": partner,
        "group": fares.is_group(adults, children),
        "lines": lines,
        "total_cents": fares.total(lines),
        "booked_at": clock.stamp(moment),
        "state": "booked",
        "changes": [],
        "cancellation": None,
    }
    store.bookings()[reference] = booking
    return booking
