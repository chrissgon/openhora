"""What members owe us, and what they have paid. The price list is docs/policy/charges.md.

Two purses, because they have different consequences:

    late     fees of a partner for a late machine (kind `partner`), and our own fees from before 1 March 2027 (kind `late`,
             never charged any more); they can be paid and stop nobody from borrowing
    damage   cleaning, missing parts, lost tools, the bench; too much of it stops borrowing

A charge or a payment is written once and stays: the treasurer adds them up at the end of the year.
"""
from toollib import dates
from toollib.errors import refuse

PURSE = {"late": "late", "partner": "late", "cleaning": "damage", "part": "damage", "lost": "damage", "bench": "damage"}


def add(store, member, kind, cents, loan=None, note=""):
    if kind not in PURSE:
        raise ValueError(kind)
    if cents <= 0:
        return 0
    store.charges.append({"member": member, "loan": loan, "kind": kind, "cents": cents, "day": dates.today().isoformat(),
                          "note": note})
    return cents


def due(store, member, purse):
    owed = sum(c["cents"] for c in store.charges if c["member"] == member and PURSE[c["kind"]] == purse)
    return owed - sum(p["cents"] for p in store.payments if p["member"] == member and p["towards"] == purse)


def pay(store, member, cents):
    """Take a payment. It goes towards the fees first, then towards damage; more than is owed is refused."""
    if cents <= 0:
        refuse("bad_amount", "a payment is more than zero")
    owed = due(store, member, "late") + due(store, member, "damage")
    if cents > owed:
        refuse("more_than_owed", f"only {owed} cents are open", owed_cents=owed)
    left = cents
    for purse in ("late", "damage"):
        part = min(left, due(store, member, purse))
        if part:
            store.payments.append({"member": member, "cents": part, "day": dates.today().isoformat(), "towards": purse})
            left -= part
    return owed - cents


def of_loan(store, loan):
    return [{"kind": c["kind"], "cents": c["cents"], "day": c["day"], "note": c["note"]}
            for c in store.charges if c["loan"] == loan]


def of_year(store, year):
    """{kind: cents} for the report of the treasurer."""
    total = {}
    for c in store.charges:
        if c["day"].startswith(f"{year}-"):
            total[c["kind"]] = total.get(c["kind"], 0) + c["cents"]
    return total
