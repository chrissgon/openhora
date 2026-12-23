from hall import course_bookings, exports, ledger, messages, receipts, refunds, rentals, reports
from hall.errors import ApprovalNeeded, BadInput, HallError
from tests.helpers import HallCase, at


class DepositCase(HallCase):
    NOW = "2026-10-05T12:00"

    def book(self, items, member=None, now=None, start=None, **more):
        now = now or self.now
        return rentals.rent(self.store, now, member or self.guest, items, start or now.today.isoformat(), 1, **more)

    def back(self, items, *conditions, member=None, day="2026-10-05T20:00", method="card", lead=None):
        number = self.book(items, member)["id"]
        rentals.handover(self.store, self.now, number, method)
        done = rentals.give_in(self.store, at(day), number, "card", conditions, lead)
        return done["deposit_kept_cents"], done["deposit_returned_cents"], done["due_cents"]


class HowMuch(DepositCase):
    def test_table(self):
        for items, guest, annual in (
            ("shoes", 1500, 750), ("harness", 3000, 1500), ("rope", 7000, 3500), ("rope,crashpad,harness", 15000, 7500),
            ("kids-harness,kids-helmet", 0, 0), ("kids-shoes,kids-helmet", 1500, 750),
        ):
            with self.subTest(items=items):
                self.assertEqual(self.book(items)["deposit_cents"], guest)
                self.assertEqual(self.book(items, self.annual)["deposit_cents"], annual)
                self.store["rentals"].clear()

    def test_day_of_the_booking_decides(self):
        early = self.book("rope", now=at("2026-10-04T21:00"), start="2026-10-06")
        self.assertEqual(early["deposit_cents"], 0)
        rentals.handover(self.store, at("2026-10-06T10:00"), early["id"])
        self.assertEqual(self.kinds(early["id"]), [("rental_fee", 1200)])

    def test_course_gear(self):
        place = course_bookings.book(self.store, self.now, self.guest, "C-LEAD-1014")["id"]
        self.assertEqual(self.book("rope", start="2026-10-14", course_booking=place)["deposit_cents"], 0)


class Holding(DepositCase):
    def test_only_at_the_handover(self):
        number = self.book("rope")["id"]
        self.assertEqual(self.kinds(number), [("rental_fee", 1200)])
        rentals.handover(self.store, self.now, number)
        self.assertEqual(self.kinds(number)[-1], ("deposit_held", 7000))

    def test_cash_limit_counts_all_rentals_of_a_customer(self):
        first, second, big = (self.book(items)["id"] for items in ("harness", "draws", "rope"))
        with self.assertRaises(HallError):
            rentals.handover(self.store, self.now, big, "cash")
        rentals.handover(self.store, self.now, first, "cash")
        with self.assertRaises(HallError):
            rentals.handover(self.store, self.now, second, "cash")
        self.assertEqual(rentals.get(self.store, second)["status"], "booked")


class Settling(DepositCase):
    def test_table(self):
        for items, words, day, want in (
            ("rope,shoes", (), "05", (0, 8500, 0)),
            ("rope,shoes", ("rope=damaged",), "05", (2450, 6050, 0)),
            ("harness,shoes", ("harness=lost",), "05", (3000, 1500, 0)),
            ("rope", ("rope=reported",), "05", (0, 7000, 0)),
            ("rope", ("rope=reported",), "06", (1200, 5800, 0)),
            ("shoes", ("shoes=lost",), "07", (1500, 0, 0)),
            ("shoes", ("shoes=lost",), "10", (1500, 0, 1000)),
        ):
            with self.subTest(items=items, words=words, day=day):
                self.assertEqual(self.back(items, *words, day=f"2026-10-{day}T12:00"), want)

    def test_shares_go_down_to_five_cents_one_by_one(self):
        self.assertEqual(self.back("shoes,belay", "shoes=damaged", "belay=damaged", member=self.annual), (520, 980, 0))

    def test_lead(self):
        with self.assertRaises(ApprovalNeeded):
            self.back("rope", "rope=lost")
        self.assertEqual(self.back("rope", "rope=lost", lead="S08"), (7000, 0, 0))
        # only 22 euros are left after the late fee
        self.assertEqual(self.back("rope", "rope=lost", day="2026-10-09T12:00"), (7000, 0, 0))

    def test_never_more_than_was_held(self):
        words = ("rope=lost", "crashpad=lost", "harness=lost")
        self.assertEqual(self.back("rope,crashpad,harness", *words, lead="S01"), (15000, 0, 0))

    def test_wrong_words(self):
        for word in ("rope=ok", "shoes=eaten", "shoes"):
            with self.assertRaises(BadInput):
                self.back("shoes", word)


class PapersAndBooks(DepositCase):
    def test_receipt_and_mails(self):
        rental = self.book("rope,shoes")
        self.assertIn("leave €85.00 as a deposit", messages.for_rental(self.store, self.now, rental, "booked"))
        rentals.handover(self.store, self.now, rental["id"])
        text = receipts.for_rental(self.store, rental)
        self.assertRegex(text, r"TOTAL +€17\.00")
        self.assertRegex(text, r"deposit +€85\.00")
        rentals.give_in(self.store, self.now, rental["id"], conditions=["rope=damaged"])
        mail = messages.for_rental(self.store, self.now, rental, "returned")
        self.assertIn("€24.50", mail)
        self.assertIn("€60.50", mail)

    def test_no_word_about_a_deposit_of_zero(self):
        self.assertNotIn("deposit", messages.for_rental(self.store, self.now, self.book("kids-helmet"), "booked"))

    def test_income_and_till(self):
        self.back("shoes,harness", "shoes=lost", method="cash")
        month = reports.month(self.store, "2026-10")
        self.assertEqual(month["by_kind"], {"deposit_kept_damage": 1500, "rental_fee": 1000})
        self.assertEqual(reports.till(self.store, "2026-10-05")["till_cents"], 1500)

    def test_export(self):
        self.back("rope", "rope=damaged", day="2026-10-06T12:00")
        self.assertEqual(exports.deposits(self.store, "2026-10").splitlines(), [
            "date;reference;member;type;account;vat;amount",
            "05.10.2026;R0001;M0001;deposit_held;1710;0;70,00",
            "06.10.2026;R0001;M0001;deposit_kept_late;4420;21;12,00",
            "06.10.2026;R0001;M0001;deposit_kept_damage;4830;0;24,50",
            "06.10.2026;R0001;M0001;deposit_returned;1710;0;-33,50",
            "TOTAL;;;;;;73,00",
        ])
        self.assertEqual(exports.rentals(self.store, "2026-10").splitlines()[-1], "TOTAL;;;;;;12,00")

    def test_a_refund_never_touches_it(self):
        number = self.book("rope")["id"]
        rentals.handover(self.store, self.now, number)
        self.assertEqual(ledger.balance(self.store, number), 1200)
        with self.assertRaises(HallError):
            refunds.give(self.store, self.now, number, 1300, "wet rope")
