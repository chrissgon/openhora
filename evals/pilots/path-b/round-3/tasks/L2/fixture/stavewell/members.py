"""The member list of a choir."""

from dataclasses import dataclass, replace
from datetime import date
from typing import Optional

from . import plans
from .errors import NotAllowed, NotFound

#: The voice parts that a new choir starts with. A choir can rename them and add to them.
DEFAULT_PARTS = ("Soprano", "Alto", "Tenor", "Bass")

ACTIVE = "active"
ON_LEAVE = "on leave"
LEFT = "left"

#: From this age on, a member writes and is written to in their own name (0011).
OWN_CONSENT_AGE = 16


@dataclass(frozen=True)
class Member:
    id: str
    first_name: str
    surname: str
    part: str
    status: str = ACTIVE
    email: Optional[str] = None
    birth_year: Optional[int] = None
    guardian_email: Optional[str] = None
    #: The day on which the leader noted that a guardian agrees to recordings (0018).
    recording_consent_on: Optional[date] = None

    def is_child(self, today):
        """Under 16. With only the year of birth we count the later birthday, so in doubt: a child."""
        if self.birth_year is None:
            return False
        return today.year - self.birth_year - 1 < OWN_CONSENT_AGE

    def shown_name(self, today):
        """A child appears with the first letter of the surname only."""
        if self.is_child(today):
            return f"{self.first_name} {self.surname[:1]}."
        return f"{self.first_name} {self.surname}"

    def address(self, today):
        """Where a message for this member goes. Never to a child."""
        return self.guardian_email if self.is_child(today) else self.email


class MemberList:
    """The members of one choir. It keeps to the plan's number of singers."""

    def __init__(self, plan, members=()):
        self.plan = plan
        self._members = {member.id: member for member in members}

    def __len__(self):
        return len(self._members)

    def __iter__(self):
        return iter(sorted(self._members.values(), key=lambda m: (m.surname.lower(), m.first_name.lower())))

    def get(self, member_id):
        try:
            return self._members[member_id]
        except KeyError:
            raise NotFound("There is no such member in this choir.") from None

    def active(self):
        return [member for member in self if member.status == ACTIVE]

    def in_part(self, part):
        return [member for member in self.active() if member.part == part]

    def add(self, member):
        if member.status == ACTIVE:
            plans.check_singers(self.plan, len(self.active()) + 1)
        self._members[member.id] = member
        return member

    def set_status(self, member_id, status):
        member = self.get(member_id)
        if status == ACTIVE and member.status != ACTIVE:
            plans.check_singers(self.plan, len(self.active()) + 1)
        self._members[member_id] = replace(member, status=status)
        return self._members[member_id]

    def note_recording_consent(self, member_id, day, by_leader):
        """The choir leader notes that a guardian agrees. We keep the day, not a paper."""
        if not by_leader:
            raise NotAllowed("Only the choir leader can note a guardian's agreement.")
        self._members[member_id] = replace(self.get(member_id), recording_consent_on=day)
        return self._members[member_id]
