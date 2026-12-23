"""Files for the bookkeeper. Commas, a point in amounts, no names (docs/operations/bookkeeping.md)."""

import csv
import io

from tarsk import bookings, clock, money, reports, timetable

CANCELLATIONS = ["reference", "kind", "cancelled_at", "departure", "hours_before", "by", "late", "paid", "kept", "refunded"]
SALES = ["reference", "kind", "booked_at", "sailing", "people", "total"]


def _csv(head, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(head)
    writer.writerows(rows)
    return out.getvalue()


def cancellations(store, month):
    rows = []
    for reference, b in sorted(store.bookings().items()):
        done = b["cancellation"]
        if not done or reports.month_of(done["at"]) != month:
            continue
        leaves = timetable.departure(b["sailing"])
        before = int((leaves - clock.parse(done["at"])).total_seconds() // 3600)
        rows.append([
            reference, bookings.kind_of(b), done["at"], clock.stamp(leaves), before, done["by"],
            "yes" if reports.is_late(b) else "no", money.plain(b["total_cents"]), money.plain(done["kept_cents"]), money.plain(done["refund_cents"]),
        ])
    return _csv(CANCELLATIONS, rows)


def sales(store, month):
    rows = [
        [r, bookings.kind_of(b), b["booked_at"], b["sailing"], bookings.people(b), money.plain(b["total_cents"])]
        for r, b in sorted(store.bookings().items()) if reports.month_of(b["booked_at"]) == month
    ]
    return _csv(SALES, rows)
