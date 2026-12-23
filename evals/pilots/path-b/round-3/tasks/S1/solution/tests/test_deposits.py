"""The rule of docs/product/gear-deposit.md, number by number."""

from hall import catalogue, course_bookings, deposits, exports, members, messages, receipts, refunds, rentals, reports
from hall import vouchers
from hall.errors import ApprovalNeeded, BadInput, HallError
from tests.helpers import HallCase, at


class DepositCase(HallCase):
    NOW = "2026-10-05T12:00"

    def rent(self, items, member=None, start="2026-10-05", days=1, **more):
        return rentals.rent(self.store, self.now, member or self.guest, items, start, days, **more)

    def out(self, items, member=None, method="card", **more):
        number = self.rent(items, member, **more)["id"]
        return rentals.handover(self.store, self.now, number, method)["id"]

    def back(self, number, *conditions, day="2026-10-05", **more):
        rental = rentals.give_in(self.store, at(f"{day}T18:00"), number, conditions=conditions, **more)
        return rental["deposit_kept_cents"], rental["deposit_returned_cents"], rental["due_cents"]


class Amount(DepositCase):
    def held(self, items, member=None, **more):
        return self.rent(items, member, **more)["deposit_cents"]

    def test_each_class(self):
        for items, cents in (("shoes", 1500), ("harness", 3000), ("rope", 7000), ("shoes,harness,belay", 6000)):
            with self.subTest(items=items):
                self.assertEqual(self.held(items), cents)

    def test_every_class_of_the_catalogue_has_an_amount(self):
        self.assertEqual(set(deposits.BY_CLASS), set(catalogue.CLASSES))

    def test_days_play_no_part(self):
        self.assertEqual(self.held("shoes", days=14), 1500)

    def test_cap_first_then_half(self):
        self.assertEqual(self.held("rope,crashpad,harness"), 15000)
        self.assertEqual(self.held("rope,crashpad,harness", self.annual), 7500)
        self.assertEqual(self.held("rope,crashpad,harness", self.month), 15000)

    def test_no_deposit_on_safety_gear_for_children(self):
        self.assertEqual(self.held("kids-harness,kids-helmet"), 0)
        self.assertEqual(self.held("kids-harness,kids-helmet,kids-shoes"), 1500)

    def test_no_deposit_on_gear_of_a_course(self):
        booking = course_bookings.book(self.store, self.now, self.guest, "C-LEAD-1014")["id"]
        self.assertEqual(self.held("rope,harness", start="2026-10-14", course_booking=booking), 0)

    def test_a_voucher_does_not_touch_it(self):
        code = vouchers.issue(self.store, self.now, 10000)["id"]
        self.assertEqual(self.held("rope", voucher=code), 7000)

    def test_the_day_of_the_booking_counts(self):
        early = rentals.rent(self.store, at("2026-10-04T20:00"), self.guest, "rope", "2026-10-06", 1)
        self.assertEqual(early["deposit_cents"], 0)
        self.assertEqual(self.held("rope", start="2026-10-06"), 7000)

    def test_the_kind_on_the_day_of_the_booking_counts(self):
        number = self.rent("rope")["id"]
        members.change_kind(self.store, self.guest, "annual")
        rentals.handover(self.store, self.now, number)
        self.assertIn(("deposit_held", 7000), self.kinds(number))


class Holding(DepositCase):
    def test_nothing_is_held_before_the_handover(self):
        number = self.rent("rope")["id"]
        self.assertEqual(self.kinds(number), [("rental_fee", 1200)])
        rentals.handover(self.store, self.now, number)
        self.assertEqual(self.kinds(number)[-1], ("deposit_held", 7000))

    def test_cash_up_to_fifty_euros_for_one_customer(self):
        self.out("shoes,harness", method="cash")
        with self.assertRaises(HallError):
            self.out("shoes", method="cash")
        with self.assertRaises(HallError):
            self.out("rope", self.month, method="cash")
        self.out("rope", self.month)

    def test_a_refund_by_hand_cannot_take_it(self):
        number = self.out("rope")
        with self.assertRaises(HallError):
            refunds.give(self.store, self.now, number, 1300, "wet", approved_by="S01")


class Settling(DepositCase):
    def test_whole_and_in_time(self):
        self.assertEqual(self.back(self.out("rope,shoes")), (0, 8500, 0))

    def test_damage_keeps_a_share_of_the_item(self):
        number = self.out("rope,shoes")
        self.assertEqual(self.back(number, "rope=damaged"), (2450, 6050, 0))
        self.assertIn(("deposit_kept_damage", 2450), self.kinds(number))

    def test_a_share_is_rounded_for_the_customer(self):
        self.assertEqual(self.back(self.out("shoes", self.annual), "shoes=damaged"), (260, 490, 0))

    def test_loss_keeps_the_item(self):
        self.assertEqual(self.back(self.out("harness,shoes"), "harness=lost"), (3000, 1500, 0))

    def test_never_more_than_the_deposit(self):
        number = self.out("rope,crashpad,harness")
        found = self.back(number, "rope=lost", "crashpad=lost", "harness=lost", approved_by="S01")
        self.assertEqual(found, (15000, 0, 0))

    def test_the_late_fee_comes_first(self):
        number = self.out("shoes")
        self.assertEqual(self.back(number, "shoes=lost", day="2026-10-07"), (1500, 0, 0))
        self.assertEqual(self.kinds(number)[2:], [("deposit_kept_late", 1000), ("deposit_kept_damage", 500)])

    def test_only_a_late_fee_can_be_left_over(self):
        number = self.out("shoes")
        self.assertEqual(self.back(number, "shoes=lost", day="2026-10-10"), (1500, 0, 1000))
        self.assertEqual(self.kinds(number)[-1], ("late_fee", 1000))

    def test_whoever_tells_us_pays_nothing(self):
        self.assertEqual(self.back(self.out("rope"), "rope=reported"), (0, 7000, 0))

    def test_a_lead_approves_above_forty_euros(self):
        number = self.out("rope")
        for badge in (None, "S03"):
            with self.subTest(badge=badge), self.assertRaises(ApprovalNeeded):
                self.back(number, "rope=lost", approved_by=badge)
        self.assertEqual(rentals.get(self.store, number)["status"], "out")
        self.assertEqual(self.back(number, "rope=lost", approved_by="S02"), (7000, 0, 0))

    def test_a_late_fee_needs_nobody(self):
        self.assertEqual(self.back(self.out("rope"), day="2026-10-10"), (6000, 1000, 0))

    def test_a_rental_from_before(self):
        number = self.rent("rope")["id"]
        rental = rentals.get(self.store, number)
        del rental["deposit_cents"], rental["deposit_items"]
        rentals.handover(self.store, self.now, number)
        self.assertEqual(self.back(number, "rope=damaged", day="2026-10-06"), (0, 0, 1200))

    def test_words_that_do_not_fit(self):
        number = self.out("shoes")
        for word in ("rope=ok", "shoes=broken", "shoes"):
            with self.subTest(word=word), self.assertRaises(BadInput):
                self.back(number, word)


class Papers(DepositCase):
    def test_income_is_only_what_we_keep(self):
        number = self.out("rope")
        self.assertEqual(reports.month(self.store, "2026-10")["revenue_cents"], 1200)
        self.back(number, "rope=damaged", day="2026-10-06")
        found = reports.month(self.store, "2026-10")
        self.assertEqual(found["revenue_cents"], 1200 + 1200 + 2450)
        self.assertEqual(found["by_kind"]["deposit_kept_damage"], 2450)

    def test_cash_is_in_the_till(self):
        number = self.out("shoes,harness", method="cash")
        self.assertEqual(reports.till(self.store, "2026-10-05")["till_cents"], 4500)
        self.back(number, "shoes=lost", day="2026-10-05")
        self.assertEqual(reports.till(self.store, "2026-10-05")["till_cents"], 1500)

    def test_the_receipt_keeps_it_out_of_the_total(self):
        number = self.out("rope")
        lines = receipts.for_rental(self.store, rentals.get(self.store, number)).splitlines()
        self.assertIn("€12.00", next(line for line in lines if line.startswith("TOTAL")))
        self.assertIn("€70.00", next(line for line in lines if line.startswith("Deposit")))

    def test_the_mails_name_the_amounts(self):
        rental = self.rent("rope")
        self.assertIn("€70.00", messages.for_rental(self.store, self.now, rental, "booked"))
        rentals.handover(self.store, self.now, rental["id"])
        self.back(rental["id"], "rope=damaged")
        text = messages.for_rental(self.store, self.now, rental, "returned")
        self.assertIn("€24.50", text)
        self.assertIn("€45.50", text)

    def test_no_word_about_a_deposit_of_zero(self):
        rental = self.rent("kids-helmet")
        self.assertNotIn("deposit", messages.for_rental(self.store, self.now, rental, "booked").lower())

    def test_the_file_for_the_bookkeeper(self):
        self.back(self.out("rope"), "rope=damaged", day="2026-10-06")
        self.assertEqual(exports.deposits(self.store, "2026-10").splitlines(), [
            "date;reference;member;type;account;vat;amount",
            "05.10.2026;R0001;M0001;deposit_held;1710;0;70,00",
            "06.10.2026;R0001;M0001;deposit_kept_late;4420;21;12,00",
            "06.10.2026;R0001;M0001;deposit_kept_damage;4830;0;24,50",
            "06.10.2026;R0001;M0001;deposit_returned;1710;0;-33,50",
            "TOTAL;;;;;;73,00",
        ])
        self.assertNotIn("deposit", exports.rentals(self.store, "2026-10"))
