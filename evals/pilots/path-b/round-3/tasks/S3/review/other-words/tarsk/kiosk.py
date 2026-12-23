"""The screen of the machine at Wendle Quay and on the pier of Tarsk. People type in their booking number, and the
machine says what they can still do."""

from tarsk import bookings, cancellation, messages, money, timetable


def screen(booking, moment):
    """The text of the screen for one booking."""
    values = messages.common(booking)
    if booking["state"] != "booked":
        return messages.fill("kiosk-closed", **values)
    left = (timetable.departure(booking["sailing"]) - moment).total_seconds() // 60
    if left <= 0:
        return messages.fill("kiosk-left", **values)
    if bookings.kind_of(booking) != "passenger":
        return messages.fill("kiosk-counter", **values)
    if moment <= cancellation.free_until(booking):
        return messages.fill("kiosk-free", **values)
    result = cancellation.quote(booking, moment)
    return messages.fill("kiosk-late", refund=money.text(result["refund_cents"]), kept=money.text(result["kept_cents"]), **values)


def buttons(booking, moment):
    """Which buttons light up: ticket, change, cancel."""
    if booking["state"] != "booked":
        return []
    left = (timetable.departure(booking["sailing"]) - moment).total_seconds() // 60
    if left <= 0:
        return []
    lit = ["ticket"]
    if bookings.kind_of(booking) == "passenger":
        if moment <= cancellation.free_until(booking):
            lit.append("change")
        lit.append("cancel")
    return lit
