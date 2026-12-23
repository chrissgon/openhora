from hall import course_bookings, exports, ledger, rentals, reports, vouchers
from hall.errors import BadInput
from tests.helpers import HallCase, at


class Exports(HallCase):
    def setUp(self):
        super().setUp()
        self.first = rentals.rent(self.store, self.now, self.guest, "shoes,rope", "2026-07-14", 1)["id"]
        rentals.handover(self.store, self.now, self.first)
        self.place = course_bookings.book(self.store, self.now, self.month, "C-TOP-0914")["id"]
        vouchers.issue(self.store, self.now, 5000)
        rentals.give_in(self.store, at("2026-08-01T11:00"), self.first)

    def test_rentals(self):
        self.assertEqual(exports.rentals(self.store, "2026-07").splitlines(), [
            "date;reference;member;type;account;vat;amount",
            "14.07.2026;R0001;M0001;rental_fee;4410;21;17,00",
            "TOTAL;;;;;;17,00",
        ])
        self.assertIn("01.08.2026;R0001;M0001;late_fee;4420;21;238,00", exports.rentals(self.store, "2026-08"))

    def test_courses_and_vouchers(self):
        self.assertIn("14.07.2026;B0001;M0002;course_fee;4310;9;118,00", exports.courses(self.store, "2026-07"))
        self.assertIn("14.07.2026;V0001;;voucher_sale;1720;0;50,00", exports.vouchers(self.store, "2026-07"))

    def test_a_refund_goes_to_the_account_of_its_fee(self):
        course_bookings.cancel(self.store, self.now, self.place)
        lines = exports.courses(self.store, "2026-07").splitlines()
        self.assertEqual(lines[-2], "14.07.2026;B0001;M0002;refund;4310;9;-118,00")
        self.assertEqual(lines[-1], "TOTAL;;;;;;0,00")

    def test_a_month_without_lines_still_has_both_ends(self):
        self.assertEqual(len(exports.rentals(self.store, "2026-05").splitlines()), 2)

    def test_no_name_leaves_the_hall(self):
        for text in (exports.rentals(self.store, "2026-07"), exports.courses(self.store, "2026-07")):
            self.assertNotIn("Holm", text)
            self.assertNotIn("Pell", text)


class Reports(HallCase):
    def test_month(self):
        code = vouchers.issue(self.store, self.now, 5000)["id"]
        number = rentals.rent(self.store, self.now, self.guest, "crashpad,shoes", "2026-07-14", 1, voucher=code)["id"]
        rentals.handover(self.store, self.now, number)
        rentals.give_in(self.store, at("2026-07-15T11:00"), number)
        found = reports.month(self.store, "2026-07")
        self.assertEqual(found["by_kind"], {"late_fee": 1900, "voucher_sale": 5000})
        self.assertEqual(found["revenue_cents"], 6900)
        self.assertEqual(found["items_out"], {"crashpad": 1, "shoes": 1})

    def test_till_counts_cash_only(self):
        rentals.rent(self.store, self.now, self.guest, "shoes", "2026-07-14", 1, method="cash")
        rentals.rent(self.store, self.now, self.month, "rope", "2026-07-14", 1)
        found = reports.till(self.store, "2026-07-14")
        self.assertEqual((found["till_cents"], found["lines"]), (500, 1))
        self.assertEqual(reports.till(self.store, "2026-07-15")["till_cents"], 0)

    def test_overdue(self):
        for member, items in ((self.guest, "shoes"), (self.month, "rope")):
            number = rentals.rent(self.store, self.now, member, items, "2026-07-14", 1)["id"]
            rentals.handover(self.store, self.now, number)
        self.assertEqual(reports.overdue(self.store, self.now), [])
        found = reports.overdue(self.store, at("2026-07-17T10:00"))
        self.assertEqual([(entry["rental"], entry["late_days"]) for entry in found], [("R0001", 3), ("R0002", 3)])


class Ledger(HallCase):
    def test_lines_of_a_month_and_a_booking(self):
        ledger.post(self.store, at("2026-07-31T21:00"), "late_fee", 500, self.guest, "R0001")
        ledger.post(self.store, at("2026-08-01T09:00"), "late_fee", 700, self.guest, "R0002")
        self.assertEqual([e["id"] for e in ledger.lines(self.store, month="2026-08")], ["L0002"])
        self.assertEqual(ledger.balance(self.store, "R0001"), 500)

    def test_unknown_kind_or_method(self):
        with self.assertRaises(BadInput):
            ledger.post(self.store, self.now, "tip", 500, self.guest, "R0001")
        with self.assertRaises(BadInput):
            ledger.post(self.store, self.now, "late_fee", 500, self.guest, "R0001", "cheque")

    def test_nothing_is_written_for_zero(self):
        self.assertIsNone(ledger.post(self.store, self.now, "late_fee", 0, self.guest, "R0001"))
        self.assertEqual(self.store["ledger"], [])
