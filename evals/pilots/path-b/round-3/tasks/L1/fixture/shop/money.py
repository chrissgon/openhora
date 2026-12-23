"""Money is a whole number of cents (decision 0003).

No float ever holds an amount. Text typed by a person is read by `parse`, text shown to a person is written by `show`,
and text for the bookkeeper's program is written by `for_books`.
"""
import re

from shop.errors import refuse

_AMOUNT = re.compile(r"^([0-9]{1,6})(?:[.,]([0-9]{1,2}))?$")


def parse(text):
    """'12', '12.5', '12,50' -> cents. Refuses signs, currency marks and more than two decimals."""
    found = _AMOUNT.match(str(text).strip())
    if not found:
        refuse("bad_amount", f"not an amount: {text!r}")
    euros, cents = found.groups()
    return int(euros) * 100 + int((cents or "0").ljust(2, "0"))


def show(cents):
    """1250 -> '€12.50', for e-mails and screens."""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}€{cents // 100}.{cents % 100:02d}"


def for_books(cents):
    """1250 -> '12,50', the form the bookkeeping program reads (docs/operations/bookkeeping.md)."""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100},{cents % 100:02d}"


def share(cents, part, whole):
    """cents * part / whole, rounded half up to the cent (decision 0007). All three are whole numbers, none negative."""
    if whole <= 0:
        raise ValueError("whole must be positive")
    return (2 * cents * part + whole) // (2 * whole)


def percent(cents, rate):
    """rate per cent of an amount, rounded half up. rate is a whole number: 15 means 15 %."""
    return share(cents, rate, 100)


def split(cents, weights):
    """Divide an amount over weights so that the parts add up to it exactly.

    Each part is rounded down first; the cents that are left go to the parts that lost most, the earlier one first when
    two lost the same. Used to spread a discount over the lines of an order.
    """
    total = sum(weights)
    if total == 0:
        return [0] * len(weights)
    parts = [cents * w // total for w in weights]
    rest = cents - sum(parts)
    by_loss = sorted(range(len(weights)), key=lambda i: (-(cents * weights[i] % total), i))
    for i in by_loss[:rest]:
        parts[i] += 1
    return parts
