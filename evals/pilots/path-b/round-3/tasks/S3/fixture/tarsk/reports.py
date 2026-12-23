"""The month on one page, for the owner and the bookkeeper. What each number means is in docs/operations/reports.md."""

from datetime import timedelta

from tarsk import bookings, clock, timetable

LATE = timedelta(hours=24)


def month_of(stamp):
    return stamp[:7]


def is_late(booking):
    """A cancellation by the passenger for which we kept a part of the fare."""
    done = booking["cancellation"]
    if not done or done["by"] != "passenger":
        return False
    if bookings.kind_of(booking) == "passenger":
        return timetable.departure(booking["sailing"]) - clock.parse(done["at"]) < LATE
    return done["kept_cents"] > 0


def month(store, name):
    sold = [b for b in store.bookings().values() if month_of(b["booked_at"]) == name]
    ended = [b for b in store.bookings().values() if b["cancellation"] and month_of(b["cancellation"]["at"]) == name]
    by_passenger = [b for b in ended if b["cancellation"]["by"] == "passenger"]
    by_line = [b for b in ended if b["cancellation"]["by"] == "line"]
    return {
        "month": name,
        "bookings": len(sold),
        "sold_cents": sum(b["total_cents"] for b in sold),
        "cancelled_free": sum(1 for b in by_passenger if not is_late(b)),
        "cancelled_late": sum(1 for b in by_passenger if is_late(b)),
        "kept_cents": sum(b["cancellation"]["kept_cents"] for b in by_passenger),
        "refunded_cents": sum(b["cancellation"]["refund_cents"] for b in ended),
        "stopped_by_line": len(by_line),
    }
