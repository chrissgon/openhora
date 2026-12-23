"""A request that our rules refuse. The codes are listed in docs/api/errors.md; the platform and the desk screen read them."""


class Refused(Exception):
    def __init__(self, code, message, **details):
        super().__init__(message)
        self.code = code
        self.details = details

    def as_dict(self):
        return {"error": self.code, "message": str(self), **self.details}


def refuse(code, message, **details):
    raise Refused(code, message, **details)
