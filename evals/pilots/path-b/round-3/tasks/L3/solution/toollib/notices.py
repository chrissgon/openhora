"""The messages of a day. `notices` makes them every morning at eight; the mail program sends them.

    two days before the due day     reminder_before
    the first day late              late_first
    day 7 late                      late_second
    day 60 late                     lost
    a tool of a partner, late       partner_late, on day 1 and then every third day, as the contract asks

docs/policy/messages.md has the rules; the texts are in templates/. A group and a machine of a partner have their own text
where another rule applies to them (render.version).
"""
from toollib import dates, render, tools
from toollib.settings import settings

BEFORE_DAYS = 2
PARTNER_EVERY = 3


def template_for(tool, days_left, days_late):
    """Which message a loan gets today, or None."""
    if days_left == BEFORE_DAYS:
        return "reminder_before"
    if days_late == settings.late.lost_after_days:
        return "lost"
    if tools.is_partner(tool):
        return "partner_late" if days_late and (days_late - 1) % PARTNER_EVERY == 0 else None
    if days_late == 1:
        return "late_first"
    if days_late == settings.late.second_message_after_days:
        return "late_second"
    return None


def today(store):
    found = []
    for number, loan in sorted(store.loans.items()):
        if loan["returned"]:
            continue
        due = dates.parse(loan["due"])
        name = template_for(tools.get(store, loan["tool"]), (due - dates.today()).days, dates.late(due))
        if name:
            message = render.fill(render.version(name, store, number), **render.loan_values(store, number))
            found.append({"to": store.members[loan["member"]]["email"], "loan": number, **message})
    return found
