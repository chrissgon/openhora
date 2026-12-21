"""Loans past their due date."""


def overdue(loans, today):
    """The loans due before today, earliest due date first."""
    return sorted((loan for loan in loans if loan.due_on < today), key=lambda loan: loan.due_on)
