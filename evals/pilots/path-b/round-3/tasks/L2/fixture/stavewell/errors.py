"""The errors that the application shows to people.

`message` is a sentence for the choir leader. It says what is wrong and what can
be done. `code` is for the web application, which picks the place on the page.
"""


class StavewellError(Exception):
    code = "error"

    def __init__(self, message, **details):
        super().__init__(message)
        self.message = message
        self.details = details


class PlanLimit(StavewellError):
    """The choir's plan does not allow it. `details["fits"]` names a plan that does, or None."""

    code = "plan-limit"


class NotAllowed(StavewellError):
    """This person may not do this in this choir."""

    code = "not-allowed"


class BadFile(StavewellError):
    """A file that we cannot take: the wrong kind, too large or too long."""

    code = "bad-file"


class NotFound(StavewellError):
    code = "not-found"


class Conflict(StavewellError):
    """The thing was changed by somebody else in the meantime."""

    code = "conflict"
