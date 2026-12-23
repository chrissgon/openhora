import csv
import io
import json
import unittest

from tests.helpers import OfficeTest


class ReportsTest(OfficeTest):
    def setUp(self):
        super().setUp()
        early, late, line = self.book(), self.book(children=1), self.book(sailing=self.ORRIN)
        self.run_json("2027-04-02T10:00", "cancel", "--booking", early)
        self.run_json("2027-04-14T07:00", "cancel", "--booking", late)
        self.run_json("2027-04-14T06:00", "stop-sailing", "--sailing", self.ORRIN, "--reason", "wind")
        self.line = line

    def test_the_month(self):
        self.assertEqual(self.run_json("2027-05-01T10:00", "report", "--month", "2027-04"), {
            "month": "2027-04", "bookings": 3, "sold_cents": 2960 + 3700 + 1920, "cancelled_free": 1, "cancelled_late": 1,
            "kept_cents": 920, "refunded_cents": 2960 + 2780 + 1920, "stopped_by_line": 1,
        })

    def test_the_cancellations(self):
        rows = list(csv.DictReader(io.StringIO(self.text("2027-05-01T10:00", "export-cancellations", "--month", "2027-04"))))
        self.assertEqual([r["late"] for r in rows], ["no", "yes", "no"])
        self.assertEqual([r["by"] for r in rows], ["passenger", "passenger", "line"])
        self.assertEqual((rows[1]["hours_before"], rows[1]["paid"], rows[1]["kept"], rows[1]["refunded"]), ("2", "37.00", "9.20", "27.80"))

    def test_what_was_late_by_the_old_rule_stays_late(self):
        """A cancellation 14 hours before, written down when we still kept half."""
        with open(self.path, encoding="utf-8") as f:
            data = json.load(f)
        old = data["bookings"]["TL00002"]["cancellation"]
        old.update(at="2027-04-13T19:00", kept_cents=1850, refund_cents=1850)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        found = self.run_json("2027-06-01T10:00", "report", "--month", "2027-04")
        self.assertEqual((found["cancelled_free"], found["cancelled_late"], found["kept_cents"]), (1, 1, 1850))
        self.assertIn(",yes,37.00,18.50,18.50", self.text("2027-06-01T10:00", "export-cancellations", "--month", "2027-04"))

    def test_no_name_in_an_export(self):
        for name in ("export-cancellations", "export-sales"):
            text = self.text("2027-05-01T10:00", name, "--month", "2027-04")
            self.assertNotIn("Lorrimer", text)
            self.assertNotIn("post.example", text)

    def test_another_month_is_empty(self):
        self.assertEqual(self.run_json("2027-05-01T10:00", "report", "--month", "2027-03")["bookings"], 0)


if __name__ == "__main__":
    unittest.main()
