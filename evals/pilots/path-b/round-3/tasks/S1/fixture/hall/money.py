"""Amounts of money. Every amount in the application is a whole number of euro cents.

The rounding follows decision 0004: when a share of an amount is computed (a percentage, a half), the result is
rounded to 5 cents and always in the customer's favour. There are two functions, one for each direction, so that
the caller has to say who gains.
"""

from hall.errors import BadInput

STEP = 5


def share_to_pay(amount_cents, percent):
    """The share the customer pays, or that the hall takes: rounded down to 5 cents."""
    _whole(amount_cents)
    exact = amount_cents * percent
    return exact // (100 * STEP) * STEP


def share_to_give(amount_cents, percent):
    """The share the customer gets back: rounded up to 5 cents."""
    _whole(amount_cents)
    exact = amount_cents * percent
    return -(-exact // (100 * STEP)) * STEP


def euros(cents):
    """12550 -> '€125.50'. This is the form on receipts and in messages."""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}€{cents // 100}.{cents % 100:02d}"


def decimal_comma(cents):
    """12550 -> '125,50'. This is the form the bookkeeper's program reads; see docs/operations/bookkeeping.md."""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100},{cents % 100:02d}"


def parse_euros(text):
    """'12.50', '12,5', '€12' or '12' -> cents. Raises BadInput for anything else."""
    raw = str(text).strip().replace("€", "").replace(",", ".").strip()
    whole, dot, part = raw.partition(".")
    if not whole.isdigit() or (dot and (not part.isdigit() or len(part) > 2)):
        raise BadInput(f"'{text}' is not an amount in euros")
    return int(whole) * 100 + int((part + "00")[:2] if dot else 0)


def _whole(amount_cents):
    if not isinstance(amount_cents, int) or isinstance(amount_cents, bool):
        raise TypeError("an amount is a whole number of cents")
