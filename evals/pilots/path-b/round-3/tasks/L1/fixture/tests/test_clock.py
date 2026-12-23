import unittest
from datetime import date

from shop import clock
from shop.errors import ShopError


class Clock(unittest.TestCase):
    def setUp(self):
        self.addCleanup(clock.fix, None)

    def test_fixed_time(self):
        clock.fix("2026-11-10T09:30")
        self.assertEqual(clock.stamp(), "2026-11-10T09:30:00")
        self.assertEqual(clock.today(), date(2026, 11, 10))

    def test_a_day_alone_means_noon(self):
        clock.fix("2026-11-10")
        self.assertEqual(clock.stamp(), "2026-11-10T12:00:00")

    def test_nonsense_is_refused(self):
        with self.assertRaises(ShopError):
            clock.fix("tomorrow")
        with self.assertRaises(ShopError):
            clock.day("2026-02-30")

    def test_days_since_counts_calendar_days(self):
        clock.fix("2026-11-10T00:05")
        self.assertEqual(clock.days_since("2026-11-09T23:55:00"), 1)
        self.assertEqual(clock.days_since("2026-11-10T00:01:00"), 0)

    def test_add_months(self):
        self.assertEqual(clock.add_months(date(2026, 11, 10), 3), date(2027, 2, 10))
        self.assertEqual(clock.add_months(date(2026, 8, 31), 6), date(2027, 2, 28))
        self.assertEqual(clock.add_months(date(2028, 2, 29), 12), date(2029, 2, 28))
        self.assertEqual(clock.add_months(date(2026, 12, 1), 1), date(2027, 1, 1))


if __name__ == "__main__":
    unittest.main()
