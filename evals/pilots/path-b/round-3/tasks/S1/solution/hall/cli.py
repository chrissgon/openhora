"""The command line: the only door to the application.

``python3 -m hall [--store FILE] [--now 2026-09-04T18:30] COMMAND ...``

A command prints one JSON object, except receipts, messages and exports, which print their text. Exit code 0 means the
action was done and saved. Exit code 2 means a rule of the hall refused it: nothing was saved, and the JSON object has
``error`` and ``message``. The tablet reads the names of the fields, see ``docs/operations/tablet-contract.md``.
"""

import argparse
import json
import sys

import hall
from hall import (
    catalogue, config, course_bookings, courses, exports, ledger, members, messages, passes, receipts, refunds,
    rentals, reports, stock, vouchers, waiting, waivers,
)
from hall.clock import Clock, parse_day
from hall.errors import HallError
from hall.money import parse_euros
from hall.storage import Store


def build_parser():
    parser = argparse.ArgumentParser(prog="hall", description="The booking application of Sallowcrag Hall")
    parser.add_argument("--store", default=config.DEFAULT_STORE, help="the file with the records")
    parser.add_argument("--now", help="act as if it were this moment, for example 2026-09-04T18:30")
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, text):
        return commands.add_parser(name, help=text, description=text)

    command("version", "the version of the application")

    c = command("member-add", "a new member or guest")
    c.add_argument("--name", required=True)
    c.add_argument("--born", required=True)
    c.add_argument("--kind", default="guest")
    c.add_argument("--mail", default="")
    c = command("member-show", "one member")
    c.add_argument("--member", required=True)
    c = command("member-kind", "change the kind of a member")
    c.add_argument("--member", required=True)
    c.add_argument("--kind", required=True)
    c = command("member-guardian", "name the adult who answers for a young climber")
    c.add_argument("--member", required=True)
    c.add_argument("--guardian", required=True)
    c = command("waiver-sign", "note that a waiver was signed today")
    c.add_argument("--member", required=True)

    c = command("pass-buy", "sell an entry, a card or a pass")
    c.add_argument("--member", required=True)
    c.add_argument("--what", required=True, choices=("single", "card", "month", "annual"))
    c = command("pass-enter", "somebody enters with a pass")
    c.add_argument("--member", required=True)
    c = command("pass-pause", "let an annual pass rest")
    c.add_argument("--member", required=True)
    c.add_argument("--from-day", required=True)
    c.add_argument("--days", type=int, required=True)
    command("pass-end", "every morning: members whose pass has ended become guests")

    command("gear-list", "the catalogue")
    c = command("gear-free", "how many pieces are free")
    c.add_argument("--item", required=True)
    c.add_argument("--start", required=True)
    c.add_argument("--days", type=int, default=1)

    for name, text in (("quote", "what a rental would cost"), ("rent", "book a rental and take the fee")):
        c = command(name, text)
        c.add_argument("--member", required=True)
        c.add_argument("--items", required=True, help="codes with commas, for example shoes,harness")
        c.add_argument("--start", required=True)
        c.add_argument("--days", type=int, default=1)
        c.add_argument("--voucher")
        c.add_argument("--course-booking")
        if name == "rent":
            c.add_argument("--method", default="card", choices=("card", "cash"))
    c = command("handover", "the gear leaves the desk")
    c.add_argument("--rental", required=True)
    c.add_argument("--deposit-method", default="card", choices=("card", "cash"))
    c = command("return", "the gear comes back")
    c.add_argument("--rental", required=True)
    c.add_argument("--condition", action="append", metavar="ITEM=WORD",
                   help="ok, damaged, lost or reported; can be repeated; ok when an item is not named")
    c.add_argument("--approved-by")
    c.add_argument("--method", default="card", choices=("card", "cash"))
    c = command("rental-show", "one rental")
    c.add_argument("--rental", required=True)
    c = command("rental-cancel", "cancel a rental before the handover")
    c.add_argument("--rental", required=True)

    c = command("course-list", "courses that have not begun")
    c.add_argument("--level")
    c = command("course-book", "book a place in a course")
    c.add_argument("--member", required=True)
    c.add_argument("--course", required=True)
    c.add_argument("--method", default="card", choices=("card", "cash"))
    c = command("course-cancel", "cancel a place in a course")
    c.add_argument("--booking", required=True)
    c = command("waiting-join", "put a member on the waiting list of a full course")
    c.add_argument("--member", required=True)
    c.add_argument("--course", required=True)
    c = command("waiting-leave", "take a member off the waiting list")
    c.add_argument("--member", required=True)
    c.add_argument("--course", required=True)
    c = command("waiting-next", "who is asked first when a place is free")
    c.add_argument("--course", required=True)

    c = command("voucher-sell", "sell a gift voucher")
    c.add_argument("--value", required=True)
    c.add_argument("--method", default="card", choices=("card", "cash"))
    c = command("voucher-show", "one voucher")
    c.add_argument("--voucher", required=True)

    c = command("refund", "give money back by hand")
    c.add_argument("--reference", required=True, help="a rental or a course booking")
    c.add_argument("--amount", required=True, help="in euros")
    c.add_argument("--reason", required=True)
    c.add_argument("--method", default="card", choices=("card", "cash"))
    c.add_argument("--approved-by")

    c = command("receipt", "the receipt of a rental or a course booking, as text")
    c.add_argument("--reference", required=True)
    c = command("message", "the mail for a rental or a course booking, as text")
    c.add_argument("--reference", required=True)
    c.add_argument("--kind", default="booked")

    c = command("ledger", "lines of the ledger")
    c.add_argument("--month")
    c.add_argument("--reference")
    c = command("report", "the numbers of a month")
    c.add_argument("--month", required=True)
    c = command("till", "what has to be in the till for a day")
    c.add_argument("--day", required=True)
    command("overdue", "gear that should be back")
    for name in ("rentals", "courses", "vouchers", "deposits"):
        c = command(f"export-{name}", f"the monthly file for the bookkeeper: {name}")
        c.add_argument("--month", required=True)
    return parser


def run(args, store, clock):
    """Does the action and returns what to print: a dictionary, or a text."""
    name = args.command
    if name == "version":
        return {"version": hall.__version__}
    if name == "member-add":
        return members.add(store, clock, args.name, args.born, args.kind, args.mail)
    if name == "member-show":
        member = members.get(store, args.member)
        return dict(member, waiver_until=waivers.valid_until(store, args.member) or "")
    if name == "member-kind":
        return members.change_kind(store, args.member, args.kind)
    if name == "member-guardian":
        return members.set_guardian(store, args.member, args.guardian)
    if name == "waiver-sign":
        return waivers.sign(store, clock, args.member)
    if name == "pass-buy":
        return passes.buy(store, clock, args.member, args.what)
    if name == "pass-enter":
        return passes.enter(store, clock, args.member)
    if name == "pass-pause":
        return passes.pause(store, clock, args.member, args.from_day, args.days)
    if name == "pass-end":
        return passes.end_passes(store, clock)
    if name == "gear-list":
        return {"items": [item.as_dict() for item in catalogue.all_items().values()]}
    if name == "gear-free":
        item = catalogue.item(args.item)
        return {"item": item.code, "free": stock.free(store, item, parse_day(args.start), args.days)}
    if name == "quote":
        return rentals.quote(store, clock, args.member, args.items, args.start, args.days, args.voucher,
                             args.course_booking)
    if name == "rent":
        return rentals.rent(store, clock, args.member, args.items, args.start, args.days, args.voucher,
                            args.course_booking, args.method)
    if name == "handover":
        return rentals.handover(store, clock, args.rental, args.deposit_method)
    if name == "return":
        return rentals.give_in(store, clock, args.rental, args.method, args.condition, args.approved_by)
    if name == "rental-show":
        return rentals.get(store, args.rental)
    if name == "rental-cancel":
        return rentals.cancel(store, clock, args.rental)
    if name == "course-list":
        return {"courses": [dict(c.as_dict(), places_left=course_bookings.places_left(store, c))
                            for c in courses.upcoming(clock.today, args.level)]}
    if name == "course-book":
        return course_bookings.book(store, clock, args.member, args.course, args.method)
    if name == "course-cancel":
        return course_bookings.cancel(store, clock, args.booking)
    if name == "waiting-join":
        return waiting.join(store, clock, args.member, args.course)
    if name == "waiting-leave":
        return waiting.leave(store, args.member, args.course)
    if name == "waiting-next":
        return {"next": waiting.next_up(store, args.course)}
    if name == "voucher-sell":
        return vouchers.issue(store, clock, parse_euros(args.value), args.method)
    if name == "voucher-show":
        return vouchers.get(store, args.voucher)
    if name == "refund":
        return refunds.give(store, clock, args.reference, parse_euros(args.amount), args.reason, args.method,
                            args.approved_by)
    if name == "receipt":
        record = refunds.booking_of(store, args.reference)
        make = receipts.for_rental if args.reference.startswith("R") else receipts.for_course
        return make(store, record)
    if name == "message":
        record = refunds.booking_of(store, args.reference)
        if args.reference.startswith("R"):
            return messages.for_rental(store, clock, record, args.kind)
        return messages.for_course(store, record)
    if name == "ledger":
        return {"lines": ledger.lines(store, month=args.month, reference=args.reference)}
    if name == "report":
        return reports.month(store, args.month)
    if name == "till":
        return reports.till(store, args.day)
    if name == "overdue":
        return {"overdue": reports.overdue(store, clock)}
    if name == "export-rentals":
        return exports.rentals(store, args.month)
    if name == "export-courses":
        return exports.courses(store, args.month)
    if name == "export-vouchers":
        return exports.vouchers(store, args.month)
    if name == "export-deposits":
        return exports.deposits(store, args.month)
    raise AssertionError(f"command without an action: {name}")


def main(argv=None, out=None):
    out = out or sys.stdout
    args = build_parser().parse_args(argv)
    try:
        clock = Clock.from_text(args.now) if args.now else Clock()
        store = Store(args.store)
        result = run(args, store, clock)
    except HallError as error:
        print(json.dumps(error.as_dict(), ensure_ascii=False), file=out)
        return 2
    store.save()
    if isinstance(result, str):
        out.write(result)
    else:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True), file=out)
    return 0
