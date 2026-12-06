"""Making invoices."""

_made = set()


def make_invoice(lesson_id):
    """The invoice of a lesson, or None when it was already made (a second click on Pay does not make a second one)."""
    if lesson_id in _made:
        return None
    _made.add(lesson_id)
    return {"lesson": lesson_id}
