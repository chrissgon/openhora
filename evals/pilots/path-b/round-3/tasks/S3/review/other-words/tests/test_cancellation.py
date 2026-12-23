import unittest

from tests.helpers import OfficeTest


class PassengerTest(OfficeTest):
    """Two adults to Tarsk, 29.60 euros, Wednesday, 14 April, 9:00."""

    def quote(self, now, reference):
        found = self.run_json(now, "cancel-quote", "--booking", reference)
        return found["free"], found["kept_cents"], found["refund_cents"]

    def test_long_before(self):
        self.assertEqual(self.quote("2027-04-02T10:00", self.book()), (True, 0, 2960))

    def test_exactly_six_hours_before_is_still_free(self):
        self.assertEqual(self.quote("2027-04-14T03:00", self.book()), (True, 0, 2960))

    def test_a_minute_later_a_quarter_is_kept(self):
        self.assertEqual(self.quote("2027-04-14T03:01", self.book()), (False, 740, 2220))

    def test_until_the_ship_leaves(self):
        self.assertEqual(self.quote("2027-04-14T08:59", self.book()), (False, 740, 2220))

    def test_when_the_ship_has_left(self):
        reference = self.book()
        self.assertEqual(self.run_json("2027-04-14T09:00", "cancel-quote", "--booking", reference, code=1)["error"], "too-late")

    def test_what_we_keep_is_rounded_down(self):
        self.assertEqual(self.quote("2027-04-14T07:00", self.book(children=1)), (False, 920, 2780))

    def test_never_more_than_twenty_euros(self):
        # 5 adults and a bicycle: 78.00, a quarter is 19.50. 7 adults: 103.60, a quarter would be 25.90.
        self.assertEqual(self.quote("2027-04-14T07:00", self.book("2027-04-01T10:00", None, 5, 0, "--bikes", "1")), (False, 1950, 5850))
        self.assertEqual(self.quote("2027-04-14T07:00", self.book(adults=7)), (False, 2000, 8360))

    def test_it_does_not_matter_when_somebody_booked(self):
        for booked in ("2027-03-02T10:00", "2027-05-04T10:00"):
            reference = self.book(booked, "TARSK-OUT-20270512-0900")
            self.assertEqual(self.quote("2027-05-12T03:00", reference), (True, 0, 2960))
            self.assertEqual(self.quote("2027-05-12T03:01", reference), (False, 740, 2220))

    def test_a_quote_changes_nothing(self):
        reference = self.book()
        self.quote("2027-04-14T07:00", reference)
        self.assertEqual(self.run_json("2027-04-14T07:00", "show", "--booking", reference)["state"], "booked")

    def test_a_booking_is_cancelled_once(self):
        reference = self.book()
        self.run_json("2027-04-02T10:00", "cancel", "--booking", reference)
        self.assertEqual(self.run_json("2027-04-02T10:01", "cancel", "--booking", reference, code=1)["error"], "not-allowed")


class OthersTest(OfficeTest):
    """Everybody who does not fall under the rule for passengers."""

    def quote(self, now, reference):
        found = self.run_json(now, "cancel-quote", "--booking", reference)
        return found["free"], found["kept_cents"]

    def test_a_vehicle_has_72_hours(self):
        reference = self.book("2027-04-01T10:00", self.MORNING, 2, 0, "--vehicle", "car")
        self.assertEqual(self.quote("2027-04-11T09:00", reference), (True, 0))
        self.assertEqual(self.quote("2027-04-11T09:01", reference), (False, 3580))

    def test_the_limit_of_twenty_euros_is_not_for_vehicles(self):
        reference = self.book("2027-04-01T10:00", self.MORNING, 7, 0, "--vehicle", "car")
        self.assertEqual(self.quote("2027-04-14T07:00", reference), (False, 7280))

    def test_a_group_has_14_days(self):
        reference = self.book("2027-03-01T10:00", self.MORNING, 12)
        self.assertEqual(self.quote("2027-03-31T09:00", reference), (True, 0))
        self.assertEqual(self.quote("2027-03-31T09:01", reference), (False, 7080))

    def test_islanders_pay_nothing(self):
        reference = self.book("2027-04-01T10:00", self.MORNING, 2, 0, "--resident")
        self.assertEqual(self.quote("2027-04-14T08:59", reference)[1], 0)

    def test_the_hotel_has_its_contract(self):
        reference = self.book("2027-04-01T10:00", self.MORNING, 2, 0, "--partner", "harbour-hotel")
        self.assertEqual(self.quote("2027-04-13T09:00", reference), (True, 0))
        self.assertEqual(self.quote("2027-04-13T09:01", reference), (False, 1480))

    def test_the_field_school_has_its_contract(self):
        reference = self.book("2027-04-01T10:00", self.MORNING, 10, 0, "--partner", "orrin-field-school")
        self.assertEqual(self.quote("2027-04-10T09:00", reference), (True, 0))
        self.assertEqual(self.quote("2027-04-10T09:01", reference), (False, 4440))


if __name__ == "__main__":
    unittest.main()
