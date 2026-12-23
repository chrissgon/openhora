"""Rehearsals: when they are, and which pieces are on."""

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import List, Optional

from .errors import NotFound


@dataclass
class Rehearsal:
    id: str
    starts: datetime
    minutes: int = 120
    place: str = ""
    piece_ids: List[str] = field(default_factory=list)
    cancelled: bool = False
    note: str = ""

    @property
    def ends(self):
        return self.starts + timedelta(minutes=self.minutes)


def weekly(first, until, at, minutes, place, skip=()):
    """One rehearsal a week from `first` to `until`, leaving out the days in `skip` (holidays)."""
    out, day = [], first
    while day <= until:
        if day not in skip:
            out.append(Rehearsal(f"r-{day.isoformat()}", datetime.combine(day, at), minutes, place))
        day += timedelta(days=7)
    return out


class Plan:
    """The calendar of a choir's programme."""

    def __init__(self, rehearsals=(), concert: Optional[date] = None):
        self._rehearsals = {r.id: r for r in rehearsals}
        self.concert = concert

    def __iter__(self):
        return iter(sorted(self._rehearsals.values(), key=lambda r: r.starts))

    def get(self, rehearsal_id):
        try:
            return self._rehearsals[rehearsal_id]
        except KeyError:
            raise NotFound("This rehearsal is not in the plan.") from None

    def next_after(self, moment):
        for rehearsal in self:
            if rehearsal.starts > moment and not rehearsal.cancelled:
                return rehearsal
        return None

    def cancel(self, rehearsal_id, note=""):
        rehearsal = self.get(rehearsal_id)
        rehearsal.cancelled, rehearsal.note = True, note
        return rehearsal

    def move(self, rehearsal_id, starts):
        rehearsal = self.get(rehearsal_id)
        rehearsal.starts = starts
        return rehearsal

    def left_before_concert(self, today):
        """How many rehearsals remain. Leaders look at this number more often than at anything else."""
        if self.concert is None:
            return None
        return sum(1 for r in self if today <= r.starts.date() < self.concert and not r.cancelled)

    def minutes_for(self, piece_id, today):
        """A fair share of the remaining time for a piece: equal parts of each rehearsal it is on."""
        total = 0.0
        for rehearsal in self:
            if rehearsal.starts.date() >= today and not rehearsal.cancelled and piece_id in rehearsal.piece_ids:
                total += rehearsal.minutes / len(rehearsal.piece_ids)
        return round(total)


def reminder_time(rehearsal, hours_before=24, not_before=time(8, 0), not_after=time(20, 30)):
    """When the reminder goes out: a day before, but never at night."""
    moment = rehearsal.starts - timedelta(hours=hours_before)
    if moment.time() < not_before:
        return datetime.combine(moment.date(), not_before)
    if moment.time() > not_after:
        return datetime.combine(moment.date(), not_after)
    return moment
