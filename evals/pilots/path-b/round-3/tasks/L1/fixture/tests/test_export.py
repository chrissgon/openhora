import tempfile
import unittest
from pathlib import Path

from shop import clock, export, refunds, reports
from tests.helper import ShopTest


class Exports(ShopTest):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "out.csv"

    def lines(self):
        return self.path.read_text(encoding="utf-8").splitlines()

    def test_sales(self):
        self.buy("TD-G1", "EV-HEX", ship="home")
        refunds.refund(self.conn, 1, [("TD-G1", 1)], "sofie")
        answer = export.sales(self.conn, "2026-11-10", "2026-11-10", self.path)
        self.assertEqual(self.lines(), [
            "date;document;customer;item;quantity;amount;account",
            "2026-11-10;S1;C0001;TD-G1;1;40,00;8010",
            "2026-11-10;S1;C0001;EV-HEX;1;15,00;2300",
            "2026-11-10;S1;C0001;shipping;1;4,95;8090",
            "2026-11-10;R1;C0001;TD-G1;-1;-40,00;8010",
            "TOTAL;;;;;19,95;",
        ])
        self.assertEqual((answer["rows"], answer["total_cents"]), (4, 1995))

    def test_both_days_count(self):
        for day in ("2026-11-09", "2026-11-10", "2026-11-11", "2026-11-12"):
            clock.fix(day)
            self.buy("TD-G2")
        self.assertEqual(export.payments(self.conn, "2026-11-10", "2026-11-11", self.path)["total_cents"], 2000)
        self.assertEqual([line.split(";")[0] for line in self.lines()], ["date", "2026-11-10", "2026-11-11", "TOTAL"])

    def test_an_empty_period_still_has_a_total(self):
        export.sales(self.conn, "2025-01-01", "2025-01-31", self.path)
        self.assertEqual(self.lines()[-1], "TOTAL;;;;;0,00;")
        self.refused("bad_date", export.sales, self.conn, "2025-02-01", "2025-01-31", self.path)

    def test_nobody_is_named(self):
        self.buy("TD-G1")
        export.sales(self.conn, "2026-11-10", "2026-11-10", self.path)
        text = self.path.read_text(encoding="utf-8")
        self.assertNotIn("Drosthof", text)
        self.assertNotIn("post.example", text)


class DayReport(ShopTest):
    def test_a_day_adds_up(self):
        self.buy("TD-G1", "EV-HEX")
        self.buy("TD-G2", customer="C0002")
        refunds.refund(self.conn, 2, [("TD-G2", 1)], "sofie")
        report = reports.day(self.conn, "2026-11-10")
        self.assertEqual((report["orders"], report["sold_cents"], report["refunded_cents"]), (2, 6500, 1000))
        self.assertEqual((report["card_cents"], report["difference_cents"]), (5500, 0))
        self.assertEqual(report["owed_to_clubs"], {"Ropewalk Strategy Club": 1500})

    def test_best_sellers_leave_tickets_out(self):
        self.buy("TD-A1:3", "EV-HEX:5", "TD-G1")
        rows = reports.best_sellers(self.conn, "2026-11-01", "2026-11-30")
        self.assertEqual([(r["sku"], r["pieces"]) for r in rows], [("TD-A1", 3), ("TD-G1", 1)])


if __name__ == "__main__":
    unittest.main()
