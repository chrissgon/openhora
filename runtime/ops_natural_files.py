#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The files family of the natural writes, with the project (package NR-5a): a new file and the saving of a file the sender sent. Each
slot is code: the account is a service word of the line (or a Google Doc), the one account that lists folders, `accounts.default`, or the person's choice; a folder is a name the
account lists, folded, or the default; a file name must pass the same check the typed command's does (runtime/files_document.py) and is asked when it does not; no line replaces the text of a file
(`ops_natural_writes.NOT_FROM_A_LINE`, 1506); the file to save is
a file THIS sender sent: exactly one, or exactly one of the kind the line names, else the sender's files are listed (a file of someone else is never named).

resolve(ctx, op, slots, channel, sender, said) -> {"args"} | {"ask"} | {"say"} (the interface of runtime/natural_writes.py).
seed(op, decision, line)                the seed of `ops_natural_writes.open_line` for a new file the interpreter decided (file-create), built from the spans its check verified, or None: the closed
                                        forms ("chamado <name>") are not asked. It carries `name`, `content` and `folder`; a `folder` span that is only a word for a service ("drive", "onedrive") is no folder: it
                                        names the account when it names exactly one service and nothing when it is the bare "drive" (ops_file_read.GENERIC). The `content` is cut from the line as typed, line breaks included, when the line holds it in one form. A decision with no `content` gives None (the closed
                                        forms read nothing either: the person is told it could not be prepared); one with no `name`, or a name the check of the file names refuses, is asked the name by `resolve`.

Sibling of runtime/ops_natural_writes.py. Standard library only. Runs on Python 3.9: python3 runtime/ops_natural_files.py --help
"""
from __future__ import annotations

import re
import sys
import unicodedata

import attachments as att
import files_document as fd
import natural
import ops_actor
import ops_core as core
import ops_file_read
import ops_natural_writes
import turn_gate

CARDS_MAX = 5      # the most cards of held files one line brings back


def held_files(ctx: dict, channel, sender) -> list:
    """The files held for an answer that THIS caller may name: on a messaging app only those the sender sent; the terminal and the page see them all. Oldest first."""
    rows = core._stored(ctx, ctx["store"].attachments_list, ["held"])
    if channel == att.CHANNEL:
        platform, ident = ops_actor.split(sender)
        rows = [r for r in rows if (r["platform"], r["sender"]) == (platform, ident)]
    return [att.public(r) for r in rows]


def _create(ctx: dict, slots: dict):
    w = ops_natural_writes
    wanted = slots.get("account") or ("google" if slots.get("gdoc") else None)
    state, account = w.pick_account(ctx, wanted, "folders")
    if state == "spec":
        return account
    state, folder = w.named_target(ctx, account, "folders", slots.get("folder"), "folder")
    if state == "spec":
        return folder
    name = slots.get("name")
    if not name:          # a file the interpreter decided with no name (`seed`): the name is asked, as for a name with no extension
        return w.ask_spec("name", "NW_ASK_FILE_NAME")
    if slots.get("gdoc") and not fd.extension_of(name):
        name = name + "." + fd.GDOC_WORD
    if fd.name_problem(fd.typed_name(name), fd.CREATE_EXTENSIONS + (fd.GDOC_WORD,)):
        return w.ask_spec("name", "NW_ASK_FILE_NAME")
    args = {"account": account, "file_name": name, "content": slots["content"]}
    origins = {"account": turn_gate.account_origin(slots, wanted), "file_name": turn_gate.origin_of(slots, "name", "line-span"), "content": turn_gate.origin_of(slots, "content", "line-span")}
    if folder:
        args["folder"] = folder
        origins["folder"] = turn_gate.origin_of(slots, "folder", "line-span")
    return {"args": args, "origins": origins}


def _save(ctx: dict, slots: dict, channel, sender):
    w = ops_natural_writes
    if slots.get("attachment") is not None and slots["attachment"] not in [r["id"] for r in held_files(ctx, channel, sender)]:
        return w.say_spec("ATT_NO_SUCH", n=slots["attachment"])          # a file somebody else sent, or one no longer held, is a file that does not exist
    if slots.get("attachment") is None:
        held = held_files(ctx, channel, sender)
        if not held:
            return w.say_spec("NW_NO_HELD")
        if slots.get("kind") == "image":
            held = [r for r in held if r.get("save_only")]
            if not held:
                return w.say_spec("NW_NO_HELD_KIND", kind=slots["kind"])
        elif slots.get("kind"):
            held = [r for r in held if r.get("kind") == slots["kind"] or str(r.get("name") or "").lower().endswith("." + slots["kind"])]
            if not held:
                return w.say_spec("NW_NO_HELD_KIND", kind=slots["kind"])
        if len(held) > 1:          # which of several files: the card of each, with its buttons, is sent again (package ATT-3); no numbered question
            return w.cards_spec([r["id"] for r in held[-CARDS_MAX:]], "NW_WHICH_FILE")
        slots = dict(slots, attachment=held[0]["id"])
    state, account = w.pick_account(ctx, slots.get("account"), "folders")
    if state == "spec":
        if account.get("ask", {}).get("need") == "account":          # both services could serve it and the line names none: the file's card offers each (package ATT-3)
            return w.cards_spec([slots["attachment"]], "NW_PICK_ON_CARD")
        return account
    listed = list(((ctx["cfg"].get("accounts") or {}).get(account) or {}).get("folders") or {})
    folder_origin = turn_gate.origin_of(slots, "folder", "line-span")
    if slots.get("folder") is None and listed and "default" not in listed and slots.get("_folders"):
        # a caption or a button of a file's card never opens a question: a folder list with no `default` leaves the file's card (a caption), or takes the first folder listed (a
        # button; the card of the save names the folder, and the approval is of that card)
        if slots["_folders"] == "silent":
            return {"silent": True}
        slots = dict(slots, folder=listed[0])
        folder_origin = "config"          # the first folder the project lists: the card names it and the approval is of that card
    state, folder = w.named_target(ctx, account, "folders", slots.get("folder"), "folder")
    if state == "spec":
        return folder
    args = {"account": account, "attachment": slots["attachment"]}
    origins = {"account": turn_gate.account_origin(slots, slots.get("account")), "attachment": "held"}          # a file this sender sent and the hold keeps: `held_files` was asked above, for this sender
    if folder:
        args["folder"] = folder
        origins["folder"] = folder_origin
    return {"args": args, "origins": origins}


def _in_word(char: str) -> bool:
    return char.isalnum() or char == "_" or unicodedata.category(char).startswith("M")      # an accent written apart belongs to its letter


def _cuts(line: str, at: int) -> bool:
    """Whether a cut of the line before its character `at` splits a word or a number (a figure with a point, a comma or a colon inside it is one number)."""
    if not 0 < at < len(line):
        return False
    before, after = line[at - 1], line[at]
    if _in_word(before) and _in_word(after):
        return True
    if after in ".,:" and before.isdigit():
        return line[at + 1:at + 2].isdigit()
    return before in ".,:" and after.isdigit() and line[max(at - 2, 0):at - 1].isdigit()


def _places(span: str, line: str) -> list:
    """The places (start, end) of the line that hold the words of `span` with any white space between them and cut no word and no number."""
    words = span.split()
    if not words:
        return []
    pattern = "(?=(" + r"\s+".join(map(re.escape, words)) + "))"          # a look-ahead, so that two places that overlap are both seen
    return [m.span(1) for m in re.finditer(pattern, line) if not _cuts(line, m.start(1)) and not _cuts(line, m.end(1))]


def _as_typed(content: str, line: str):
    """The text as typed, line breaks included, when the line holds it in one form; else as the model copied it."""
    found = {line[a:b] for a, b in _places(content, line)}
    return found.pop() if len(found) == 1 else content


def seed(op: str, decision: dict, line: str):
    """The seed of a new file (see the module's text), or None when the operation is not a new file or the decision has no content."""
    if op != "file-create":
        return None
    spans = decision.get("spans") or {}
    content = spans.get("content")
    if not content or not content.strip():
        return None
    slots = {"content": _as_typed(content, line)}
    name = (spans.get("name") or "").strip()
    if name:
        slots["name"] = name
    folder = (spans.get("folder") or "").strip()
    if folder:
        if natural.ascii_normal(folder) in ops_file_read.GENERIC:
            pass          # the bare "drive" is what a person calls their cloud folder: no folder and no account (the family asks which account when two have folders)
        elif (service := ops_file_read._service_of(folder)) is not None:
            slots["account"] = service          # "onedrive" names the account, not a folder
        else:
            slots["folder"] = folder
    # provenance: the name, the content and the folder are spans of the line the interpreter's check verified; the account is a service word of the line
    return turn_gate.Seed({"op": op, "slots": slots}, {key: "line-span" for key in ("name", "content", "folder", "account") if key in slots})


def resolve(ctx: dict, op: str, slots: dict, channel, sender, said):
    if op == "file-create":
        return _create(ctx, slots)
    return _save(ctx, slots, channel, sender)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
