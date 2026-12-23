import unittest
from datetime import date, datetime, time

from stavewell import attendance, letters, library, members, plans, rehearsals, roles, seating
from stavewell.errors import Conflict, NotAllowed, PlanLimit

TODAY = date(2026, 2, 20)


def member(number, part="Alto", **more):
    return members.Member(f"m{number}", f"Name{number}", "Teller", part, **more)


class MemberListTest(unittest.TestCase):
    def test_leave_does_not_count(self):
        book = members.MemberList(plans.Plan(plans.SMALL), [member(n) for n in range(20)])
        with self.assertRaises(PlanLimit):
            book.add(member(20))
        book.add(member(21, status=members.ON_LEAVE))
        with self.assertRaises(PlanLimit):
            book.set_status("m21", members.ACTIVE)
        book.set_status("m0", members.LEFT)
        book.set_status("m21", members.ACTIVE)

    def test_a_child_is_never_written_to(self):
        child = member(1, birth_year=2011, email="child@home.example", guardian_email="parent@home.example")
        self.assertEqual(child.address(TODAY), "parent@home.example")
        self.assertEqual(child.shown_name(TODAY), "Name1 T.")

    def test_only_the_leader_notes_an_agreement(self):
        book = members.MemberList(plans.Plan(plans.SMALL), [member(1, birth_year=2014)])
        with self.assertRaises(NotAllowed):
            book.note_recording_consent("m1", TODAY, by_leader=False)
        self.assertEqual(book.note_recording_consent("m1", TODAY, by_leader=True).recording_consent_on, TODAY)


class RolesTest(unittest.TestCase):
    def test_two_deputies(self):
        choir = roles.Roles("a", {"b", "c"})
        with self.assertRaises(PlanLimit):
            choir.add_deputy("d")
        choir.remove_deputy("b")
        choir.add_deputy("d")
        self.assertTrue(choir.may("d", "upload-track"))
        self.assertFalse(choir.may("d", "change-plan"))

    def test_handing_over(self):
        choir = roles.Roles("a", {"b"})
        choir.hand_over("b")
        self.assertTrue(choir.may("b", "change-plan"))
        self.assertFalse(choir.may("a", "upload-track"))


class RehearsalTest(unittest.TestCase):
    def setUp(self):
        days = rehearsals.weekly(date(2026, 3, 4), date(2026, 4, 15), time(19, 30), 120, "Parish room", [date(2026, 4, 8)])
        self.plan = rehearsals.Plan(days, concert=date(2026, 4, 18))

    def test_holidays_are_left_out(self):
        self.assertEqual(self.plan.left_before_concert(date(2026, 3, 1)), 6)
        self.plan.cancel("r-2026-03-11", "The heating")
        self.assertEqual(self.plan.left_before_concert(date(2026, 3, 1)), 5)

    def test_time_for_a_piece(self):
        for index, rehearsal in enumerate(self.plan):
            rehearsal.piece_ids = ["x", "y"] if index % 2 else ["x"]
        self.assertEqual(self.plan.minutes_for("y", date(2026, 3, 1)), 180)

    def test_no_reminder_at_night(self):
        late = rehearsals.Rehearsal("r", datetime(2026, 3, 4, 22, 0))
        self.assertEqual(rehearsals.reminder_time(late), datetime(2026, 3, 3, 20, 30))


class AttendanceTest(unittest.TestCase):
    def test_counting(self):
        book = attendance.Book([attendance.Mark("r1", "m1", "present"), attendance.Mark("r1", "m2", "excused")])
        book.set(attendance.Mark("r1", "m1", "missing"))
        self.assertEqual(attendance.summary_line(book.count("r1")), "0 present, 1 excused, 1 missing")
        self.assertEqual(book.thin_parts("r1", [member(1, "Alto"), member(2, "Bass")]), ["Bass"])
        self.assertIsNone(book.share("m3", ["r1"]))


class LibraryTest(unittest.TestCase):
    def test_lending(self):
        shelf = library.Library([library.Piece("p1", "Evening Hymn", "A. Marrable", copies=3, minutes=4)])
        shelf.lend("p1", 2, "m1")
        with self.assertRaises(Conflict):
            shelf.lend("p1", 2, "m2")
        self.assertEqual(shelf.with_member("m1"), [("Evening Hymn", 2)])
        self.assertEqual(shelf.get("p1").in_cupboard, 2)
        self.assertEqual(len(shelf.search("marrable evening")), 1)


class SeatingTest(unittest.TestCase):
    def test_everybody_has_a_place(self):
        people = [seating.Singer(f"s{n}", ("Soprano", "Alto", "Bass")[n % 3], 150 + n) for n in range(23)]
        rows = seating.arrange(people, widest=8)
        self.assertEqual([len(row) for row in rows], [7, 8, 8])
        self.assertEqual(sorted(s.id for row in rows for s in row), sorted(s.id for s in people))


class LettersTest(unittest.TestCase):
    def test_the_second_trial_mail_names_the_day(self):
        self.assertIn("3 March 2026", letters.trial_mail("Ilse", date(2026, 2, 1), 24))


if __name__ == "__main__":
    unittest.main()
