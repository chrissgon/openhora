"""Who may do what in a choir.

There is one choir leader, up to two deputies, a treasurer if the choir wants one, and
the singers. A person can be more than one of these.
"""

from dataclasses import dataclass, field
from typing import Optional, Set

from .errors import NotAllowed, PlanLimit

#: The same on every plan.
MAX_DEPUTIES = 2

LEADER = "leader"
DEPUTY = "deputy"
TREASURER = "treasurer"
SINGER = "singer"

#: What each role may do. The leader may do everything.
ALLOWED = {
    DEPUTY: {"plan-rehearsal", "mark-attendance", "edit-library", "upload-track", "hear-recording", "comment"},
    TREASURER: {"see-invoices", "change-plan"},
    SINGER: {"see-rehearsals", "report-absence", "hear-track", "send-recording"},
}


@dataclass
class Roles:
    leader: str
    deputies: Set[str] = field(default_factory=set)
    treasurer: Optional[str] = None

    def add_deputy(self, member_id):
        if member_id == self.leader or member_id in self.deputies:
            return
        if len(self.deputies) >= MAX_DEPUTIES:
            raise PlanLimit(f"A choir has up to {MAX_DEPUTIES} deputies. Take one off the list first.", fits=None)
        self.deputies.add(member_id)

    def remove_deputy(self, member_id):
        self.deputies.discard(member_id)

    def of(self, member_id):
        roles = {SINGER}
        if member_id == self.leader:
            roles.add(LEADER)
        if member_id in self.deputies:
            roles.add(DEPUTY)
        if member_id == self.treasurer:
            roles.add(TREASURER)
        return roles

    def may(self, member_id, action):
        roles = self.of(member_id)
        return LEADER in roles or any(action in ALLOWED.get(role, ()) for role in roles)

    def require(self, member_id, action):
        if not self.may(member_id, action):
            raise NotAllowed("You cannot do this in this choir. Your choir leader can.", action=action)

    def hand_over(self, new_leader):
        """The leader passes the choir on. The old one stays as a singer."""
        self.deputies.discard(new_leader)
        self.leader = new_leader
