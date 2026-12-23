"""The month on one page, for the owner and the bookkeeper. What each number means is in docs/operations/reports.md."""


def month_of(stamp):
    return stamp[:7]


def is_late(booking):
    """A cancellation by the passenger for which we kept a part of the fare. It is read from what was written down on
    that day and never worked out again, so that a closed month stays as it was (decision 0012)."""
    done = booking["cancellation"]
    return bool(done) and done["by"] == "passenger" and done["kept_cents"] > 0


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
