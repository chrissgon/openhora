"""The commands of the desk. Each prints one JSON object; exit 0 when it was done, 2 when a rule refused it.

    python3 -m toollib --store library.json borrow M-014 T-020
"""
import argparse
import json
import sys
from pathlib import Path

import toollib
from toollib import (api, bench, charges, dates, loans, members, notices, render, reports, reservations, tools)
from toollib.errors import Refused, refuse
from toollib.store import Store

DATA = Path(__file__).parent.parent / "data"
READ_ONLY = {"find", "loan", "overdue", "notices", "print", "report", "version"}


def build_parser():
    parser = argparse.ArgumentParser(prog="toollib", description="The desk of the Hollowmere Tool Library.")
    parser.add_argument("--store", default="library-state.json", help="the file with the state")
    parser.add_argument("--today", help="pretend it is this day: 2026-11-03")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("version")
    commands.add_parser("init", help="make a new library from data/")

    borrow = commands.add_parser("borrow", help="lend a tool")
    borrow.add_argument("member")
    borrow.add_argument("tool")
    commands.add_parser("renew", help="renew a loan").add_argument("loan")
    back = commands.add_parser("return", help="take a tool back")
    back.add_argument("loan")
    back.add_argument("--dirty", action="store_true", help="it has to be cleaned")
    back.add_argument("--missing-part", action="store_true", help="a part is missing")
    lost = commands.add_parser("lost", help="the tool will not come back")
    lost.add_argument("loan")
    lost.add_argument("--note", default="")
    commands.add_parser("loan", help="show a loan").add_argument("loan")
    commands.add_parser("overdue", help="loans that are late")

    reserve = commands.add_parser("reserve", help="wait for a tool")
    reserve.add_argument("member")
    reserve.add_argument("tool")
    reserve.add_argument("--cancel", action="store_true")

    member = commands.add_parser("member", help="show or add a member").add_subparsers(dest="action", required=True)
    member.add_parser("show").add_argument("member")
    join = member.add_parser("join")
    join.add_argument("name")
    join.add_argument("email")
    join.add_argument("--kind", default="personal", choices=members.KINDS)
    pay = commands.add_parser("pay", help="take a payment, in cents")
    pay.add_argument("member")
    pay.add_argument("cents", type=int)

    find = commands.add_parser("find", help="find tools")
    find.add_argument("words", nargs="*")
    find.add_argument("--category")
    state = commands.add_parser("state", help="set the state of a tool")
    state.add_argument("tool")
    state.add_argument("state")

    seat = commands.add_parser("bench", help="the workshop").add_subparsers(dest="action", required=True)
    start = seat.add_parser("start")
    start.add_argument("member")
    start.add_argument("bench")
    start.add_argument("time")
    start.add_argument("hours", type=int)
    stop = seat.add_parser("stop")
    stop.add_argument("bench")
    stop.add_argument("time")

    commands.add_parser("notices", help="the messages of today")
    paper = commands.add_parser("print", help="the text of a receipt or a sign")
    paper.add_argument("what", choices=("loan", "return", "sign", "welcome"))
    paper.add_argument("which")

    report = commands.add_parser("report", help="numbers for the council")
    report.add_argument("what", choices=("late", "money", "open", "popular", "quiet"))
    report.add_argument("--year", type=int)

    request = commands.add_parser("request", help="call the interface of the platform")
    request.add_argument("method")
    request.add_argument("path")
    request.add_argument("body", nargs="?", default="{}")
    return parser


def run(args):
    if args.command == "version":
        return {"version": toollib.__version__}
    if args.command == "init":
        if Path(args.store).exists():
            refuse("library_exists", f"{args.store} is there already")
        store = Store.new(args.store)
        answer = {"tools": tools.load(store, DATA / "tools.csv"), "members": members.load(store, DATA / "members.csv")}
    else:
        store = Store.open(args.store)
        answer = act(store, args)
    if args.command not in READ_ONLY:
        store.save()
    return answer


def act(store, args):
    c = args.command
    if c == "borrow":
        return loans.borrow(store, args.member, args.tool)
    if c == "renew":
        return loans.renew(store, args.loan)
    if c == "return":
        return loans.bring_back(store, args.loan, args.dirty, args.missing_part)
    if c == "lost":
        return loans.lose(store, args.loan, args.note)
    if c == "loan":
        return loans.describe(store, args.loan)
    if c == "overdue":
        return {"overdue": loans.overdue(store)}
    if c == "reserve":
        return (reservations.cancel if args.cancel else reservations.reserve)(store, args.member, args.tool)
    if c == "member":
        number = members.join(store, args.name, args.email, args.kind) if args.action == "join" else args.member
        return members.describe(store, number)
    if c == "pay":
        return {"member": args.member, "paid_cents": args.cents, "still_open_cents": charges.pay(store, args.member, args.cents)}
    if c == "find":
        return {"tools": tools.find(store, args.words, args.category)}
    if c == "state":
        tools.set_state(store, args.tool, args.state)
        return tools.describe(store, args.tool)
    if c == "bench":
        if args.action == "start":
            return bench.start(store, args.member, args.bench, args.time, args.hours)
        return bench.stop(store, args.bench, args.time)
    if c == "notices":
        return {"messages": notices.today(store)}
    if c == "print":
        if args.what == "sign":
            return render.sign(args.which)
        if args.what == "welcome":
            return render.fill("welcome", name=members.get(store, args.which)["name"])
        loan = loans.get(store, args.which)
        if args.what == "return" and not loan["returned"]:
            refuse("loan_is_open", f"{args.which} is not back yet", loan=args.which)
        return (render.loan_receipt if args.what == "loan" else render.return_receipt)(store, args.which)
    if c == "report":
        year = args.year or dates.today().year
        if args.what == "late":
            return reports.late_year(store, year)
        if args.what == "money":
            return reports.money_year(store, year)
        if args.what == "open":
            return {"open": reports.open_amounts(store)}
        if args.what == "quiet":
            return {"tools": reports.quiet(store)}
        return {"tools": reports.popular(store, year)}
    if c == "request":
        try:
            body = json.loads(args.body)
        except ValueError:
            refuse("bad_request", "the body is not JSON")
        status, answer = api.handle(store, args.method, args.path, body)
        return {"status": status, "body": answer}
    raise AssertionError(c)


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        dates.set_today(args.today)
        answer, code = run(args), 0
    except Refused as refused:
        answer, code = refused.as_dict(), 2
    print(json.dumps(answer, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
