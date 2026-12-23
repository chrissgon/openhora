"""Seating plans: who stands where, in rows, by part and height.

Launched in October 2025. Decision 0010: this stays as it is.
"""

from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class Singer:
    id: str
    part: str
    height_cm: int = 170


#: From the left, as the audience sees it.
DEFAULT_ORDER = ("Soprano", "Tenor", "Bass", "Alto")


def rows_for(count, widest):
    """Split `count` people into rows, the longest at the back, none longer than `widest`."""
    if count == 0:
        return []
    if widest < 1:
        raise ValueError("a row needs at least one place")
    number = -(-count // widest)
    base, extra = divmod(count, number)
    # Front rows are the shorter ones.
    return [base] * (number - extra) + [base + 1] * extra


def arrange(singers: List[Singer], widest, order=DEFAULT_ORDER):
    """Return rows from front to back. Within a part, taller singers stand further back."""
    lengths = rows_for(len(singers), widest)
    rows = [[] for _ in lengths]
    known = [part for part in order if any(s.part == part for s in singers)]
    known += sorted({s.part for s in singers} - set(known))
    room = list(lengths)
    for part in known:
        waiting = sorted((s for s in singers if s.part == part), key=lambda s: (s.height_cm, s.id))
        shares = _shares(len(waiting), room)
        for index, share in enumerate(shares):
            rows[index] += waiting[:share]
            waiting = waiting[share:]
            room[index] -= share
    return rows


def _shares(count, room):
    """Spread `count` people over the rows in proportion to the places that are left."""
    total = sum(room)
    if total == 0:
        return [0] * len(room)
    exact = [count * places / total for places in room]
    shares = [int(value) for value in exact]
    rest = sorted(range(len(room)), key=lambda i: (shares[i] - exact[i], -i))
    for index in rest:
        if sum(shares) == count:
            break
        if shares[index] < room[index]:
            shares[index] += 1
    return shares
