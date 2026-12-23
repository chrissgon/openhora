"""The members.

Everybody who rents or books is a member record, also a guest who comes once: the kind says what they pay. The rules
are in ``docs/product/members.md``. The kind can change (somebody buys an annual pass), so every booking keeps the
amounts that were computed when it was made and nothing looks the kind up again later (decision 0003).
"""

from hall.clock import age_on, parse_day
from hall.errors import BadInput, NotFound

KINDS = ("guest", "month", "annual")

#: Reduction on gear fees for annual members, in percent.
ANNUAL_GEAR_REDUCTION = 20

#: From this age a climber may rent without an adult.
ADULT = 18


def add(store, clock, name, birth_date, kind, mail=""):
    if kind not in KINDS:
        raise BadInput(f"'{kind}' is not a kind of member; it is one of {', '.join(KINDS)}")
    if not name.strip():
        raise BadInput("A member needs a name")
    born = parse_day(birth_date)
    if born >= clock.today:
        raise BadInput("The birth date is in the future")
    number = store.next_id("M")
    store["members"][number] = {
        "id": number,
        "name": name.strip(),
        "birth_date": born.isoformat(),
        "kind": kind,
        "mail": mail,
        "since": clock.today.isoformat(),
        "guardian": "",
    }
    return store["members"][number]


def get(store, number):
    found = store["members"].get(number)
    if found is None:
        raise NotFound(f"There is no member '{number}'")
    return found


def change_kind(store, number, kind):
    """Bookings that already exist keep their amounts; only new ones see the new kind."""
    if kind not in KINDS:
        raise BadInput(f"'{kind}' is not a kind of member; it is one of {', '.join(KINDS)}")
    member = get(store, number)
    member["kind"] = kind
    return member


def set_guardian(store, number, guardian):
    adult = get(store, guardian)
    member = get(store, number)
    if number == guardian:
        raise BadInput("Nobody is their own guardian")
    member["guardian"] = adult["id"]
    return member


def is_annual(member):
    return member["kind"] == "annual"


def may_rent_alone(member, day):
    """Below 18 a guardian has to be on the record, see docs/product/members.md."""
    if age_on(parse_day(member["birth_date"]), day) >= ADULT:
        return True
    return bool(member.get("guardian"))
