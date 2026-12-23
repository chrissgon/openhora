"""What it costs when a tool comes back late (docs/policy/late-fees.md).

Our own tools: a fee per tool and day from the first day, up to a maximum per tool.
Tools of a partner: the fee of the contract, without a maximum; we only collect it (docs/policy/partner-tools.md).
"""
from toollib import tools
from toollib.settings import settings


def fee(tool, days_late):
    """The fee in cents for one tool."""
    if days_late <= 0:
        return 0
    if tools.is_partner(tool):
        return days_late * getattr(settings.partner, tool["owner"]).late_fee_cents_per_day
    return min(days_late * settings.late.fee_cents_per_day, settings.late.fee_max_cents)


def kind(tool):
    """The kind of the charge, so that the treasurer can pass on what is not ours."""
    return "partner" if tools.is_partner(tool) else "late"


def days_until_maximum():
    """The day on which the fee stops growing; the second message mentions it."""
    return settings.late.fee_max_cents // settings.late.fee_cents_per_day
