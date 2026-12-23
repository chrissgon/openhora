"""What the office can refuse. The message is shown to the person at the counter as it is, so it is written for them."""


class OfficeError(Exception):
    """Something that cannot be done, with a reason that a customer may read."""

    code = "refused"


class NotFound(OfficeError):
    code = "not-found"


class NoRoom(OfficeError):
    code = "no-room"


class TooLate(OfficeError):
    code = "too-late"


class NotAllowed(OfficeError):
    code = "not-allowed"
