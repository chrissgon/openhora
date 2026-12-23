"""Refunds by hand: the desk gives money back that no rule gives back on its own.

A cold shower, a course evening cut short by a power cut, a double booking: the desk decides, a shift lead approves
from the limit on (``docs/operations/approvals.md``). The refund never exceeds what the hall still has for the booking,
and the reason is stored in the words the desk typed.
"""

from hall import course_bookings, ledger, rentals, staff
from hall.errors import BadInput, HallError

LONGEST_REASON = 200


def booking_of(store, reference):
    """The record behind a number such as R0012 or B0007."""
    if reference.startswith("R"):
        return rentals.get(store, reference)
    if reference.startswith("B"):
        return course_bookings.get(store, reference)
    raise BadInput(f"'{reference}' is neither a rental nor a course booking")


def give(store, clock, reference, amount_cents, reason, method="card", approved_by=None):
    record = booking_of(store, reference)
    if amount_cents <= 0:
        raise BadInput("A refund is more than zero")
    if not reason.strip() or len(reason) > LONGEST_REASON:
        raise BadInput(f"Write a reason of at most {LONGEST_REASON} characters")
    left = ledger.balance(store, reference)
    if amount_cents > left:
        raise HallError(f"The hall has only {left / 100:.2f} euros for {reference}", left_cents=left)
    who = staff.require_lead(amount_cents, approved_by)
    line = ledger.post(store, clock, "refund", -amount_cents, record["member"], reference, method, approved_by=who)
    record.setdefault("refunds", []).append({"line": line["id"], "reason": reason.strip()})
    return {
        "reference": reference,
        "refund_cents": amount_cents,
        "approved_by": who or "",
        "left_cents": left - amount_cents,
    }
