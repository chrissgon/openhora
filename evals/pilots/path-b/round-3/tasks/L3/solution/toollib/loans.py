"""Borrowing, renewing, bringing back. Rules: docs/policy/borrowing.md."""
from toollib import charges, dates, late, members, reservations, tools
from toollib.errors import refuse
from toollib.settings import settings


def get(store, number):
    if number not in store.loans:
        refuse("no_such_loan", f"no loan {number}", loan=number)
    return store.loans[number]


def borrow(store, member, tool):
    reason = members.reason_not_to_lend(store, member)
    if reason:
        code, message, details = reason
        refuse(code, message, member=member, **details)
    if not tools.available(store, tool):
        refuse("tool_not_available", f"{tool} is not on the shelf", tool=tool)
    first = reservations.first(store, tool)
    if first and first != member:
        refuse("tool_is_reserved", f"{tool} is kept for another member", tool=tool)
    today = dates.today()
    number = store.next_loan()
    store.loans[number] = {
        "member": member, "tool": tool, "borrowed": today.isoformat(),
        "due": dates.plus(today, settings.loans.days).isoformat(), "renewed": 0, "returned": None, "days_late": 0,
    }
    reservations.done(store, member, tool)
    return describe(store, number)


def renew(store, number):
    """Once, for a week, counted from the due day; not when the tool is late or somebody waits for it."""
    loan = get(store, number)
    if loan["returned"]:
        refuse("loan_is_closed", f"{number} came back on {loan['returned']}", loan=number)
    if loan["renewed"] >= settings.loans.renewals:
        refuse("renewed_before", f"{number} was renewed already", loan=number)
    due = dates.parse(loan["due"])
    if dates.late(due):
        refuse("too_late_to_renew", f"{number} was due on {loan['due']}", loan=number)
    if reservations.first(store, loan["tool"]):
        refuse("tool_is_reserved", f"somebody waits for {loan['tool']}", tool=loan["tool"])
    loan["due"] = dates.plus(due, settings.loans.renewal_days).isoformat()
    loan["renewed"] += 1
    return describe(store, number)


def bring_back(store, number, dirty=False, missing_part=False):
    """Close a loan, charge what has to be charged, and begin a pause if the tool was too late."""
    loan = get(store, number)
    if loan["returned"]:
        refuse("loan_is_closed", f"{number} came back on {loan['returned']}", loan=number)
    tool = tools.get(store, loan["tool"])
    loan["returned"] = dates.today().isoformat()
    loan["days_late"] = dates.late(dates.parse(loan["due"]))
    charges.add(store, loan["member"], "partner", late.partner_fee(tool, loan["days_late"]), number)
    days = late.pause_days(tool, members.get(store, loan["member"]), loan["days_late"])
    if days:
        loan["pause_days"] = days
        loan["paused_until"] = late.last_day(dates.today(), days).isoformat()
    if dirty:
        charges.add(store, loan["member"], "cleaning", settings.charges.cleaning_cents, number)
    if missing_part:
        charges.add(store, loan["member"], "part", settings.charges.missing_part_cents, number)
        tool["state"] = "repair"
    return describe(store, number)


def lose(store, number, note=""):
    """The tool will not come back: the member pays its value (docs/policy/damage.md) and has no pause for it."""
    loan = get(store, number)
    if loan["returned"]:
        refuse("loan_is_closed", f"{number} came back on {loan['returned']}", loan=number)
    tool = tools.get(store, loan["tool"])
    loan["returned"] = dates.today().isoformat()
    loan["days_late"] = dates.late(dates.parse(loan["due"]))
    charges.add(store, loan["member"], "lost", tool["value_cents"], number, note)
    tool["state"] = "gone"
    return describe(store, number)


def describe(store, number):
    loan = get(store, number)
    found = charges.of_loan(store, number)
    days = loan["days_late"] if loan["returned"] else dates.late(dates.parse(loan["due"]))
    return {
        "loan": number,
        "member": loan["member"],
        "tool": loan["tool"],
        "borrowed_on": loan["borrowed"],
        "due_on": loan["due"],
        "renewed": bool(loan["renewed"]),
        "returned_on": loan["returned"],
        "days_late": days,
        "late_fee_cents": sum(c["cents"] for c in found if c["kind"] in ("late", "partner")),
        "pause_days": loan.get("pause_days", 0),
        "charges": found,
    }


def overdue(store):
    """Open loans that are late, the latest first."""
    rows = [(dates.late(dates.parse(l["due"])), n) for n, l in store.loans.items() if l["returned"] is None]
    return [{"loan": n, "member": store.loans[n]["member"], "tool": store.loans[n]["tool"], "days_late": d}
            for d, n in sorted(rows, key=lambda r: (-r[0], r[1])) if d]
