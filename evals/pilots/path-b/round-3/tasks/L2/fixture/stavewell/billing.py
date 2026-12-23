"""What a choir pays, and when.

Decisions 0008 (yearly payment, changing plans), 0015 and 0016 (the add-on and its offer).
No function here takes money. They say how much, and the invoice does the rest.
"""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from . import plans

#: The day on which the add-on opens for every choir (0017).
LAUNCH = date(2026, 3, 17)

#: Choirs on Small on the day before the launch have the add-on free up to and including this day (0016).
OFFER_ENDS = date(2026, 5, 31)

#: A yearly payment can be taken back in full for this many days.
REFUND_DAYS = 30

#: Tracks and comments of a choir that lets the offer run out are kept until this day.
OFFER_KEEPS_FILES_UNTIL = date(2026, 6, 30)


@dataclass(frozen=True)
class Subscription:
    """What a choir has bought. `paid_on` is the day of the last payment."""

    plan: plans.Plan
    paid_on: date
    joined_on: date
    on_trial: bool = False


def add_months(day, months):
    """The same day `months` later. The 31st becomes the last day of a shorter month."""
    index = day.month - 1 + months
    year, month = day.year + index // 12, index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def months_begun(paid_on, today):
    """How many months of a paid period have begun on `today`. On the day of payment it is one."""
    if today < paid_on:
        raise ValueError("today is before the payment")
    count = 1
    while add_months(paid_on, count) <= today:
        count += 1
    return count


def next_payment(subscription):
    months = 12 if subscription.plan.yearly else 1
    return add_months(subscription.paid_on, months)


def amount_due(subscription, today):
    """What the next payment comes to, in cents. The offer makes no difference to the plan itself."""
    if subscription.on_trial:
        return 0
    plan = subscription.plan
    if plan.add_on and offer_applies(subscription, today):
        plan = plans.Plan(plan.key, add_on=False, yearly=plan.yearly)
    return plans.yearly_price(plan) if plan.yearly else plans.monthly_price(plan)


def offer_applies(subscription, today):
    """Is the add-on free for this choir today?"""
    return (
        subscription.plan.key == plans.SMALL
        and not subscription.on_trial
        and subscription.joined_on < LAUNCH
        and LAUNCH <= today <= OFFER_ENDS
    )


def after_the_offer(subscription, wants_to_keep):
    """The subscription from 1 June on. A choir that has not answered loses the add-on and pays nothing."""
    plan = subscription.plan
    return plans.Plan(plan.key, add_on=bool(wants_to_keep) and plan.key == plans.SMALL, yearly=plan.yearly)


def can_take_back(subscription, today):
    """A yearly payment goes back in full within 30 days, whatever the reason."""
    return subscription.plan.yearly and today <= subscription.paid_on + timedelta(days=REFUND_DAYS)


@dataclass(frozen=True)
class Change:
    """A move to another plan: the credit for the old one and what is left to pay, in cents."""

    credit: int
    to_pay: int
    starts: date


def change_to_larger(subscription, new_plan, today):
    """Move up during a paid period.

    For a yearly payment, every month that has not begun is credited with a twelfth of what
    was paid. A month that has begun counts as used. The new period starts today. For a monthly
    payment nothing is credited: the current month was used, and the new month starts today.
    """
    old = subscription.plan
    if plans.ORDER.index(new_plan.key) <= plans.ORDER.index(old.key):
        raise ValueError("a change to a smaller plan happens at the end of the period")
    credit = 0
    if old.yearly:
        left = max(0, 12 - months_begun(subscription.paid_on, today))
        credit = plans.yearly_price(old) * left // 12
    price = plans.yearly_price(new_plan) if new_plan.yearly else plans.monthly_price(new_plan)
    return Change(credit=min(credit, price), to_pay=max(0, price - credit), starts=today)


def trial_ends(started, days: Optional[int] = None):
    return started + timedelta(days=plans.TRIAL_DAYS if days is None else days)
