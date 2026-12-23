"""Texts for people: receipts, messages, signs. The words are in templates/, the numbers come from the settings.

A template starts with a line "Subject: ..." when it is a message. A $name that nobody fills in is a mistake and stops the
program: rather no receipt than a wrong one.
"""
from pathlib import Path
from string import Template

from toollib import dates, late, tools
from toollib.settings import settings

FOLDER = Path(__file__).parent.parent / "templates"


def euros(cents):
    """1250 -> '12.50 euros', 1000 -> '10 euros', 100 -> '1 euro', 50 -> '50 cents'."""
    if cents == 100:
        return "1 euro"
    if 0 < cents < 100:
        return f"{cents} cents"
    return f"{cents // 100} euros" if cents % 100 == 0 else f"{cents // 100}.{cents % 100:02d} euros"


def common():
    """The names every template may use."""
    return {
        "library": settings.library.name,
        "site": settings.library.site,
        "email": settings.library.email,
        "loan_days": settings.loans.days,
        "renewal_days": settings.loans.renewal_days,
        "grace_days": settings.late.grace_days,
        "pause_from": settings.late.grace_days + 1,
        "pause_max": settings.late.pause_max_days,
        "cleaning": euros(settings.charges.cleaning_cents),
        "bench_hour": euros(settings.bench.cents_per_hour),
        "bench_extra": euros(settings.bench.overstay_cents),
        "bench_minutes": settings.bench.overstay_per_minutes,
    }


def fill(template, **values):
    text = (FOLDER / f"{template}.txt").read_text(encoding="utf-8")
    subject = None
    if text.startswith("Subject: "):
        first, _, text = text.partition("\n")
        subject = Template(first[len("Subject: "):]).substitute(common(), **values)
    return {"template": template, "subject": subject, "body": Template(text.strip() + "\n").substitute(common(), **values)}


def days_text(days):
    return "1 day" if days == 1 else f"{days} days"


def version(name, store, number):
    """The template for a loan: a machine of a partner and a group have their own text where the rule is another one."""
    loan = store.loans[number]
    if tools.is_partner(tools.get(store, loan["tool"])):
        special = f"{name}_partner"
    elif store.members[loan["member"]]["kind"] == "group":
        special = f"{name}_group"
    else:
        return name
    return special if (FOLDER / f"{special}.txt").exists() else name


def loan_values(store, number):
    loan = store.loans[number]
    tool = tools.get(store, loan["tool"])
    member = store.members[loan["member"]]
    due = dates.parse(loan["due"])
    values = {
        "name": member["name"], "tool": tool["name"], "tool_id": loan["tool"], "loan": number,
        "borrowed": dates.show(dates.parse(loan["borrowed"])), "due": dates.show(due), "value": euros(tool["value_cents"]),
    }
    days = loan["days_late"] if loan["returned"] else dates.late(due)
    values["days_late"] = days_text(days)
    values["grace_until"] = dates.show(dates.plus(due, settings.late.grace_days))
    if loan["returned"]:
        values["returned"] = dates.show(dates.parse(loan["returned"]))
        if loan.get("paused_until"):
            values["pause_days"] = days_text(loan["pause_days"])
            values["borrow_again"] = dates.show(dates.plus(dates.parse(loan["paused_until"]), 1))
    else:
        pause = late.pause_days(tool, member, days)
        if pause:
            values["pause_days"] = days_text(pause)
            values["borrow_again"] = dates.show(dates.plus(late.last_day(dates.today(), pause), 1))
    if tools.is_partner(tool):
        values["fee_so_far"] = euros(late.partner_fee(tool, days))
        partner = getattr(settings.partner, tool["owner"])
        values["partner"] = partner.name
        values["partner_fee"] = euros(partner.late_fee_cents_per_day)
    return values


def loan_receipt(store, number):
    """The paper that goes with the tool."""
    return fill(version("receipt_loan", store, number), **loan_values(store, number))


def return_receipt(store, number):
    from toollib import charges
    lines = [f"  {c['kind']}: {euros(c['cents'])}" for c in charges.of_loan(store, number)]
    name = "receipt_return_pause" if store.loans[number].get("paused_until") else "receipt_return"
    return fill(name, lines="\n".join(lines) or "  nothing to pay", **loan_values(store, number))


def sign(which):
    """A sign for the wall: 'desk' or 'workshop'."""
    return fill(f"sign_{which}")
