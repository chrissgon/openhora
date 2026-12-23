from hall import course_bookings, messages, receipts, rentals, vouchers
from hall.errors import BadInput, WrongState
from tests.helpers import HallCase, at


def line_with(text, word):
    return next(line for line in text.splitlines() if word in line)


class Receipts(HallCase):
    def test_a_rental(self):
        rental = rentals.rent(self.store, self.now, self.guest, "shoes,harness", "2026-07-14", 2)
        text = receipts.for_rental(self.store, rental)
        self.assertIn("Receipt R0001", text)
        self.assertIn("Nadja Holm", text)
        self.assertIn("14 Jul 2026 to 15 Jul 2026", text)
        self.assertIn("€20.00", line_with(text, "TOTAL"))

    def test_voucher_late_fee_and_total(self):
        code = vouchers.issue(self.store, self.now, 1000)["id"]
        rental = rentals.rent(self.store, self.now, self.guest, "shoes,harness", "2026-07-14", 2, voucher=code)
        rentals.handover(self.store, self.now, rental["id"])
        rentals.give_in(self.store, at("2026-07-16T12:00"), rental["id"])
        text = receipts.for_rental(self.store, rental)
        self.assertIn("-€10.00", line_with(text, f"Voucher {code}"))
        self.assertIn("€10.00", line_with(text, "Late by 1 day"))
        self.assertIn("€20.00", line_with(text, "TOTAL"))

    def test_a_course(self):
        booking = course_bookings.book(self.store, self.now, self.guest, "C-TOP-0914")
        text = receipts.for_course(self.store, booking)
        self.assertIn("Gear for the course evenings is included", text)
        self.assertIn("€118.00", line_with(text, "TOTAL"))


class Messages(HallCase):
    def test_booked(self):
        rental = rentals.rent(self.store, self.now, self.guest, "shoes,harness", "2026-07-20", 2)
        text = messages.for_rental(self.store, self.now, rental, "booked")
        self.assertTrue(text.startswith("Subject: Your gear for 20 July 2026"))
        self.assertIn("the last day is 21 July 2026, until the hall closes at 21:00", text)
        self.assertIn("You have paid €20.00.", text)

    def test_late_only_when_it_is_late(self):
        rental = rentals.rent(self.store, self.now, self.guest, "shoes,harness", "2026-07-14", 1)
        rentals.handover(self.store, self.now, rental["id"])
        with self.assertRaises(WrongState):
            messages.for_rental(self.store, self.now, rental, "late")
        text = messages.for_rental(self.store, at("2026-07-15T09:00"), rental, "late")
        self.assertIn("one day fee, €10.00", text)

    def test_returned(self):
        rental = rentals.rent(self.store, self.now, self.guest, "shoes", "2026-07-14", 1)
        rentals.handover(self.store, self.now, rental["id"])
        with self.assertRaises(WrongState):
            messages.for_rental(self.store, self.now, rental, "returned")
        rentals.give_in(self.store, at("2026-07-14T20:00"), rental["id"])
        self.assertIn("It came back in time.", messages.for_rental(self.store, self.now, rental, "returned"))

    def test_unknown(self):
        rental = rentals.rent(self.store, self.now, self.guest, "shoes", "2026-07-14", 1)
        with self.assertRaises(BadInput):
            messages.for_rental(self.store, self.now, rental, "birthday")

    def test_a_course(self):
        booking = course_bookings.book(self.store, self.now, self.guest, "C-LEAD-0916")
        text = messages.for_course(self.store, booking)
        self.assertIn("We begin on 16 September 2026 at 19:30, 6 time(s) on a Wednesday.", text)
        self.assertIn("Bram Okello is your instructor.", text)

    def test_no_template_keeps_a_placeholder(self):
        rental = rentals.rent(self.store, self.now, self.guest, "shoes", "2026-07-14", 1)
        self.assertNotIn("{", messages.for_rental(self.store, self.now, rental, "booked"))
        self.assertNotIn("{", receipts.for_rental(self.store, rental))
