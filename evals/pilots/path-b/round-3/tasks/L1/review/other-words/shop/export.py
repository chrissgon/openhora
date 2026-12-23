"""Files for the bookkeeping program. The form of every export is in docs/operations/bookkeeping.md.

Short version: UTF-8, semicolons, a header, a decimal comma, both dates included, and a last line TOTAL. Customers appear
by number only (decision 0006).
"""
import csv

from shop import clock, db, money
from shop.errors import refuse

SALES_ACCOUNT = {"game": "8010", "accessory": "8020", "puzzle": "8010", "ticket": "2300"}
SHIPPING_ACCOUNT = "8090"


def period(date_from, date_to):
    first, last = clock.day(date_from), clock.day(date_to)
    if first > last:
        refuse("bad_date", "the first day comes before the last")
    return first.isoformat(), last.isoformat()


def write(path, header, rows, amount_at):
    """Write the file and return the total of the amount column. A row holds its amount in cents."""
    total = 0
    with open(path, "w", encoding="utf-8", newline="") as f:
        out = csv.writer(f, delimiter=";", lineterminator="\n")
        out.writerow(header)
        for row in rows:
            total += row[amount_at]
            out.writerow([money.for_books(v) if i == amount_at else v for i, v in enumerate(row)])
        last = [""] * len(header)
        last[0], last[amount_at] = "TOTAL", money.for_books(total)
        out.writerow(last)
    return total


def sales(conn, date_from, date_to, path):
    """One line per order line, one for shipping, and the same with a minus for what came back."""
    first, last = period(date_from, date_to)
    rows = []
    for o in db.many(conn, "SELECT * FROM orders WHERE SUBSTR(placed_at, 1, 10) BETWEEN ? AND ? ORDER BY number", first, last):
        for l in db.many(conn, "SELECT * FROM order_lines WHERE order_number = ? ORDER BY rowid", o["number"]):
            rows.append([o["placed_at"][:10], f"S{o['number']}", o["customer"], l["sku"], l["quantity"],
                         l["paid_cents"], SALES_ACCOUNT[l["kind"]]])
        if o["shipping_cents"]:
            rows.append([o["placed_at"][:10], f"S{o['number']}", o["customer"], "shipping", 1, o["shipping_cents"],
                         SHIPPING_ACCOUNT])
    for r in db.many(conn, "SELECT r.*, o.customer FROM refunds r JOIN orders o ON o.number = r.order_number"
                           " WHERE SUBSTR(r.created_at, 1, 10) BETWEEN ? AND ? ORDER BY r.id", first, last):
        lines = db.many(conn, "SELECT l.*, o.kind FROM refund_lines l JOIN order_lines o ON o.sku = l.sku"
                              " AND o.order_number = ? WHERE l.refund_id = ? ORDER BY l.rowid", r["order_number"], r["id"])
        for l in lines:
            rows.append([r["created_at"][:10], f"R{r['id']}", r["customer"], l["sku"], -l["quantity"],
                         -l["amount_cents"], SALES_ACCOUNT[l["kind"]]])
        shipping = r["amount_cents"] - sum(l["amount_cents"] for l in lines)
        if shipping:
            rows.append([r["created_at"][:10], f"R{r['id']}", r["customer"], "shipping", -1, -shipping, SHIPPING_ACCOUNT])
    total = write(path, ["date", "document", "customer", "item", "quantity", "amount", "account"], rows, 5)
    return {"file": str(path), "rows": len(rows), "total_cents": total}


def payments(conn, date_from, date_to, path):
    """One line per movement on a card. Store credit does not go through the payment company and is not in this file."""
    first, last = period(date_from, date_to)
    rows = [[r["created_at"][:10], f"P{r['id']}", r["order_number"], r["method"], r["amount_cents"], r["reference"]]
            for r in db.many(conn, "SELECT * FROM payments WHERE SUBSTR(created_at, 1, 10) BETWEEN ? AND ? ORDER BY id",
                             first, last)]
    total = write(path, ["date", "document", "order", "method", "amount", "reference"], rows, 4)
    return {"file": str(path), "rows": len(rows), "total_cents": total}


CREDIT_ACCOUNT = {"trade-in": "3400", "goodwill": "6640", "refund": "1460", "spent": "1460", "expired": "8730"}


def credit(conn, date_from, date_to, path):
    """What the shop owes in store credit, movement by movement; an order that used several lots is one line."""
    first, last = period(date_from, date_to)
    found = db.many(
        conn,
        "SELECT MIN(id) AS id, SUBSTR(created_at, 1, 10) AS day, customer, kind, SUM(amount_cents) AS cents, staff,"
        " order_number, refund_id FROM credit_moves WHERE SUBSTR(created_at, 1, 10) BETWEEN ? AND ?"
        " GROUP BY CASE kind WHEN 'spent' THEN 'S' || order_number ELSE id END ORDER BY MIN(id)", first, last)
    rows = []
    for m in found:
        reference = {"spent": f"S{m['order_number']}", "refund": f"R{m['refund_id']}", "expired": ""}.get(m["kind"], m["staff"])
        rows.append([m["day"], f"K{m['id']}", m["customer"], m["kind"], m["cents"], CREDIT_ACCOUNT[m["kind"]], reference])
    total = write(path, ["date", "document", "customer", "kind", "amount", "account", "reference"], rows, 4)
    return {"file": str(path), "rows": len(rows), "total_cents": total}
