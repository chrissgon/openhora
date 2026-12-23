"""What happens when a choir goes, or stops paying: what it can still do, and when we delete what.

`docs/policies/billing.md` and `docs/policies/privacy.md` promise these numbers.
"""

import csv
import io
from datetime import timedelta

#: After an invoice is due.
FIRST_LETTER_DAYS = 7
SECOND_LETTER_DAYS = 21
READ_ONLY_DAYS = 45
DELETE_DAYS = 180

#: After a choir has left in an orderly way, or a trial has ended without a plan.
KEEP_AFTER_LEAVING_DAYS = 30

#: Safety copies are written over after this time (0005).
SAFETY_COPY_DAYS = 14

OPEN = "open"
READ_ONLY = "read only"
MAY_BE_DELETED = "may be deleted"


def state_of_unpaid(due, today):
    """What a choir with an unpaid invoice can still do."""
    late = (today - due).days
    if late >= DELETE_DAYS:
        return MAY_BE_DELETED
    if late >= READ_ONLY_DAYS:
        return READ_ONLY
    return OPEN


def letter_for_unpaid(due, today):
    """The letter that goes out today: 1, 2, or None."""
    late = (today - due).days
    return {FIRST_LETTER_DAYS: 1, SECOND_LETTER_DAYS: 2}.get(late)


def deletion_day(left_on):
    """The day on which the main copy is deleted. The last safety copy follows 14 days later."""
    return left_on + timedelta(days=KEEP_AFTER_LEAVING_DAYS)


def members_as_table(members):
    """The list that every choir can take with it, at any time and without asking."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["first name", "surname", "voice part", "state", "mail", "guardian's mail"])
    for member in members:
        writer.writerow(
            [member.first_name, member.surname, member.part, member.status, member.email or "", member.guardian_email or ""]
        )
    return out.getvalue()


def attendance_as_table(book, members, rehearsals):
    """One line for each member, one column for each rehearsal."""
    rehearsals = list(rehearsals)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["name", "voice part", *(r.starts.date().isoformat() for r in rehearsals)])
    for member in members:
        marks = [book.of(r.id, member.id) or "" for r in rehearsals]
        writer.writerow([f"{member.first_name} {member.surname}", member.part, *marks])
    return out.getvalue()


def library_as_table(library):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["title", "composer", "voicing", "copies", "lent", "minutes", "tags"])
    for piece in library:
        writer.writerow(
            [piece.title, piece.composer, piece.voicing, piece.copies, len(piece.lent), piece.minutes or "", " ".join(piece.tags)]
        )
    return out.getvalue()
