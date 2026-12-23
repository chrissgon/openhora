"""One kind of error for everything that a person at the desk can do wrong.

`code` is for programs and for tests, and it never changes once it has been used.
`message` is for people. It says what is wrong and, where there is one, the way out.
"""


class Refused(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class NotThere(Refused):
    """Something with this number does not exist."""

    def __init__(self, what, key):
        super().__init__("not-there", f"There is no {what} {key}.")


class BrokenFile(Refused):
    """The data file cannot be read, or it comes from a newer program."""

    def __init__(self, message):
        super().__init__("broken-file", message)
