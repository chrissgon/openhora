"""Stock that changes without a sale: deliveries, damage, and the count twice a year (docs/product/stock.md).

An order and a refund change the number on the shelf through shop.catalog. Everything else goes through here and leaves a
line in stock_changes, so that a difference can be explained later.
"""
from shop import audit, catalog, clock, db, staff
from shop.errors import refuse

DIFFERENCE_TO_EXPLAIN = 5


def _change(conn, sku, quantity, reason, by, delivery_id=None):
    row = catalog.get(conn, sku)
    if row["stock"] + quantity < 0:
        refuse("not_enough_stock", f"{sku}: only {row['stock']} on the shelf", sku=sku, left=row["stock"])
    conn.execute("UPDATE products SET stock = stock + ? WHERE sku = ?", (quantity, sku))
    conn.execute(
        "INSERT INTO stock_changes (sku, quantity, reason, delivery_id, staff, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (sku, quantity, reason, delivery_id, by, clock.stamp()),
    )


def deliver(conn, supplier, note_number, items, by):
    """Book a delivery. The number of the supplier's note is used once: booking it twice is the usual mistake."""
    staff.may(conn, by, "refund")
    supplier, note_number = supplier.strip(), note_number.strip()
    if not supplier or not note_number:
        refuse("bad_delivery", "a delivery has a supplier and the number of its note")
    if db.one(conn, "SELECT 1 FROM deliveries WHERE supplier = ? AND note_number = ?", supplier, note_number):
        refuse("delivery_known", f"note {note_number} of {supplier} is booked already")
    with db.transaction(conn):
        delivery = conn.execute(
            "INSERT INTO deliveries (supplier, note_number, staff, created_at) VALUES (?, ?, ?, ?)",
            (supplier, note_number, by, clock.stamp()),
        ).lastrowid
        for sku, quantity in items:
            _change(conn, sku, quantity, "delivery", by, delivery)
    return {"delivery": delivery, "supplier": supplier, "items": len(items), "pieces": sum(q for _, q in items)}


def damaged(conn, sku, quantity, by):
    """Take copies off the shelf that cannot be sold as new."""
    staff.may(conn, by, "refund")
    if quantity < 1:
        refuse("bad_quantity", "at least one copy")
    with db.transaction(conn):
        _change(conn, sku, -quantity, "damaged", by)
        audit.write(conn, by, "damaged", sku, str(quantity))
    return {"sku": sku, "stock": catalog.get(conn, sku)["stock"]}


def count(conn, sku, found, by):
    """Set the stock to what was counted. A large difference needs a manager: usually somebody counted the wrong shelf."""
    if found < 0:
        refuse("bad_quantity", "a count is zero or more")
    difference = found - catalog.get(conn, sku)["stock"]
    staff.may(conn, by, "block" if abs(difference) > DIFFERENCE_TO_EXPLAIN else "refund")
    if difference:
        with db.transaction(conn):
            _change(conn, sku, difference, "count", by)
            audit.write(conn, by, "count", sku, f"{difference:+d}")
    return {"sku": sku, "stock": found, "difference": difference}


def history(conn, sku):
    """Why the number is what it is: every change that was not a sale or a refund, the newest first."""
    catalog.get(conn, sku)
    rows = db.many(
        conn,
        "SELECT c.*, d.supplier, d.note_number FROM stock_changes c LEFT JOIN deliveries d ON d.id = c.delivery_id"
        " WHERE c.sku = ? ORDER BY c.id DESC",
        sku,
    )
    return [{"at": r["created_at"], "quantity": r["quantity"], "reason": r["reason"], "staff": r["staff"],
             "note": f"{r['supplier']} {r['note_number']}" if r["supplier"] else None} for r in rows]
