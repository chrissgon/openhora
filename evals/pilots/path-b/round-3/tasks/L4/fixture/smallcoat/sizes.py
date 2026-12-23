"""Sizes. A size is the height of a child in centimetres, in steps of six.

Shoes have their own numbers and are not in this list.
"""

from .errors import Refused

SIZES = (50, 56, 62, 68, 74, 80, 86, 92, 98, 104, 110, 116, 122, 128, 134, 140, 146, 152)

SHOE_SIZES = tuple(range(18, 39))


def check(size):
    if size not in SIZES:
        raise Refused("unknown-size", f"{size} is not a size. The nearest one is {nearest(size)}.")
    return size


def check_shoe(size):
    if size not in SHOE_SIZES:
        raise Refused("unknown-size", f"Shoes go from {SHOE_SIZES[0]} to {SHOE_SIZES[-1]}.")
    return size


def nearest(height):
    """The size for a height. In doubt the larger one: a sleeve can be turned up."""
    for size in SIZES:
        if height <= size:
            return size
    return SIZES[-1]


def steps_between(small, large):
    """How many sizes lie between two sizes. 98 to 110 is 2. Negative if the second one is smaller."""
    return SIZES.index(check(large)) - SIZES.index(check(small))


def usual_size(months):
    """A rough guess from the age, for an empty form. The desk always asks the family."""
    table = ((1, 56), (3, 62), (6, 68), (9, 74), (12, 80), (18, 86), (24, 92), (36, 98), (48, 104), (60, 110), (72, 116))
    for limit, size in table:
        if months < limit:
            return size
    extra = (months - 72) // 12
    index = min(SIZES.index(116) + 1 + extra, len(SIZES) - 1)
    return SIZES[index]
