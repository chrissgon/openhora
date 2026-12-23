import datetime as dt
import unittest

from hall.clock import Clock, add_days, age_on, day_of, days_between, parse_day, parse_month
from hall.errors import BadInput


class Reading(unittest.TestCase):
    def test_moments(self):
        self.assertEqual(Clock.from_text("2026-09-04T18:30").stamp(), "2026-09-04T18:30")
        self.assertEqual(Clock.from_text("2026-09-04 18:30").stamp(), "2026-09-04T18:30")
        self.assertEqual(Clock.from_text("2026-09-04").stamp(), "2026-09-04T00:00")

    def test_bad_moment(self):
        with self.assertRaises(BadInput):
            Clock.from_text("yesterday")

    def test_day(self):
        self.assertEqual(parse_day("2026-09-04"), dt.date(2026, 9, 4))
        for text in ("4.9.2026", "", None, "2026-02-30"):
            with self.subTest(text=text), self.assertRaises(BadInput):
                parse_day(text)

    def test_month_has_an_open_end(self):
        self.assertEqual(parse_month("2026-09"), (dt.date(2026, 9, 1), dt.date(2026, 10, 1)))
        self.assertEqual(parse_month("2026-12"), (dt.date(2026, 12, 1), dt.date(2027, 1, 1)))
        with self.assertRaises(BadInput):
            parse_month("2026-13")


class Counting(unittest.TestCase):
    def test_days(self):
        first = dt.date(2026, 10, 30)
        self.assertEqual(add_days(first, 3), dt.date(2026, 11, 2))
        self.assertEqual(days_between(first, dt.date(2026, 11, 2)), 3)
        self.assertEqual(day_of("2026-10-30T09:15"), first)

    def test_age_changes_on_the_birthday(self):
        born = dt.date(2010, 5, 20)
        self.assertEqual(age_on(born, dt.date(2026, 5, 19)), 15)
        self.assertEqual(age_on(born, dt.date(2026, 5, 20)), 16)
