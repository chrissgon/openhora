# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""What a person sent to the messaging bridge, as an intent (runtime/messaging.py). Pure: one update of a messenger
provider (providers/messenger/README.md) in, one dict out, nothing called.

  {"kind": "action", "action": "<id>"}                a tapped button
  {"kind": "approve", "id": 12}                       /approve 12 ("sha256": the typed hash, when /approve 12 <hash> carries one)
  {"kind": "reject", "id": 12, "note": "text"|None}   /reject 12 [note]
  {"kind": "release", "id": 12}                       /release 12
  {"kind": "answer", "id": 12, "text": "..."}         /answer 12 <text>
  {"kind": "add", "id": 3} {"kind": "discard", "id": 3}   /add 3, /discard 3: the answer to the card of a file that was sent (the attachment's number)
  {"kind": "attachment", "attachments": [...], "text": "..."|None}   files sent (ATT-1), the caption in "text"; checked by messaging_provider.valid_attachments
  {"kind": "remind", "when": "15:00", "text": "..."}  /remind <time> <text> (RM-1): the time as typed (HH:MM, YYYY-MM-DD HH:MM or in <n>m|h|d) and the words;
                                                      the moment is worked out by the operation, with the clock
  {"kind": "natural", "op": "remind", "how": "command", "text": "..."}   `/remind <rest>` that the strict grammar above does not claim: the person's own words, worked out by code with the
                                                      clock (NR-1, runtime/natural.py). S41-11: it is the one natural intent left. A reminder or a write to the person's accounts said in words
                                                      with no slash is no intent of this module any more: it is a plain `text` line, and the interpreter reads it (L63)
  {"kind": "reminders"} {"kind": "forget", "id": 3}   /reminders, /forget <n>
  {"kind": "pending"} {"kind": "project", "name": ""} {"kind": "help"}
  {"kind": "conversation", "arg": ""|"on"|"off"}      /conversation [on|off]; any other argument is a `usage`
  {"kind": "reply", "reply_to": "<message id>", "text": "..."}   a reply to a message, not a command
  {"kind": "text", "text": "..."}                     anything else: a line for the planning agent (a command the
                                                      bridge does not handle itself, such as /status, goes there too:
                                                      the operations layer decides, by the channel's policy)
  {"kind": "usage", "text": "Usage: ..."}             a command it handles with arguments it cannot read
  {"kind": "forwarded"}                               a message the sender forwarded (the update's `forwarded` key; FWD): no text is carried. It is never a request, a command,
                                                      an answer or an approval, whatever its words say; the bridge answers it with one sentence (FWD_NOT_A_REQUEST) and reads
                                                      nothing else of it. A forwarded FILE stays an `attachment` intent with "text": None and "forwarded": True, so its caption never preselects and no grant adds it without its card

The sentences it names (HELP, the usage lines) are the phrase table's English text (runtime/phrases.py); the bridge says them in the project's language, and `usage_key`
maps the sentence of a `usage` intent to its key. The intents themselves are the same in every language.

S41-11: `parse` makes no claim of a line of words before the reply gesture. The intent `natural` is taken by the row `reminder-form` (narrowed to `/remind <free words>`) and, when that row
takes nothing, by the row `say`; the rows `write-form` and `say-natural` are retired (a write said in words is read by the interpreter, L63).

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import card_words  # noqa: E402  (the same folder: the first line of an e-mail reply, which the argument of /conversation is read from)
import natural  # noqa: E402  (the same folder: a line in the person's own words, matched by code to an operation; package NR-1)
import natural_writes  # noqa: E402  (the same folder: the pairs of quotes, `unquoted`, which the number of a list reads too)
import phrases  # noqa: E402  (the same folder: the sentences, in the project's language; the bridge says them, this module only names them)
import typed_command  # noqa: E402  (the same folder: the word of a typed command)
import reminders  # noqa: E402  (the same folder: the pure part of a reminder, which reads the words after /remind)

USAGE = ("approve", "reject", "release", "answer", "add", "discard", "forget")      # the commands that need a number; how each is written is its key USAGE_<NAME>
HELP = phrases.en("HELP")
USAGE_KEYS = {phrases.en("USAGE_" + name.upper()): "USAGE_" + name.upper() for name in USAGE}      # the phrase-table key of each usage sentence
USAGE_KEYS[phrases.en("RM_USAGE")] = "RM_USAGE"
USAGE_KEYS[phrases.en("CONV_USAGE")] = "CONV_USAGE"


def usage_key(text: str):
    """The phrase-table key of a usage sentence this module returned in a `usage` intent (the bridge says it in the project's language), else None."""
    return USAGE_KEYS.get(text)


def _id(text: str):
    word = text.split(None, 1)[0] if text.split() else ""
    return int(word) if word.isascii() and word.isdigit() else None


def _starts_with_a_day(text: str) -> bool:
    """Whether the first words of a strict reminder's text are a day, a date or a week of some language's table ("tomorrow call", "de amanha ligar", "sexta pagar", "dia 25
    pagar", "next week call", "18/11 ligar"; one or two connectors may come first): the line is then read in the person's own words, shown and confirmed, instead of
    making a reminder for the hour with that word in its text."""
    found = natural.nt.find(text or "")
    norm, tables = found["norm"], found["tables"]
    stop = natural._stop(tables) | {w for t in tables for p in t["prefixes"] for w in p.split()}

    def lead(before: str) -> bool:
        words = re.findall(r"[a-z0-9]+", before)
        return len(words) <= 2 and all(w in stop for w in words)
    first = next(iter(found["hits"]), None)
    if first and first["kind"] in ("date", "slash", "relative") and lead(norm[:first["s"]]):
        return True
    week = natural._week(norm, tables)
    return bool(week and lead(norm[:week[0]])) or bool(re.match(r"\s*[0-9]{1,2}/[0-9]{1,2}(?:/[0-9]{2,4})?(?![0-9])", text or ""))


COMMAND_WORD = re.compile(r"/[A-Za-z-]+(?:@[A-Za-z0-9_]+)?(?![^\s])")


def bare_command(text):
    """The command inside one pair of quotes when the whole line is that pair ("/help"; `natural_writes.unquoted`) and what is inside starts with a command word, else None.
    It gives no right: the caller reads the result as if it had been typed with no quotes."""
    inner = natural_writes.unquoted(text)
    return inner if inner is not None and COMMAND_WORD.match(inner) else None


def parse(update: dict) -> dict:
    action = update.get("action")
    if action:
        return {"kind": "action", "action": action}
    text = (update.get("text") or "").strip()
    forwarded = "forwarded" in update and update["forwarded"] is not False      # as messaging_provider.forwarded_of: fail closed
    if update.get("attachments"):
        found = {"kind": "attachment", "attachments": list(update["attachments"]), "text": None if forwarded else (text or None)}
        if forwarded:
            found["forwarded"] = True          # the key is there only for a forward: no standing grant adds such a file without its card (messaging_attach)
        return found
    if forwarded:
        return {"kind": "forwarded"}          # before the "/" test and every matcher: a forwarded "/approve 12" or "remind me at 15:00" is nothing the person asked
    if not text:
        return {"kind": "ignore"}
    read = typed_command.unaddressed(text)      # a control character before the "/" is a blank to the operations layer, so to this one too (#1435)
    if read.startswith("/"):
        text = read      # the line goes on without the bot's name, so whatever reads it later reads the plain form (#1435)
        name, rest = typed_command.split(text)      # the word ends at any blank (a line end, a no-break space), so `/remind\n15:00 x` is a command and never a line for a model
        if name in USAGE:
            number = _id(rest)
            tail = rest.split(None, 1)[1].strip() if len(rest.split(None, 1)) > 1 else ""
            if number is None or (name == "answer" and not tail):
                return {"kind": "usage", "text": phrases.en("USAGE_" + name.upper())}
            if name == "answer":
                return {"kind": "answer", "id": number, "text": tail}
            if name == "reject":
                return {"kind": "reject", "id": number, "note": tail or None}
            if name == "approve" and tail:
                return {"kind": name, "id": number, "sha256": tail.split()[0].lower()}
            return {"kind": name, "id": number}
        if name == "remind":
            strict = reminders.strict(rest)
            if strict and not _starts_with_a_day(strict[1]):
                return {"kind": "remind", "when": strict[0], "text": strict[1]}
            # the strict grammar does not claim it, or its words begin with a day ("/remind 15:00 amanha ligar": the day is not part of the words): the person's own words (NR-1)
            return {"kind": "natural", "op": "remind", "how": "command", "text": rest}      # the strict grammar does not claim it: the person's own words (NR-1)
        if name == "reminders":
            return {"kind": "reminders"}
        if name == "pending":
            return {"kind": "pending"}
        if name == "project":
            return {"kind": "project", "name": rest}
        if name in ("help", "start"):
            return {"kind": "help"}
        if name == "conversation":
            said = card_words.reply_line(text).split()      # an e-mail's signature or quote under the line is no argument; any other second line makes it unreadable
            arg = said[1].lower() if len(said) == 2 else ""
            if len(said) not in (1, 2) or (len(said) == 2 and arg not in ("on", "off")):
                return {"kind": "usage", "text": phrases.en("CONV_USAGE")}
            return {"kind": "conversation", "arg": arg}
        return {"kind": "text", "text": text}
    # S41-11: no line of words is claimed here any more: a reminder or a write said in words is read by the interpreter (L63), and a decision said in words by `natural.decision`, both further on.
    # The one natural kind left is `/remind <free words>`, above (how "command").
    if update.get("reply_to"):
        return {"kind": "reply", "reply_to": update["reply_to"], "text": text}
    return {"kind": "text", "text": text}
