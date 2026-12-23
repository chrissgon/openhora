"""Reading a pasted list of members.

Leaders keep their lists in spreadsheets, mails and shopping notes. We take whatever comes,
one person on each line, and show a preview. A line that we do not understand is never
guessed: it comes back with a sentence that says what is missing.
"""

import re
from dataclasses import dataclass, field
from typing import List, Optional

from .members import DEFAULT_PARTS, Member

#: Short forms that people really use, in lower case and without points.
SHORT_PARTS = {
    "s": "Soprano", "sop": "Soprano", "sopr": "Soprano", "sopran": "Soprano",
    "a": "Alto", "alt": "Alto",
    "t": "Tenor", "ten": "Tenor",
    "b": "Bass", "bar": "Bass", "bariton": "Bass", "baritone": "Bass",
}

SEPARATORS = re.compile(r"\s*[,;\t]\s*")
MAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TWO_PARTS = re.compile(r"^(?P<name>[a-z]+)\s*(?P<one>\d)\s*/\s*(?P<two>\d)$")


@dataclass
class Row:
    """One line of the paste: either a member or a problem."""

    number: int
    text: str
    member: Optional[Member] = None
    problem: str = ""
    choices: List[str] = field(default_factory=list)


def find_part(word, parts=DEFAULT_PARTS):
    """'sop. 1' -> 'Soprano 1' if the choir has it, else 'Soprano'. None if we do not know the word."""
    cleaned = re.sub(r"[.\s]+", " ", word.lower()).strip()
    for part in parts:
        if cleaned == part.lower():
            return part
    name, _, digit = cleaned.partition(" ")
    long_name = SHORT_PARTS.get(name)
    if long_name is None:
        long_name = next((part for part in parts if part.lower() == name), None)
    if long_name is None:
        return None
    if digit and f"{long_name} {digit}" in parts:
        return f"{long_name} {digit}"
    return long_name if long_name in parts else None


def two_parts(word):
    """'Alto 1/2' -> ['Alto 1', 'Alto 2']. The leader has to choose."""
    found = TWO_PARTS.match(word.lower().strip())
    if not found:
        return []
    name = SHORT_PARTS.get(found["name"], found["name"].capitalize())
    return [f"{name} {found['one']}", f"{name} {found['two']}"]


def split_name(words):
    """Accept 'Ilse, Hartog' as well as 'Ilse Hartog'. The last word is the surname, unless there are two fields."""
    if len(words) >= 2:
        return words[0], " ".join(words[1:])
    parts = words[0].split()
    if len(parts) < 2:
        return parts[0] if parts else "", ""
    return " ".join(parts[:-1]), parts[-1]


def read_line(number, text, parts=DEFAULT_PARTS):
    row = Row(number, text)
    fields = [value for value in SEPARATORS.split(text.strip()) if value]
    if not fields:
        row.problem = "This line is empty."
        return row
    mail = next((value for value in fields if MAIL.match(value)), None)
    rest = [value for value in fields if value != mail]
    part, names = None, []
    for value in rest:
        choices = two_parts(value)
        if choices:
            row.choices = choices
            row.problem = f"Which of the two: {choices[0]} or {choices[1]}?"
            continue
        found = find_part(value, parts) if names else None
        if found and part is None:
            part = found
        else:
            names.append(value)
    if row.problem:
        return row
    if not names:
        row.problem = "There is no name on this line."
        return row
    first_name, surname = split_name(names)
    if not surname:
        row.problem = "We need a first name and a surname."
    elif part is None:
        row.problem = f"Which voice part? You have {', '.join(parts)}."
    else:
        row.member = Member(id=f"new-{number}", first_name=first_name, surname=surname, part=part, email=mail)
    return row


def read(text, parts=DEFAULT_PARTS):
    """All the lines that are not empty, in their order, with the numbers that the leader sees."""
    return [
        read_line(number, line, parts)
        for number, line in enumerate(text.splitlines(), start=1)
        if line.strip()
    ]


def doubles(rows, members=()):
    """Names that appear twice, in the paste or in the paste and the list. Two real people may share a name."""
    seen, found = {}, []
    for member in members:
        seen[(member.first_name.lower(), member.surname.lower())] = "already in your list"
    for row in rows:
        if row.member is None:
            continue
        key = (row.member.first_name.lower(), row.member.surname.lower())
        if key in seen:
            found.append((row.number, seen[key]))
        else:
            seen[key] = f"also on line {row.number}"
    return found
