"""The errors a command can end with.

Every error has a short code that never changes and a message for the person at the desk. The tablet shows the
message and decides by the code; ``docs/operations/tablet-contract.md`` describes the format.
"""


class HallError(Exception):
    """An action that the hall's rules do not allow. The command line turns it into exit code 2."""

    code = "not_allowed"

    def __init__(self, message, **details):
        super().__init__(message)
        self.message = message
        self.details = details

    def as_dict(self):
        out = {"error": self.code, "message": self.message}
        if self.details:
            out["details"] = self.details
        return out


class NotFound(HallError):
    """A member, a rental, a course or an item with this number does not exist."""

    code = "not_found"


class BadInput(HallError):
    """The desk typed something that cannot be read: a date, an amount, an item code."""

    code = "bad_input"


class WrongState(HallError):
    """The thing exists, but this step does not fit where it stands (a return of gear that never left)."""

    code = "wrong_state"


class NoStock(HallError):
    """All pieces of an item are booked for the days asked for."""

    code = "no_stock"


class CourseFull(HallError):
    """No place is left; the desk can offer the waiting list."""

    code = "course_full"


class ApprovalNeeded(HallError):
    """The amount is above the limit of ``docs/operations/approvals.md`` and no shift lead was named."""

    code = "approval_needed"


class WaiverMissing(HallError):
    """The member has no valid waiver, so no gear leaves the desk."""

    code = "waiver_missing"
