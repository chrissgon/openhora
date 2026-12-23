import unittest

from toollib import bench, charges, members, reports
from tests.helper import LibraryTest


class Paying(LibraryTest):
    def test_old_late_fees_are_paid_first(self):
        charges.add(self.store, "M-1", "late", 300)
        charges.add(self.store, "M-1", "cleaning", 500)
        self.assertEqual(charges.pay(self.store, "M-1", 400), 400)
        self.assertEqual((charges.due(self.store, "M-1", "late"), charges.due(self.store, "M-1", "damage")), (0, 400))

    def test_nobody_pays_too_much(self):
        charges.add(self.store, "M-1", "cleaning", 500)
        self.assertEqual(self.refused("more_than_owed", charges.pay, self.store, "M-1", 501), {"owed_cents": 500})
        self.refused("bad_amount", charges.pay, self.store, "M-1", 0)

    def test_much_open_damage_stops_borrowing(self):
        charges.add(self.store, "M-1", "lost", 2500)
        self.lend()
        charges.add(self.store, "M-1", "cleaning", 500)
        self.assertEqual(self.refused("damage_due", self.lend, "M-1", "T-2")["damage_due_cents"], 3000)
        charges.pay(self.store, "M-1", 500)
        self.lend("M-1", "T-2")

    def test_the_member_sees_both_purses(self):
        charges.add(self.store, "M-1", "partner", 600)
        charges.add(self.store, "M-1", "part", 1000)
        shown = members.describe(self.store, "M-1")
        self.assertEqual((shown["fees_due_cents"], shown["damage_due_cents"]), (600, 1000))


class Bench(LibraryTest):
    def test_by_the_hour(self):
        bench.start(self.store, "M-1", "2", "18:00", 2)
        self.refused("bench_taken", bench.start, self.store, "M-2", "2", "18:30", 1)
        self.assertEqual(bench.stop(self.store, "2", "19:55")["cents"], 600)

    def test_every_started_ten_minutes_over_time(self):
        self.assertEqual([bench.overstay(m) for m in (0, 1, 10, 11, 60)], [0, 50, 50, 100, 300])
        bench.start(self.store, "M-1", "1", "18:00", 1)
        self.assertEqual(bench.stop(self.store, "1", "19:21"), {"bench": "1", "member": "M-1", "cents": 450, "overstay_cents": 150})
        self.assertEqual(charges.due(self.store, "M-1", "damage"), 450)

    def test_what_cannot_be(self):
        self.refused("no_such_bench", bench.start, self.store, "M-1", "9", "18:00", 1)
        self.refused("bad_hours", bench.start, self.store, "M-1", "1", "18:00", 5)
        self.refused("bad_time", bench.start, self.store, "M-1", "1", "25:00", 1)
        self.refused("bench_is_free", bench.stop, self.store, "3", "19:00")


class Reports(LibraryTest):
    def test_the_year_of_late_tools(self):
        self.back(self.lend(), "2026-11-20")
        self.day("2026-11-21")
        charges.add(self.store, "M-2", "late", 150)
        self.back(self.lend("M-2", "T-8"), "2026-12-06")
        self.back(self.lend("M-2", "T-2"), "2026-12-10")
        report = reports.late_year(self.store, 2026)
        self.assertEqual((report["returned"], report["late"], report["days_late"]), (3, 2, 4))
        self.assertEqual((report["pauses"], report["pause_days"]), (1, 3))
        self.assertEqual((report["late_fees_cents"], report["partner_fees_cents"]), (150, 200))
        self.assertEqual(reports.late_year(self.store, 2025)["returned"], 0)

    def test_money_and_open_amounts(self):
        charges.add(self.store, "M-1", "cleaning", 500)
        charges.add(self.store, "M-2", "late", 700)
        charges.pay(self.store, "M-2", 100)
        self.assertEqual(reports.money_year(self.store, 2026),
                         {"year": 2026, "charged": {"cleaning": 500, "late": 700}, "paid_cents": 100})
        self.assertEqual([r["member"] for r in reports.open_amounts(self.store)], ["M-2", "M-1"])

    def test_popular_and_quiet(self):
        self.back(self.lend(), "2026-11-05")
        self.lend("M-2")
        self.assertEqual(reports.popular(self.store, 2026)[0], {"tool": "T-1", "name": "Cordless drill", "loans": 2})
        self.assertNotIn("T-1", reports.quiet(self.store))
        self.assertIn("T-4", reports.quiet(self.store))


if __name__ == "__main__":
    unittest.main()
