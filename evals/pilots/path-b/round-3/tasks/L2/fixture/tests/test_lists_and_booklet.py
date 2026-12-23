import unittest
from datetime import date, datetime

from stavewell import attendance, booklet, import_list, leaving, library, rehearsals
from stavewell.members import Member

TODAY = date(2026, 2, 20)


class Pasting(unittest.TestCase):
    def one(self, line, parts=("Soprano", "Alto", "Tenor", "Bass")):
        return import_list.read(line, parts)[0]

    def test_the_form_in_the_help(self):
        row = self.one("Ilse, Hartog, Alto, ilse@home.example")
        self.assertEqual((row.member.first_name, row.member.surname, row.member.part, row.member.email),
                         ("Ilse", "Hartog", "Alto", "ilse@home.example"))

    def test_the_forms_in_real_life(self):
        self.assertEqual(self.one("Jan Peter Mulder; ten.").member.first_name, "Jan Peter")
        self.assertEqual(self.one("Bas\tKruse\tB").member.part, "Bass")
        self.assertEqual(self.one("Ilse Hartog, sop. 1", ("Soprano 1", "Soprano 2")).member.part, "Soprano 1")

    def test_two_parts_are_a_question(self):
        row = self.one("Ilse Hartog, Alto 1/2")
        self.assertIsNone(row.member)
        self.assertEqual(row.choices, ["Alto 1", "Alto 2"])

    def test_nothing_is_guessed(self):
        self.assertIn("Which voice part", self.one("Ilse Hartog").problem)
        self.assertIn("surname", self.one("Ilse, alto").problem)

    def test_line_numbers_are_those_of_the_paste(self):
        rows = import_list.read("Ilse Hartog, alto\n\nIlse Hartog, alto")
        self.assertEqual([row.number for row in rows], [1, 3])
        self.assertEqual(import_list.doubles(rows), [(3, "also on line 1")])


class BookletTest(unittest.TestCase):
    def setUp(self):
        self.people = [
            Member("1", "Ilse", "Hartog", "Alto", birth_year=1961),
            Member("2", "Noor", "Hartog", "Soprano", birth_year=2013),
        ]
        pieces = [library.Piece("a", "Evening Hymn", "A. Marrable", minutes=4), library.Piece("b", "The Ferry", minutes=6)]
        self.booklet = booklet.Booklet("Spring", date(2026, 5, 9), "Parish hall", "Ingrid Solbakk", pieces, 1, ["the caretaker", "Olle"])

    def test_a_child_has_no_surname(self):
        text = booklet.as_text(self.booklet, self.people, TODAY)
        self.assertIn("Noor H.", text)
        self.assertNotIn("Noor Hartog", text)
        self.assertIn("Our thanks to the caretaker and Olle", text)

    def test_length(self):
        self.assertEqual(booklet.length_line(self.booklet), "About 30 minutes, with an interval")
        self.booklet.pieces[0].minutes = None
        self.assertEqual(booklet.length_line(self.booklet), "")


class Leaving(unittest.TestCase):
    def test_an_unpaid_invoice(self):
        due = date(2026, 1, 10)
        self.assertEqual(leaving.letter_for_unpaid(due, date(2026, 1, 17)), 1)
        self.assertIsNone(leaving.letter_for_unpaid(due, date(2026, 1, 18)))
        self.assertEqual(leaving.state_of_unpaid(due, date(2026, 2, 23)), leaving.OPEN)
        self.assertEqual(leaving.state_of_unpaid(due, date(2026, 2, 24)), leaving.READ_ONLY)
        self.assertEqual(leaving.state_of_unpaid(due, date(2026, 7, 9)), leaving.MAY_BE_DELETED)

    def test_tables(self):
        people = [Member("1", "Ilse", "Hartog", "Alto")]
        plan = [rehearsals.Rehearsal("r1", datetime(2026, 3, 4, 19, 30))]
        book = attendance.Book([attendance.Mark("r1", "1", "present")])
        self.assertEqual(leaving.attendance_as_table(book, people, plan).splitlines()[1], "Ilse Hartog,Alto,present")
        self.assertIn("Ilse,Hartog,Alto,active", leaving.members_as_table(people))
        self.assertIn("Evening Hymn", leaving.library_as_table(library.Library([library.Piece("a", "Evening Hymn")])))


if __name__ == "__main__":
    unittest.main()
