import unittest
from datetime import datetime

from courier.deliveries import Delivery, DeliveryError, mark_delivered, mark_failed, pick_up


class DeliveryStatesTest(unittest.TestCase):
    def setUp(self):
        self.delivery = Delivery(id="D-100", driver_id="drv-7", shop_id="shop-3")

    def test_deliver_after_pick_up(self):
        pick_up(self.delivery, "drv-7")
        mark_delivered(self.delivery, "drv-7", " R. Ames ", datetime(2027, 1, 12, 15, 4))
        self.assertEqual(self.delivery.state, "delivered")
        self.assertEqual(self.delivery.signed_by, "R. Ames")

    def test_cannot_deliver_before_pick_up(self):
        with self.assertRaises(DeliveryError):
            mark_delivered(self.delivery, "drv-7", "R. Ames", datetime(2027, 1, 12, 15, 4))

    def test_signature_name_required(self):
        pick_up(self.delivery, "drv-7")
        with self.assertRaises(DeliveryError):
            mark_delivered(self.delivery, "drv-7", "  ", datetime(2027, 1, 12, 15, 4))

    def test_other_driver_refused(self):
        with self.assertRaises(DeliveryError):
            pick_up(self.delivery, "drv-9")

    def test_failed_with_reason(self):
        pick_up(self.delivery, "drv-7")
        mark_failed(self.delivery, "drv-7", "nobody home")
        self.assertEqual(self.delivery.failure_reason, "nobody home")


if __name__ == "__main__":
    unittest.main()
