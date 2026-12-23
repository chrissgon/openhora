import unittest

from tests.helpers import OfficeTest


class MessagesTest(OfficeTest):
    def mail(self, reference, kind):
        return self.text("2027-04-02T10:00", "mail", "--booking", reference, "--kind", kind)

    def test_the_confirmation_names_ship_and_money(self):
        text = self.mail(self.book(children=1), "confirmation")
        for part in ("TL00001", "Wendle Quay to Tarsk", "Wednesday, 14 April 2027, 9:00", "2 adults, 1 child", "€37.00", "Wednesday, 14 April 2027, 3:00"):
            self.assertIn(part, text)

    def test_every_kind_of_booking_has_its_own_terms(self):
        vehicle = self.book("2027-04-01T10:00", self.MORNING, 1, 0, "--vehicle", "car")
        self.assertIn("72 hours", self.mail(vehicle, "confirmation"))
        group = self.book("2027-03-01T10:00", self.MORNING, 12)
        self.assertIn("14 days", self.mail(group, "confirmation"))
        hotel = self.book("2027-04-01T10:00", self.MORNING, 1, 0, "--partner", "harbour-hotel")
        self.assertIn("Harbour Hotel Tarsk", self.mail(hotel, "confirmation"))
        island = self.book("2027-04-01T10:00", self.MORNING, 1, 0, "--resident")
        self.assertIn("until the ship leaves", self.mail(island, "confirmation"))

    def test_no_blank_stays_empty(self):
        reference = self.book()
        for kind in ("confirmation", "reminder", "reminder-short", "changed", "stopped"):
            self.assertNotIn("$", self.mail(reference, kind), kind)

    def test_cancelled_in_time(self):
        reference = self.book()
        self.run_json("2027-04-02T10:00", "cancel", "--booking", reference)
        text = self.mail(reference, "cancelled")
        self.assertIn("costs you nothing", text)
        self.assertIn("€29.60", text)

    def test_cancelled_late(self):
        reference = self.book()
        self.run_json("2027-04-14T07:00", "cancel", "--booking", reference)
        text = self.mail(reference, "cancelled")
        self.assertIn("We keep: €7.40", text)
        self.assertIn("You get back: €22.20", text)

    def test_the_ticket(self):
        text = self.text("2027-04-02T10:00", "ticket", "--booking", self.book())
        self.assertIn("15 minutes before", text)

    def test_the_day_ticket(self):
        text = self.text("2027-04-02T10:00", "day-ticket", "--adults", "2", "--children", "1")
        self.assertIn("Valid for 24 hours", text)
        self.assertIn("€85.00", text)

    def test_the_telephone(self):
        self.assertIn("press 3", self.text("2027-04-02T10:00", "phone-menu"))
        self.assertIn("six hours before the departure", self.text("2027-04-02T10:00", "phone-menu", "--key", "3"))
        self.assertIn("14 euros 80", self.text("2027-04-02T10:00", "phone-menu", "--key", "2"))


class RemindersTest(OfficeTest):
    def due(self, now, *more):
        return [r["booking"] for r in self.run_json(now, "reminders", *more)]

    def test_twelve_hours_before_free_cancellation_ends(self):
        reference = self.book()
        self.assertEqual(self.due("2027-04-13T14:59"), [])
        self.assertEqual(self.due("2027-04-13T15:00"), [reference])

    def test_with_a_vehicle_84_hours_before(self):
        reference = self.book("2027-04-01T10:00", self.MORNING, 1, 0, "--vehicle", "car")
        self.assertEqual(self.due("2027-04-10T20:59"), [])
        self.assertEqual(self.due("2027-04-10T21:00"), [reference])

    def test_only_once(self):
        self.book()
        self.assertEqual(len(self.due("2027-04-13T16:00", "--mark")), 1)
        self.assertEqual(self.due("2027-04-13T17:00"), [])

    def test_not_for_a_booking_of_this_morning(self):
        self.book("2027-04-13T18:00")
        self.assertEqual(self.due("2027-04-13T20:00"), [])


if __name__ == "__main__":
    unittest.main()
