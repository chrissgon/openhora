"""Money we hold on rented gear. Every number here is explained in ``docs/product/gear-deposit.md``.

Two questions are answered, both without touching the records:

- ``for_booking``: how much has to be left for a rental that is booked today?
- ``settle``: the gear is back; where does each euro of the deposit go?

``hold`` and ``release`` then write the result into the ledger, with the kinds of ``docs/operations/accounts.md``.
"""

import datetime as dt
from collections import namedtuple

from hall import catalogue, ledger, staff
from hall.errors import BadInput, HallError
from hall.members import is_annual
from hall.money import euros, share_to_pay

#: Bookings made before this day (first day of the autumn season 2026) know no deposit.
SINCE = dt.date(2026, 10, 5)
PER_ITEM = {"small": 1500, "medium": 3000, "large": 7000, "child-safety": 0}
CEILING = 15000
ANNUAL_PERCENT = 50
DAMAGE_PERCENT = 35
#: What we hold in notes and coins for one customer, over all rentals; docs/operations/cash-handling.md.
CASH_CEILING = 5000
WORDS = ("ok", "damaged", "lost", "reported")

Settlement = namedtuple("Settlement", "late damage back due")


def _member_share(cents, annual):
    return share_to_pay(cents, ANNUAL_PERCENT) if annual else cents


def for_booking(items, member, booked_on, course_gear=False):
    """The deposit of one rental in cents, as it is agreed on the day of the booking."""
    if course_gear or booked_on < SINCE:
        return 0
    return _member_share(min(CEILING, sum(PER_ITEM[item.gear_class] for item in items)), is_annual(member))


def read_conditions(rental, texts):
    """['rope=lost'] -> {'rope': 'lost'}; an item nobody names is ok."""
    found = {}
    for text in texts or ():
        code, _, word = text.partition("=")
        if code not in rental["items"]:
            raise BadInput(f"'{code}' does not belong to rental {rental['id']}")
        if word not in WORDS:
            raise BadInput(f"'{word}' is not a condition; it is one of {', '.join(WORDS)}")
        if code in found:
            raise BadInput(f"'{code}' is named twice")
        found[code] = word
    return found


def settle(rental, conditions, late_fee):
    """Late fee first, then damage and loss, and never more than was held."""
    held = rental.get("deposit_held_cents", 0)
    known = catalogue.all_items()
    late = min(held, late_fee)
    wanted = 0
    for code, word in conditions.items():
        whole = _member_share(PER_ITEM[known[code].gear_class], rental.get("deposit_annual", False))
        if word == "lost":
            wanted += whole
        elif word == "damaged":
            wanted += share_to_pay(whole, DAMAGE_PERCENT)
    damage = min(held - late, wanted)
    return Settlement(late, damage, held - late - damage, late_fee - late)


def _cash_of(store, member):
    return sum(r["deposit_held_cents"] for r in store["rentals"].values()
               if r["member"] == member and r["status"] == "out" and r.get("deposit_method") == "cash")


def hold(store, clock, rental, method):
    cents = rental.get("deposit_cents", 0)
    if not cents:
        return
    if method == "cash" and cents + _cash_of(store, rental["member"]) > CASH_CEILING:
        raise HallError(f"We hold at most {euros(CASH_CEILING)} in cash for one customer; please use a card",
                        deposit_cents=cents)
    rental["deposit_held_cents"] = cents
    rental["deposit_method"] = method
    ledger.post(store, clock, "deposit_held", cents, rental["member"], rental["id"], method)


def release(store, clock, rental, conditions, late_fee, approved_by=None):
    """Ends the deposit of a rental. Returns what is still due at the desk."""
    parts = settle(rental, conditions, late_fee)
    lead = staff.require_lead(parts.damage, approved_by)
    who, number = rental["member"], rental["id"]
    # what we keep moves no coin: it came in with the deposit
    ledger.post(store, clock, "deposit_kept_late", parts.late, who, number, "deposit")
    ledger.post(store, clock, "deposit_kept_damage", parts.damage, who, number, "deposit", approved_by=lead)
    ledger.post(store, clock, "deposit_returned", -parts.back, who, number, rental.get("deposit_method", "card"))
    rental["conditions"] = {code: conditions.get(code, "ok") for code in rental["items"]}
    rental["deposit_kept_damage_cents"] = parts.damage
    rental["deposit_kept_cents"] = parts.late + parts.damage
    rental["deposit_returned_cents"] = parts.back
    rental["due_cents"] = parts.due
    return parts.due
