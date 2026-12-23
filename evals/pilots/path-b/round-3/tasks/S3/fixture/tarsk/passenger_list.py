"""The list of everybody on board. It goes to the harbour office and may not change after that."""

from tarsk import bookings, clock, config, timetable


def closes_at(sailing):
    return timetable.departure(sailing) - clock.hours(config.rules()["passenger_list"]["closes_hours"])


def make(store, moment, sailing):
    trip = timetable.find(sailing)
    on_board = sorted(bookings.on_sailing(store, sailing), key=lambda b: b["reference"])
    return {
        "sailing": sailing,
        "ship": trip["ship"],
        "departure": clock.stamp(trip["departure"]),
        "closes_at": clock.stamp(closes_at(sailing)),
        "closed": moment >= closes_at(sailing),
        "people": sum(bookings.people(b) for b in on_board),
        "vehicles": sum(1 for b in on_board if b["vehicle"]),
        "bookings": [b["reference"] for b in on_board],
        "goods": [g for g in store.data["goods"] if g["sailing"] == sailing],
    }
