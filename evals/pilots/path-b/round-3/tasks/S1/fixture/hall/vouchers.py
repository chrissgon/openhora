"""Gift vouchers. The rules are in ``docs/product/vouchers.md``.

A voucher has a value in euros and is valid for three years to the end of the year. It pays fees of the hall, in one
go or in parts. It is never paid out in money.
"""

import datetime as dt

from hall import ledger
from hall.errors import BadInput, NotFound, WrongState

SMALLEST_CENTS = 1000
LARGEST_CENTS = 25000
VALID_YEARS = 3


def issue(store, clock, value_cents, method="card"):
    if not SMALLEST_CENTS <= value_cents <= LARGEST_CENTS:
        raise BadInput("A voucher is worth from 10 to 250 euros")
    code = store.next_id("V")
    store["vouchers"][code] = {
        "id": code,
        "value_cents": value_cents,
        "left_cents": value_cents,
        "sold_on": clock.today.isoformat(),
        "valid_until": dt.date(clock.today.year + VALID_YEARS, 12, 31).isoformat(),
    }
    ledger.post(store, clock, "voucher_sale", value_cents, "", code, method)
    return store["vouchers"][code]


def get(store, code):
    found = store["vouchers"].get(code)
    if found is None:
        raise NotFound(f"There is no voucher '{code}'")
    return found


def usable_cents(store, code, day):
    """What a voucher can still pay on a day."""
    voucher = get(store, code)
    if day.isoformat() > voucher["valid_until"]:
        raise WrongState(f"This voucher ended on {voucher['valid_until']}")
    if voucher["left_cents"] == 0:
        raise WrongState("Nothing is left on this voucher")
    return voucher["left_cents"]


def use(store, code, cents):
    voucher = get(store, code)
    if cents > voucher["left_cents"]:
        raise WrongState("The voucher does not cover this amount")
    voucher["left_cents"] -= cents
    return voucher


def give_back(store, code, cents):
    """After a cancellation the value goes back on the voucher, not into the customer's hand."""
    voucher = get(store, code)
    voucher["left_cents"] = min(voucher["value_cents"], voucher["left_cents"] + cents)
    return voucher
