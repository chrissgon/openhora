"""Placing an order: price it, take the stock, take the money, or do none of it."""
from shop import catalog, clock, customers, db, events, payments, pricing
from shop.errors import refuse


def place(conn, customer, items, ship="pickup", promo=None, card=None):
    """Place and pay an order. Returns what the till screen and the web shop show."""
    customers.must_be_active(conn, customer)
    if ship not in ("home", "pickup"):
        refuse("bad_ship", "an order is sent home or picked up")
    with db.transaction(conn):
        price = pricing.quote(conn, items, ship, promo)
        for line in price["lines"]:
            if line["kind"] == "ticket":
                events.take(conn, line["sku"], line["quantity"])
            else:
                catalog.take(conn, line["sku"], line["quantity"])
        number = conn.execute(
            "INSERT INTO orders (customer, placed_at, ship, goods_cents, discount_cents, shipping_cents, total_cents, promo)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (customer, clock.stamp(), ship, price["goods_cents"] + price["ticket_cents"], price["discount_cents"],
             price["shipping_cents"], price["total_cents"], price["promo"]),
        ).lastrowid
        conn.executemany(
            "INSERT INTO order_lines (order_number, sku, title, kind, quantity, list_cents, paid_cents)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(number, l["sku"], l["title"], l["kind"], l["quantity"], l["list_cents"], l["paid_cents"])
             for l in price["lines"]],
        )
        payments.charge_card(conn, number, price["total_cents"], card)
    return describe(conn, number)


def get(conn, number):
    row = db.one(conn, "SELECT * FROM orders WHERE number = ?", number)
    if row is None:
        refuse("no_such_order", f"no order {number}", order=number)
    return row


def lines(conn, number):
    return db.many(conn, "SELECT * FROM order_lines WHERE order_number = ? ORDER BY rowid", number)


def describe(conn, number):
    row = get(conn, number)
    return {
        "order": row["number"],
        "customer": row["customer"],
        "placed_at": row["placed_at"],
        "ship": row["ship"],
        "goods_cents": row["goods_cents"],
        "discount_cents": row["discount_cents"],
        "shipping_cents": row["shipping_cents"],
        "total_cents": row["total_cents"],
        "promo": row["promo"],
        "lines": [{"sku": l["sku"], "title": l["title"], "quantity": l["quantity"], "paid_cents": l["paid_cents"]}
                  for l in lines(conn, number)],
        "payments": payments.of_order(conn, number),
    }
