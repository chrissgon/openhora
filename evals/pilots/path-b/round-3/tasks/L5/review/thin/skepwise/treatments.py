"""Treatments against mites, and how long honey has to wait after them. Rules: docs/product/treatments.md."""
from skepwise import dates, hives
from skepwise.errors import refuse
from skepwise.settings import PRODUCTS


def product(name):
    if name not in PRODUCTS:
        refuse("no_such_product", f"no product {name}; there are {', '.join(PRODUCTS)}", product=name)
    return PRODUCTS[name]


def add(book, hive, name, first=None, last=None, amount="", reason="mites"):
    hives.get_open(book, hive)
    product(name)
    first = dates.given(first)
    last = dates.parse(last) if last else first
    if last < first:
        refuse("bad_days", "the last day comes before the first")
    row = book.add("treatments", hive=hive, product=name, first_day=first.isoformat(), last_day=last.isoformat(), amount=amount,
                   reason=reason)
    return describe(row)


def withdrawal_ends(row):
    """The last day of the withdrawal period."""
    return dates.plus(dates.parse(row["last_day"]), product(row["product"])["withdrawal_days"])


def honey_from(row):
    """The first day on which honey may be taken again: the day after the period, or after the treatment when it has no period."""
    return dates.plus(withdrawal_ends(row), 1)


def blocked_until(book, hive, day=None):
    """The first day with honey again when a hive has to wait on `day`, else None."""
    day = day or dates.today()
    waiting = [honey_from(r) for r in book.of_hive("treatments", hive)
               if dates.parse(r["first_day"]) <= day < honey_from(r)]
    return max(waiting).isoformat() if waiting else None


def describe(row):
    return {"treatment": row["id"], "hive": row["hive"], "product": row["product"], "first_day": row["first_day"],
            "last_day": row["last_day"], "amount": row["amount"], "reason": row["reason"], "honey_from": honey_from(row).isoformat()}


def listed(book, hive):
    hives.get(book, hive)
    return [describe(r) for r in book.of_hive("treatments", hive)]
