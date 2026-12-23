"""Gear rental, from the booking to the return. The rules are in ``docs/product/gear-rental.md``.

A rental goes through these states::

    booked --handover--> out --return--> returned
      |
      +--cancel--> cancelled

The fee is paid when the rental is booked. The gear leaves the desk at the handover, on the first day or later. All
amounts are computed once, at the booking, and stay on the record (decision 0003).
"""

from hall import catalogue, course_bookings, deposits, ledger, members, pricing, stock, vouchers, waivers
from hall.clock import days_between, moment, parse_day
from hall.errors import BadInput, NotFound, WrongState
from hall.money import share_to_give

#: Until this many hours before the first day begins, a cancellation gives the whole fee back.
FREE_CANCEL_HOURS = 24
LATE_CANCEL_PERCENT = 50

#: A late rental costs at most this many days on top.
MAX_LATE_DAYS = 14


def get(store, number):
    found = store["rentals"].get(number)
    if found is None:
        raise NotFound(f"There is no rental '{number}'")
    return found


def quote(store, clock, member_id, items_text, start_text, days, voucher=None, course_booking=None):
    """What a rental would cost, without booking it."""
    member = members.get(store, member_id)
    items = catalogue.parse_items(items_text)
    start = parse_day(start_text)
    if start < clock.today:
        raise BadInput("The first day is in the past")
    if course_booking:
        course_bookings.require_gear(store, course_booking, member_id, items)
    fee = pricing.rental_fee(items, days, member, course_gear=bool(course_booking))
    from_voucher = 0
    if voucher and fee:
        fee, from_voucher = pricing.after_voucher(fee, vouchers.usable_cents(store, voucher, clock.today))
    return {
        "member": member_id,
        "items": [item.code for item in items],
        "start": start.isoformat(),
        "days": days,
        "fee_cents": fee,
        "voucher_cents": from_voucher,
        "course_booking": course_booking or "",
        "deposit_cents": deposits.for_booking(items, member, clock.today, bool(course_booking)),
    }


def rent(store, clock, member_id, items_text, start_text, days, voucher=None, course_booking=None, method="card"):
    """Books a rental and takes the fee."""
    offer = quote(store, clock, member_id, items_text, start_text, days, voucher, course_booking)
    items = catalogue.parse_items(items_text)
    start = parse_day(start_text)
    if not members.may_rent_alone(members.get(store, member_id), start):
        raise WrongState("Climbers under 18 need a guardian on their record before they rent")
    stock.require_free(store, items, start, days)
    number = store.next_id("R")
    rental = dict(offer, id=number, status="booked", booked_at=clock.stamp(), voucher=voucher or "",
                  deposit_annual=members.is_annual(members.get(store, member_id)))
    store["rentals"][number] = rental
    if offer["voucher_cents"]:
        vouchers.use(store, voucher, offer["voucher_cents"])
        ledger.post(store, clock, "rental_fee", offer["voucher_cents"], member_id, number, "voucher")
    ledger.post(store, clock, "rental_fee", offer["fee_cents"], member_id, number, method)
    return rental


def handover(store, clock, number, deposit_method="card"):
    """The gear leaves the desk, and the deposit that was agreed at the booking comes in."""
    rental = get(store, number)
    if rental["status"] != "booked":
        raise WrongState(f"Rental {number} is {rental['status']}; only a booked rental can be handed over")
    if clock.today < parse_day(rental["start"]):
        raise WrongState(f"Rental {number} begins on {rental['start']}")
    waivers.require(store, rental["member"], clock.today)
    deposits.hold(store, clock, rental, deposit_method)
    rental["status"] = "out"
    rental["out_at"] = clock.stamp()
    return rental


def late_days(rental, day):
    return max(0, days_between(stock.last_day(rental), day))


def late_fee(rental, day):
    """One day fee of every item for each day after the last one, without any reduction."""
    known = catalogue.all_items()
    per_day = pricing.day_fees([known[code] for code in rental["items"]])
    return per_day * min(late_days(rental, day), MAX_LATE_DAYS)


def give_in(store, clock, number, method="card", conditions=(), approved_by=None):
    """The gear comes back. The deposit is settled, and what it does not cover of a late fee is charged at once."""
    rental = get(store, number)
    if rental["status"] != "out":
        raise WrongState(f"Rental {number} is {rental['status']}; only gear that is out can come back")
    found = deposits.read_conditions(rental, conditions)
    fee = late_fee(rental, clock.today)
    due = deposits.release(store, clock, rental, found, fee, approved_by)
    rental["status"] = "returned"
    rental["returned_at"] = clock.stamp()
    rental["late_days"] = late_days(rental, clock.today)
    rental["late_fee_cents"] = fee
    ledger.post(store, clock, "late_fee", due, rental["member"], number, method)
    return rental


def cancel(store, clock, number):
    """Before the handover a rental can be cancelled. What comes back depends on the hours that are left."""
    rental = get(store, number)
    if rental["status"] != "booked":
        raise WrongState(f"Rental {number} is {rental['status']}; only a booked rental can be cancelled")
    begins = moment(rental["start"] + "T00:00")
    hours_left = (begins - clock.now).total_seconds() / 3600
    percent = 100 if hours_left >= FREE_CANCEL_HOURS else LATE_CANCEL_PERCENT
    back = share_to_give(rental["fee_cents"], percent)
    to_voucher = share_to_give(rental["voucher_cents"], percent)
    rental["status"] = "cancelled"
    rental["cancelled_at"] = clock.stamp()
    rental["refund_cents"] = back
    if to_voucher:
        vouchers.give_back(store, rental["voucher"], to_voucher)
        ledger.post(store, clock, "refund", -to_voucher, rental["member"], number, "voucher")
    ledger.post(store, clock, "refund", -back, rental["member"], number)
    return rental
