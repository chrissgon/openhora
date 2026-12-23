"""The one kind of error a command may end with.

A rule of the shop that says no is a ShopError: it carries a short code that the till screen and the web shop translate
into a sentence, and a plain message for the person who reads the log. Anything else that is raised is a bug.
"""


class ShopError(Exception):
    """A request the shop's rules refuse."""

    def __init__(self, code, message, **details):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details

    def as_dict(self):
        answer = {"error": self.code, "message": self.message}
        answer.update(self.details)
        return answer


def refuse(code, message, **details):
    """Raise a ShopError; reads better than a raise inside a long rule."""
    raise ShopError(code, message, **details)
