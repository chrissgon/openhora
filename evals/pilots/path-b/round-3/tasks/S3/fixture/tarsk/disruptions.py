"""When we do not sail, or much too late. This is our side, not the passenger's (docs/product/disruptions.md)."""

from tarsk import bookings, clock, config, timetable
from tarsk.errors import NotAllowed


def stop(store, moment, sailing, reason):
    """We cancel a sailing: everybody gets everything back, whatever the time and whatever they have booked."""
    timetable.find(sailing)
    if sailing in store.data["stopped_sailings"]:
        raise NotAllowed("This sailing has been cancelled already.")
    store.data["stopped_sailings"][sailing] = {"at": clock.stamp(moment), "reason": reason}
    touched = []
    for booking in bookings.on_sailing(store, sailing):
        booking["state"] = "stopped"
        booking["cancellation"] = {
            "at": clock.stamp(moment),
            "by": "line",
            "kept_cents": 0,
            "refund_cents": booking["total_cents"],
        }
        touched.append(booking["reference"])
    return {"sailing": sailing, "bookings": sorted(touched), "refund_cents": sum(store.bookings()[r]["total_cents"] for r in touched)}


def late(store, moment, reference, minutes):
    """A passenger does not want to wait for a late ship: from 60 minutes on they get everything back."""
    booking = bookings.get(store, reference)
    if booking["state"] != "booked":
        raise NotAllowed("This booking is not open.")
    if minutes < config.rules()["disruption"]["delay_minutes"]:
        raise NotAllowed("Money back because of a delay begins at 60 minutes.")
    booking["state"] = "stopped"
    booking["cancellation"] = {"at": clock.stamp(moment), "by": "line", "kept_cents": 0, "refund_cents": booking["total_cents"]}
    return booking["cancellation"]
