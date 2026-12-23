import unittest

from tests.helpers import OfficeTest


class ChangesTest(OfficeTest):
    def change(self, now, reference, sailing=None, code=0):
        return self.run_json(now, "change", "--booking", reference, "--sailing", sailing or self.NEXT_DAY, code=code)

    def test_another_day(self):
        found = self.change("2027-04-10T09:00", self.book())
        self.assertEqual(found["sailing"], self.NEXT_DAY)
        self.assertEqual(found["changes"][0]["from"], self.MORNING)

    def test_as_long_as_a_cancellation_is_free(self):
        self.change("2027-04-14T03:00", self.book())
        self.assertEqual(self.change("2027-04-14T03:01", self.book(), code=1)["error"], "too-late")

    def test_an_islander_has_the_same_limit(self):
        self.change("2027-04-14T03:00", self.book("2027-04-01T10:00", self.MORNING, 1, 0, "--resident"))
        reference = self.book("2027-04-01T10:00", self.MORNING, 1, 0, "--resident")
        self.assertEqual(self.change("2027-04-14T03:01", reference, code=1)["error"], "too-late")

    def test_the_hotel_has_its_contract(self):
        reference = self.book("2027-04-01T10:00", self.MORNING, 1, 0, "--partner", "harbour-hotel")
        self.assertEqual(self.change("2027-04-13T09:01", reference, code=1)["error"], "too-late")

    def test_a_vehicle(self):
        reference = self.book("2027-04-01T10:00", self.MORNING, 1, 0, "--vehicle", "car")
        self.assertEqual(self.change("2027-04-11T09:01", reference, code=1)["error"], "too-late")
        self.change("2027-04-11T09:00", reference)

    def test_not_to_another_island(self):
        self.assertEqual(self.change("2027-04-10T09:00", self.book(), self.ORRIN, code=1)["error"], "not-allowed")

    def test_the_new_departure_counts_afterwards(self):
        reference = self.book()
        self.change("2027-04-10T09:00", reference)
        found = self.run_json("2027-04-14T08:00", "cancel-quote", "--booking", reference)
        self.assertTrue(found["free"])

    def test_a_cancelled_booking_stays_cancelled(self):
        reference = self.book()
        self.run_json("2027-04-02T10:00", "cancel", "--booking", reference)
        self.assertEqual(self.change("2027-04-02T10:01", reference, code=1)["error"], "not-allowed")

    def test_no_room_on_the_other_ship(self):
        for _ in range(5):
            self.book(sailing="ORRIN-OUT-20270415-1230", adults=11)
        reference = self.book(sailing=self.ORRIN, adults=6)
        self.assertEqual(self.change("2027-04-10T09:00", reference, "ORRIN-OUT-20270415-1230", code=1)["error"], "no-room")


if __name__ == "__main__":
    unittest.main()
