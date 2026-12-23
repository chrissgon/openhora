"""The people who work at the hall, from ``data/staff.csv``, and who may approve what.

The limit is in ``docs/operations/approvals.md``. A command that moves money by hand calls ``require_lead`` with the
amount and with the badge code the desk typed after ``--approved-by``.
"""

from hall.errors import ApprovalNeeded, NotFound
from hall.money import euros
from hall.tables import keyed

#: Above this amount a shift lead has to approve; exactly this amount is still free.
APPROVAL_ABOVE_CENTS = 4000


def person(code):
    found = keyed("staff.csv", "code").get(code)
    if found is None:
        raise NotFound(f"There is no badge '{code}'")
    return found


def require_lead(amount_cents, approved_by):
    """Returns the badge that approved, or None when the amount needs nobody."""
    if amount_cents <= APPROVAL_ABOVE_CENTS:
        return None
    if not approved_by:
        raise ApprovalNeeded(
            f"{euros(amount_cents)} is above {euros(APPROVAL_ABOVE_CENTS)}: a shift lead has to approve it",
            amount_cents=amount_cents,
        )
    who = person(approved_by)
    if who["role"] != "lead":
        raise ApprovalNeeded(f"{who['name']} is not a shift lead", amount_cents=amount_cents)
    return approved_by
