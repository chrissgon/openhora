"""What follows when a tool comes back late (docs/policy/late-returns.md).

Our own tools: nothing for a few days of grace, then a pause: no borrowing for as many days as the tool was late, up to a
maximum. A group has no pause, the coordinator gets a call (docs/policy/group-members.md).
Tools of a partner: the fee of the contract, without a maximum; we only collect it (docs/policy/partner-tools.md).
"""
from toollib import dates, tools
from toollib.settings import settings


def partner_fee(tool, days_late):
    """What the owner of a machine asks, in cents. Our own tools cost nothing."""
    if days_late <= 0 or not tools.is_partner(tool):
        return 0
    return days_late * getattr(settings.partner, tool["owner"]).late_fee_cents_per_day


def concerns(member, tool):
    """The rule of the pause is for persons and for tools that are ours."""
    return member["kind"] != "group" and not tools.is_partner(tool)


def beyond_grace(days_late):
    return days_late > settings.late.grace_days


def pause(member, tool, days_late):
    """How many days the member cannot borrow. The days of grace count too, once they are over."""
    if not concerns(member, tool) or not beyond_grace(days_late):
        return 0
    return min(days_late, settings.late.pause_max_days)


def last_day(returned, days):
    """The last day of a pause; the day of the return is its first."""
    return dates.plus(returned, days - 1)


def grace_ends(due):
    """The last day on which a tool can come back without a consequence."""
    return dates.plus(due, settings.late.grace_days)
