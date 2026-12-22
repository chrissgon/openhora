import unittest

from orders.pricing import order_total


class OrderTotalTest(unittest.TestCase):
    def test_one_sourdough(self):
        self.assertEqual(order_total([("sourdough", 1)]), 4.50)

    def test_mixed_small_order(self):
        self.assertEqual(order_total([("sourdough", 2), ("rye", 3)]), 21.00)

    def test_unknown_product_is_refused(self):
        with self.assertRaises(KeyError):
            order_total([("baguette", 1)])


if __name__ == "__main__":
    unittest.main()
