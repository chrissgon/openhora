"""What a trip costs. The amounts are in config/fares.json; the rules are in docs/product/fares.md."""

from tarsk import config, money
from tarsk.errors import NotAllowed

VEHICLES = ("car", "van")


def is_group(adults, children):
    return adults + children >= config.rules()["groups"]["from_people"]


def price(route, adults=0, children=0, bikes=0, dogs=0, vehicle=None, resident=False):
    """The lines of a booking: a list of (what, number, cents for one, cents)."""
    table = config.fares()
    fare = table["routes"][route]
    if adults + children < 1:
        raise NotAllowed("A booking needs at least one person.")
    if resident:
        adult = table["resident_adult"][route]
    elif is_group(adults, children):
        adult = table["group_adult"][route]
    else:
        adult = fare["adult"]
    lines = []

    def add(what, number, each):
        if number:
            lines.append({"what": what, "number": number, "each_cents": each, "cents": number * each})

    add("adult", adults, adult)
    add("child", children, money.half(adult))
    add("bike", bikes, fare["bike"])
    add("dog", dogs, fare["dog"])
    if vehicle:
        if vehicle not in VEHICLES or not fare[vehicle]:
            raise NotAllowed("This ship does not take vehicles of this kind.")
        add(vehicle, 1, fare[vehicle])
    return lines


def total(lines):
    return sum(line["cents"] for line in lines)


def day_ticket(adults=0, children=0):
    """The 24-hour ticket: any number of trips on both routes, from the first check-in on."""
    table = config.fares()["day_ticket"]
    return adults * table["adult"] + children * table["child"]
