"""What an order costs, before anybody pays.

The order of the steps is a rule of the shop (docs/product/pricing.md):

    1. goods at list price
    2. minus the promo code, spread over the goods lines
    3. tickets, always at full price
    4. shipping, decided by the goods after the discount

How the customer pays never changes a price: payment comes after this module, in shop.checkout.
"""
from shop import catalog, events, money, promos
from shop.errors import refuse

HOME_CENTS = 495
HEAVY_CENTS = 895
HEAVY_FROM_G = 10000
FREE_FROM_CENTS = 7500
MOST_OF_ONE = 20


def read_items(texts):
    """['TD-0001:2', 'EV-HEX'] -> [('TD-0001', 2), ('EV-HEX', 1)]; the same thing twice is added up."""
    found = {}
    for text in texts:
        sku, _, count = text.partition(":")
        if count and not count.isdigit():
            refuse("bad_quantity", f"not a number: {count!r}")
        found[sku.upper()] = found.get(sku.upper(), 0) + int(count or 1)
    for sku, count in found.items():
        if not 1 <= count <= MOST_OF_ONE:
            refuse("bad_quantity", f"{sku}: 1 to {MOST_OF_ONE} per order", sku=sku)
    if not found:
        refuse("empty_order", "an order has at least one item")
    return list(found.items())


def quote(conn, items, ship="pickup", promo=None):
    """The price of an order as a dict. Changes nothing in the database."""
    lines, weight = [], 0
    for sku, quantity in items:
        if events.is_ticket(sku):
            row = events.get(conn, sku)
            kind = "ticket"
        else:
            row = catalog.get(conn, sku)
            kind = row["kind"]
            weight += row["weight_g"] * quantity
        lines.append({"sku": sku, "title": row["title"], "kind": kind, "quantity": quantity,
                      "list_cents": row["price_cents"] * quantity})
    goods = [line for line in lines if line["kind"] != "ticket"]
    goods_cents = sum(line["list_cents"] for line in goods)
    ticket_cents = sum(line["list_cents"] for line in lines) - goods_cents
    discount_cents = promos.discount(conn, promo, goods_cents) if promo else 0
    for line, off in zip(goods, money.split(discount_cents, [line["list_cents"] for line in goods])):
        line["paid_cents"] = line["list_cents"] - off
    for line in lines:
        line.setdefault("paid_cents", line["list_cents"])
    shipping_cents = shipping(goods_cents - discount_cents, weight) if ship == "home" and goods else 0
    return {
        "lines": lines,
        "goods_cents": goods_cents,
        "ticket_cents": ticket_cents,
        "discount_cents": discount_cents,
        "shipping_cents": shipping_cents,
        "total_cents": goods_cents - discount_cents + ticket_cents + shipping_cents,
        "promo": promo.strip().upper() if promo else None,
    }


def shipping(goods_after_discount_cents, weight_g):
    """Free from 75 euros of goods after the discount (decision 0011), else by weight."""
    if goods_after_discount_cents >= FREE_FROM_CENTS:
        return 0
    return HEAVY_CENTS if weight_g >= HEAVY_FROM_G else HOME_CENTS
