"""What concerns the ship and not the ticket: passenger list, dangerous goods, sailings that do not take place."""

import unittest

from tests.helpers import OfficeTest


class PassengerListTest(OfficeTest):
    def test_it_closes_four_hours_before(self):
        self.book(children=1)
        found = self.run_json("2027-04-14T04:59", "passenger-list", "--sailing", self.MORNING)
        self.assertEqual((found["people"], found["closed"], found["closes_at"]), (3, False, "2027-04-14T05:00"))
        self.assertTrue(self.run_json("2027-04-14T05:00", "passenger-list", "--sailing", self.MORNING)["closed"])


class GoodsTest(OfficeTest):
    def announce(self, now, reference, kind="gas", code=0):
        return self.run_json(now, "goods", "--booking", reference, "--kind", kind, "--kilos", "11", code=code)

    def test_24_hours_before(self):
        self.announce("2027-04-13T09:00", self.book())
        self.assertEqual(self.announce("2027-04-13T09:01", self.book(), code=1)["error"], "too-late")

    def test_it_stands_on_the_list(self):
        self.announce("2027-04-10T09:00", self.book())
        self.assertEqual(self.run_json("2027-04-14T04:00", "passenger-list", "--sailing", self.MORNING)["goods"][0]["kind"], "gas")

    def test_fireworks_stay_on_land(self):
        self.assertEqual(self.announce("2027-04-10T09:00", self.book(), "fireworks", code=1)["error"], "not-allowed")


class StoppedTest(OfficeTest):
    def test_everybody_gets_everything_back(self):
        one, two = self.book(), self.book("2027-04-01T10:00", self.MORNING, 1, 0, "--vehicle", "van")
        found = self.run_json("2027-04-14T08:30", "stop-sailing", "--sailing", self.MORNING, "--reason", "fog")
        self.assertEqual((found["bookings"], found["refund_cents"]), ([one, two], 2960 + 1480 + 5800))
        self.assertIn("€29.60", self.text("2027-04-14T08:31", "mail", "--booking", one, "--kind", "stopped"))

    def test_an_hour_late(self):
        reference = self.book()
        self.assertEqual(self.run_json("2027-04-14T09:30", "late-ship", "--booking", reference, "--minutes", "59", code=1)["error"], "not-allowed")
        self.assertEqual(self.run_json("2027-04-14T10:00", "late-ship", "--booking", reference, "--minutes", "60")["refund_cents"], 2960)


if __name__ == "__main__":
    unittest.main()
