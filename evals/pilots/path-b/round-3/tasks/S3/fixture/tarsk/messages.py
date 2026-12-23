"""Mails and short messages. The words are in templates/, one file for each; this module only fills in the blanks.
Nothing is sent from here: the office prints or sends what these functions return."""

import os
from string import Template

from tarsk import bookings, cancellation, clock, config, money, reminders, timetable

FOLDER = os.path.join(config.ROOT, "templates")

KINDS = ("confirmation", "reminder", "reminder-short", "changed", "cancelled", "stopped")


def fill(template, /, **values):
    with open(os.path.join(FOLDER, template + ".txt"), encoding="utf-8") as f:
        return Template(f.read()).substitute(values)


def who(booking):
    parts = []
    for line in booking["lines"]:
        number, what = line["number"], line["what"]
        if what == "child":
            word = "child" if number == 1 else "children"
        else:
            word = what if number == 1 else what + "s"
        parts.append(f"{number} {word}")
    return ", ".join(parts)


def common(booking):
    trip = timetable.find(booking["sailing"])
    return {
        "name": booking["name"],
        "reference": booking["reference"],
        "route": f"{trip['from']} to {trip['to']}",
        "departure": clock.in_words(trip["departure"]),
        "ship": trip["ship"],
        "who": who(booking),
        "total": money.text(booking["total_cents"]),
        "free_until": clock.in_words(cancellation.free_until(booking)),
    }


def terms_text(booking):
    """The paragraph about cancelling: another one for each kind of booking."""
    kind = bookings.kind_of(booking)
    if kind == "partner":
        return fill("terms-partner", partner=config.partner(booking["partner"])["name"], **common(booking)).strip()
    return fill("terms-" + kind, **common(booking)).strip()


def make(booking, kind):
    values = common(booking)
    if kind in ("confirmation", "changed"):
        return fill(kind, terms=terms_text(booking), **values)
    if kind == "cancelled":
        done = booking["cancellation"]
        name = "cancelled-free" if done["kept_cents"] == 0 else "cancelled-late"
        return fill(name, kept=money.text(done["kept_cents"]), refund=money.text(done["refund_cents"]), days=config.rules()["refund"]["working_days"], **values)
    if kind == "stopped":
        return fill(kind, refund=money.text(booking["total_cents"]), days=config.rules()["refund"]["working_days"], **values)
    if kind in ("reminder", "reminder-short"):
        return fill(kind, check_in=check_in(booking), **values)
    raise ValueError(kind)


def check_in(booking):
    rules = config.rules()["check_in"]
    return rules["vehicle_minutes"] if booking["vehicle"] else rules["foot_minutes"]


def reminders_due(store, moment):
    """All reminders that are due now, as (reference, address, text)."""
    return [(r, store.bookings()[r]["email"], make(store.bookings()[r], "reminder")) for r in reminders.due(store, moment)]
