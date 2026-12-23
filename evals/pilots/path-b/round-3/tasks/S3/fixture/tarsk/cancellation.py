"""What somebody gets back who cancels. The rule is in docs/product/cancellation.md, the numbers in config/rules.json."""

from datetime import timedelta

from tarsk import bookings, clock, config, money, timetable
from tarsk.errors import NotAllowed, TooLate


def terms_for(booking):
    """(how long before the departure a cancellation is free, the share that we keep afterwards in per cent)."""
    rules = config.rules()
    kind = bookings.kind_of(booking)
    if kind == "partner":
        contract = config.partner(booking["partner"])
        return clock.hours(contract["free_hours"]), contract["late_share_percent"]
    if kind == "group":
        return timedelta(days=rules["groups"]["free_days"]), rules["groups"]["deposit_percent"]
    if kind == "vehicle":
        return clock.hours(rules["vehicles"]["free_hours"]), rules["vehicles"]["late_share_percent"]
    free = clock.hours(rules["cancellation"]["free_hours"])
    if kind == "resident":
        return free, rules["residents"]["late_share_percent"]
    return free, rules["cancellation"]["late_share_percent"]


def free_until(booking):
    """The last minute in which a cancellation costs nothing. That minute itself is still free."""
    free, _ = terms_for(booking)
    return timetable.departure(booking["sailing"]) - free


def quote(booking, moment):
    """What a cancellation at this moment would mean. Changes nothing."""
    if booking["state"] == "cancelled":
        raise NotAllowed("This booking has been cancelled already.")
    if booking["state"] == "stopped":
        raise NotAllowed("We have cancelled this sailing ourselves, and all the money goes back.")
    leaves = timetable.departure(booking["sailing"])
    if moment >= leaves:
        raise TooLate("The ship has left. For a trip that was not used there is no money back.")
    _, percent = terms_for(booking)
    until = free_until(booking)
    free = moment <= until
    kept = 0 if free else money.share(booking["total_cents"], percent)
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
