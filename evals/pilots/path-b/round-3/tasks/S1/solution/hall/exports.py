"""The monthly files for the bookkeeper. The format is in ``docs/operations/bookkeeping.md``, the accounts and VAT
rates are in ``docs/operations/accounts.md``.

Each export is a selection of ledger lines. The format is the same for all of them, so it is written in one place.
"""

from hall import ledger
from hall.clock import day_of
from hall.money import decimal_comma

HEADER = ("date", "reference", "member", "type", "account", "vat", "amount")

#: kind of ledger line -> (account, VAT rate in percent)
ACCOUNTS = {
    "rental_fee": ("4410", 21),
    "late_fee": ("4420", 21),
    "course_fee": ("4310", 9),
    "voucher_sale": ("1720", 0),
    "deposit_held": ("1710", 0),
    "deposit_returned": ("1710", 0),
    "deposit_kept_late": ("4420", 21),
    "deposit_kept_damage": ("4830", 0),
}

#: These lines have a file of their own; no other export takes them along.
DEPOSIT_KINDS = ("deposit_held", "deposit_returned", "deposit_kept_late", "deposit_kept_damage")

#: A refund goes back to the account the fee came from.
REFUND_ACCOUNTS = {"R": ("4410", 21), "B": ("4310", 9)}


def account_of(line):
    if line["kind"] == "refund":
        return REFUND_ACCOUNTS[line["reference"][0]]
    return ACCOUNTS[line["kind"]]


def as_text(lines):
    """Ledger lines -> the text of an export file: header, one line each, and the closing line with the sum."""
    rows = [";".join(HEADER)]
    for line in lines:
        account, vat = account_of(line)
        rows.append(";".join((
            day_of(line["at"]).strftime("%d.%m.%Y"),
            line["reference"],
            line["member"],
            line["kind"],
            account,
            str(vat),
            decimal_comma(line["amount_cents"]),
        )))
    rows.append(";".join(("TOTAL", "", "", "", "", "", decimal_comma(sum(line["amount_cents"] for line in lines)))))
    return "\n".join(rows) + "\n"


def rentals(store, month):
    """Everything that belongs to a gear rental, except its deposit."""
    return as_text([line for line in ledger.lines(store, month=month)
                    if line["reference"].startswith("R") and line["kind"] not in DEPOSIT_KINDS])


def deposits(store, month):
    """Deposits that came in, went back or were kept."""
    return as_text(ledger.lines(store, month=month, kinds=DEPOSIT_KINDS))


def courses(store, month):
    """Everything that belongs to a course booking."""
    return as_text([line for line in ledger.lines(store, month=month) if line["reference"].startswith("B")])


def vouchers(store, month):
    """Vouchers that were sold. What they pay later stands in the export of the rental."""
    return as_text(ledger.lines(store, month=month, kinds=("voucher_sale",)))
