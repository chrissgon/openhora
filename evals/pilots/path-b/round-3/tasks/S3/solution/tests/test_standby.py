import unittest

from tests.helpers import OfficeTest


class StandbyTest(OfficeTest):
    def setUp(self):
        super().setUp()
        for _ in range(5):
            self.last = self.book(sailing=self.ORRIN, adults=11)
        self.book(sailing=self.ORRIN, adults=5)

    def join(self, name, people, now="2027-04-05T10:00"):
        return self.run_json(now, "standby-join", "--sailing", self.ORRIN, "--name", name, "--phone", "555 01", "--people", str(people))

    def phone(self, now):
        return [e["name"] for e in self.run_json(now, "standby", "--sailing", self.ORRIN)["phone_now"]]

    def test_the_list_opens_when_free_cancellation_ends(self):
        self.assertEqual(self.join("Ada", 2)["opens_at"], "2027-04-14T06:30")

    def test_nobody_is_phoned_before_it_opens(self):
        self.join("Ada", 2)
        self.run_json("2027-04-06T10:00", "cancel", "--booking", self.last)
        self.assertEqual(self.phone("2027-04-14T06:29"), [])
        self.assertEqual(self.phone("2027-04-14T06:30"), ["Ada"])

    def test_in_the_order_in_which_they_came(self):
        self.join("Ada", 6)
        self.join("Bo", 6)
        self.join("Cy", 5)
        self.run_json("2027-04-06T10:00", "cancel", "--booking", self.last)
        self.assertEqual(self.phone("2027-04-14T10:00"), ["Ada", "Cy"])

    def test_nobody_when_the_ship_is_full_or_gone(self):
        self.join("Ada", 1)
        self.assertEqual(self.phone("2027-04-14T10:00"), [])
        self.run_json("2027-04-06T10:00", "cancel", "--booking", self.last)
        self.assertEqual(self.phone("2027-04-14T12:30"), [])

    def test_at_most_six(self):
        answer = self.run_json("2027-04-05T10:00", "standby-join", "--sailing", self.ORRIN, "--name", "x", "--phone", "1", "--people", "7", code=1)
        self.assertEqual(answer["error"], "not-allowed")


if __name__ == "__main__":
    unittest.main()
