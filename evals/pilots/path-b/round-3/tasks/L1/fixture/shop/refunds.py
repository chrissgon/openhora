"""Things that come back. The rules are in docs/product/refunds.md.

A refund is counted per line: the customer gets back what that line cost after the discount. Shipping is paid back only
when the whole order comes back within the 14 days the law gives.
"""
from shop import audit, catalog, checkout, clock, db, events, money, payments, staff
from shop.errors import refuse

WINDOW_DAYS = 30
SHIPPING_BACK_DAYS = 14


def already_back(conn, number, sku):
    return db.one(
        conn,
        "SELECT COALESCE(SUM(l.quantity), 0) FROM refund_lines l JOIN refunds r ON r.id = l.refund_id"
        " WHERE r.order_number = ? AND l.sku = ?",
        number, sku)[0]


def line_amount(line, before, quantity):
    """What `quantity` pieces of a line bring back when `before` pieces came back earlier.

    Counted from the running total, so that a line returned piece by piece brings back exactly what it cost.
    """
    whole = line["quantity"]
    return money.share(line["paid_cents"], before + quantity, whole) - money.share(line["paid_cents"], before, whole)


def refund(conn, number, items, by):
    """Take items back and pay for them. Returns the amounts."""
    staff.may(conn, by, "refund")
    order = checkout.get(conn, number)
    age = clock.days_since(order["placed_at"])
    ordered = {line["sku"]: line for line in checkout.lines(conn, number)}
    with db.transaction(conn):
        back = []
        for sku, quantity in items:
            if sku not in ordered:
                refuse("not_in_order", f"order {number} has no {sku}", sku=sku)
            line, before = ordered[sku], already_back(conn, number, sku)
            if quantity > line["quantity"] - before:
                refuse("more_than_ordered", f"{sku}: {line['quantity'] - before} can still come back", sku=sku)
            if line["kind"] == "ticket":
                if not events.can_come_back(conn, sku):
                    refuse("ticket_too_late", f"{sku} can no longer come back", sku=sku)
            elif age > WINDOW_DAYS:
                refuse("return_window_closed", f"order {number} is {age} days old", days=age)
            back.append((sku, quantity, line_amount(line, before, quantity), line["kind"]))
        shipping = order["shipping_cents"] if age <= SHIPPING_BACK_DAYS and _is_everything(conn, number, ordered, back) else 0
        amount = sum(cents for _, _, cents, _ in back) + shipping
        if amount == 0:
            refuse("nothing_to_refund", "these items cost nothing")
        refund_id = conn.execute(
            "INSERT INTO refunds (order_number, amount_cents, staff, created_at) VALUES (?, ?, ?, ?)",
            (number, amount, by, clock.stamp()),
        ).lastrowid
        for sku, quantity, cents, kind in back:
            conn.execute("INSERT INTO refund_lines VALUES (?, ?, ?, ?)", (refund_id, sku, quantity, cents))
            if kind != "ticket":
                catalog.put_back(conn, sku, quantity)
        payments.refund_card(conn, number, amount)
        audit.write(conn, by, "refund", f"order {number}", f"{amount} cents")
    return {"refund": refund_id, "order": number, "amount_cents": amount, "shipping_cents": shipping,
            "to_card_cents": amount}


def _is_everything(conn, number, ordered, back):
    """True when, with this refund, nothing of the order is left with the customer."""
    now = {sku: quantity for sku, quantity, _, _ in back}
    return all(line["quantity"] == already_back(conn, number, sku) + now.get(sku, 0) for sku, line in ordered.items())
