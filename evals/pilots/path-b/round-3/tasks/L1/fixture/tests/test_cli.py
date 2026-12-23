import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import shop
from shop import clock
from shop.cli import main


class Commands(unittest.TestCase):
    """The commands as the till screen calls them: a database file, one JSON object, an exit code."""

    def setUp(self):
        self.addCleanup(clock.fix, None)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.db = str(self.folder / "shop.db")
        self.call("init")

    def call(self, *words, now="2026-11-10T14:00", code=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["--db", self.db, "--now", now, *words]), code, out.getvalue())
        return json.loads(out.getvalue())

    def test_version(self):
        self.assertEqual(self.call("version"), {"version": shop.__version__})

    def test_init_twice_loads_once(self):
        self.assertEqual(self.call("init"), {"products": 0, "customers": 0, "staff": 0})

    def test_from_order_to_refund(self):
        order = self.call("checkout", "--customer", "C0001", "--item", "TD-0001:2", "--card", "tok_a")
        self.assertEqual(self.call("order", str(order["order"])), order)
        back = self.call("refund", "1", "--item", "TD-0001", "--by", "sofie")
        self.assertEqual(back["amount_cents"] * 2, order["total_cents"])
        self.assertIn("goes back to the card", self.call("mail", "refund", "1")["body"])
        self.assertEqual(self.call("report", "day", "--date", "2026-11-10")["difference_cents"], 0)

    def test_a_refusal_is_an_answer_too(self):
        answer = self.call("checkout", "--customer", "C0017", "--item", "TD-0001", "--card", "tok_a", code=2)
        self.assertEqual((answer["error"], answer["customer"]), ("customer_blocked", "C0017"))
        self.assertEqual(self.call("product", "show", "TD-9999", code=2)["error"], "no_such_product")

    def test_price_needs_the_right(self):
        self.assertEqual(self.call("product", "price", "TD-0001", "41.00", "--by", "mila", code=2)["error"], "not_allowed")
        self.assertEqual(self.call("product", "price", "TD-0001", "41,00", "--by", "sofie")["price_cents"], 4100)
        self.assertEqual(self.call("audit", "--subject", "TD-0001")["acts"][0]["staff"], "sofie")

    def test_customers(self):
        self.assertEqual(self.call("customer", "add", "Hanne Overwater", "hanne@home.example")["customer"], "C0151")
        self.assertEqual(self.call("customer", "block", "C0151", "--by", "sofie", code=2)["error"], "not_allowed")
        self.assertEqual(self.call("customer", "block", "C0151", "--by", "runa")["status"], "blocked")

    def test_export_writes_the_file(self):
        self.call("checkout", "--customer", "C0001", "--item", "TD-0002", "--card", "tok_a")
        path = self.folder / "sales.csv"
        answer = self.call("export", "sales", "--from", "2026-11-01", "--to", "2026-11-30", "--out", str(path))
        self.assertEqual(answer["rows"], 1)
        self.assertTrue(path.read_text(encoding="utf-8").startswith("date;document;customer"))

    def test_events_and_quote(self):
        self.assertEqual(self.call("events")["events"][0]["code"], "EV-DICE")
        self.assertEqual(self.call("quote", "--item", "EV-DICE:2")["total_cents"], 1600)


if __name__ == "__main__":
    unittest.main()
