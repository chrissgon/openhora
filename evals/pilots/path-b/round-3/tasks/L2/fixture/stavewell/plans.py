"""The three plans: what they cost, and how many singers they are for.

Decisions 0003 (plans by singers), 0006 (trial), 0009 (prices), 0015 (add-on).
Amounts are whole cents, tax included.
"""

from dataclasses import dataclass

from .errors import PlanLimit

SMALL = "small"
CHAMBER = "chamber"
FULL = "full"

#: From the smallest to the largest. Code that looks for "a plan that fits" walks along this.
ORDER = (SMALL, CHAMBER, FULL)

NAMES = {SMALL: "Small", CHAMBER: "Chamber", FULL: "Full"}

MONTHLY_PRICE = {SMALL: 900, CHAMBER: 1900, FULL: 3400}

MAX_SINGERS = {SMALL: 20, CHAMBER: 45, FULL: 90}

#: The practice tracks. Part of Chamber and Full; Small can add them.
ADD_ON_PRICE = 400
ADD_ON_INCLUDED = {SMALL: False, CHAMBER: True, FULL: True}

#: Whoever pays by the year pays this many months and gets twelve (0008).
MONTHS_PAID_PER_YEAR = 10

#: Was 14 until November 2025 (0006).
TRIAL_DAYS = 30
TRIAL_PLAN = CHAMBER


@dataclass(frozen=True)
class Plan:
    key: str
    add_on: bool = False
    yearly: bool = False

    def __post_init__(self):
        if self.key not in ORDER:
            raise ValueError(f"unknown plan: {self.key!r}")
        if self.add_on and ADD_ON_INCLUDED[self.key]:
            raise ValueError(f"{NAMES[self.key]} already includes the add-on")

    @property
    def name(self):
        return NAMES[self.key]

    @property
    def has_practice_tracks(self):
        return self.add_on or ADD_ON_INCLUDED[self.key]


def monthly_price(plan):
    """What one month costs, in cents."""
    return MONTHLY_PRICE[plan.key] + (ADD_ON_PRICE if plan.add_on else 0)


def yearly_price(plan):
    """What twelve months cost when they are paid at once."""
    return monthly_price(plan) * MONTHS_PAID_PER_YEAR


def smallest_plan_for(singers):
    """The key of the smallest plan for this many active singers, or None above 90."""
    for key in ORDER:
        if singers <= MAX_SINGERS[key]:
            return key
    return None


def check_singers(plan, active):
    """Raise PlanLimit when a choir with `active` singers does not fit into `plan`."""
    limit = MAX_SINGERS[plan.key]
    if active <= limit:
        return
    fits = smallest_plan_for(active)
    if fits is None:
        raise PlanLimit(
            f"Stavewell is made for choirs of up to {MAX_SINGERS[FULL]} singers. "
            "Set members who are taking a break to 'on leave': they do not count.",
            fits=None,
        )
    raise PlanLimit(
        f"The {plan.name} plan is for up to {limit} singers. {NAMES[fits]} is for up to "
        f"{MAX_SINGERS[fits]} and costs {euros(MONTHLY_PRICE[fits])} per month.",
        fits=fits,
    )


def euros(cents):
    """900 -> '€9', 7550 -> '€75.50'. Whole euros are written without cents, as in the style guide."""
    whole, rest = divmod(cents, 100)
    return f"€{whole}" if rest == 0 else f"€{whole}.{rest:02d}"
