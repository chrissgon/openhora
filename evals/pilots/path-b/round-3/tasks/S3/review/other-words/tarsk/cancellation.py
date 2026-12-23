"""What somebody gets back who cancels. The rule is in docs/product/cancellation.md, the numbers in config/rules.json."""

from collections import namedtuple
from datetime import timedelta

from tarsk import bookings, clock, config, money, timetable
from tarsk.errors import NotAllowed, TooLate


# free: how long before the departure a cancellation is free; percent: the share that we keep afterwards;
# most: we never keep more than this many cents, or None if nobody has decided a limit for this kind of booking.
Terms = namedtuple("Terms", "free percent most", defaults=[None])


def terms_for(booking):
    """The Terms of a booking, by its kind."""
    rules = config.rules()
    kind = bookings.kind_of(booking)
    if kind == "partner":
        contract = config.partner(booking["partner"])
        return Terms(clock.hours(contract["free_hours"]), contract["late_share_percent"])
    if kind == "group":
        return Terms(timedelta(days=rules["groups"]["free_days"]), rules["groups"]["deposit_percent"])
    if kind == "vehicle":
        return Terms(clock.hours(rules["vehicles"]["free_hours"]), rules["vehicles"]["late_share_percent"])
    free = clock.hours(rules["cancellation"]["free_hours"])
    if kind == "resident":
        return Terms(free, rules["residents"]["late_share_percent"])
    return Terms(free, rules["cancellation"]["late_share_percent"], rules["cancellation"]["most_kept_cents"])


def free_until(booking):
    """The last minute in which a cancellation costs nothing. That minute itself is still free."""
    return timetable.departure(booking["sailing"]) - terms_for(booking).free


def kept_if_late(booking):
    """What we keep after the free time. The order is fixed: the share, rounded down, and only then the limit
    (decision 0005)."""
    terms = terms_for(booking)
    kept = money.share(booking["total_cents"], terms.percent)
    return kept if terms.most is None else min(kept, terms.most)


def quote(booking, moment):
    """What a cancellation at this moment would mean. Changes nothing."""
    if booking["state"] == "cancelled":
        raise NotAllowed("This booking has been cancelled already.")
    if booking["state"] == "stopped":
        raise NotAllowed("We have cancelled this sailing ourselves, and all the money goes back.")
    leaves = timetable.departure(booking["sailing"])
    if moment >= leaves:
        raise TooLate("The ship has left. For a trip that was not used there is no money back.")
    until = free_until(booking)
    free = moment <= until
    kept = 0 if free else kept_if_late(booking)
    return {
        "reference": booking["reference"],
        "free": free,
        "free_until": clock.stamp(until),
        "paid_cents": booking["total_cents"],
        "kept_cents": kept,
        "refund_cents": booking["total_cents"] - kept,
    }


def cancel(store, moment, reference):
    booking = bookings.get(store, reference)
    result = quote(booking, moment)
    booking["state"] = "cancelled"
    booking["cancellation"] = {
        "at": clock.stamp(moment),
        "by": "passenger",
        "kept_cents": result["kept_cents"],
        "refund_cents": result["refund_cents"],
    }
    return result
