from hall import course_bookings, members, rentals, vouchers
from hall.errors import BadInput, NotFound, WaiverMissing, WrongState
from tests.helpers import HallCase, at


class Booking(HallCase):
    def test_the_fee_is_taken_at_the_booking(self):
        rental = rentals.rent(self.store, self.now, self.guest, "shoes,harness", "2026-07-14", 1)
        self.assertEqual(rental["status"], "booked")
        self.assertEqual(rental["fee_cents"], 1000)
        self.assertEqual(self.kinds(rental["id"]), [("rental_fee", 1000)])

    def test_a_quote_changes_nothing(self):
        offer = rentals.quote(self.store, self.now, self.annual, "shoes,harness", "2026-07-14", 1)
        self.assertEqual(offer["fee_cents"], 800)
        self.assertEqual(self.store["rentals"], {})
        self.assertEqual(self.store["ledger"], [])

    def test_the_amount_stays_when_the_member_changes_kind(self):
        rental = rentals.rent(self.store, self.now, self.guest, "shoes", "2026-07-20", 1)
        members.change_kind(self.store, self.guest, "annual")
        self.assertEqual(rentals.get(self.store, rental["id"])["fee_cents"], 500)

    def test_not_in_the_past(self):
        with self.assertRaises(BadInput):
            rentals.rent(self.store, self.now, self.guest, "shoes", "2026-07-13", 1)

    def test_young_climbers_need_a_guardian(self):
        child = self.member("Pia Holm", "2014-02-11", "guest")
        with self.assertRaises(WrongState):
            rentals.rent(self.store, self.now, child, "kids-shoes", "2026-07-14", 1)
        members.set_guardian(self.store, child, self.guest)
        rental = rentals.rent(self.store, self.now, child, "kids-shoes", "2026-07-14", 1)
        self.assertEqual(rental["fee_cents"], 300)

    def test_a_voucher_pays_first(self):
        code = vouchers.issue(self.store, self.now, 2000)["id"]
        rental = rentals.rent(self.store, self.now, self.guest, "crashpad", "2026-07-14", 2, voucher=code)
        self.assertEqual((rental["fee_cents"], rental["voucher_cents"]), (800, 2000))
        self.assertEqual(vouchers.get(self.store, code)["left_cents"], 0)
        self.assertEqual(self.kinds(rental["id"]), [("rental_fee", 2000), ("rental_fee", 800)])

    def test_gear_of_a_course_costs_nothing(self):
        booking = course_bookings.book(self.store, self.now, self.guest, "C-TOP-0914")["id"]
        rental = rentals.rent(self.store, self.now, self.guest, "shoes,harness", "2026-09-14", 1,
                              course_booking=booking)
        self.assertEqual(rental["fee_cents"], 0)
        self.assertEqual(self.kinds(rental["id"]), [])
        with self.assertRaises(BadInput):
            rentals.rent(self.store, self.now, self.guest, "rope", "2026-09-14", 1, course_booking=booking)
        with self.assertRaises(BadInput):
            rentals.rent(self.store, self.now, self.month, "shoes", "2026-09-14", 1, course_booking=booking)


class HandoverAndReturn(HallCase):
    def out(self, items="shoes", days=1, member=None):
        rental = rentals.rent(self.store, self.now, member or self.guest, items, "2026-07-14", days)
        rentals.handover(self.store, self.now, rental["id"])
        return rental["id"]

    def test_handover_needs_the_day_and_a_waiver(self):
        later = rentals.rent(self.store, self.now, self.guest, "shoes", "2026-07-15", 1)["id"]
        with self.assertRaises(WrongState):
            rentals.handover(self.store, self.now, later)
        new = members.add(self.store, self.now, "Kit Vale", "1990-01-01", "guest")["id"]
        number = rentals.rent(self.store, self.now, new, "shoes", "2026-07-14", 1)["id"]
        with self.assertRaises(WaiverMissing):
            rentals.handover(self.store, self.now, number)
        self.assertEqual(rentals.get(self.store, number)["status"], "booked")

    def test_in_time(self):
        number = self.out(days=3)
        rental = rentals.give_in(self.store, at("2026-07-16T20:55"), number)
        self.assertEqual((rental["late_days"], rental["late_fee_cents"]), (0, 0))
        self.assertEqual(self.kinds(number), [("rental_fee", 1500)])

    def test_late(self):
        number = self.out("shoes,rope", member=self.annual)
        rental = rentals.give_in(self.store, at("2026-07-16T10:00"), number)
        self.assertEqual((rental["late_days"], rental["late_fee_cents"]), (2, 3400))
        self.assertEqual(self.kinds(number)[-1], ("late_fee", 3400))

    def test_the_late_fee_ends_after_fourteen_days(self):
        number = self.out()
        rental = rentals.give_in(self.store, at("2026-08-20T10:00"), number)
        self.assertEqual(rental["late_days"], 37)
        self.assertEqual(rental["late_fee_cents"], 14 * 500)

    def test_each_step_once(self):
        number = self.out()
        with self.assertRaises(WrongState):
            rentals.handover(self.store, self.now, number)
        rentals.give_in(self.store, self.now, number)
        with self.assertRaises(WrongState):
            rentals.give_in(self.store, self.now, number)
        with self.assertRaises(NotFound):
            rentals.give_in(self.store, self.now, "R0999")


class Cancelling(HallCase):
    def cancelled(self, start, **more):
        rental = rentals.rent(self.store, self.now, self.guest, "belay", start, 4, **more)
        return rentals.cancel(self.store, self.now, rental["id"])

    def test_a_day_ahead_gives_everything_back(self):
        rental = self.cancelled("2026-07-16")
        self.assertEqual(rental["refund_cents"], 1050)
        self.assertEqual(self.kinds(rental["id"]), [("rental_fee", 1050), ("refund", -1050)])

    def test_later_gives_half_back(self):
        # the first day begins at midnight, seven hours from now
        self.assertEqual(self.cancelled("2026-07-15")["refund_cents"], 525)

    def test_the_part_of_a_voucher_goes_back_on_the_voucher(self):
        code = vouchers.issue(self.store, self.now, 5000)["id"]
        rental = self.cancelled("2026-07-16", voucher=code)
        self.assertEqual(rental["refund_cents"], 0)
        self.assertEqual(vouchers.get(self.store, code)["left_cents"], 5000)

    def test_not_after_the_handover(self):
        rental = rentals.rent(self.store, self.now, self.guest, "belay", "2026-07-14", 1)
        rentals.handover(self.store, self.now, rental["id"])
        with self.assertRaises(WrongState):
            rentals.cancel(self.store, self.now, rental["id"])
