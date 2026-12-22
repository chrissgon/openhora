import unittest

from rental.pricing import rental_price, started_hours


class StartedHoursTest(unittest.TestCase):
    def test_partial_hour_counts_as_started(self):
        self.assertEqual(started_hours(2 * 3600 + 600), 3)

    def test_exact_hours(self):
        self.assertEqual(started_hours(3600), 1)

    def test_nothing(self):
        self.assertEqual(started_hours(0), 0)
        self.assertEqual(started_hours(-5), 0)


class RentalPriceTest(unittest.TestCase):
    def test_hours_under_the_day_price(self):
        self.assertEqual(rental_price("city", 3), 1800)

    def test_hours_capped_at_the_day_price(self):
        self.assertEqual(rental_price("city", 6), 2400)

    def test_full_days_and_rest(self):
        self.assertEqual(rental_price("ebike", 26), 4400 + 2200)

    def test_unknown_bike(self):
        with self.assertRaises(ValueError):
            rental_price("tandem", 1)


if __name__ == "__main__":
    unittest.main()
