"""Date helpers."""


def days_between(start, end):
    """Calendar days from start to end, counting both the first and the last day."""
    return (end - start).days + 1
