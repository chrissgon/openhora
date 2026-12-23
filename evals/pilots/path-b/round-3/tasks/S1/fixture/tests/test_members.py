import datetime as dt

from hall import members, waivers
from hall.errors import BadInput, NotFound, WaiverMissing
from tests.helpers import HallCase, at


class Members(HallCase):
    def test_numbers_count_up(self):
        self.assertEqual([self.guest, self.month, self.annual], ["M0001", "M0002", "M0003"])

    def test_kinds(self):
        self.assertTrue(members.is_annual(members.get(self.store, self.annual)))
        self.assertFalse(members.is_annual(members.get(self.store, self.month)))
        with self.assertRaises(BadInput):
            members.add(self.store, self.now, "Kit Vale", "1990-01-01", "gold")

    def test_a_guest_becomes_an_annual_member(self):
        members.change_kind(self.store, self.guest, "annual")
        self.assertTrue(members.is_annual(members.get(self.store, self.guest)))

    def test_bad_records(self):
        with self.assertRaises(BadInput):
            members.add(self.store, self.now, "  ", "1990-01-01", "guest")
        with self.assertRaises(BadInput):
            members.add(self.store, self.now, "Kit Vale", "2027-01-01", "guest")
        with self.assertRaises(NotFound):
            members.get(self.store, "M0999")

    def test_a_young_climber_needs_a_guardian(self):
        child = members.add(self.store, self.now, "Pia Holm", "2014-02-11", "guest")
        day = dt.date(2026, 7, 14)
        self.assertFalse(members.may_rent_alone(child, day))
        members.set_guardian(self.store, child["id"], self.guest)
        self.assertTrue(members.may_rent_alone(child, day))
        with self.assertRaises(BadInput):
            members.set_guardian(self.store, child["id"], child["id"])


class Waivers(HallCase):
    def test_a_waiver_holds_for_a_year(self):
        self.assertEqual(waivers.valid_until(self.store, self.guest), "2027-07-13")
        waivers.require(self.store, self.guest, dt.date(2027, 7, 13))
        with self.assertRaises(WaiverMissing):
            waivers.require(self.store, self.guest, dt.date(2027, 7, 14))

    def test_nobody_climbs_without_one(self):
        new = members.add(self.store, self.now, "Kit Vale", "1990-01-01", "guest")["id"]
        with self.assertRaises(WaiverMissing):
            waivers.require(self.store, new, self.now.today)
        waivers.sign(self.store, at("2026-07-20"), new)
        waivers.require(self.store, new, dt.date(2026, 7, 20))
