"""Late fees on unpaid invoices."""

from moorings.dates import days_between

GRACE_DAYS = 7
FEE_PER_DAY_CENTS = 50
MAX_FEE_CENTS = 2000


def days_late(due, paid):
    """Days between the due date and the payment, 0 when paid on or before the due date."""
    if paid <= due:
        return 0
    return days_between(due, paid)


def late_fee_cents(due, paid):
    """Late fee in cents: none within the grace days, then a fee for every day late, up to a cap."""
    late = days_late(due, paid)
    if late <= GRACE_DAYS:
        return 0
    return min(late * FEE_PER_DAY_CENTS, MAX_FEE_CENTS)
