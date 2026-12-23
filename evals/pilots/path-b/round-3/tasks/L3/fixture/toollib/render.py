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
        "fee_per_day": euros(settings.late.fee_cents_per_day),
        "fee_max": euros(settings.late.fee_max_cents),
        "fee_max_days": late.days_until_maximum(),
        "fee_block": euros(settings.late.no_borrowing_over_cents),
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
    values["days_late"] = f"{days} day" if days == 1 else f"{days} days"
    values["fee_so_far"] = euros(late.fee(tool, days))
    if tools.is_partner(tool):
        partner = getattr(settings.partner, tool["owner"])
        values["partner"] = partner.name
        values["partner_fee"] = euros(partner.late_fee_cents_per_day)
    return values


def loan_receipt(store, number):
    """The paper that goes with the tool."""
    tool = tools.get(store, store.loans[number]["tool"])
    return fill("receipt_loan_partner" if tools.is_partner(tool) else "receipt_loan", **loan_values(store, number))


def return_receipt(store, number):
    from toollib import charges
    lines = [f"  {c['kind']}: {euros(c['cents'])}" for c in charges.of_loan(store, number)]
    return fill("receipt_return", lines="\n".join(lines) or "  nothing to pay",
                returned=dates.show(dates.parse(store.loans[number]["returned"])), **loan_values(store, number))


def sign(which):
    """A sign for the wall: 'desk' or 'workshop'."""
    return fill(f"sign_{which}")
