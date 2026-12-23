"""Receipts, printed at the desk or sent by mail. The rules are in ``docs/product/receipts.md``.

A receipt shows what the customer paid for and one total. It is built from the record, not from the ledger, so it can
be printed again years later with the same text.
"""

from hall import catalogue, config, courses, members
from hall.clock import parse_day
from hall.money import euros
from hall.stock import last_day

WIDTH = 46


def _line(left, right):
    space = max(1, WIDTH - len(left) - len(right))
    return left + " " * space + right


def _day(text):
    return parse_day(text).strftime("%d %b %Y")


def for_rental(store, rental):
    member = members.get(store, rental["member"])
    known = catalogue.all_items()
    days = rental["days"]
    lines = [_line(known[code].name, f"{days} day{'s' if days > 1 else ''}") for code in rental["items"]]
    lines.append("")
    if rental["course_booking"]:
        lines.append(_line("Gear of your course", euros(0)))
    else:
        lines.append(_line("Rental fee", euros(rental["fee_cents"] + rental["voucher_cents"])))
    if rental["voucher_cents"]:
        lines.append(_line(f"Voucher {rental['voucher']}", euros(-rental["voucher_cents"])))
    late = rental.get("late_fee_cents", 0)
    if late:
        lines.append(_line(f"Late by {rental['late_days']} day(s)", euros(late)))
    if rental.get("refund_cents"):
        lines.append(_line("Given back", euros(-rental["refund_cents"])))
    damage = rental.get("deposit_kept_damage_cents", 0)
    if damage:
        lines.append(_line("Kept for damage or loss", euros(damage)))
    total = rental["fee_cents"] + late + damage - rental.get("refund_cents", 0)
    last = _line("TOTAL", euros(total))
    if rental["status"] == "out" and rental.get("deposit_held_cents"):
        last += "\n\n" + _line("We hold for you, not in the sum: deposit", euros(rental["deposit_held_cents"]))
    return config.template("receipt.txt").format(
        hall=config.HALL_NAME,
        address=config.HALL_ADDRESS,
        number=rental["id"],
        name=member["name"],
        period=f"{_day(rental['start'])} to {last_day(rental).strftime('%d %b %Y')}",
        lines="\n".join(lines),
        total=last,
        mail=config.DESK_MAIL,
    )


def for_course(store, booking):
    member = members.get(store, booking["member"])
    course = courses.get(booking["course"])
    lines = [_line(course.name, euros(booking["price_cents"]))]
    lines.append(f"{course.weeks} x {course.weekday}, {course.starts_at}")
    lines.append("Gear for the course evenings is included")
    if booking.get("refund_cents"):
        lines.append(_line("Given back", euros(-booking["refund_cents"])))
    return config.template("receipt.txt").format(
        hall=config.HALL_NAME,
        address=config.HALL_ADDRESS,
        number=booking["id"],
        name=member["name"],
        period=f"{_day(course.first_day.isoformat())} to {_day(course.last_day.isoformat())}",
        lines="\n".join(lines),
        total=_line("TOTAL", euros(booking["price_cents"] - booking.get("refund_cents", 0))),
        mail=config.DESK_MAIL,
    )
