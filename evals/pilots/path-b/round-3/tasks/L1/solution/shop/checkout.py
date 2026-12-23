"""Placing an order: price it, take the stock, take the money, or do none of it."""
from shop import catalog, clock, credit, customers, db, events, payments, pricing
from shop.errors import refuse


def place(conn, customer, items, ship="pickup", promo=None, card=None, use_credit=False):
    """Place and pay an order, with store credit first when the customer wants that. Returns what the till screen and the web shop show."""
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
        by_credit = 0
        if use_credit:
            by_credit = payments.credit_for(price["total_cents"], price["ticket_cents"], credit.balance(conn, customer))
        if by_credit:
            credit.spend(conn, customer, number, by_credit)
            payments.pay_with_credit(conn, number, by_credit)
        if price["total_cents"] > by_credit:
            payments.charge_card(conn, number, price["total_cents"] - by_credit, card)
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
    moved = payments.of_order(conn, number)
    paid = {way: sum(p["amount_cents"] for p in moved if p["method"] == way and p["amount_cents"] > 0)
            for way in (payments.CREDIT, payments.CARD)}
    return {
        "order": row["number"],
        "customer": row["customer"],
        "placed_at": row["placed_at"],
        "ship": row["ship"],
        "goods_cents": row["goods_cents"],
        "discount_cents": row["discount_cents"],
        "shipping_cents": row["shipping_cents"],
        "total_cents": row["total_cents"],
        "credit_cents": paid[payments.CREDIT],
        "card_cents": paid[payments.CARD],
        "promo": row["promo"],
        "lines": [{"sku": l["sku"], "title": l["title"], "quantity": l["quantity"], "paid_cents": l["paid_cents"]}
                  for l in lines(conn, number)],
        "payments": moved,
    }
