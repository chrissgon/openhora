"""Products: what we sell, what it costs, how many are on the shelf.

A product is never deleted: an old order still points at it. When we stop selling it, `on_sale` becomes 0 and it cannot
be ordered any more, but it can still come back as a refund.
"""
import csv

from shop import db, money
from shop.errors import refuse

KINDS = ("game", "accessory", "puzzle")


def load(conn, path):
    """Load data/products.csv; a sku that is already there stays as it is. Returns how many were new."""
    new = 0
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["kind"] not in KINDS:
                refuse("bad_product", f"{row['sku']}: unknown kind {row['kind']!r}")
            done = conn.execute(
                "INSERT OR IGNORE INTO products (sku, title, kind, price_cents, weight_g, stock) VALUES (?, ?, ?, ?, ?, ?)",
                (row["sku"], row["title"], row["kind"], money.parse(row["price"]), int(row["weight_g"]), int(row["stock"])),
            )
            new += done.rowcount
    return new


def get(conn, sku):
    row = db.one(conn, "SELECT * FROM products WHERE sku = ?", sku)
    if row is None:
        refuse("no_such_product", f"no product {sku}", sku=sku)
    return row


def describe(row):
    return {
        "sku": row["sku"],
        "title": row["title"],
        "kind": row["kind"],
        "price_cents": row["price_cents"],
        "stock": row["stock"],
        "on_sale": bool(row["on_sale"]),
    }


def search(conn, words, kind=None):
    """Products on sale whose title holds every word, cheapest first."""
    sql, values = "SELECT * FROM products WHERE on_sale = 1", []
    for word in words:
        sql += " AND title LIKE ?"
        values.append(f"%{word}%")
    if kind:
        sql += " AND kind = ?"
        values.append(kind)
    return conn.execute(sql + " ORDER BY price_cents, sku", values).fetchall()


def set_price(conn, sku, price_cents):
    """A new price counts from the next order. Orders keep the price they were placed at."""
    get(conn, sku)
    if price_cents <= 0:
        refuse("bad_amount", "a price is more than zero")
    conn.execute("UPDATE products SET price_cents = ? WHERE sku = ?", (price_cents, sku))


def retire(conn, sku):
    get(conn, sku)
    conn.execute("UPDATE products SET on_sale = 0 WHERE sku = ?", (sku,))


def take(conn, sku, quantity):
    """Take from the shelf; refuses when there are not enough. Runs inside the transaction of the order."""
    done = conn.execute(
        "UPDATE products SET stock = stock - ? WHERE sku = ? AND stock >= ? AND on_sale = 1", (quantity, sku, quantity)
    )
    if done.rowcount == 0:
        left = get(conn, sku)
        if not left["on_sale"]:
            refuse("not_on_sale", f"{sku} is no longer sold", sku=sku)
        refuse("not_enough_stock", f"{sku}: {quantity} asked, {left['stock']} left", sku=sku, left=left["stock"])


def put_back(conn, sku, quantity):
    """A copy that came back goes on the shelf again. Damaged copies are booked out by hand (docs/operations/stock.md)."""
    conn.execute("UPDATE products SET stock = stock + ? WHERE sku = ?", (quantity, sku))


def low_stock(conn, at_most=3):
    return db.many(conn, "SELECT * FROM products WHERE on_sale = 1 AND stock <= ? ORDER BY stock, sku", at_most)
