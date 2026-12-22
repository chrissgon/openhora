"""Where documents are kept: one key per document, a prefix per kind."""


class MemoryStore:
    """The in-memory stand-in for the object store, used in tests."""

    def __init__(self):
        self._objects = {}

    def put(self, key, data, metadata=None):
        if not isinstance(data, bytes):
            raise TypeError("data must be bytes")
        self._objects[key] = (data, dict(metadata or {}))

    def get(self, key):
        return self._objects[key][0]

    def metadata(self, key):
        return dict(self._objects[key][1])

    def keys(self, prefix=""):
        return sorted(k for k in self._objects if k.startswith(prefix))

    def delete(self, key):
        self._objects.pop(key, None)


def invoice_key(invoice_id):
    return "invoices/{}.pdf".format(invoice_id)
