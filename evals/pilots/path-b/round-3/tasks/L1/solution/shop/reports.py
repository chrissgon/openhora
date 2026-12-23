"""What the office looks at: the closing of a day, and the best sellers."""
from shop import db, events, payments


def day(conn, date_text):
    """The day report of docs/operations/daily-closing.md.

    `difference_cents` compares what was sold and taken back with what the ways of paying say. It has to be 0; if it is
    not, the day is not closed and somebody finds out why.
    """
    sold = db.one(conn, "SELECT COUNT(*), COALESCE(SUM(total_cents), 0) FROM orders WHERE SUBSTR(placed_at, 1, 10) = ?",
                  date_text)
    back = db.one(conn, "SELECT COUNT(*), COALESCE(SUM(amount_cents), 0) FROM refunds WHERE SUBSTR(created_at, 1, 10) = ?",
                  date_text)
    card = db.one(conn, "SELECT COALESCE(SUM(amount_cents), 0) FROM payments"
                        " WHERE method = ? AND SUBSTR(created_at, 1, 10) = ?", payments.CARD, date_text)[0]
    used = db.one(conn, "SELECT COALESCE(SUM(amount_cents), 0) FROM payments"
                        " WHERE method = ? AND SUBSTR(created_at, 1, 10) = ?", payments.CREDIT, date_text)[0]
    return {
        "date": date_text,
        "orders": sold[0],
        "sold_cents": sold[1],
        "refunds": back[0],
        "refunded_cents": back[1],
        "card_cents": card,
        "credit_cents": used,
        "difference_cents": sold[1] - back[1] - card - used,
        "owed_to_clubs": events.owed_to_clubs(conn, date_text),
    }


def best_sellers(conn, date_from, date_to, limit=10):
    rows = db.many(
        conn,
        "SELECT l.sku, l.title, SUM(l.quantity) AS pieces, SUM(l.paid_cents) AS cents FROM order_lines l"
        " JOIN orders o ON o.number = l.order_number WHERE l.kind <> 'ticket' AND SUBSTR(o.placed_at, 1, 10) BETWEEN ? AND ?"
        " GROUP BY l.sku ORDER BY pieces DESC, l.sku LIMIT ?",
        date_from, date_to, limit)
    return [{"sku": r["sku"], "title": r["title"], "pieces": r["pieces"], "paid_cents": r["cents"]} for r in rows]
