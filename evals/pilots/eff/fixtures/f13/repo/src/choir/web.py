"""The routes of the members' page. A route gets the library folder, the path and the query (a dict), and answers
(status, body as bytes)."""

from choir.library import pieces, title_of


def handle(library_dir, path, query):
    """Answer one request of the members' page."""
    if path == "/pieces":
        lines = ["%s: %s" % (name, title_of(name)) for name in pieces(library_dir)]
        return 200, "\n".join(lines).encode("utf-8")
    return 404, b""
