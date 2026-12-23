import datetime as dt

from hall import members, passes
from hall.errors import BadInput, WrongState
from tests.helpers import HallCase, at


class Prices(HallCase):
    def test_age_groups(self):
        for born, group in (("2012-07-15", "child"), ("2012-07-14", "youth"), ("2008-07-14", "adult"),
                            ("1961-07-15", "adult"), ("1961-07-14", "senior")):
            with self.subTest(born=born):
                self.assertEqual(passes.age_group({"birth_date": born}, dt.date(2026, 7, 14)), group)

    def test_no_month_pass_for_children(self):
        child = members.add(self.store, self.now, "Pia Holm", "2014-02-11", "guest")
        with self.assertRaises(BadInput):
            passes.price(child, "month", self.now.today)
        self.assertEqual(passes.price(child, "single", self.now.today), 700)


class Buying(HallCase):
    def test_an_annual_pass_makes_an_annual_member(self):
        held = passes.buy(self.store, self.now, self.guest, "annual")
        self.assertEqual((held["until"], held["price_cents"]), ("2027-07-13", 46800))
        self.assertEqual(members.get(self.store, self.guest)["kind"], "annual")

    def test_a_month_ends_the_day_before(self):
        for first, last in (("2026-03-14", "2026-04-13"), ("2026-12-01", "2026-12-31"), ("2027-01-31", "2027-02-27")):
            with self.subTest(first=first):
                self.assertEqual(passes.one_month_later(dt.date.fromisoformat(first)).isoformat(), last)

    def test_a_second_month_begins_after_the_first(self):
        passes.buy(self.store, self.now, self.guest, "month")
        held = passes.buy(self.store, at("2026-08-01"), self.guest, "month")
        self.assertEqual(held["until"], "2026-09-13")

    def test_cards_add_up(self):
        passes.buy(self.store, self.now, self.guest, "card")
        self.assertEqual(passes.buy(self.store, self.now, self.guest, "card")["entries"], 20)
        self.assertEqual(members.get(self.store, self.guest)["kind"], "guest")


class Entering(HallCase):
    def test_ten_times(self):
        passes.buy(self.store, self.now, self.guest, "card")
        for left in range(9, -1, -1):
            self.assertEqual(passes.enter(self.store, self.now, self.guest)["entries"], left)
        with self.assertRaises(WrongState):
            passes.enter(self.store, self.now, self.guest)

    def test_no_pass_or_an_old_one(self):
        with self.assertRaises(WrongState):
            passes.enter(self.store, self.now, self.guest)
        passes.buy(self.store, self.now, self.guest, "month")
        with self.assertRaises(WrongState):
            passes.enter(self.store, at("2026-08-14"), self.guest)

    def test_pause(self):
        passes.buy(self.store, self.now, self.guest, "annual")
        held = passes.pause(self.store, self.now, self.guest, "2026-08-01", 30)
        self.assertEqual((held["pause_until"], held["until"]), ("2026-08-30", "2027-08-12"))
        with self.assertRaises(WrongState):
            passes.enter(self.store, at("2026-08-15"), self.guest)
        passes.enter(self.store, at("2026-08-31"), self.guest)
        with self.assertRaises(WrongState):
            passes.pause(self.store, self.now, self.guest, "2026-10-01", 14)

    def test_a_pause_has_limits(self):
        passes.buy(self.store, self.now, self.guest, "annual")
        for days in (13, 91):
            with self.subTest(days=days), self.assertRaises(BadInput):
                passes.pause(self.store, self.now, self.guest, "2026-08-01", days)
        passes.buy(self.store, self.now, self.month, "month")
        with self.assertRaises(WrongState):
            passes.pause(self.store, self.now, self.month, "2026-08-01", 30)

    def test_the_morning_after(self):
        passes.buy(self.store, self.now, self.guest, "month")
        self.assertEqual(passes.end_passes(self.store, at("2026-08-13")), {"ended": []})
        self.assertEqual(passes.end_passes(self.store, at("2026-08-14")), {"ended": [self.guest]})
        self.assertEqual(members.get(self.store, self.guest)["kind"], "guest")
