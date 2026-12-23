"""What follows when a tool comes back late (docs/policy/late-returns.md).

Our own tools: nothing for the days of grace, then a pause in borrowing as long as the tool was late, up to a maximum.
A group has no pause (docs/policy/group-members.md).
Tools of a partner: the fee of the contract, without a maximum; we only collect it (docs/policy/partner-tools.md). No pause.
"""
from toollib import dates, tools
from toollib.settings import settings


def partner_fee(tool, days_late):
    """The fee in cents that the owner of the tool asks; 0 for our own."""
    if days_late <= 0 or not tools.is_partner(tool):
        return 0
    return days_late * getattr(settings.partner, tool["owner"]).late_fee_cents_per_day


def counts(tool, member, days_late):
    """Is this member too late with this tool, so that borrowing has to wait?"""
    return days_late > settings.late.grace_days and not tools.is_partner(tool) and member["kind"] != "group"


def pause_days(tool, member, days_late):
    """How many days the member cannot borrow when the tool comes back so late."""
    return min(days_late, settings.late.pause_max_days) if counts(tool, member, days_late) else 0


def last_day(back, days):
    """The last day of a pause. The day of the return is its first."""
    return dates.plus(back, days - 1)
