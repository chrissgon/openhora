"""The programme booklet: a plain text with the pieces, the choir and the thanks.

Choirs copy it into their own layout. We decide nothing about how it looks, only
that nobody is forgotten and that no child appears with a full name.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import List

from .library import programme_minutes


@dataclass
class Booklet:
    title: str
    day: date
    place: str
    leader: str
    pieces: List = field(default_factory=list)
    interval_after: int = 0
    thanks: List[str] = field(default_factory=list)


def names_by_part(members, today, order=("Soprano", "Alto", "Tenor", "Bass")):
    """{part: [names]}, in the usual order of the parts and by surname within a part."""
    by_part = {}
    for member in members:
        by_part.setdefault(member.part, []).append(member)
    keys = [part for part in order if part in by_part] + sorted(set(by_part) - set(order))
    return {
        part: [m.shown_name(today) for m in sorted(by_part[part], key=lambda m: (m.surname, m.first_name))]
        for part in keys
    }


def programme_lines(booklet):
    lines = []
    for index, piece in enumerate(booklet.pieces, start=1):
        composer = f" ({piece.composer})" if piece.composer else ""
        lines.append(f"{index}. {piece.title}{composer}")
        if index == booklet.interval_after:
            lines.append("   Interval")
    return lines


def length_line(booklet, interval_minutes=20):
    """'About 70 minutes, with an interval'. Rounded to five minutes: nobody sings by the clock."""
    minutes, unknown = programme_minutes(booklet.pieces)
    if unknown:
        return ""
    if booklet.interval_after:
        minutes += interval_minutes
    rounded = max(5, 5 * round(minutes / 5))
    return f"About {rounded} minutes" + (", with an interval" if booklet.interval_after else "")


def as_text(booklet, members, today):
    parts = [
        booklet.title,
        f"{booklet.day.day} {booklet.day:%B %Y}, {booklet.place}",
        "",
        *programme_lines(booklet),
    ]
    length = length_line(booklet)
    if length:
        parts += ["", length]
    parts += ["", f"Led by {booklet.leader}"]
    for part, names in names_by_part(members, today).items():
        parts += ["", part, ", ".join(names)]
    if booklet.thanks:
        parts += ["", "Our thanks to " + _and(booklet.thanks)]
    return "\n".join(parts) + "\n"


def _and(names):
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]
