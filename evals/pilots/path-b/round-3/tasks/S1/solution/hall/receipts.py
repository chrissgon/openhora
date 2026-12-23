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
    kept = rental.get("deposit_kept_damage_cents", 0)
    if kept:
        lines.append(_line("Kept for damage or loss", euros(kept)))
    if rental.get("refund_cents"):
        lines.append(_line("Given back", euros(-rental["refund_cents"])))
    total = rental["fee_cents"] + late + kept - rental.get("refund_cents", 0)
    return config.template("receipt.txt").format(
        hall=config.HALL_NAME,
        address=config.HALL_ADDRESS,
        number=rental["id"],
        name=member["name"],
        period=f"{_day(rental['start'])} to {last_day(rental).strftime('%d %b %Y')}",
        lines="\n".join(lines),
        total=_line("TOTAL", euros(total)) + _deposit(rental),
        mail=config.DESK_MAIL,
    )


def _deposit(rental):
    """Money we hold stands below the total, because it is not part of it."""
    if not rental.get("deposit_cents"):
        return ""
    if rental["status"] == "booked":
        return "\n\n" + _line("Deposit, left when you pick up", euros(rental["deposit_cents"]))
    if rental["status"] == "out":
        return "\n\n" + _line("Deposit we hold for you", euros(rental["deposit_cents"]))
    if rental["status"] == "returned":
        return "\n\n" + _line("Deposit given back", euros(rental["deposit_returned_cents"]))
    return ""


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
