#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The files family of the natural writes, with the project (package NR-5a): a new file, a new revision of a file that is a source, the saving of a file the sender sent. Each
slot is code: the account is a service word of the line (or a Google Doc), the one account that lists folders, `accounts.default`, or the person's choice; a folder is a name the
account lists, folded, or the default; a file name must pass the same check the typed command's does (runtime/files_document.py) and is asked when it does not; the file to
replace is `source_resolve.resolve` over the registered Drive and OneDrive sources (one is used and named on the card, several are listed, none is said); the file to save is
a file THIS sender sent: exactly one, or exactly one of the kind the line names, else the sender's files are listed (a file of someone else is never named).

resolve(ctx, op, slots, channel, sender, said) -> {"args"} | {"ask"} | {"say"} (the interface of runtime/natural_writes.py).
seed(op, decision, line)                the seed of `ops_natural_writes.open_line` for a new file the interpreter decided (file-create), built from the spans its check verified, or None: the closed
                                        forms ("chamado <name>") are not asked. It carries `name`, `content` and `folder`; a `folder` span that is only a word for a service ("drive", "onedrive") is no folder: it
                                        names the account when it names exactly one service and nothing when it is the bare "drive" (ops_file_read.GENERIC). A decision with no `content` gives None (the closed
                                        forms read nothing either: the person is told it could not be prepared); one with no `name`, or a name the check of the file names refuses, is asked the name by `resolve`.
replace_seed(decision, line)            the seed for the new text of a file (file-replace, #1506): `words` from the span `file`, `content` the person's own text cut from the line AS TYPED (the model reads
                                        the line with its line breaks as spaces, so the words of its span are looked for with any white space between them), or None when a span is missing, the words are not
                                        in the line, or they stand twice with other white space. A place whose edge cuts a word or a number ("9h" of "19h", "50" of "10,50") is no place. The words of
                                        the file must stand in the line outside the content, else None. The closed forms are not asked: every wording takes this path, after the second look
                                        (runtime/ops_interpret.py). One source that does not hold every counted word of `words`, every number and every letter that stands alone in its name or id, or that has another
                                        extension than the one typed, is asked, as several are.

Sibling of runtime/ops_natural_writes.py. Standard library only. Runs on Python 3.9: python3 runtime/ops_natural_files.py --help
"""
from __future__ import annotations

import re
import sys
import unicodedata

import ask_select
import attachments as att
import files_document as fd
import natural
import ops_actor
import ops_core as core
import ops_file_read
import ops_natural_writes
import source_resolve
import sources
import turn_gate

CARDS_MAX = 5      # the most cards of held files one line brings back
SOURCE_ACCOUNT = {"drive": "google", "onedrive": "microsoft"}      # the type of a file source -> the account it belongs to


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


def _numbers(text: str) -> set:
    return set(re.findall(r"\d+", unicodedata.normalize("NFKC", text)))


def _extension(name: str) -> str:
    found = name.rpartition(".")[2].casefold() if "." in name else ""
    return found if found in source_resolve.EXTENSIONS else ""


def _letters(words: str) -> set:
    """The words of one letter that name a file ("turma B"), which source_resolve.words drops: every one that is no short stop word, and the last word whatever it is (a typed extension is no word here)."""
    plain = [w for w in ask_select.normal(words).split() if w not in source_resolve.EXTENSIONS]
    stop = set(natural.words_of("short_stop"))
    return {w for at, w in enumerate(plain) if len(w) == 1 and w.isalpha() and (at == len(plain) - 1 or w not in stop)}


def _holds_every_word(row: dict, words: str) -> bool:
    """Whether the source's name or its id holds every counted word of `words` (source_resolve.words, which drops a word of one character and an extension), every number of it, of
    any length, as a whole number, and every letter that stands alone (`_letters`); and an extension typed in `words` is the name's, when the name has one."""
    name, ident = source_resolve.label(row), row["id"].replace("-", " ")
    if not set(source_resolve.words(words)) <= set(source_resolve.words(name)) | set(source_resolve.words(ident)) or not _numbers(words) <= _numbers(name) | _numbers(ident):
        return False
    if not _letters(words) <= set(ask_select.normal(name).split()) | set(ask_select.normal(ident).split()):
        return False
    typed = {e.casefold() for e in re.findall(r"\w\.(\w+)", words)} & source_resolve.EXTENSIONS
    return not typed or not _extension(name) or typed == {_extension(name)}


def _replace(ctx: dict, slots: dict):
    w = ops_natural_writes
    rows = [r for r in sources.list_catalog(ctx, hashes=False) if r["type"] in SOURCE_ACCOUNT]
    if "file" in slots:
        chosen = [r for r in rows if r["id"] == slots["file"]]
    else:
        cue = (natural.words_of("cues") or [""])[0]
        found = source_resolve.resolve(f"{cue} {slots['words']}".strip(), rows)
        if found["kind"] == "one" and not _holds_every_word(found["rows"][0], slots["words"]):
            found = dict(found, kind="ask")          # #1506: a file that holds only part of what the person said is not taken: "the cv of the other shop" is not "cv"
        if found["kind"] == "ask":
            labels = {r["id"]: source_resolve.label(r) for r in found["rows"]}
            return w.ask_spec("file", "NW_ASK_FILE", options=[{"value": i, "label": labels[i]} for i in found["ids"]])
        if found["kind"] != "one":
            return w.say_spec("NAT_NO_SOURCE")
        chosen = found["rows"]
    if not chosen:
        return w.say_spec("NAT_NO_SOURCE")
    row = chosen[0]
    return {"args": {"account": SOURCE_ACCOUNT[row["type"]], "file": row["id"], "content": slots["content"]},
            "origins": {"account": "config", "file": turn_gate.origin_of(slots, "file", "grounded"), "content": turn_gate.origin_of(slots, "content", "line-span")}}      # the file: found by the words (the search over the registered sources) or chosen among those listed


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


def seed(op: str, decision: dict, line: str):
    """The seed of a new file (see the module's text), or None when the operation is not a new file or the decision has no content."""
    if op != "file-create":
        return None
    spans = decision.get("spans") or {}
    content = spans.get("content")
    if not content or not content.strip():
        return None
    slots = {"content": content}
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


def _outside(line: str, places: list) -> list:
    """The pieces of the line that no place covers."""
    pieces, done = [], 0
    for start, end in places:
        pieces.append(line[done:max(start, done)])
        done = max(done, end)
    return pieces + [line[done:]]


def replace_seed(decision: dict, line: str):
    """The seed of the new text of a file (see the module's text), or None."""
    spans = decision.get("spans") or {}
    words = (spans.get("file") or "").strip()
    places = _places(spans.get("content") or "", line)
    found = {line[start:end] for start, end in places}
    if len(found) != 1:
        return None
    named = natural.normal(words)
    if not named or not any(f" {named} " in f" {natural.normal(piece)} " for piece in _outside(line, places)):
        return None          # a file named only inside its new text was not named
    return turn_gate.Seed({"op": "file-replace", "slots": {"words": words, "content": found.pop()}}, {"words": "line-span", "content": "line-span"})


def resolve(ctx: dict, op: str, slots: dict, channel, sender, said):
    if op == "file-create":
        return _create(ctx, slots)
    if op == "file-replace":
        return _replace(ctx, slots)
    return _save(ctx, slots, channel, sender)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
