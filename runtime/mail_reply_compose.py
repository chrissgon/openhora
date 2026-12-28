#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The text of a reply, worded by the model unless the person marked it as their own text (issue 1381; before it BL7-2, an extension of slice S7; limits L60, L61 and L63).

A reply is worded the way a new e-mail is (the maintainer's rule of S7, 2026-10-20). What a person wrote is read by the model, never by a list of words (issue 1071): the text goes on the card
exactly as written only when the line MARKS it, with quotation marks, a colon or the literal marker ("exact text:", "texto exato:"...). This file decides WHETHER a reply's body is marked and,
when it is not, asks the same compose route (`mail_compose.write`, the same pinned prompt, the same rate, day and breaker limits, the same checks of the answer) for the text. It sends, approves
and opens nothing: the reply card shows the WHOLE text and its approval binds the card's hash (L55, L64), exactly as for every reply card.

  as_written(body, line)            True when the person's own words are the text, False when the model words it. In this order, and the first rule that holds decides:
                                      1. a body that is not a text or is blank: True (there is nothing to word);
                                      2. the literal marker at the start of the body: True;
                                      3. a mark inside the body, when the span took the words before it: a colon after its first or second word ("saying: yes"; never after a digit,
                                         never of a link), or a quotation that ends the body after them ('saying "yes"'): True;
                                      4. the body is looked for in the RAW line, without regard to case or to the kind and number of white space. Not found: True only when the line
                                         holds the literal marker anywhere;
                                      5. for ANY place where it stands: the literal marker ends before it, or a colon or an opening quote is right before it (spaces, line breaks,
                                         list dashes and the signs of bold aside), or it starts with a quote: True. The colon of a time ("10:30") is no such colon, and an apostrophe
                                         inside a word is no quote;
                                      6. otherwise False.
                                    Pure: nothing is read, written or called. A fault is True, the person's own words.
  text(ctx, channel, sender, body)  the reply's text: `mail_compose.write(ctx, channel, sender, [], None, body, reply=True)["body"]` when composing is on for the sender and the call
                                    gave a valid answer, else the person's own words (`body`). Never raises. Logs, prints and stores nothing.
  worded(ctx, channel, sender, body)
                                    `(text, composed)`: the same, with whether the model's wording is the text (the caller adds a notice to the card when it is not). The person's own
                                    words, and the notice, also when they hold an address or a link (the model may write none, so it is not asked), and when a number they wrote in
                                    digits is not in the model's text, in digits or (2 to 12) as a word of its language.

What the model may see for a reply: the date, the chat's language, an EMPTY recipient line, an EMPTY subject line and the person's own words (at most 1000 characters). Never the
message answered, its sender, its subject or its text, and never the reply's recipient (the index's From, L60): none of them is an argument of this file's functions, so none can be
sent. A composed body with an address or a link is refused by `mail_compose.validate` and falls back to the person's words; the model's subject is dropped.

Standard library only (the other modules are imported when a function needs them). Runs on Python 3.9: python3 runtime/mail_reply_compose.py --help
"""
from __future__ import annotations

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import mail_compose  # noqa: E402

QUOTES = "\"\u201c\u201d\u2018\u00ab\u00bb\u201e\u201a\u2039'"      # the opening quotes (the ASCII apostrophe counts only after a space, a bracket or a colon, `_marked_shape`)
COLONS = ":\uff1a"


# A mark inside the body, when the span took the words before it: a colon after its first or second word ("saying: yes"; never after a digit, never of a link), or a quotation that ends the body after them.
LED_BY_COLON = re.compile(r"\s*(?:\S+\s+)?[^\W\d_]+\s*[" + COLONS + r"](?!//)\s*\S")
LED_BY_QUOTE = re.compile(r"\s*(?:\S+\s+)?[^\W\d_]+\s+[" + QUOTES + r"]\S.*[\"'\u2019\u201c\u201d\u00ab\u00bb\u203a][\s.!?]*", re.S)
BETWEEN = " \t\r\n*_~`-\u2013\u2014\u2022"      # what may stand between the mark and the text: white space, a list dash, the signs of bold


def _heads(body: str, line: str) -> list:
    """The raw text of the line before each place where the body stands. Case and the kind and number of white space do not count: the interpreter's span may be a piece of the line with its line breaks collapsed."""
    words = body.split()
    return [line[:m.start()] for m in re.finditer(r"\s+".join(re.escape(w) for w in words), line, re.I)] if words else []


def _marked_shape(head: str, body: str) -> bool:
    """Whether the raw line shows the body as written words: a colon or an opening quote right before it, or a body that starts with a quote."""
    if body.strip()[:1] in QUOTES:
        return True
    tail = head.rstrip(BETWEEN)
    if not tail:
        return False
    if tail[-1] in COLONS:
        return not (tail == head and tail[-2:-1].isdigit() and body[:1].isdigit())      # "10:30", cut by the span at its colon, is a time
    return tail[-1] in QUOTES and (len(tail) == 1 or tail[-2].isspace() or tail[-2] in "([" + COLONS)


def as_written(body: str, line: str) -> bool:
    """Whether the person's own words are the text of the reply (see the module's text). Never raises: a fault is "as written", the person's own words."""
    try:
        if not isinstance(body, str) or not body.strip() or mail_compose.MARKER.match(body):
            return True      # the literal marker is checked first: "texto exato: ..." is the text
        if LED_BY_COLON.match(body) or LED_BY_QUOTE.fullmatch(body):
            return True
        text = line if isinstance(line, str) else ""
        heads = _heads(body, text)
        if not heads:
            return bool(mail_compose.MARKER.search(text))      # the body is not found as typed: a marker anywhere keeps the words
        ends = [m.end() for m in mail_compose.MARKER.finditer(text)]      # a marker before the body, though the span left it out
        return any(_marked_shape(head, body) or any(end <= len(head) for end in ends) for head in heads)      # any place: "responde assim: sim" holds "sim" twice
    except Exception:      # noqa: BLE001
        return True


# How the MODEL may write 2 to 12 in words, folded, one row a language ("/" between two forms): read only in the model's own answer, never in what the person wrote (issue 1071). A word that means
# something else too is left out ("um", "one", Italian "sei", French "neuf"): that number then keeps the person's words.
IN_WORDS = {
    "pt": "dois/duas tres quatro cinco seis sete oito nove dez onze doze",
    "en": "two three four five six seven eight nine ten eleven twelve",
    "es": "dos tres cuatro cinco seis siete ocho nueve diez once doce",
    "fr": "deux trois quatre cinq six sept huit - dix onze douze",
    "de": "zwei drei vier funf sechs sieben acht neun zehn elf zwolf",
    "it": "due tre quattro cinque - sette otto nove dieci undici dodici",
}


def _in_words(reply: str, tag: str) -> set:
    """The numbers from 2 to 12 the model wrote as a word of its language; a part of a longer number with a hyphen ("twenty-two") is none."""
    found = set(re.findall(r"(?<![\w-])[^\W\d_]+(?![\w-])", mail_compose._fold(reply)))
    row = IN_WORDS.get(tag.split("-")[0], "").split()
    return {str(value) for value, forms in enumerate(row, 2) if found & set(forms.split("/"))}


def _numbers(text: str) -> set:
    """The numbers written in digits, "1.800", "1,800" and "1800" read as one, and a telephone number as one."""
    return set(re.findall(r"\d+", re.sub(r"(?<=\d)[.,\s-](?=\d)", "", text)))


def _lost(body: str, reply: str, tag: str) -> bool:
    """Whether a number the person wrote in digits is not in the model's text, in digits or, from 2 to 12, as a word (the prompt allows no telephone number, and a reply that drops one says nothing about it)."""
    return not _numbers(body) <= _numbers(reply) | _in_words(reply, tag)


def worded(ctx: dict, channel, sender, body: str) -> tuple:
    """(the text of the reply, whether the model worded it): the model's body when composing is on and its answer passed `mail_compose.validate`, else (`body`, False). Never raises."""
    try:
        plain = mail_compose._plain(body)
        if "@" in plain or mail_compose.LINK.search(plain):
            return body, False      # the model may write no address and no link: it would drop the person's, so nothing is asked
        if mail_compose.available(ctx, channel, sender):
            got = mail_compose.write(ctx, channel, sender, [], None, body, reply=True)
            if got.get("composed") and isinstance(got.get("body"), str) and got["body"].strip() and not _lost(body, got["body"], str(ctx["cfg"].get("language") or "en")):
                return got["body"], True
    except Exception:      # noqa: BLE001 - nothing of the fault is kept: it can hold the person's words
        pass
    return body, False


def text(ctx: dict, channel, sender, body: str) -> str:
    """The text of the reply (see the module's text): `worded(...)[0]`. Never raises."""
    return worded(ctx, channel, sender, body)[0]


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
