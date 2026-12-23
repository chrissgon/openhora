import unittest

from skepwise import feeding, harvests, hives, reports, units, weights
from tests.helper import BookTest


class Harvests(BookTest):
    def test_a_harvest(self):
        self.assertEqual(harvests.add(self.book, self.red, 21.5, "2026-07-24", 17.2), {
            "harvest": "V-001", "hive": "H-001", "day": "2026-07-24", "kg": 21.5, "water_percent": 17.2, "ripe": True,
            "batch": "2026-205-a"})
        self.assertFalse(harvests.add(self.book, self.blue, 5, "2026-07-25", 18.1)["ripe"])
        self.assertIsNone(harvests.add(self.book, self.green, 5, "2026-07-26")["ripe"])

    def test_the_same_hive_twice_on_a_day(self):
        self.assertEqual([harvests.add(self.book, self.red, 5, "2026-01-03")["batch"] for _ in range(3)],
                         ["2026-003-a", "2026-003-b", "2026-003-c"])

    def test_r211_two_hives_on_one_day_get_two_letters(self):
        found = [harvests.add(self.book, h, 5, "2026-07-24")["batch"] for h in (self.red, self.blue, self.red)]
        self.assertEqual(found, ["2026-205-a", "2026-205-b", "2026-205-c"])

    def test_r211_a_number_that_was_given_stays(self):
        for hive in (self.red, self.blue):
            self.book.add("harvests", hive=hive, day="2026-07-24", kg=5, batch="2026-205-a")
        self.assertEqual(harvests.add(self.book, self.green, 5, "2026-07-24")["batch"], "2026-205-b")
        self.assertEqual([r["batch"] for r in self.book.harvests], ["2026-205-a", "2026-205-a", "2026-205-b"])

    def test_after_z_it_is_enough(self):
        for _ in range(26):
            harvests.add(self.book, self.red, 1, "2026-07-24")
        self.refused("too_many_batches", harvests.add, self.book, self.blue, 1, "2026-07-24")

    def test_what_cannot_be(self):
        self.refused("bad_weight", harvests.add, self.book, self.red, 201)
        self.refused("bad_weight", harvests.add, self.book, self.red, 0)
        self.refused("bad_water", harvests.add, self.book, self.red, 10, water=31)
        self.refused("no_such_harvest", harvests.label, self.book, "V-009")

    def test_a_label(self):
        number = harvests.add(self.book, self.red, 21.5, "2026-05-30")["harvest"]
        self.day("2026-07-01")
        label = harvests.label(self.book, number, 250)
        self.assertEqual(label["batch"], "2026-150-a")
        for line in ("Oda Lund", "Dunmarrow", "250 g", "Batch 2026-150-a", "Best before end of 05/2028", "Not for children under twelve months."):
            self.assertIn(line, label["text"].splitlines())
        self.refused("bad_jar", harvests.label, self.book, number, 750)

    def test_r187_best_before_counts_from_the_harvest(self):
        number = harvests.add(self.book, self.red, 21.5, "2026-05-28")["harvest"]
        self.day("2026-06-20")
        self.assertIn("05/2028", harvests.label(self.book, number)["text"])


    def test_r205_the_place_on_the_label_is_where_the_flowers_were(self):
        number = harvests.add(self.book, self.red, 14, "2026-05-30")["harvest"]
        hives.move(self.book, self.red, self.heath, "2026-07-02")
        self.assertIn("Dunmarrow", harvests.label(self.book, number)["text"])


class Report(BookTest):
    def test_r205_honey_counts_where_the_hive_stood(self):
        harvests.add(self.book, self.red, 18.5, "2026-05-30")
        harvests.add(self.book, self.blue, 14, "2026-05-30")
        for hive in (self.red, self.blue):
            hives.move(self.book, hive, self.heath, "2026-07-02")
        harvests.add(self.book, self.red, 9.5, "2026-08-25")
        for back in (False, True):
            if back:
                hives.move(self.book, self.red, self.orchard, "2026-10-12")
            self.assertEqual([(a["name"], a["honey"]) for a in reports.year(self.book, 2026)["apiaries"]], [("Orchard", 32.5), ("Heath", 9.5)])

    def test_r206_round_once_at_the_end(self):
        for day, kg in enumerate((23.4, 18.7, 31.2, 26.9), start=1):
            harvests.add(self.book, self.red, kg, f"2026-07-0{day}")
        self.assertEqual(reports.year(self.book, 2026, "lb")["honey"], 220.9)
        self.assertEqual(reports.year(self.book, 2026)["honey"], 100.2)

    def test_a_year(self):
        harvests.add(self.book, self.red, 18.5, "2026-05-30")
        harvests.add(self.book, self.blue, 14, "2026-05-31")
        harvests.add(self.book, self.red, 9, "2025-07-20")
        report = reports.year(self.book, 2026)
        self.assertEqual(report["apiaries"], [{"apiary": "A-001", "name": "Orchard", "harvests": 2, "honey": 32.5}])
        self.assertEqual((report["honey"], report["best_hive"], report["unit"]), (32.5, "H-001", "kg"))

    def test_pounds(self):
        harvests.add(self.book, self.red, 10, "2026-05-30")
        self.assertEqual(reports.year(self.book, 2026, "lb")["honey"], 22.0)
        self.refused("bad_unit", reports.year, self.book, 2026, "stone")

    def test_nothing_yet(self):
        self.assertEqual(reports.year(self.book, 2024)["honey"], 0)
        self.assertIsNone(reports.year(self.book, 2024)["best_hive"])
        self.assertEqual(units.total([]), 0)


class Feeding(BookTest):
    def test_syrup(self):
        self.assertEqual(feeding.syrup(3), {"ratio": "1:1", "water_litres": 3, "sugar_kg": 3.0, "syrup_litres": 4.9, "syrup_kg": 6.0})
        self.assertEqual(feeding.syrup(10, "3:2")["syrup_litres"], 19.3)
        self.refused("bad_ratio", feeding.syrup, 10, "2:1")

    def test_feed(self):
        self.assertEqual(feeding.add(self.book, self.red, "syrup", 6, "2026-09-05")["feed"], "F-001")
        self.refused("bad_kind", feeding.add, self.book, self.red, "cake", 6)
        self.refused("bad_weight", feeding.add, self.book, self.red, "syrup", 41)


class Scales(BookTest):
    def weigh(self, *readings):
        for day, kg in readings:
            weights.add(self.book, self.red, kg, day)

    def test_honey_that_was_taken_is_added(self):
        self.weigh(("2026-05-01", 38.2), ("2026-05-31", 31.0))
        harvests.add(self.book, self.red, 14, "2026-05-31")
        harvests.add(self.book, self.red, 3, "2026-05-01")
        found = weights.gain(self.book, self.red, "2026-05-01", "2026-05-31")
        self.assertEqual((found["difference_kg"], found["honey_kg"], found["feed_kg"], found["gain_kg"]), (-7.2, 14.0, 0, 6.8))

    def test_r214_feed_is_subtracted(self):
        self.weigh(("2026-09-01", 31.0), ("2026-09-30", 41.5))
        for day in ("2026-09-01", "2026-09-05", "2026-09-12"):
            feeding.add(self.book, self.red, "syrup", 6, day)
        found = weights.gain(self.book, self.red, "2026-09-01", "2026-09-30")
        self.assertEqual((found["difference_kg"], found["feed_kg"], found["gain_kg"]), (10.5, 12.0, -1.5))

    def test_readings(self):
        self.weigh(("2026-05-01", 38.2))
        self.refused("weighed_before", weights.add, self.book, self.red, 38.4, "2026-05-01")
        self.refused("bad_weight", weights.add, self.book, self.red, 251, "2026-05-02")
        self.refused("no_reading", weights.gain, self.book, self.red, "2026-05-01", "2026-05-02")
        self.refused("bad_days", weights.gain, self.book, self.red, "2026-05-01", "2026-05-01")


if __name__ == "__main__":
    unittest.main()
