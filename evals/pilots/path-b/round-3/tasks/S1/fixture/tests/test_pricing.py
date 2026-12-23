import unittest

from hall import catalogue, pricing
from hall.errors import BadInput

GUEST = {"kind": "guest"}
MONTH = {"kind": "month"}
ANNUAL = {"kind": "annual"}


def fee(items, days, member=GUEST, **more):
    return pricing.rental_fee(catalogue.parse_items(items), days, member, **more)


class RentalFee(unittest.TestCase):
    def test_one_day_is_the_sum_of_the_day_fees(self):
        self.assertEqual(fee("shoes,harness,belay", 1), 1300)

    def test_three_days_cost_three_times_as_much(self):
        self.assertEqual(fee("shoes", 3), 1500)

    def test_later_days_cost_half(self):
        self.assertEqual(fee("shoes", 4), 1750)
        self.assertEqual(fee("rope", 14), 3 * 1200 + 11 * 600)

    def test_annual_members_pay_a_fifth_less(self):
        self.assertEqual(fee("shoes,harness", 1, ANNUAL), 800)
        self.assertEqual(fee("shoes,harness", 1, MONTH), 1000)

    def test_reduction_is_rounded_for_the_customer(self):
        # belay for four days: 3 x 3.00 + 1.50 = 10.50; 80 % is 8.40
        self.assertEqual(fee("belay", 4, ANNUAL), 840)
        # belay and chalk bag for four days: 17.50; 80 % is 14.00
        self.assertEqual(fee("belay,chalkbag", 4, ANNUAL), 1400)

    def test_gear_of_a_course_is_in_the_course_price(self):
        self.assertEqual(fee("shoes,harness", 1, course_gear=True), 0)

    def test_length(self):
        for days in (0, 15, -1):
            with self.subTest(days=days), self.assertRaises(BadInput):
                fee("shoes", days)


class Voucher(unittest.TestCase):
    def test_a_voucher_never_pays_more_than_the_fee(self):
        self.assertEqual(pricing.after_voucher(1500, 5000), (0, 1500))
        self.assertEqual(pricing.after_voucher(1500, 1000), (500, 1000))
