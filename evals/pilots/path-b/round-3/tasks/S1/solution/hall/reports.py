"""The numbers Runa looks at on the first of the month, and the count of the till in the evening.

The rules are in ``docs/product/reports.md``. A voucher is income on the day it is sold, so a fee that a voucher pays
is left out here; otherwise the same money would count twice. A deposit is not ours while we hold it, so only the part
that we keep is income, on the day we keep it.
"""

from collections import Counter

from hall import ledger
from hall.clock import day_of, parse_day


def month(store, text):
    """Income of a month, by kind of ledger line, and how busy the desk was."""
    lines = [line for line in ledger.lines(store, month=text)
             if line["method"] != "voucher" and line["kind"] not in ledger.NOT_OURS]
    by_kind = Counter()
    for line in lines:
        by_kind[line["kind"]] += line["amount_cents"]
    handed_over = [r for r in store["rentals"].values() if r.get("out_at", "").startswith(text)]
    items = Counter(code for rental in handed_over for code in rental["items"])
    return {
        "month": text,
        "revenue_cents": sum(by_kind.values()),
        "by_kind": dict(sorted(by_kind.items())),
        "rentals_out": len(handed_over),
        "items_out": dict(sorted(items.items())),
    }


def till(store, day_text):
    """What has to be in the till for one day: all cash that came in, minus all cash that went out."""
    day = parse_day(day_text)
    cash = [line for line in store["ledger"] if line["method"] == "cash" and day_of(line["at"]) == day]
    return {
        "day": day.isoformat(),
        "cash_in_cents": sum(line["amount_cents"] for line in cash if line["amount_cents"] > 0),
        "cash_out_cents": -sum(line["amount_cents"] for line in cash if line["amount_cents"] < 0),
        "till_cents": sum(line["amount_cents"] for line in cash),
        "lines": len(cash),
    }


def overdue(store, clock):
    """Rentals that are out after their last day, the oldest first."""
    from hall.rentals import late_days

    out = []
    for rental in store["rentals"].values():
        days = late_days(rental, clock.today) if rental["status"] == "out" else 0
        if days:
            out.append({"rental": rental["id"], "member": rental["member"], "late_days": days, "items": rental["items"]})
    return sorted(out, key=lambda entry: (-entry["late_days"], entry["rental"]))
