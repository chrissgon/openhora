"""The commands. One JSON object on standard output, always (decision 0002).

    exit 0   it was done, the object says what
    exit 2   a rule said no, the object is {"error": code, "message": text, ...}
    exit 1   a bug

docs/development/cli.md lists every command with its answer; keep the two together.
"""
import argparse
import json
import sys
from pathlib import Path

import shop
from shop import (audit, catalog, checkout, clock, credit, customers, db, events, export, mailer, money, pricing, promos,
                  refunds, reports, staff, stock)
from shop.errors import ShopError

DATA = Path(__file__).parent.parent / "data"


def build_parser():
    parser = argparse.ArgumentParser(prog="shop", description="The Thistledice shop application.")
    parser.add_argument("--db", default="shop.db", help="the database file")
    parser.add_argument("--now", help="pretend it is this time, for tests: 2026-11-10T14:00")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("version", help="the version of the application")
    init = commands.add_parser("init", help="create the database and load data/")
    init.add_argument("--data", default=str(DATA))

    product = commands.add_parser("product", help="look at and change products").add_subparsers(dest="action", required=True)
    product.add_parser("show").add_argument("sku")
    find = product.add_parser("find")
    find.add_argument("words", nargs="*")
    find.add_argument("--kind", choices=catalog.KINDS)
    price = product.add_parser("price")
    price.add_argument("sku")
    price.add_argument("amount")
    price.add_argument("--by", required=True)
    product.add_parser("low")

    customer = commands.add_parser("customer", help="look at and change customers").add_subparsers(dest="action", required=True)
    customer.add_parser("show").add_argument("customer")
    add = customer.add_parser("add")
    add.add_argument("name")
    add.add_argument("email")
    for action in ("block", "unblock", "close"):
        sub = customer.add_parser(action)
        sub.add_argument("customer")
        sub.add_argument("--by", required=True)

    for name in ("quote", "checkout"):
        sub = commands.add_parser(name, help="price an order" if name == "quote" else "place and pay an order")
        sub.add_argument("--item", action="append", default=[], help="SKU or SKU:QUANTITY; may be repeated")
        sub.add_argument("--ship", choices=("home", "pickup"), default="pickup")
        sub.add_argument("--promo")
        if name == "checkout":
            sub.add_argument("--customer", required=True)
            sub.add_argument("--card", help="the token of the payment company")
            sub.add_argument("--credit", action="store_true", help="use store credit first")

    commands.add_parser("order", help="show an order").add_argument("number", type=int)
    refund = commands.add_parser("refund", help="take items back")
    refund.add_argument("number", type=int)
    refund.add_argument("--item", action="append", default=[])
    refund.add_argument("--by", required=True)
    refund.add_argument("--to-credit", action="store_true", help="the customer takes store credit instead")

    credits = commands.add_parser("credit", help="store credit").add_subparsers(dest="action", required=True)
    give = credits.add_parser("add")
    give.add_argument("customer")
    give.add_argument("amount", help="for a trade-in: the valuation, without the bonus")
    give.add_argument("--reason", choices=credit.REASONS, required=True)
    give.add_argument("--by", required=True)
    give.add_argument("--note", default="", help="for us; never leaves the shop")
    credits.add_parser("show").add_argument("customer")
    credits.add_parser("expire", help="the nightly job: write off what has ended")

    commands.add_parser("events", help="the coming events")

    shelf = commands.add_parser("stock", help="deliveries, damage and counting").add_subparsers(dest="action", required=True)
    deliver = shelf.add_parser("deliver")
    deliver.add_argument("supplier")
    deliver.add_argument("note")
    deliver.add_argument("--item", action="append", default=[])
    deliver.add_argument("--by", required=True)
    for action in ("damaged", "count"):
        sub = shelf.add_parser(action)
        sub.add_argument("sku")
        sub.add_argument("quantity", type=int)
        sub.add_argument("--by", required=True)
    shelf.add_parser("history").add_argument("sku")

    mail = commands.add_parser("mail", help="write the text of an e-mail")
    mail.add_argument("kind", choices=("order", "refund"))
    mail.add_argument("number", type=int)

    report = commands.add_parser("report", help="reports for the office").add_subparsers(dest="action", required=True)
    report.add_parser("day").add_argument("--date", required=True)
    best = report.add_parser("best")
    best.add_argument("--from", dest="date_from", required=True)
    best.add_argument("--to", dest="date_to", required=True)

    out = commands.add_parser("export", help="files for the bookkeeping program")
    out.add_argument("what", choices=("sales", "payments", "credit"))
    out.add_argument("--from", dest="date_from", required=True)
    out.add_argument("--to", dest="date_to", required=True)
    out.add_argument("--out", required=True)

    log = commands.add_parser("audit", help="what staff did")
    log.add_argument("--subject")
    return parser


def run(args):
    if args.command == "version":
        return {"version": shop.__version__}
    conn = db.open_db(args.db, create=args.command == "init")
    try:
        return COMMANDS[args.command](conn, args)
    finally:
        conn.close()


def do_init(conn, args):
    data = Path(args.data)
    with db.transaction(conn):
        return {
            "products": catalog.load(conn, data / "products.csv"),
            "customers": customers.load(conn, data / "customers.csv"),
            "staff": staff.load(conn, data / "staff.csv"),
        }


def do_product(conn, args):
    if args.action == "show":
        return catalog.describe(catalog.get(conn, args.sku))
    if args.action == "find":
        return {"products": [catalog.describe(r) for r in catalog.search(conn, args.words, args.kind)]}
    if args.action == "low":
        return {"products": [catalog.describe(r) for r in catalog.low_stock(conn)]}
    staff.may(conn, args.by, "price")
    with db.transaction(conn):
        catalog.set_price(conn, args.sku, money.parse(args.amount))
        audit.write(conn, args.by, "price", args.sku, args.amount)
    return catalog.describe(catalog.get(conn, args.sku))


def do_customer(conn, args):
    if args.action == "add":
        with db.transaction(conn):
            number = customers.add(conn, args.name, args.email)
        return customers.describe(customers.get(conn, number))
    if args.action != "show":
        staff.may(conn, args.by, "close" if args.action == "close" else "block")
        with db.transaction(conn):
            getattr(customers, args.action)(conn, args.customer)
            audit.write(conn, args.by, args.action, args.customer)
    return customers.describe(customers.get(conn, args.customer))


def do_quote(conn, args):
    return pricing.quote(conn, pricing.read_items(args.item), args.ship, args.promo)


def do_checkout(conn, args):
    return checkout.place(conn, args.customer, pricing.read_items(args.item), args.ship, args.promo, args.card,
                          args.credit)


def do_order(conn, args):
    return checkout.describe(conn, args.number)


def do_refund(conn, args):
    return refunds.refund(conn, args.number, pricing.read_items(args.item), args.by, args.to_credit)


def do_credit(conn, args):
    if args.action == "add":
        return credit.add(conn, args.customer, money.parse(args.amount), args.reason, args.by, args.note)
    if args.action == "show":
        return credit.show(conn, args.customer)
    return credit.expire(conn)


def do_events(conn, args):
    return {"events": events.upcoming(conn)}


def do_stock(conn, args):
    if args.action == "deliver":
        return stock.deliver(conn, args.supplier, args.note, pricing.read_items(args.item), args.by)
    if args.action == "history":
        return {"sku": args.sku, "changes": stock.history(conn, args.sku)}
    return getattr(stock, args.action)(conn, args.sku, args.quantity, args.by)


def do_mail(conn, args):
    return (mailer.order_confirmation if args.kind == "order" else mailer.refund_notice)(conn, args.number)


def do_report(conn, args):
    if args.action == "day":
        return reports.day(conn, clock.day(args.date).isoformat())
    return {"products": reports.best_sellers(conn, *export.period(args.date_from, args.date_to))}


def do_export(conn, args):
    return getattr(export, args.what)(conn, args.date_from, args.date_to, args.out)


def do_audit(conn, args):
    return {"acts": [dict(r) for r in audit.read(conn, args.subject)]}


COMMANDS = {
    "init": do_init, "product": do_product, "customer": do_customer, "quote": do_quote, "checkout": do_checkout,
    "order": do_order, "refund": do_refund, "credit": do_credit, "events": do_events, "stock": do_stock, "mail": do_mail,
    "report": do_report, "export": do_export, "audit": do_audit,
}


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        clock.fix(args.now)
        answer, code = run(args), 0
    except ShopError as error:
        answer, code = error.as_dict(), 2
    print(json.dumps(answer, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
