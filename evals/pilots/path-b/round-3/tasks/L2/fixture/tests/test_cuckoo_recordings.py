import unittest
from datetime import date, datetime, timedelta

from stavewell.cuckoo.recordings import Recording, Recordings, may_record
from stavewell.errors import BadFile, NotAllowed, NotFound
from stavewell.members import Member
from stavewell.roles import Roles

TODAY = date(2026, 2, 20)
SENT = datetime(2026, 2, 20, 21, 15)

ADULT = Member("m1", "Ilse", "Hartog", "Alto", birth_year=1961)
CHILD = Member("m2", "Noor", "Hartog", "Soprano", birth_year=2012, guardian_email="ilse@choir.example")


def recording(member="m1", seconds=60):
    return Recording("rec1", member, "p1", seconds, SENT)


class Sending(unittest.TestCase):
    def setUp(self):
        self.book = Recordings(Roles("lead", {"dep"}))

    def test_a_child_needs_a_noted_agreement(self):
        self.assertFalse(may_record(CHILD, TODAY))
        with self.assertRaises(NotAllowed):
            self.book.send(recording("m2"), CHILD, TODAY)
        agreed = Member("m2", "Noor", "Hartog", "Soprano", birth_year=2012, recording_consent_on=TODAY)
        self.book.send(recording("m2"), agreed, TODAY)

    def test_only_your_own_and_not_too_long(self):
        with self.assertRaises(NotAllowed):
            self.book.send(recording("m2"), ADULT, TODAY)
        with self.assertRaises(BadFile):
            self.book.send(recording(seconds=361), ADULT, TODAY)


class Hearing(unittest.TestCase):
    def setUp(self):
        self.book = Recordings(Roles("lead", {"dep"}, treasurer="money"))
        self.book.send(recording(), ADULT, TODAY)

    def test_who_can_hear(self):
        heard = {who: self.book.may_hear("rec1", who) for who in ("m1", "lead", "dep", "m3", "money")}
        self.assertEqual(heard, {"m1": True, "lead": True, "dep": True, "m3": False, "money": False})

    def test_gone_after_forty_five_days_but_the_comment_stays(self):
        self.book.comment("rec1", "lead", " Breathe before bar 12. ")
        self.assertEqual(self.book.clean_up(SENT + timedelta(days=44, hours=23)), [])
        self.assertEqual(self.book.clean_up(SENT + timedelta(days=45)), ["rec1"])
        with self.assertRaises(NotFound):
            self.book.hear("rec1", "m1")
        self.assertEqual(self.book._get("rec1").comment, "Breathe before bar 12.")

    def test_only_the_singer_deletes(self):
        with self.assertRaises(NotAllowed):
            self.book.delete("rec1", "lead")
        self.book.delete("rec1", "m1")

    def test_a_singer_does_not_comment(self):
        with self.assertRaises(NotAllowed):
            self.book.comment("rec1", "m3", "Nice")


if __name__ == "__main__":
    unittest.main()
