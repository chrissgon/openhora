"""The commands. See `docs/architecture/commands.md`: every command that exists stands there, and a test looks.

Rules for each command:
- It prints one JSON object and nothing else. Exit code 0.
- What a person has done wrong is {"error": code, "message": sentence}, exit code 1. Nothing is saved.
- What depends on the day takes --date. The program never looks at the clock.
"""

import argparse
import json
import sys
from datetime import date

from . import checkup, families, finding, items, kinds, labels, ledger, notices, paperlist, reports, rooms, store, wishes, yearly
from .errors import Refused


def _day(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError("a day looks like this: 2026-02-23") from None


# ---- families -------------------------------------------------------------------------------


def family_join(data, a):
    family = families.join(data, a.name, a.room, a.date, a.mail)
    return {"family": family["id"], "buttons": ledger.balance(data, family["id"])}


def family_child(data, a):
    child = families.add_child(data, a.family, a.first_name, a.born, a.size, a.date)
    return {"family": a.family, "child": child["number"], "size": child["size"]}


def family_size(data, a):
    child = families.set_size(data, a.family, a.child, a.size, a.date)
    return {"family": a.family, "child": child["number"], "size": child["size"]}


def family_show(data, a):
    family = families.get(data, a.family)
    return {
        "family": family["id"],
        "name": family["name"],
        "room": family["room"],
        "buttons": ledger.balance(data, family["id"]),
        "children": [{"child": c["number"], "first_name": c["first_name"], "size": c["size"]} for c in family["children"]],
    }


def family_find(data, a):
    """A lost card. With --first-name it says whether the family has a child with this name, and no more."""
    found = finding.search(data, a.name)
    if a.first_name:
        found = [entry for entry in found if finding.is_child(data, entry["family"], a.first_name)]
    return {"families": found}


def family_leave(data, a):
    wishes.tidy(data, a.date)
    return {"left": wishes.leave(data, a.family, a.date)}


# ---- pieces ---------------------------------------------------------------------------------


def item_bring(data, a):
    wishes.tidy(data, a.date)
    item = items.bring(data, a.room, a.kind, a.size, a.season, a.condition, a.date, a.family)
    out = _came_in(data, {"item": item["id"], "worth": item["worth"], "state": item["state"]}, item)
    if a.family:
        out["buttons"] = ledger.balance(data, a.family)
    return out


def _came_in(data, out, item):
    """Rail or shelf? With the number of the family if it is the shelf."""
    if "wish" in item:
        out["set_aside_for"] = wishes.get(data, item["wish"])["family"]
    return out


def item_take(data, a):
    wishes.tidy(data, a.date)
    item = items.take(data, a.item, a.family, a.date)
    return {"item": item["id"], "state": item["state"], "paid": item["worth"], "buttons": ledger.balance(data, a.family)}


def item_back(data, a):
    item = items.bring_back(data, a.item, a.date)
    return _came_in(data, {"item": item["id"], "state": item["state"]}, item)


def item_remove(data, a):
    item = items.remove(data, a.item, a.why, a.date)
    return {"item": item["id"], "state": item["state"]}


def item_list(data, a):
    found = items.on_the_rail(data, a.room, a.kind, a.size, a.season)
    keys = ("id", "kind", "size", "season", "condition", "worth")
    return {"room": a.room, "items": [{key: item[key] for key in keys} for item in found]}


def item_show(data, a):
    item = items.get(data, a.item)
    return {key: item[key] for key in ("id", "room", "kind", "size", "season", "condition", "worth", "state", "came")}


def item_label(data, a):
    return {"item": a.item, "label": labels.label(items.get(data, a.item), a.fault)}


# ---- wishes ---------------------------------------------------------------------------------


def wish_add(data, a):
    wish = wishes.add(data, a.family, a.child, a.kind, a.size, a.date, a.season, a.condition)
    return {"wish": wish["id"], "state": wish["state"]}


def wish_list(data, a):
    keys = ("child", "kind", "size", "season", "condition", "state")
    out = []
    for wish in wishes.of_family(data, a.family):
        entry = {"wish": wish["id"], **{key: wish[key] for key in keys}}
        if "item" in wish:
            entry["item"], entry["until"] = wish["item"], items.get(data, wish["item"])["until"]
        out.append(entry)
    return {"family": a.family, "wishes": out}


def wish_withdraw(data, a):
    wishes.tidy(data, a.date)
    wish = wishes.withdraw(data, a.wish, a.date)
    return {"wish": wish["id"], "state": wish["state"]}


def wish_shelf(data, a):
    wishes.tidy(data, a.date)
    return {"room": a.room, "shelf": wishes.shelf(data, a.room)}


def wish_tidy(data, a):
    lapsed, again = wishes.tidy(data, a.date)
    return {"lapsed": lapsed, "set_aside": again}


# ---- rooms ----------------------------------------------------------------------------------


def room_list(data, a):
    return {"rooms": [{"room": key, "name": rooms.ROOMS[key]["name"], "open": rooms.described(key)} for key in rooms.ROOMS]}


def room_month(data, a):
    return reports.month(data, a.room, a.date.year, a.date.month)


def room_stock(data, a):
    old = reports.long_on_the_rail(data, a.room, a.date)
    sizes = {str(size): count for size, count in reports.stock(data, a.room).items()}
    return {"room": a.room, "sizes": sizes, "long_on_the_rail": [item["id"] for item in old]}


def room_notices(data, a):
    """Everything that should hang on the board now. Empty texts are left out."""
    texts = {"closed": notices.closed_notice(a.room, a.date), "short": notices.short_notice(data, a.room)}
    if a.date.day <= 7:
        year, number = (a.date.year, a.date.month - 1) if a.date.month > 1 else (a.date.year - 1, 12)
        texts["month"] = notices.month_notice(data, a.room, year, number)
    return {"room": a.room, "notices": {key: text for key, text in texts.items() if text}}


def room_paper(data, a):
    """Type in a paper list. The file is a text, see paperlist.py."""
    try:
        with open(a.file, encoding="utf-8") as file:
            text = file.read()
    except OSError:
        raise Refused("not-there", f"There is no file {a.file}.") from None
    rooms.check_room(a.room)
    done, not_done = paperlist.enter(data, a.room, text, a.date)
    return {"room": a.room, "done": done, "not_done": not_done}


# ---- the file -------------------------------------------------------------------------------


def file_check(data, a):
    return {"version": data["version"], "findings": checkup.look(data)}


def file_year(data, a):
    return {"year": a.year, "table": yearly.table(data, a.year)}


# ---- the parser -----------------------------------------------------------------------------


def parser():
    top = argparse.ArgumentParser(prog="smallcoat")
    top.add_argument("--data", required=True, help="the data file")
    groups = top.add_subparsers(dest="group", required=True)

    def group(name):
        return groups.add_parser(name).add_subparsers(dest="command", required=True)

    def command(where, name, run, *options, writes=True):
        made = where.add_parser(name)
        for flag, settings in options:
            made.add_argument(flag, **settings)
        made.set_defaults(run=run, writes=writes)

    must = {"required": True}
    day = ("--date", {"type": _day, "required": True})
    number = {"type": int, "required": True}
    family, room, item = ("--family", must), ("--room", must), ("--item", must)
    child, size = ("--child", number), ("--size", number)

    g = group("family")
    command(g, "join", family_join, ("--name", must), room, ("--mail", {}), day)
    command(g, "child", family_child, family, ("--first-name", must), ("--born", must), size, day)
    command(g, "size", family_size, family, child, size, day)
    command(g, "show", family_show, family, writes=False)
    command(g, "find", family_find, ("--name", must), ("--first-name", {}), writes=False)
    command(g, "leave", family_leave, family, day)

    g = group("item")
    command(g, "bring", item_bring, room, ("--kind", must), size, ("--season", {"default": "all-year"}),
            ("--condition", must), ("--family", {}), day)
    command(g, "take", item_take, item, family, day)
    command(g, "back", item_back, item, day)
    command(g, "remove", item_remove, item, ("--why", must), day)
    command(g, "list", item_list, room, ("--kind", {}), ("--size", {"type": int}),
            ("--season", {"choices": kinds.SEASONS}), writes=False)
    command(g, "show", item_show, item, writes=False)
    command(g, "label", item_label, item, ("--fault", {"default": ""}), writes=False)

    g = group("wish")
    command(g, "add", wish_add, family, child, ("--kind", must), size, ("--season", {}), ("--condition", {}), day)
    command(g, "list", wish_list, family, writes=False)
    command(g, "withdraw", wish_withdraw, ("--wish", must), day)
    command(g, "shelf", wish_shelf, room, day)
    command(g, "tidy", wish_tidy, day)

    g = group("room")
    command(g, "list", room_list, writes=False)
    command(g, "month", room_month, room, day, writes=False)
    command(g, "stock", room_stock, room, day, writes=False)
    command(g, "notices", room_notices, room, day, writes=False)
    command(g, "paper", room_paper, room, ("--file", must), day)

    g = group("file")
    command(g, "check", file_check, writes=False)
    command(g, "year", file_year, ("--year", number), writes=False)
    return top


def main(argv=None, out=None):
    arguments = parser().parse_args(argv)
    out = out or sys.stdout
    try:
        data = store.load(arguments.data)
        result = arguments.run(data, arguments)
        if arguments.writes:
            store.save(arguments.data, data)
    except Refused as error:
        print(json.dumps({"error": error.code, "message": error.message}, ensure_ascii=False), file=out)
        return 1
    print(json.dumps(result, ensure_ascii=False), file=out)
    return 0
