"""Places in courses: booking, cancelling, and which gear a booking brings with it.

The rules are in ``docs/product/courses.md``. A climber on a course gets the gear of the course at the desk: the desk
makes a rental with ``--course-booking``, so that the pieces are counted and somebody notices when one stays away.
"""

from hall import courses, ledger, members
from hall.clock import age_on, days_between, parse_day
from hall.errors import BadInput, CourseFull, NotFound, WrongState
from hall.money import share_to_give

#: (days before the first evening, percent of the price that comes back). The first line that fits counts.
REFUND_STEPS = ((14, 100), (3, 50), (0, 0))


def get(store, number):
    found = store["course_bookings"].get(number)
    if found is None:
        raise NotFound(f"There is no course booking '{number}'")
    return found


def places_left(store, course):
    taken = [b for b in store["course_bookings"].values() if b["course"] == course.code and b["status"] == "booked"]
    return course.places - len(taken)


def book(store, clock, member_id, course_code, method="card"):
    member = members.get(store, member_id)
    course = courses.get(course_code)
    if clock.today > course.first_day:
        raise WrongState("This course has begun already")
    if age_on(parse_day(member["birth_date"]), course.first_day) < course.min_age:
        raise BadInput(f"This course is for climbers from {course.min_age} years")
    for other in store["course_bookings"].values():
        if other["member"] == member_id and other["course"] == course_code and other["status"] == "booked":
            raise WrongState("This member has a place in this course already")
    if places_left(store, course) < 1:
        raise CourseFull(f"{course.name} on {course.first_day.isoformat()} is full", course=course_code)
    number = store.next_id("B")
    store["course_bookings"][number] = {
        "id": number,
        "member": member_id,
        "course": course_code,
        "price_cents": course.price_cents,
        "status": "booked",
        "booked_at": clock.stamp(),
    }
    ledger.post(store, clock, "course_fee", course.price_cents, member_id, number, method)
    return store["course_bookings"][number]


def refund_percent(course, day):
    left = days_between(day, course.first_day)
    for from_days, percent in REFUND_STEPS:
        if left >= from_days:
            return percent
    return 0


def cancel(store, clock, number):
    booking = get(store, number)
    if booking["status"] != "booked":
        raise WrongState(f"Booking {number} is {booking['status']}")
    course = courses.get(booking["course"])
    back = share_to_give(booking["price_cents"], refund_percent(course, clock.today))
    booking["status"] = "cancelled"
    booking["cancelled_at"] = clock.stamp()
    booking["refund_cents"] = back
    ledger.post(store, clock, "refund", -back, booking["member"], number)
    return booking


def require_gear(store, number, member_id, items):
    """A rental can lean on a course booking only for the same member and only for gear of that course."""
    booking = get(store, number)
    if booking["member"] != member_id:
        raise BadInput("This course booking belongs to another member")
    if booking["status"] != "booked":
        raise WrongState(f"Booking {number} is {booking['status']}")
    allowed = courses.get(booking["course"]).gear
    for item in items:
        if item.code not in allowed:
            raise BadInput(f"{item.name} is not part of this course; rent it on its own")
