"""The routes of the Brightwick site. A route gets the data folder, the path and the query (a dict of strings), and answers
(status, body as bytes)."""

from brightwick.invoices import load_invoices


def handle(data_dir, path, query):
    """Answer one request."""
    if path == "/health":
        return 200, b"ok"
    if path == "/teacher/invoices":
        lines = ["%d  %s" % (invoice.id, invoice.family) for invoice in load_invoices(data_dir)]
        return 200, "\n".join(lines).encode("utf-8")
    return 404, b""
