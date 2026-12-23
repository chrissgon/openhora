import datetime as dt

from hall import course_bookings, courses, members, waiting
from hall.errors import BadInput, CourseFull, NotFound, WrongState
from tests.helpers import HallCase, at


class Programme(HallCase):
    def test_the_weekday_of_each_course_fits_its_date(self):
        for course in courses.all_courses().values():
            with self.subTest(course=course.code):
                self.assertEqual(course.first_day.strftime("%A").lower(), course.weekday)

    def test_upcoming(self):
        found = courses.upcoming(dt.date(2026, 10, 1), level="first")
        self.assertEqual([c.code for c in found], ["C-TASTE-1010", "C-TOP-1012", "C-FERR-1024", "C-TOP-1109"])

    def test_last_day(self):
        self.assertEqual(courses.get("C-TOP-1012").last_day, dt.date(2026, 11, 2))
        with self.assertRaises(NotFound):
            courses.get("C-NONE")


class Places(HallCase):
    def test_a_booking_takes_the_price(self):
        booking = course_bookings.book(self.store, self.now, self.guest, "C-TOP-0914")
        self.assertEqual(self.kinds(booking["id"]), [("course_fee", 11800)])
        self.assertEqual(course_bookings.places_left(self.store, courses.get("C-TOP-0914")), 9)

    def test_rules_of_a_place(self):
        child = self.member("Pia Holm", "2014-02-11", "guest")
        with self.assertRaises(BadInput):
            course_bookings.book(self.store, self.now, child, "C-TOP-0914")
        course_bookings.book(self.store, self.now, self.guest, "C-TOP-0914")
        with self.assertRaises(WrongState):
            course_bookings.book(self.store, self.now, self.guest, "C-TOP-0914")
        with self.assertRaises(WrongState):
            course_bookings.book(self.store, at("2026-09-15"), self.month, "C-TOP-0914")

    def test_refund_steps(self):
        for day, percent in (("2026-08-31", 100), ("2026-09-01", 50), ("2026-09-11", 50), ("2026-09-12", 0)):
            with self.subTest(day=day):
                found = course_bookings.refund_percent(courses.get("C-TOP-0914"), dt.date.fromisoformat(day))
                self.assertEqual(found, percent)

    def test_cancel(self):
        number = course_bookings.book(self.store, self.now, self.guest, "C-TOP-0914")["id"]
        booking = course_bookings.cancel(self.store, at("2026-09-05"), number)
        self.assertEqual(booking["refund_cents"], 5900)
        with self.assertRaises(WrongState):
            course_bookings.cancel(self.store, at("2026-09-05"), number)


class Waiting(HallCase):
    def setUp(self):
        super().setUp()
        self.booked = []
        for n in range(8):
            number = self.member(f"Climber {n + 1}", "1995-01-01", "guest")
            self.booked.append(course_bookings.book(self.store, self.now, number, "C-FERR-1024")["id"])

    def test_full(self):
        with self.assertRaises(CourseFull):
            course_bookings.book(self.store, self.now, self.guest, "C-FERR-1024")

    def test_the_first_on_the_list_is_asked_first(self):
        waiting.join(self.store, self.now, self.month, "C-FERR-1024")
        second = waiting.join(self.store, self.now, self.guest, "C-FERR-1024")
        self.assertEqual(second["position"], 2)
        self.assertIsNone(waiting.next_up(self.store, "C-FERR-1024"))
        course_bookings.cancel(self.store, self.now, self.booked[0])
        self.assertEqual(waiting.next_up(self.store, "C-FERR-1024")["name"], "Ruben Pell")
        waiting.leave(self.store, self.month, "C-FERR-1024")
        self.assertEqual(waiting.next_up(self.store, "C-FERR-1024")["member"], self.guest)

    def test_no_list_while_there_are_places(self):
        with self.assertRaises(WrongState):
            waiting.join(self.store, self.now, self.guest, "C-TOP-0914")
        with self.assertRaises(WrongState):
            waiting.leave(self.store, self.guest, "C-FERR-1024")

    def test_an_annual_member_waits_like_everybody_else(self):
        waiting.join(self.store, self.now, self.guest, "C-FERR-1024")
        self.assertTrue(members.is_annual(members.get(self.store, self.annual)))
        self.assertEqual(waiting.join(self.store, self.now, self.annual, "C-FERR-1024")["position"], 2)
