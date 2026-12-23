"""What a rental costs. The rules are in ``docs/product/gear-rental.md``.

- The fee is the sum of the day fees of the items, for each day.
- From the fourth day on, a day costs half.
- Annual members get 20 % off the result.
- A voucher takes its value off what is left, never below zero.

A rental that belongs to a course costs nothing: the course price holds the gear.
"""

from hall.errors import BadInput
from hall.members import ANNUAL_GEAR_REDUCTION, is_annual
from hall.money import share_to_pay

FULL_PRICE_DAYS = 3
LATER_DAYS_PERCENT = 50
MAX_DAYS = 14


def day_fees(items):
    return sum(item.day_fee_cents for item in items)


def rental_fee(items, days, member, course_gear=False):
    """The fee before a voucher."""
    if not 1 <= days <= MAX_DAYS:
        raise BadInput(f"A rental lasts from 1 to {MAX_DAYS} days")
    if course_gear:
        return 0
    per_day = day_fees(items)
    full = per_day * min(days, FULL_PRICE_DAYS)
    later = share_to_pay(per_day * max(0, days - FULL_PRICE_DAYS), LATER_DAYS_PERCENT)
    fee = full + later
    if is_annual(member):
        fee = share_to_pay(fee, 100 - ANNUAL_GEAR_REDUCTION)
    return fee


def after_voucher(fee_cents, voucher_cents):
    """(what the customer pays, what the voucher pays)."""
    used = min(fee_cents, voucher_cents)
    return fee_cents - used, used
