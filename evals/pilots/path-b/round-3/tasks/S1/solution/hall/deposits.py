"""The deposit on rented gear. The rule is in ``docs/product/gear-deposit.md``; every number below comes from there.

The amount is computed once, at the booking, and written on the rental together with the share of each item
(``deposit_cents`` and ``deposit_items``). It is held at the handover and settled at the return. A rental without
these fields was booked before the deposit began: nothing was agreed, so nothing is held.
"""

from hall import ledger, seasons, staff
from hall.errors import BadInput, HallError
from hall.members import is_annual
from hall.money import euros, share_to_pay

#: Deposit for one item by its class in the catalogue. Children's safety gear never has one (decision 0007).
BY_CLASS = {"small": 1500, "medium": 3000, "large": 7000, "child-safety": 0}

#: The most we hold for one rental, before the reduction for annual members.
CAP_CENTS = 15000

#: What an annual member leaves, in percent of the capped sum.
ANNUAL_PERCENT = 50

#: What we keep of the deposit of a damaged item, in percent.
DAMAGED_PERCENT = 35

#: Rentals booked from the first day of this season on have a deposit.
FIRST_SEASON = "2026-autumn"

#: The most we hold in cash for one customer at a time, over all their rentals, see docs/operations/cash-handling.md.
CASH_LIMIT_CENTS = 5000

CONDITIONS = ("ok", "damaged", "lost", "reported")


def terms(items, member, day, course_gear=False):
    """The fields a quote and a rental carry: the deposit of the rental and the deposit of each item."""
    if course_gear or day < seasons.season(FIRST_SEASON).first_day:
        return {"deposit_cents": 0, "deposit_items": {}}
    percent = ANNUAL_PERCENT if is_annual(member) else 100
    whole = min(sum(BY_CLASS[item.gear_class] for item in items), CAP_CENTS)
    return {
        "deposit_cents": share_to_pay(whole, percent),
        "deposit_items": {item.code: share_to_pay(BY_CLASS[item.gear_class], percent) for item in items},
    }


def cash_held(store, member_id):
    """The cash deposits of one member that lie in the till at the moment."""
    return sum(
        rental.get("deposit_cents", 0) for rental in store["rentals"].values()
        if rental["member"] == member_id and rental["status"] == "out" and rental.get("deposit_method") == "cash"
    )


def hold(store, clock, rental, method="card"):
    """At the handover: the deposit comes in, on the card or in cash."""
    amount = rental.get("deposit_cents", 0)
    if not amount:
        return
    if method == "cash" and amount + cash_held(store, rental["member"]) > CASH_LIMIT_CENTS:
        raise HallError(
            f"The deposit is {euros(amount)}; we hold at most {euros(CASH_LIMIT_CENTS)} in cash for one customer, "
            "so it needs a card"
        )
    rental["deposit_method"] = method
    ledger.post(store, clock, "deposit_held", amount, rental["member"], rental["id"], method)


def parse_conditions(rental, words):
    """['rope=damaged'] -> {'shoes': 'ok', 'rope': 'damaged'}, with 'ok' for everything that was not named."""
    out = {code: "ok" for code in rental["items"]}
    for word in words or ():
        code, _, state = word.partition("=")
        if code not in out:
            raise BadInput(f"'{code}' is not part of rental {rental['id']}")
        if state not in CONDITIONS:
            raise BadInput(f"'{state}' is not a condition; it is one of {', '.join(CONDITIONS)}")
        out[code] = state
    return out


def damage_cents(rental, conditions):
    """What damage and loss would cost if the deposit were large enough. Reported gear costs nothing."""
    shares = rental.get("deposit_items", {})
    total = 0
    for code, state in conditions.items():
        if state == "lost":
            total += shares.get(code, 0)
        elif state == "damaged":
            total += share_to_pay(shares.get(code, 0), DAMAGED_PERCENT)
    return total


def settle(store, clock, rental, late_fee_cents, conditions, approved_by=None):
    """At the return: the late fee first, then damage and loss, then the rest goes back.

    Returns what the customer still has to pay. Only a late fee can be left over; for damage and loss we never ask for
    more than the deposit.
    """
    held = rental.get("deposit_cents", 0)
    for_late = min(late_fee_cents, held)
    for_damage = min(damage_cents(rental, conditions), held - for_late)
    who = staff.require_lead(for_damage, approved_by)
    back = held - for_late - for_damage
    rental["conditions"] = conditions
    rental["deposit_kept_late_cents"] = for_late
    rental["deposit_kept_damage_cents"] = for_damage
    rental["deposit_kept_cents"] = for_late + for_damage
    rental["deposit_returned_cents"] = back
    rental["due_cents"] = late_fee_cents - for_late
    where = (rental["member"], rental["id"])
    ledger.post(store, clock, "deposit_kept_late", for_late, *where, "deposit")
    ledger.post(store, clock, "deposit_kept_damage", for_damage, *where, "deposit", approved_by=who)
    ledger.post(store, clock, "deposit_returned", -back, *where, rental.get("deposit_method", "card"))
    return rental["due_cents"]
