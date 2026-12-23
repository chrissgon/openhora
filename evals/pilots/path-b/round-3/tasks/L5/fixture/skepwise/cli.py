"""The commands. Each prints one JSON object; exit 0 when it was done, 2 when it was refused. docs/development/commands.md"""
import argparse
import json
import sys
from pathlib import Path

import skepwise
from skepwise import (checkup, dates, feeding, harvests, hives, importing, inspections, mites, queens, register, reminders, reports,
                      treatments, weights)
from skepwise.book import Book
from skepwise.errors import Refused, refuse


def build_parser():
    parser = argparse.ArgumentParser(prog="skepwise", description="The records of a beekeeper.")
    parser.add_argument("--book", default="my-book", help="the folder with the book")
    parser.add_argument("--today", help="pretend it is this day: 2026-06-30")
    top = parser.add_subparsers(dest="command", required=True)

    def add(name, *words, into=top, **options):
        command = into.add_parser(name)
        for word in words:
            command.add_argument(word)
        for option, how in options.items():
            command.add_argument(f"--{option}", **how)
        return command

    text, flag = {"default": None}, {"action": "store_true"}
    add("version")
    add("init", "keeper")
    group = add("apiary").add_subparsers(dest="action", required=True)
    add("add", "name", into=group, place={"default": ""})
    add("list", into=group)
    group = add("hive").add_subparsers(dest="action", required=True)
    add("add", "name", "apiary", into=group, day=text)
    add("move", "hive", "apiary", into=group, day=text)
    add("close", "hive", into=group, reason={"required": True}, day=text)
    add("show", "hive", into=group)
    add("list", into=group, all=flag)
    add("queen", "hive", "born", marked=flag, origin={"default": "unknown"}, day=text)
    add("inspect", "hive", day=text, queen=flag, brood={"type": int, "default": 0}, food={"type": float, "default": 0.0},
        temper={"default": "calm"}, note={"default": ""})
    add("inspections", "hive")
    add("treat", "hive", "product", first=text, last=text, amount={"default": ""}, reason={"default": "mites"})
    add("treatments", "hive")
    group = add("mites").add_subparsers(dest="action", required=True)
    add("board", "hive", "mites", into=group, first={"required": True}, last=text)
    add("wash", "hive", "mites", "bees", into=group, day=text)
    add("list", "hive", into=group)
    add("harvest", "hive", "kg", day=text, water={"type": float, "default": None})
    add("harvests", year={"type": int, "default": None})
    add("label", "harvest", grams={"type": int, "default": 500})
    add("feed", "hive", "kind", "kg", day=text)
    add("syrup", "water", ratio={"default": "1:1"})
    add("weigh", "hive", "kg", day=text)
    command = add("gain", "hive")
    command.add_argument("--from", dest="first", required=True)
    command.add_argument("--to", dest="last", required=True)
    add("reminders")
    add("checkup")
    add("report", "year", unit={"default": "kg"})
    command = add("register")
    command.add_argument("--from", dest="first", required=True)
    command.add_argument("--to", dest="last", required=True)
    command.add_argument("--out", required=True)
    add("import", "what", "file")
    return parser


def numeric(kind, value):
    try:
        return kind(value)
    except ValueError:
        refuse("bad_number", f"not a number: {value!r}")


def act(book, args):
    c, action = args.command, getattr(args, "action", None)
    if c == "apiary":
        return hives.add_apiary(book, args.name, args.place) if action == "add" else {"apiaries": book.apiaries}
    if c == "hive":
        if action == "add":
            return hives.add(book, args.name, args.apiary, args.day)
        if action == "move":
            return hives.move(book, args.hive, args.apiary, args.day)
        if action == "close":
            return hives.close(book, args.hive, args.reason, args.day)
        return hives.describe(book, args.hive) if action == "show" else {"hives": hives.listed(book, args.all)}
    if c == "queen":
        return queens.add(book, args.hive, numeric(int, args.born), args.marked, args.origin, args.day)
    if c == "inspect":
        return inspections.add(book, args.hive, args.day, args.queen, args.brood, args.food, args.temper, args.note)
    if c == "inspections":
        return {"inspections": inspections.listed(book, args.hive)}
    if c == "treat":
        return treatments.add(book, args.hive, args.product, args.first, args.last, args.amount, args.reason)
    if c == "treatments":
        return {"treatments": treatments.listed(book, args.hive)}
    if c == "mites":
        if action == "board":
            return mites.add_board(book, args.hive, numeric(int, args.mites), args.first, args.last)
        if action == "wash":
            return mites.add_wash(book, args.hive, numeric(int, args.mites), numeric(int, args.bees), args.day)
        return {"counts": mites.listed(book, args.hive)}
    if c == "harvest":
        return harvests.add(book, args.hive, numeric(float, args.kg), args.day, args.water)
    if c == "harvests":
        return {"harvests": harvests.listed(book, args.year)}
    if c == "label":
        return harvests.label(book, args.harvest, args.grams)
    if c == "feed":
        return feeding.add(book, args.hive, args.kind, numeric(float, args.kg), args.day)
    if c == "weigh":
        return weights.add(book, args.hive, numeric(float, args.kg), args.day)
    if c == "gain":
        return weights.gain(book, args.hive, args.first, args.last)
    if c == "reminders":
        return {"day": dates.today().isoformat(), "reminders": reminders.today(book)}
    if c == "checkup":
        return {"day": dates.today().isoformat(), "look_at": checkup.look(book)}
    if c == "report":
        return reports.year(book, numeric(int, args.year), args.unit)
    if c == "register":
        return register.write(book, args.first, args.last, args.out)
    if c == "import":
        what = {"weights": importing.weights_file, "inspections": importing.inspections_file}
        if args.what not in what:
            refuse("bad_kind", f"import takes {' or '.join(what)}")
        return what[args.what](book, args.file)
    raise AssertionError(c)


def run(args):
    if args.command == "version":
        return {"version": skepwise.__version__}
    if args.command == "syrup":
        return feeding.syrup(numeric(float, args.water), args.ratio)
    if args.command == "init":
        if (Path(args.book) / "book.json").exists():
            refuse("book_exists", f"there is a book in {args.book} already")
        book, answer = Book.new(args.keeper, args.book), {"book": args.book, "keeper": args.keeper}
    else:
        book = Book.open(args.book)
        answer = act(book, args)
    if book.changed:
        book.save()
    return answer


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        dates.set_today(args.today)
        answer, code = run(args), 0
    except Refused as refused:
        answer, code = refused.as_dict(), 2
    print(json.dumps(answer, ensure_ascii=False, indent=2))
    return code
