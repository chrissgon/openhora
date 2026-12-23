"""Entry to the hall: single entries, ten-entry cards, month passes and annual passes.

The rules are in ``docs/product/passes.md``. The turnstile counts the money of the entries (account 4100, not in this
ledger). The application only knows which pass somebody has, for how long, and how many entries are left, because the
kind of a member decides what gear costs.
"""

import calendar
import datetime as dt

from hall import members
from hall.clock import add_days, age_on, parse_day
from hall.errors import BadInput, WrongState
from hall.tables import keyed

CARD_ENTRIES = 10
CARD_VALID_DAYS = 730

#: The longest pause of an annual pass in one year of the pass.
LONGEST_PAUSE_DAYS = 90


def price_list():
    """Price in cents by (kind of entry, group of age)."""
    return {code: int(row["price_cents"]) for code, row in keyed("entry-prices.csv", "code").items()}


def age_group(member, day):
    """child until 13, youth until 17, adult from 18, senior from 65."""
    age = age_on(parse_day(member["birth_date"]), day)
    if age < 14:
        return "child"
    if age < 18:
        return "youth"
    return "senior" if age >= 65 else "adult"


def price(member, what, day):
    code = f"{what}-{age_group(member, day)}"
    found = price_list().get(code)
    if found is None:
        raise BadInput(f"There is no price for '{code}'")
    return found


def one_month_later(day):
    """The last day of a month pass: 14 March -> 13 April, 31 January -> 27 or 28 February."""
    year, month = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
    length = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(day.day, length)) - dt.timedelta(days=1)


def buy(store, clock, member_id, what):
    """Writes the pass on the record of the member and sets the kind that belongs to it."""
    member = members.get(store, member_id)
    today = clock.today
    cost = price(member, what, today)
    if what == "single":
        return {"member": member_id, "pass": what, "price_cents": cost}
    if what == "card":
        entries = member.get("pass", {}).get("entries", 0) if member.get("pass", {}).get("what") == "card" else 0
        member["pass"] = {
            "what": "card",
            "entries": entries + CARD_ENTRIES,
            "until": add_days(today, CARD_VALID_DAYS - 1).isoformat(),
        }
    elif what in ("month", "annual"):
        begins = today
        current = member.get("pass", {})
        if current.get("what") == what and current["until"] >= today.isoformat():
            begins = add_days(parse_day(current["until"]), 1)
        until = one_month_later(begins) if what == "month" else add_days(begins, 364)
        member["pass"] = {"what": what, "until": until.isoformat()}
        members.change_kind(store, member_id, what)
    return dict(member["pass"], member=member_id, price_cents=cost)


def enter(store, clock, member_id):
    """Somebody stands at the turnstile with a pass. Returns what is left."""
    member = members.get(store, member_id)
    held = member.get("pass")
    today = clock.today.isoformat()
    if not held:
        raise WrongState("This member has no pass; sell a single entry")
    if today > held["until"]:
        raise WrongState(f"The pass ended on {held['until']}")
    if held.get("pause_from") and held["pause_from"] <= today <= held["pause_until"]:
        raise WrongState(f"The pass is paused until {held['pause_until']}")
    if held["what"] == "card":
        if held["entries"] < 1:
            raise WrongState("No entry is left on this card")
        held["entries"] -= 1
    return dict(held, member=member_id)


def pause(store, clock, member_id, first_text, days):
    """An annual pass can rest once in its year, for an injury, a child or a long journey."""
    member = members.get(store, member_id)
    held = member.get("pass", {})
    if held.get("what") != "annual":
        raise WrongState("Only an annual pass can be paused")
    if held.get("pause_from"):
        raise WrongState("This pass has been paused already")
    if not 14 <= days <= LONGEST_PAUSE_DAYS:
        raise BadInput(f"A pause lasts from 14 to {LONGEST_PAUSE_DAYS} days")
    first = parse_day(first_text)
    if first < clock.today:
        raise BadInput("A pause cannot begin in the past")
    held["pause_from"] = first.isoformat()
    held["pause_until"] = add_days(first, days - 1).isoformat()
    held["until"] = add_days(parse_day(held["until"]), days).isoformat()
    return dict(held, member=member_id)


def end_passes(store, clock):
    """Every morning: whoever has a month or annual pass that ended becomes a guest again."""
    ended = []
    for member in store["members"].values():
        held = member.get("pass", {})
        if held.get("what") in ("month", "annual") and held["until"] < clock.today.isoformat():
            if member["kind"] != "guest":
                members.change_kind(store, member["id"], "guest")
                ended.append(member["id"])
    return {"ended": ended}
