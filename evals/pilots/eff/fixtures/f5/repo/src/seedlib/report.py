"""The desk report: one line per overdue loan."""

from seedlib.overdue import overdue
from seedlib.storage import load_loans


def desk_report(path, today):
    """Lines for the library desk, one per overdue loan of the loans file at path."""
    return ["%s: %s, due %s" % (loan.member, loan.seed, loan.due_on.isoformat())
            for loan in overdue(load_loans(path), today)]
