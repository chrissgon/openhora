import unittest

from skepwise import checkup, feeding, hives, inspections, mites, queens, reminders, treatments, weights
from tests.helper import BookTest


class Reminders(BookTest):
    def on(self, day, kind, hive="H-001"):
        self.day(day)
        return [r for r in reminders.today(self.book) if r["kind"] == kind and r["hive"] == hive]

    def test_every_nine_days_until_july_then_every_three_weeks(self):
        inspections.add(self.book, self.red, "2026-06-12")
        self.assertEqual(self.on("2026-06-20", "inspection"), [])
        self.assertEqual(self.on("2026-06-21", "inspection"), [{"hive": "H-001", "kind": "inspection", "due": "2026-06-21", "last": "2026-06-12"}])
        self.day("2026-08-10")
        inspections.add(self.book, self.red)
        self.assertEqual([bool(self.on(d, "inspection")) for d in ("2026-08-30", "2026-08-31")], [False, True])

    def test_a_hive_that_nobody_has_opened_yet(self):
        self.assertEqual(self.on("2025-04-09", "inspection"), [])
        self.assertEqual(self.on("2025-04-10", "inspection")[0]["last"], None)

    def test_plates_have_to_come_out(self):
        treatments.add(self.book, self.red, "thymella", "2026-07-28", "2026-08-25")
        self.assertEqual([len(self.on(f"2026-08-{d}", "take_out")) for d in (24, 25, 26)], [0, 1, 0])
        self.day("2026-10-20")
        treatments.add(self.book, self.blue, "acivap", "2026-08-25")
        self.assertEqual(self.on("2026-08-25", "take_out", "H-002"), [])

    def test_honey_again_once(self):
        treatments.add(self.book, self.red, "acivap", "2026-07-20")
        found = [d for d in range(20, 32) if self.on(f"2026-07-{d}", "honey_again")]
        self.assertEqual(len(found), 1)

    def test_count_again_after_a_week(self):
        mites.add_board(self.book, self.red, 66, "2026-07-10", "2026-07-20")
        self.assertEqual([len(self.on(f"2026-07-{d}", "count_again")) for d in (26, 27, 28)], [0, 1, 1])
        self.day("2026-10-20")
        mites.add_board(self.book, self.red, 1, "2026-07-27", "2026-07-29")
        self.assertEqual(self.on("2026-08-06", "count_again"), [])

    def test_r202_honey_again_on_the_first_day(self):
        treatments.add(self.book, self.red, "acivap", "2026-07-20")
        self.assertEqual([len(self.on(f"2026-07-{d}", "honey_again")) for d in (27, 28, 29)], [0, 1, 0])

    def test_r207_no_inspection_in_winter(self):
        """Meant to be like that: decision 0010."""
        self.assertEqual([len(self.on(d, "inspection")) for d in ("2025-10-31", "2025-11-01", "2025-12-15", "2026-02-28", "2026-03-01")], [1, 0, 0, 0, 1])

    def test_r216_a_paper_found_later_does_not_count(self):
        for day in ("2026-06-12", "2026-05-20"):
            inspections.add(self.book, self.red, day)
        self.assertEqual(self.on("2026-06-14", "inspection"), [])

    def test_a_closed_hive_is_quiet(self):
        hives.close(self.book, self.red, "dead", "2026-04-20")
        self.assertEqual(self.on("2026-06-01", "inspection"), [])


class Checkup(BookTest):
    def kinds(self, day):
        self.day(day)
        return [(r["hive"], r["kind"]) for r in checkup.look(self.book)]

    def test_a_jump_on_the_scale(self):
        weights.add(self.book, self.red, 31.4, "2026-06-12")
        weights.add(self.book, self.red, 47.0, "2026-06-13")
        self.assertEqual(checkup.jumps(self.book, hives.get(self.book, self.red)), [{"hive": "H-001", "kind": "jump", "day": "2026-06-13", "kg": 15.6}])
        feeding.add(self.book, self.red, "fondant", 15, "2026-06-13")
        self.assertEqual(self.kinds("2026-07-01"), [])

    def test_an_old_queen(self):
        queens.add(self.book, self.red, 2022)
        queens.add(self.book, self.blue, 2023)
        self.assertEqual(self.kinds("2026-07-01"), [("H-001", "old_queen")])

    def test_light_in_autumn(self):
        inspections.add(self.book, self.red, "2026-09-20", food_kg=11.5)
        inspections.add(self.book, self.blue, "2026-09-20", food_kg=12)
        self.assertEqual(self.kinds("2026-10-20"), [("H-001", "light"), ("H-003", "not_seen_since_summer")])
        self.assertEqual(self.kinds("2026-09-30"), [])


if __name__ == "__main__":
    unittest.main()
