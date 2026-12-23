"""Who was there, who was not, and who said so before."""

from collections import Counter
from dataclasses import dataclass

PRESENT = "present"
EXCUSED = "excused"
MISSING = "missing"
MARKS = (PRESENT, EXCUSED, MISSING)

#: Below this share of a part, the leader sees a hint before the rehearsal. A hint, no more.
THIN_PART = 0.5


@dataclass(frozen=True)
class Mark:
    rehearsal_id: str
    member_id: str
    value: str

    def __post_init__(self):
        if self.value not in MARKS:
            raise ValueError(f"unknown mark: {self.value!r}")


class Book:
    """The marks of one choir. The last mark for a member and a rehearsal holds."""

    def __init__(self, marks=()):
        self._marks = {}
        for mark in marks:
            self.set(mark)

    def set(self, mark):
        self._marks[(mark.rehearsal_id, mark.member_id)] = mark.value

    def of(self, rehearsal_id, member_id):
        return self._marks.get((rehearsal_id, member_id))

    def count(self, rehearsal_id):
        found = Counter(value for (rehearsal, _), value in self._marks.items() if rehearsal == rehearsal_id)
        return {mark: found.get(mark, 0) for mark in MARKS}

    def share(self, member_id, rehearsal_ids):
        """The share of these rehearsals at which the member was present. None without any mark."""
        values = [self.of(r, member_id) for r in rehearsal_ids]
        values = [v for v in values if v is not None]
        if not values:
            return None
        return sum(v == PRESENT for v in values) / len(values)

    def thin_parts(self, rehearsal_id, members):
        """The parts of which at most half has not excused itself for this rehearsal."""
        by_part = {}
        for member in members:
            by_part.setdefault(member.part, []).append(member.id)
        thin = []
        for part, ids in sorted(by_part.items()):
            coming = sum(self.of(rehearsal_id, i) != EXCUSED for i in ids)
            if coming / len(ids) <= THIN_PART:
                thin.append(part)
        return thin


def summary_line(counts):
    """'31 present, 4 excused, 2 missing'. Leaves out what is zero, but always says who was present."""
    parts = [f"{counts[PRESENT]} present"]
    parts += [f"{counts[mark]} {mark}" for mark in (EXCUSED, MISSING) if counts[mark]]
    return ", ".join(parts)
