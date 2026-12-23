from hall import course_bookings, refunds, rentals
from hall.errors import ApprovalNeeded, BadInput, HallError, NotFound
from tests.helpers import HallCase


class Refunds(HallCase):
    def setUp(self):
        super().setUp()
        self.booking = course_bookings.book(self.store, self.now, self.guest, "C-TOP-0914")["id"]

    def give(self, cents, reason="power cut on the second evening", **more):
        return refunds.give(self.store, self.now, self.booking, cents, reason, **more)

    def test_a_small_refund_needs_nobody(self):
        done = self.give(4000)
        self.assertEqual((done["approved_by"], done["left_cents"]), ("", 7800))
        self.assertEqual(self.kinds(self.booking)[-1], ("refund", -4000))

    def test_above_the_limit_a_lead_approves(self):
        with self.assertRaises(ApprovalNeeded):
            self.give(4005)
        with self.assertRaises(ApprovalNeeded):
            self.give(4005, approved_by="S03")
        with self.assertRaises(NotFound):
            self.give(4005, approved_by="S99")
        self.assertEqual(self.give(4005, approved_by="S02")["approved_by"], "S02")
        self.assertEqual(self.store["ledger"][-1]["approved_by"], "S02")

    def test_never_more_than_was_paid(self):
        self.give(4000)
        with self.assertRaises(HallError):
            self.give(7805, approved_by="S01")

    def test_a_reason_is_needed(self):
        with self.assertRaises(BadInput):
            self.give(500, reason=" ")
        with self.assertRaises(BadInput):
            self.give(0)

    def test_for_a_rental(self):
        number = rentals.rent(self.store, self.now, self.guest, "shoes", "2026-07-14", 1)["id"]
        done = refunds.give(self.store, self.now, number, 250, "shoes were wet")
        self.assertEqual(done["left_cents"], 250)
        with self.assertRaises(BadInput):
            refunds.give(self.store, self.now, "V0001", 250, "no")
