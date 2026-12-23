"""Waivers. No gear leaves the desk without a signed one.

A waiver is valid for one year from the day it was signed. The paper goes into the folder behind the desk; the
application only remembers the day.
"""

from hall import members
from hall.clock import add_days, parse_day
from hall.errors import WaiverMissing

VALID_DAYS = 365


def sign(store, clock, member_id):
    members.get(store, member_id)
    store["waivers"][member_id] = clock.today.isoformat()
    return {"member": member_id, "signed_on": clock.today.isoformat(), "valid_until": valid_until(store, member_id)}


def valid_until(store, member_id):
    signed = store["waivers"].get(member_id)
    if not signed:
        return None
    return add_days(parse_day(signed), VALID_DAYS - 1).isoformat()


def require(store, member_id, day):
    until = valid_until(store, member_id)
    if until is None:
        raise WaiverMissing("This member has not signed a waiver yet")
    if day.isoformat() > until:
        raise WaiverMissing(f"The waiver ended on {until}; the member has to sign a new one")
