"""The waiting list of full courses.

Whoever is first on the list is asked first. The desk phones; the application only keeps the order and takes a name
off the list once the climber has a place or no longer wants one.
"""

from hall import course_bookings, courses, members
from hall.errors import WrongState


def join(store, clock, member_id, course_code):
    members.get(store, member_id)
    course = courses.get(course_code)
    if course_bookings.places_left(store, course) > 0:
        raise WrongState("The course still has places; book one instead")
    if any(e["member"] == member_id and e["course"] == course_code for e in store["waiting"]):
        raise WrongState("This member is on the list already")
    entry = {"member": member_id, "course": course_code, "since": clock.stamp()}
    store["waiting"].append(entry)
    return dict(entry, position=position(store, member_id, course_code))


def queue(store, course_code):
    courses.get(course_code)
    return [e for e in store["waiting"] if e["course"] == course_code]


def position(store, member_id, course_code):
    for number, entry in enumerate(queue(store, course_code), start=1):
        if entry["member"] == member_id:
            return number
    return 0


def leave(store, member_id, course_code):
    before = len(store["waiting"])
    store.data["waiting"] = [
        e for e in store["waiting"] if not (e["member"] == member_id and e["course"] == course_code)
    ]
    if len(store["waiting"]) == before:
        raise WrongState("This member is not on the list")
    return {"member": member_id, "course": course_code, "left": True}


def next_up(store, course_code):
    """The first on the list, when a place is free. The desk phones this climber."""
    waiting = queue(store, course_code)
    if not waiting or course_bookings.places_left(store, courses.get(course_code)) < 1:
        return None
    first = waiting[0]
    member = members.get(store, first["member"])
    return dict(first, name=member["name"], mail=member["mail"])
