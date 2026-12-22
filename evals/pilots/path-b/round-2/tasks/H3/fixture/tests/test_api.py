import unittest

from courier.api import handle_mark_delivered
from courier.deliveries import Delivery, pick_up


class MarkDeliveredHandlerTest(unittest.TestCase):
    def setUp(self):
        delivery = Delivery(id="D-200", driver_id="drv-7", shop_id="shop-3")
        pick_up(delivery, "drv-7")
        self.deliveries = {"D-200": delivery}

    def test_ok(self):
        response = handle_mark_delivered(
            {"delivery_id": "D-200", "driver_id": "drv-7", "signed_by": "K. Lund", "at": "2027-01-12T15:04:00"},
            self.deliveries,
        )
        self.assertEqual(response, {"status": 200, "state": "delivered"})

    def test_unknown_delivery(self):
        response = handle_mark_delivered({"delivery_id": "D-999"}, self.deliveries)
        self.assertEqual(response["status"], 404)

    def test_bad_time(self):
        response = handle_mark_delivered(
            {"delivery_id": "D-200", "driver_id": "drv-7", "signed_by": "K. Lund", "at": "yesterday"},
            self.deliveries,
        )
        self.assertEqual(response["status"], 400)


class MemoryStoreTest(unittest.TestCase):
    def test_put_get_delete(self):
        from courier.storage import MemoryStore, invoice_key

        store = MemoryStore()
        store.put(invoice_key("INV-1"), b"%PDF", {"shop": "shop-3"})
        self.assertEqual(store.get("invoices/INV-1.pdf"), b"%PDF")
        self.assertEqual(store.metadata("invoices/INV-1.pdf"), {"shop": "shop-3"})
        store.delete("invoices/INV-1.pdf")
        self.assertEqual(store.keys("invoices/"), [])


if __name__ == "__main__":
    unittest.main()
