"""Members: persons and groups. Rules: docs/policy/membership.md and docs/policy/group-members.md."""
import csv

from toollib import charges, dates, late
from toollib.errors import refuse
from toollib.settings import settings

KINDS = ("personal", "reduced", "group")


def load(store, path):
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            store.members.setdefault(row["id"], {
                "name": row["name"], "email": row["email"], "kind": row["kind"], "joined": row["joined"],
                "paid_until": row["paid_until"],
            })
    return len(store.members)


def get(store, member):
    if member not in store.members:
        refuse("no_such_member", f"no member {member}", member=member)
    return store.members[member]


def join(store, name, email, kind="personal"):
    if kind not in KINDS:
        refuse("bad_kind", f"a membership is {', '.join(KINDS)}")
    if not name.strip() or "@" not in email:
        refuse("bad_member", "a member has a name and an e-mail address")
    number = f"M-{max((int(m[2:]) for m in store.members), default=0) + 1:03d}"
    today = dates.today()
    store.members[number] = {
        "name": name.strip(), "email": email, "kind": kind, "joined": today.isoformat(),
        "paid_until": dates.months_later(today, settings.membership.months).isoformat(),
    }
    return number


def tools_allowed(member):
    return settings.loans.tools_per_group if member["kind"] == "group" else settings.loans.tools_per_member


def open_loans(store, number):
    return [n for n, loan in store.loans.items() if loan["member"] == number and loan["returned"] is None]


def paused_until(store, number):
    """The last day of the pause in which the member is today, or None. Of several pauses the one that ends last counts."""
    last = max((l["paused_until"] for l in store.loans.values() if l["member"] == number and l.get("paused_until")), default=None)
    return last if last and dates.today() <= dates.parse(last) else None


def late_tool(store, number):
    """The loan of a tool that is still out and later than the days of grace, or None."""
    for loan in open_loans(store, number):
        row = store.loans[loan]
        if late.counts(store.tools[row["tool"]], store.members[number], dates.late(dates.parse(row["due"]))):
            return loan
    return None


def reason_not_to_lend(store, number):
    """Why this member cannot borrow today: (code, message, details), or None."""
    member = get(store, number)
    if dates.today() > dates.parse(member["paid_until"]):
        return "membership_ended", f"paid until {member['paid_until']}", {"paid_until": member["paid_until"]}
    loan = late_tool(store, number)
    if loan:
        return "tool_late", f"{loan} has to come back first", {"loan": loan}
    paused = paused_until(store, number)
    if paused:
        return "paused", f"a pause until {paused}", {"paused_until": paused}
    damage = charges.due(store, number, "damage")
    if damage > settings.charges.no_borrowing_over_damage_cents:
        return "damage_due", f"damage of {damage} cents is open", {"damage_due_cents": damage}
    if len(open_loans(store, number)) >= tools_allowed(member):
        return "too_many_tools", f"{tools_allowed(member)} tools at a time", {"allowed": tools_allowed(member)}
    return None


def describe(store, number):
    member = get(store, number)
    reason = reason_not_to_lend(store, number)
    return {
        "member": number,
        "name": member["name"],
        "kind": member["kind"],
        "paid_until": member["paid_until"],
        "loans": open_loans(store, number),
        "fees_due_cents": charges.due(store, number, "late"),
        "damage_due_cents": charges.due(store, number, "damage"),
        "paused_until": paused_until(store, number),
        "can_borrow": reason is None,
        "reason": reason[0] if reason else None,
    }
