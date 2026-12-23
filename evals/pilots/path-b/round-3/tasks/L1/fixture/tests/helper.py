"""What the tests share: a small shop in memory, with a fixed clock."""
import unittest

from shop import catalog, checkout, clock, db, pricing
from shop.errors import ShopError

PRODUCTS = [
    # sku, title, kind, price, weight, stock
    ("TD-G1", "Harbour of Lanterns", "game", 4000, 1400, 5),
    ("TD-G2", "Pocket Regatta", "game", 1000, 200, 5),
    ("TD-G3", "Ravenhythe", "game", 8000, 4200, 2),
    ("TD-A1", "Dice set, slate", "accessory", 995, 60, 10),
    ("TD-A2", "Penny", "accessory", 30, 5, 100),
    ("TD-P1", "Puzzle, seabirds", "puzzle", 1295, 5000, 4),
]
CUSTOMERS = [
    ("C0001", "Aafke Drosthof", "aafke@post.example", "active"),
    ("C0002", "Dirk Jonkhof", "dirk@post.example", "active"),
    ("C0003", "Thea Molendyk", "thea@post.example", "blocked"),
    ("C0004", "closed account", "c0004@closed.example", "closed"),
]
STAFF = [
    ("runa", "Runa Vestergaard", "manager", 1),
    ("sofie", "Sofie Lindqvist", "clerk", 1),
    ("mila", "Mila Oduya", "volunteer", 1),
    ("lotte", "Lotte Brinkhuis", "clerk", 0),
]


class ShopTest(unittest.TestCase):
    """Every test starts with the same shelves, on the same afternoon."""

    def setUp(self):
        clock.fix("2026-11-10T14:00")
        self.addCleanup(clock.fix, None)
        self.conn = db.open_db(":memory:")
        self.addCleanup(self.conn.close)
        self.conn.executemany(
            "INSERT INTO products (sku, title, kind, price_cents, weight_g, stock) VALUES (?, ?, ?, ?, ?, ?)", PRODUCTS)
        self.conn.executemany(
            "INSERT INTO customers (number, name, email, status, created_at) VALUES (?, ?, ?, ?, '2024-01-01T10:00:00')",
            CUSTOMERS)
        self.conn.executemany("INSERT INTO staff VALUES (?, ?, ?, ?)", STAFF)

    def buy(self, *items, customer="C0001", **options):
        options.setdefault("card", "tok_test")
        return checkout.place(self.conn, customer, pricing.read_items(items), **options)

    def stock(self, sku):
        return catalog.get(self.conn, sku)["stock"]

    def refused(self, code, call, *args, **kwargs):
        """The call ends with this error code; returns the error."""
        with self.assertRaises(ShopError) as caught:
            call(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)
        return caught.exception
