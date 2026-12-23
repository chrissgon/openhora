import unittest

from tests.helpers import OfficeTest


class BookingsTest(OfficeTest):
    def test_a_booking_has_a_number_and_a_total(self):
        found = self.run_json("2027-04-01T10:00", "show", "--booking", self.book(children=1))
        self.assertEqual((found["reference"], found["total_cents"], found["state"]), ("TL00001", 3700, "booked"))

    def test_numbers_are_never_used_twice(self):
        first = self.book()
        self.run_json("2027-04-02T10:00", "cancel", "--booking", first)
        self.assertEqual(self.book(), "TL00002")

    def test_the_number_may_be_typed_in_small_letters(self):
        self.book()
        self.assertEqual(self.run_json("2027-04-01T10:00", "show", "--booking", "tl00001")["reference"], "TL00001")

    def test_an_unknown_number(self):
        self.assertEqual(self.run_json("2027-04-01T10:00", "show", "--booking", "TL99999", code=1)["error"], "not-found")

    def test_a_ship_that_has_left(self):
        answer = self.run_json("2027-04-14T09:00", "book", "--sailing", self.MORNING, "--name", "x", "--email", "x@post.example", "--adults", "1", code=1)
        self.assertEqual(answer["error"], "too-late")

    def test_the_ship_is_full(self):
        for _ in range(5):
            self.book(sailing=self.ORRIN, adults=11)
        answer = self.run_json("2027-04-01T10:00", "book", "--sailing", self.ORRIN, "--name", "x", "--email", "x@post.example", "--adults", "6", code=1)
        self.assertEqual(answer["error"], "no-room")
        self.book(sailing=self.ORRIN, adults=5)

    def test_seats_come_back_after_a_cancellation(self):
        for _ in range(5):
            last = self.book(sailing=self.ORRIN, adults=11)
        self.run_json("2027-04-02T10:00", "cancel", "--booking", last)
        self.book(sailing=self.ORRIN, adults=11)

    def test_fourteen_cars(self):
        for _ in range(14):
            self.book("2027-04-01T10:00", self.MORNING, 1, 0, "--vehicle", "car")
        answer = self.run_json("2027-04-01T10:00", "book", "--sailing", self.MORNING, "--name", "x", "--email", "x@post.example", "--adults", "1", "--vehicle", "van", code=1)
        self.assertEqual(answer["error"], "no-room")

    def test_a_partner_needs_a_contract(self):
        answer = self.run_json("2027-04-01T10:00", "book", "--sailing", self.MORNING, "--name", "x", "--email", "x@post.example", "--adults", "1", "--partner", "somebody", code=1)
        self.assertEqual(answer["error"], "not-found")


if __name__ == "__main__":
    unittest.main()
