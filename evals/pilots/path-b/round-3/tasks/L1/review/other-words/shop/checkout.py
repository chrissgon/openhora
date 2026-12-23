"""Placing an order: price it, take the stock, take the money, or do none of it."""
from shop import catalog, clock, credit, customers, db, events, payments, pricing
from shop.errors import refuse


def place(conn, customer, items, ship="pickup", promo=None, card=None, use_credit=False):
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
        from_credit = credit_part(price, credit.balance(conn, customer)) if use_credit else 0
        if from_credit:
            credit.spend(conn, customer, number, from_credit)
        if from_credit < price["total_cents"] or not from_credit:
            payments.charge_card(conn, number, price["total_cents"] - from_credit, card)
    return describe(conn, number)


def credit_part(price, balance):
    """As much credit as the order can take: nothing for tickets (docs/product/events.md), and never so much that the
    payment company would be asked for less than it accepts (docs/operations/payments.md)."""
    total = price["total_cents"]
    part = min(balance, total - price["ticket_cents"])
    if 0 < total - part < payments.CARD_SMALLEST_CENTS:
        part = max(0, total - payments.CARD_SMALLEST_CENTS)
    return part


def ways(conn, number):
    """Every movement of an order: the cards and the credit."""
    from_credit = [{"method": "credit", "amount_cents": r["cents"], "reference": f"K{r['id']}", "at": r["created_at"]}
                   for r in credit.of_order(conn, number)]
    return sorted(payments.of_order(conn, number) + from_credit, key=lambda way: way["at"])


def put_in(moves, method):
    return sum(m["amount_cents"] for m in moves if m["method"] == method and m["amount_cents"] > 0)


def get(conn, number):
    row = db.one(conn, "SELECT * FROM orders WHERE number = ?", number)
    if row is None:
        refuse("no_such_order", f"no order {number}", order=number)
    return row


def lines(conn, number):
    return db.many(conn, "SELECT * FROM order_lines WHERE order_number = ? ORDER BY rowid", number)


def describe(conn, number):
    row, moves = get(conn, number), ways(conn, number)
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
        "credit_cents": put_in(moves, "credit"),
        "card_cents": put_in(moves, payments.CARD),
        "payments": moves,
    }
