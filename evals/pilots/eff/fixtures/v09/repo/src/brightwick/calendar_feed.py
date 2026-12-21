"""A teacher's lesson calendar as an iCal feed."""


def ical_feed(lessons):
    """The text of an iCal feed with one event per lesson."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0"]
    for lesson in lessons:
        lines += ["BEGIN:VEVENT", "SUMMARY:" + lesson["title"], "DTSTART:" + lesson["start"], "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines)
