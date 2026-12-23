"""Tickets for tournaments and game evenings.

We sell them for the clubs. The money is theirs from the moment the customer pays, and we hand it over the next working
day: docs/product/events.md says what follows from that.
"""
from datetime import datetime, timedelta

from shop import clock, db
from shop.errors import refuse

PREFIX = "EV-"
BACK_UNTIL = timedelta(hours=48)


def is_ticket(sku):
    return sku.startswith(PREFIX)


def get(conn, code):
    row = db.one(conn, "SELECT * FROM events WHERE code = ?", code)
    if row is None:
        refuse("no_such_event", f"no event {code}", sku=code)
    return row


def seats_left(conn, code):
    sold = db.one(conn, "SELECT COALESCE(SUM(quantity), 0) FROM order_lines WHERE sku = ?", code)[0]
    back = db.one(conn, "SELECT COALESCE(SUM(quantity), 0) FROM refund_lines WHERE sku = ?", code)[0]
    return get(conn, code)["seats"] - sold + back


def take(conn, code, quantity):
    """Refuse a ticket for an event that has begun or is full. Seats are counted from the orders, never stored."""
    row = get(conn, code)
    if datetime.fromisoformat(row["starts_at"]) <= clock.now():
        refuse("event_has_begun", f"{code} has begun", sku=code)
    left = seats_left(conn, code)
    if quantity > left:
        refuse("not_enough_seats", f"{code}: {quantity} asked, {left} left", sku=code, left=left)


def can_come_back(conn, code):
    """A ticket can be returned until 48 hours before the event starts."""
    return clock.now() <= datetime.fromisoformat(get(conn, code)["starts_at"]) - BACK_UNTIL


def upcoming(conn):
    rows = db.many(conn, "SELECT * FROM events WHERE starts_at > ? ORDER BY starts_at", clock.stamp())
    return [
        {"code": r["code"], "title": r["title"], "club": r["club"], "starts_at": r["starts_at"],
         "price_cents": r["price_cents"], "seats_left": seats_left(conn, r["code"])}
        for r in rows
    ]


def owed_to_clubs(conn, day):
    """What we hand over for one day of sales: tickets sold minus tickets that came back, per club."""
    sold = db.many(
        conn,
        "SELECT e.club, SUM(l.paid_cents) AS cents FROM order_lines l JOIN orders o ON o.number = l.order_number"
        " JOIN events e ON e.code = l.sku WHERE SUBSTR(o.placed_at, 1, 10) = ? GROUP BY e.club",
        day,
    )
    back = db.many(
        conn,
        "SELECT e.club, SUM(l.amount_cents) AS cents FROM refund_lines l JOIN refunds r ON r.id = l.refund_id"
        " JOIN events e ON e.code = l.sku WHERE SUBSTR(r.created_at, 1, 10) = ? GROUP BY e.club",
        day,
    )
    owed = {r["club"]: r["cents"] for r in sold}
    for r in back:
        owed[r["club"]] = owed.get(r["club"], 0) - r["cents"]
    return dict(sorted(owed.items()))
