import json
import os
import tempfile
import unittest

from hall import reports, stock
from hall.storage import Store


class Files(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = os.path.join(self.folder.name, "deep", "store.json")

    def test_save_and_load(self):
        store = Store(self.path)
        self.assertEqual(store.next_id("R"), "R0001")
        store["members"]["M0001"] = {"id": "M0001", "name": "Žofie Ness"}
        store.save()
        again = Store(self.path)
        self.assertEqual(again["members"]["M0001"]["name"], "Žofie Ness")
        self.assertEqual(again.next_id("R"), "R0002")
        self.assertEqual(os.listdir(os.path.dirname(self.path)), ["store.json"])

    def test_a_table_that_an_older_file_does_not_have_is_empty(self):
        os.makedirs(os.path.dirname(self.path))
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"members": {}, "counters": {"M": 4}}, f)
        store = Store(self.path)
        self.assertEqual(store["waiting"], [])
        self.assertEqual(store.next_id("M"), "M0005")

    def test_two_stores_do_not_share_records(self):
        Store()["ledger"].append({"id": "L0001"})
        self.assertEqual(Store()["ledger"], [])

    def test_a_record_of_version_2_4_can_still_be_read(self):
        """Rentals had no voucher and no course booking then."""
        store = Store()
        store["rentals"]["R0001"] = {
            "id": "R0001", "member": "M0001", "items": ["shoes"], "start": "2026-05-02", "days": 2,
            "fee_cents": 1000, "status": "returned", "out_at": "2026-05-02T10:00",
        }
        self.assertEqual(stock.last_day(store["rentals"]["R0001"]).isoformat(), "2026-05-03")
        self.assertEqual(reports.month(store, "2026-05")["items_out"], {"shoes": 1})
