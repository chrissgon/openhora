import unittest
from datetime import date

from toollib import openings
from tests.helper import LibraryTest


class Openings(LibraryTest):
    def test_three_days_a_week(self):
        week = [openings.hours(date(2026, 11, d)) for d in range(2, 9)]
        self.assertEqual([bool(h) for h in week], [False, True, False, True, False, True, False])
        self.assertEqual(week[5], ("10:00", "14:00"))

    def test_closed_at_the_turn_of_the_year(self):
        self.assertIsNone(openings.hours(date(2026, 12, 24)))
        self.assertEqual(openings.closed_because(date(2027, 1, 2)), "the turn of the year")
        self.assertEqual(openings.hours(date(2027, 1, 5)), ("17:00", "20:00"))

    def test_the_next_days(self):
        rows = openings.following(date(2026, 12, 22), 3)
        self.assertEqual([r["day"] for r in rows], ["2026-12-22", "2027-01-05", "2027-01-07"])
        self.assertEqual(rows[2]["workshop_to"], "22:00")
        self.refused("bad_count", openings.following, date(2026, 12, 22), 0)

    def test_the_last_chance_before_a_due_day(self):
        self.assertEqual(openings.last_chance(date(2026, 11, 17)), date(2026, 11, 17))
        self.assertEqual(openings.last_chance(date(2026, 11, 16)), date(2026, 11, 14))
        self.assertEqual(openings.last_chance(date(2027, 1, 3)), date(2026, 12, 22))


if __name__ == "__main__":
    unittest.main()
