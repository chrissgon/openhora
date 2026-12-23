"""The commands of the counter: python3 -m tarsk <command>. docs/operations/commands.md explains each of them."""

import argparse
import json
import sys

from tarsk import (__version__, bookings, cancellation, changes, clock, disruptions, exports, goods, kiosk, messages, passenger_list,
                   phone_menu, reminders, reports, standby, tickets, timetable)
from tarsk.errors import OfficeError
from tarsk.storage import Store


def parser():
    p = argparse.ArgumentParser(prog="tarsk", description="The ticket office of the Tarsk Line")
    p.add_argument("--store", default="office.json", help="the file with the bookings")
    p.add_argument("--now", help="another time than now, for tests and for looking back: 2027-05-05T09:00")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("sailings", help="the ships of a day")
    c.add_argument("--date", required=True)
    c.add_argument("--route")

    c = sub.add_parser("book", help="a new booking")
    c.add_argument("--sailing", required=True)
    c.add_argument("--name", required=True)
    c.add_argument("--email", required=True)
    for what in ("adults", "children", "bikes", "dogs"):
        c.add_argument("--" + what, type=int, default=0)
    c.add_argument("--vehicle", choices=["car", "van"])
    c.add_argument("--resident", action="store_true")
    c.add_argument("--partner")

    for name, text in (("show", "one booking"), ("cancel-quote", "what a cancellation would mean now"), ("cancel", "cancel a booking"),
                       ("ticket", "print the ticket"), ("receipt", "print the receipt"), ("kiosk", "the screen of the machine")):
        c = sub.add_parser(name, help=text)
        c.add_argument("--booking", required=True)

    c = sub.add_parser("change", help="move a booking to another ship")
    c.add_argument("--booking", required=True)
    c.add_argument("--sailing", required=True)

    c = sub.add_parser("mail", help="the text of a mail")
    c.add_argument("--booking", required=True)
    c.add_argument("--kind", required=True, choices=messages.KINDS)

    c = sub.add_parser("reminders", help="the reminders that are due now")
    c.add_argument("--mark", action="store_true", help="remember them as sent")

    c = sub.add_parser("standby-join", help="put somebody on the standby list")
    c.add_argument("--sailing", required=True)
    c.add_argument("--name", required=True)
    c.add_argument("--phone", required=True)
    c.add_argument("--people", type=int, default=1)

    c = sub.add_parser("standby", help="whom to phone now")
    c.add_argument("--sailing", required=True)

    c = sub.add_parser("stop-sailing", help="we do not sail: everybody gets the money back")
    c.add_argument("--sailing", required=True)
    c.add_argument("--reason", required=True)

    c = sub.add_parser("late-ship", help="money back because of a delay")
    c.add_argument("--booking", required=True)
    c.add_argument("--minutes", type=int, required=True)

    c = sub.add_parser("goods", help="announce dangerous goods")
    c.add_argument("--booking", required=True)
    c.add_argument("--kind", required=True)
    c.add_argument("--kilos", type=int, required=True)

    c = sub.add_parser("passenger-list", help="who is on board")
    c.add_argument("--sailing", required=True)

    c = sub.add_parser("day-ticket", help="print a 24-hour ticket")
    c.add_argument("--adults", type=int, default=0)
    c.add_argument("--children", type=int, default=0)

    c = sub.add_parser("phone-menu", help="what the telephone says")
    c.add_argument("--key", default="welcome")

    for name in ("report", "export-cancellations", "export-sales"):
        c = sub.add_parser(name)
        c.add_argument("--month", required=True, help="2027-05")
    return p


def run(args, store, moment):
    """(what to print, does the store have to be written)"""
    name = args.command
    if name == "sailings":
        from datetime import date

        return [{"sailing": s, "departure": clock.stamp(timetable.departure(s))} for s in timetable.sailings_on(date.fromisoformat(args.date), args.route)], False
    if name == "book":
        return bookings.book(store, moment, args.sailing, args.name, args.email, args.adults, args.children, args.bikes, args.dogs,
                             args.vehicle, args.resident, args.partner), True
    if name == "show":
        return bookings.get(store, args.booking), False
    if name == "cancel-quote":
        return cancellation.quote(bookings.get(store, args.booking), moment), False
    if name == "cancel":
        return cancellation.cancel(store, moment, args.booking), True
    if name == "change":
        return changes.change(store, moment, args.booking, args.sailing), True
    if name == "ticket":
        return tickets.ticket(bookings.get(store, args.booking)), False
    if name == "receipt":
        return tickets.receipt(bookings.get(store, args.booking)), False
    if name == "kiosk":
        booking = bookings.get(store, args.booking)
        return {"buttons": kiosk.buttons(booking, moment), "screen": kiosk.screen(booking, moment)}, False
    if name == "mail":
        return messages.make(bookings.get(store, args.booking), args.kind), False
    if name == "reminders":
        found = messages.reminders_due(store, moment)
        if args.mark:
            reminders.mark(store, [r for r, _, _ in found])
        return [{"booking": r, "to": to, "text": text} for r, to, text in found], args.mark
    if name == "standby-join":
        return standby.join(store, moment, args.sailing, args.name, args.phone, args.people), True
    if name == "standby":
        return {"opens_at": clock.stamp(standby.opens_at(args.sailing)), "phone_now": standby.offers(store, moment, args.sailing)}, False
    if name == "stop-sailing":
        return disruptions.stop(store, moment, args.sailing, args.reason), True
    if name == "late-ship":
        return disruptions.late(store, moment, args.booking, args.minutes), True
    if name == "goods":
        return goods.announce(store, moment, args.booking, args.kind, args.kilos), True
    if name == "passenger-list":
        return passenger_list.make(store, moment, args.sailing), False
    if name == "day-ticket":
        return tickets.day_ticket(moment, args.adults, args.children), False
    if name == "phone-menu":
        return phone_menu.say(args.key), False
    if name == "report":
        return reports.month(store, args.month), False
    if name == "export-cancellations":
        return exports.cancellations(store, args.month), False
    return exports.sales(store, args.month), False


def main(argv=None):
    args = parser().parse_args(argv)
    moment = clock.parse(args.now) if args.now else clock.now()
    store = Store(args.store)
    try:
        result, write = run(args, store, moment)
    except OfficeError as error:
        print(json.dumps({"error": error.code, "message": str(error)}, ensure_ascii=False))
        return 1
    if write:
        store.save()
    if isinstance(result, str):
        sys.stdout.write(result if result.endswith("\n") else result + "\n")
    else:
        print(json.dumps(result, indent=1, ensure_ascii=False))
    return 0
