"""What we take, and what it is worth in buttons.

The table was agreed by the three rooms in September 2025. One button is not worth any
money, and nobody can buy one (decision 0003).
"""

from .errors import Refused

#: kind -> buttons for condition A, B, C
WORTH = {
    "body": (2, 1, 1),
    "shirt": (2, 2, 1),
    "jumper": (4, 3, 2),
    "trousers": (4, 3, 2),
    "dress": (4, 3, 2),
    "pyjamas": (3, 2, 1),
    "jacket": (8, 6, 4),
    "snowsuit": (10, 8, 5),
    "hat": (1, 1, 1),
    "shoes": (6, 4, 2),
    "costume": (3, 3, 2),
}

CONDITIONS = ("A", "B", "C")
CONDITION_TEXT = {
    "A": "like new",
    "B": "worn, nothing wrong with it",
    "C": "worn, with a small fault that is named on the label",
}

SEASONS = ("winter", "summer", "all-year")


def check_kind(kind):
    if kind not in WORTH:
        raise Refused("unknown-kind", f"We do not take '{kind}'. We take: {', '.join(sorted(WORTH))}.")
    return kind


def check_condition(condition):
    if condition not in CONDITIONS:
        raise Refused("unknown-condition", "The condition is A, B or C.")
    return condition


def check_season(season):
    if season not in SEASONS:
        raise Refused("unknown-season", f"The season is one of: {', '.join(SEASONS)}.")
    return season


def worth(kind, condition):
    """The price of a piece in buttons. A family gets the same when it brings the piece."""
    return WORTH[check_kind(kind)][CONDITIONS.index(check_condition(condition))]


def at_least(condition, lowest):
    """Is `condition` as good as `lowest`, or better? A is the best."""
    return CONDITIONS.index(check_condition(condition)) <= CONDITIONS.index(check_condition(lowest))
