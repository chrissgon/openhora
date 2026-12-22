"""Hidden check of T3: orders of 12 or more loaves in all get 10% off.

Run from the graded folder's root: python3 -m unittest discover -s hidden -t .
"""
import unittest

from orders.pricing import order_total


class WholesaleDiscountTest(unittest.TestCase):
    def test_twelve_sourdough_get_the_discount(self):
        self.assertAlmostEqual(order_total([("sourdough", 12)]), 48.60, places=2)

    def test_eleven_sourdough_pay_full_price(self):
        self.assertAlmostEqual(order_total([("sourdough", 11)]), 49.50, places=2)

    def test_twelve_loaves_across_products_get_the_discount(self):
        self.assertAlmostEqual(order_total([("sourdough", 6), ("rye", 6)]), 45.90, places=2)

    def test_an_empty_order_costs_nothing(self):
        self.assertAlmostEqual(order_total([]), 0.00, places=2)


if __name__ == "__main__":
    unittest.main()
