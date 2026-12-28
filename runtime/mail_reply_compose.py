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
                                      2. the literal marker: the body starts with it, or the RAW line holds one that ends at or before the body's place (the interpreter's span may leave it
                                         out), or the body is not found in the line and the line holds one anywhere: True;
                                      3. the line's shape marks a text: the raw character right before the body is a colon or an opening quote, or the body itself starts with a quote: True.
                                         The colon of a time ("10:30") is no such colon, and an apostrophe inside a word is no quote;
                                      4. otherwise False.
                                    Pure: nothing is read, written or called. A fault is True, the person's own words.
  text(ctx, channel, sender, body)  the reply's text: `mail_compose.write(ctx, channel, sender, [], None, body, reply=True)["body"]` when composing is on for the sender and the call
                                    gave a valid answer, else the person's own words (`body`). Never raises. Logs, prints and stores nothing.
  worded(ctx, channel, sender, body)
                                    `(text, composed)`: the same, with whether the model's wording is the text (the caller adds a notice to the card when it is not).

What the model may see for a reply: the date, the chat's language, an EMPTY recipient line, an EMPTY subject line and the person's own words (at most 1000 characters). Never the
message answered, its sender, its subject or its text, and never the reply's recipient (the index's From, L60): none of them is an argument of this file's functions, so none can be
sent. A composed body with an address or a link is refused by `mail_compose.validate` and falls back to the person's words; the model's subject is dropped.

Standard library only (the other modules are imported when a function needs them). Runs on Python 3.9: python3 runtime/mail_reply_compose.py --help
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import mail_compose  # noqa: E402

QUOTES = "\"\u201c\u2018\u00ab\u201e\u201a\u2039'"      # the opening quotes (the ASCII apostrophe counts only after a space, a bracket or a colon, `_marked_shape`)
COLONS = ":\uff1a"


def _raw_context(body: str, line: str):
    """(the raw text of the line before the body, True) when the body is a piece of the line as typed (compared without regard to case), else ("", False)."""
    needle = body.strip().lower()
    where = line.lower().find(needle) if needle and isinstance(line, str) else -1
    return (line[:where], True) if where >= 0 else ("", False)


def _marked_shape(head: str, body: str) -> bool:
    """Whether the raw line shows the body as written words: a colon or an opening quote right before it, or a body that starts with a quote."""
    if body.strip()[:1] in QUOTES:
        return True
    tail = head.rstrip()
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
        text = line if isinstance(line, str) else ""
        head, found = _raw_context(body, text)
        if not found:
            return bool(mail_compose.MARKER.search(text))      # the body is not found as typed: a marker anywhere keeps the words
        if any(m.end() <= len(head) for m in mail_compose.MARKER.finditer(text)):
            return True      # the marker stands before the body, though the span left it out
        return _marked_shape(head, body)
    except Exception:      # noqa: BLE001
        return True


def worded(ctx: dict, channel, sender, body: str) -> tuple:
    """(the text of the reply, whether the model worded it): the model's body when composing is on and its answer passed `mail_compose.validate`, else (`body`, False). Never raises."""
    try:
        if mail_compose.available(ctx, channel, sender):
            got = mail_compose.write(ctx, channel, sender, [], None, body, reply=True)
            if got.get("composed") and isinstance(got.get("body"), str) and got["body"].strip():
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
