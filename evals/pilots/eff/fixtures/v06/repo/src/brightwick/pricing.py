"""The prices of Brightwick's plans, in whole cents."""


def monthly_price(plan):
    """The monthly price of a plan: `solo` 1200, `team` 2900."""
    return {"solo": 1200, "team": 2900}[plan]


def annual_price(monthly_cents):
    """The price of a year paid at once, from the monthly price."""
    return 10 * monthly_cents
