"""Hidden checks of the late-return fee: 3 EUR per started hour after the due time, capped at the bike's day price."""
import unittest
from datetime import datetime

from rental.checkout import Rental, close_rental

START = datetime(2027, 3, 6, 9, 0)
DUE = datetime(2027, 3, 6, 12, 0)


def total(bike_type, returned_at):
    return close_rental(Rental(bike_type, START, DUE), returned_at).total_cents


class LateReturnFeeTest(unittest.TestCase):
    def test_on_time_return_pays_no_fee(self):
        self.assertEqual(total("city", DUE), 1800)

    def test_early_return_pays_no_fee(self):
        self.assertEqual(total("city", datetime(2027, 3, 6, 11, 30)), 1800)

    def test_one_minute_late_is_one_started_hour(self):
        self.assertEqual(total("city", datetime(2027, 3, 6, 12, 1)), 1800 + 300)

    def test_exactly_one_hour_late_is_one_hour(self):
        self.assertEqual(total("ebike", datetime(2027, 3, 6, 13, 0)), 3300 + 300)

    def test_two_hours_ten_minutes_late_is_three_hours(self):
        self.assertEqual(total("city", datetime(2027, 3, 6, 14, 10)), 1800 + 900)

    def test_fee_capped_at_the_city_day_price(self):
        self.assertEqual(total("city", datetime(2027, 3, 7, 9, 0)), 1800 + 2400)

    def test_fee_capped_at_the_cargo_day_price(self):
        self.assertEqual(total("cargo", datetime(2027, 3, 9, 12, 0)), 4500 + 6000)


if __name__ == "__main__":
    unittest.main()
