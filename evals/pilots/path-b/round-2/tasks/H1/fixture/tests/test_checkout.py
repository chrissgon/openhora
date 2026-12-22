import unittest
from datetime import datetime

from rental.checkout import close_rental, open_rental


class CloseRentalTest(unittest.TestCase):
    def setUp(self):
        self.rental = open_rental("city", datetime(2027, 3, 6, 9, 0), datetime(2027, 3, 6, 12, 0))

    def test_on_time_return_pays_the_booked_price(self):
        receipt = close_rental(self.rental, datetime(2027, 3, 6, 12, 0))
        self.assertEqual(receipt.total_cents, 1800)

    def test_early_return_is_not_refunded(self):
        receipt = close_rental(self.rental, datetime(2027, 3, 6, 10, 15))
        self.assertEqual(receipt.total_cents, 1800)

    def test_receipt_names_the_bike(self):
        receipt = close_rental(self.rental, datetime(2027, 3, 6, 12, 0))
        self.assertIn("City bike, 3 h booked", receipt.render())

    def test_return_before_start_is_refused(self):
        with self.assertRaises(ValueError):
            close_rental(self.rental, datetime(2027, 3, 6, 8, 0))


class OpenRentalTest(unittest.TestCase):
    def test_due_before_start_is_refused(self):
        with self.assertRaises(ValueError):
            open_rental("ebike", datetime(2027, 3, 6, 9, 0), datetime(2027, 3, 6, 8, 0))


if __name__ == "__main__":
    unittest.main()
