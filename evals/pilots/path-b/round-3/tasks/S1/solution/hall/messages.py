"""The mails a customer gets. The texts are the templates under ``hall/templates/``, the rules for them are in
``docs/product/messages.md``.

The application only writes the text. The tablet sends it, so nothing in this package opens a connection.
"""

from hall import catalogue, config, courses, members, pricing, seasons
from hall.clock import parse_day
from hall.errors import BadInput, WrongState
from hall.money import euros
from hall.stock import last_day

RENTAL_KINDS = ("booked", "late", "returned")


#: Left out when there is no deposit, so that nobody looks for an amount of zero (decision 0011).
BOOKED_DEPOSIT = """
When you pick up the gear we hold a deposit of {deposit}, on your card or up to €50 in cash. You get it back when the
gear is back in time and whole.
"""


def _settled(rental):
    """How the deposit ended, with every amount that is not zero."""
    parts = []
    if rental.get("deposit_kept_late_cents"):
        parts.append(f"We took {euros(rental['deposit_kept_late_cents'])} of the late fee out of your deposit.")
    if rental.get("due_cents"):
        parts.append(f"You paid the other {euros(rental['due_cents'])} at the desk.")
    if rental.get("deposit_kept_damage_cents"):
        parts.append(f"We kept {euros(rental['deposit_kept_damage_cents'])} of it for damage or loss.")
    if rental.get("deposit_returned_cents"):
        parts.append(f"You get {euros(rental['deposit_returned_cents'])} of your deposit back. On a card it can take "
                     "up to 5 working days until your bank shows it.")
    if rental.get("deposit_kept_cents"):
        parts.append(f"If you do not agree, write to {config.DESK_MAIL} within 14 days.")
    return "\n" + "\n".join(parts) + "\n"


def _long_day(day):
    return f"{day.day} {day.strftime('%B %Y')}"


def _items(rental):
    known = catalogue.all_items()
    return ", ".join(known[code].name for code in rental["items"])


def for_rental(store, clock, rental, kind):
    if kind not in RENTAL_KINDS:
        raise BadInput(f"'{kind}' is not a message; it is one of {', '.join(RENTAL_KINDS)}")
    member = members.get(store, rental["member"])
    known = catalogue.all_items()
    end = last_day(rental)
    if kind == "late" and (rental["status"] != "out" or clock.today <= end):
        raise WrongState(f"Rental {rental['id']} is not late")
    if kind == "returned" and rental["status"] != "returned":
        raise WrongState(f"Rental {rental['id']} is not back yet")
    late = rental.get("late_fee_cents", 0)
    deposit = rental.get("deposit_cents", 0)
    fields = {
        "name": member["name"],
        "number": rental["id"],
        "items": _items(rental),
        "start": _long_day(parse_day(rental["start"])),
        "end": _long_day(end),
        "closes": seasons.closing_time(end),
        "fee": euros(rental["fee_cents"]),
        "per_day": euros(pricing.day_fees([known[code] for code in rental["items"]])),
        "late_line": f"It came back late; the late fee was {euros(late)}." if late else "It came back in time.",
        "deposit": BOOKED_DEPOSIT.format(deposit=euros(deposit)) if deposit else "",
        "settled": _settled(rental) if deposit else "",
        "mail": config.DESK_MAIL,
        "hall": config.HALL_NAME,
    }
    return config.template(f"message-{kind}.txt").format(**fields)


def for_course(store, booking):
    member = members.get(store, booking["member"])
    course = courses.get(booking["course"])
    known = catalogue.all_items()
    shown = course.as_dict()
    return config.template("message-course.txt").format(
        name=member["name"],
        course=course.name,
        first_day=_long_day(course.first_day),
        starts_at=course.starts_at,
        weeks=course.weeks,
        weekday=course.weekday.capitalize(),
        instructor=shown["instructor"],
        gear=", ".join(known[code].name for code in course.gear),
        hall=config.HALL_NAME,
    )
