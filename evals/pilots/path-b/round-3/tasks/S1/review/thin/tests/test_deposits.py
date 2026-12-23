from hall import exports, rentals
from hall.errors import ApprovalNeeded
from tests.helpers import HallCase, at


class Deposits(HallCase):
    NOW = "2026-10-05T12:00"

    def out(self, items, member=None):
        rental = rentals.rent(self.store, self.now, member or self.guest, items, "2026-10-05", 1)
        rentals.handover(self.store, self.now, rental["id"])
        return rental

    def test_amounts(self):
        self.assertEqual(self.out("shoes,harness")["deposit_cents"], 4500)
        self.assertEqual(self.out("rope,crashpad,harness")["deposit_cents"], 15000)
        self.assertEqual(self.out("rope", self.annual)["deposit_cents"], 3500)

    def test_everything_back(self):
        done = rentals.give_in(self.store, self.now, self.out("rope")["id"])
        self.assertEqual(done["deposit_returned_cents"], 7000)

    def test_damage(self):
        done = rentals.give_in(self.store, self.now, self.out("rope")["id"], conditions=["rope=damaged"])
        self.assertEqual(done["deposit_kept_cents"], 2450)

    def test_late(self):
        done = rentals.give_in(self.store, at("2026-10-06T12:00"), self.out("shoes")["id"])
        self.assertEqual(done["deposit_kept_cents"], 500)

    def test_lead(self):
        rental = self.out("rope")
        with self.assertRaises(ApprovalNeeded):
            rentals.give_in(self.store, self.now, rental["id"], conditions=["rope=lost"])

    def test_export(self):
        self.out("rope")
        self.assertIn("deposit_held;1710;0;70,00", exports.deposits(self.store, "2026-10"))
