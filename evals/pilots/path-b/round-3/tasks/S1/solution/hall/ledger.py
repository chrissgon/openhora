"""The ledger: one line for every movement of money. Lines are added, never changed and never removed.

``amount_cents`` is seen from the hall: positive when money comes in, negative when it goes out. The kinds in use are
listed below; ``docs/operations/accounts.md`` gives the bookkeeper's account and the VAT rate for each kind. A mistake
is put right by a second line, not by editing the first.
"""

from hall.clock import day_of, parse_month
from hall.errors import BadInput

KINDS = (
    "rental_fee", "course_fee", "late_fee", "refund", "voucher_sale",
    "deposit_held", "deposit_returned", "deposit_kept_late", "deposit_kept_damage",
)

#: "voucher" and "deposit" are money that came in earlier: such a line moves nothing over the desk.
METHODS = ("card", "cash", "voucher", "deposit")

#: Money of a customer that we hold and give back. It is not income (decision 0010).
NOT_OURS = ("deposit_held", "deposit_returned")


def post(store, clock, kind, amount_cents, member, reference, method="card", approved_by=None):
    if kind not in KINDS:
        raise BadInput(f"'{kind}' is not a kind of ledger line")
    if method not in METHODS:
        raise BadInput(f"'{method}' is not a way to pay; it is one of {', '.join(METHODS)}")
    if amount_cents == 0:
        return None
    line = {
        "id": store.next_id("L"),
        "at": clock.stamp(),
        "kind": kind,
        "amount_cents": amount_cents,
        "member": member,
        "reference": reference,
        "method": method,
    }
    if approved_by:
        line["approved_by"] = approved_by
    store["ledger"].append(line)
    return line


def lines(store, month=None, reference=None, kinds=None):
    """The lines in the order they were written, filtered."""
    out = list(store["ledger"])
    if month:
        first, following = parse_month(month)
        out = [line for line in out if first <= day_of(line["at"]) < following]
    if reference:
        out = [line for line in out if line["reference"] == reference]
    if kinds:
        out = [line for line in out if line["kind"] in kinds]
    return out


def balance(store, reference):
    """What the hall has earned with one booking and could give back. A deposit that we hold is not part of it."""
    return sum(line["amount_cents"] for line in lines(store, reference=reference) if line["kind"] not in NOT_OURS)
