#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The name of one item of the numbered list of cards, and which effects a list position approves at once (issue 1381; limits L54 and L64). Pure: it reads what it is given.

The list and the reply to a position say the same name, so that the person reads it twice. A plan and an acceptance are "request 12: <title>" (the number that "cancel request 12"
takes, never cut); an effect of the person's accounts is read from the lines of its card that THIS reader may see (the event's title, the file's name, the message's subject, the
task's title); anything else, and a card that cannot be read, is the heading of the decision. A name is one line of at most NAME_MAX characters: it is text, never an instruction.

  AT_ONCE                  the effect words a list position approves at once; every other word, and no word, has its card shown again
  request(number, row, fallback, cfg)     the name of a plan or an acceptance
  effect(item, groups, owner, cfg)        the name of an effect
  plain(title, cfg)                       the heading of a decision

Standard library only. Runs on Python 3.9: python3 runtime/item_name.py --help
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phrases  # noqa: E402  (the same folder: the sentences, in the reader's language)
import plan  # noqa: E402  (the title of a request)
import snapshot_text  # noqa: E402  (a text of one line, with no hidden character and no link)

NAME_MAX = 80
# The list is what MAY run at once, not what cannot be undone: a new word is shown again by itself. It is compared with the word of the effect document (`effect_word`), never with a title or a body.
AT_ONCE = ("calendar", "files", "mailbox", "tasks", "deliver", "topics")
# Where the name of each word's card is: (the keys of the card's lines, in the order they are preferred, and the field)
LINES = {"calendar": (("CARD_CAL_TITLE", "CARD_CAL_NOW_TITLE", "CARD_CAL_DROP_TITLE"), "title"),
         "files": (("CARD_FILE_NAME", "CARD_FILE_NOW", "CARD_FILE_SENT", "CARD_FILE_SAVE", "CARD_FILE_TRASH_NAME"), "name"),
         "mailbox": (("CARD_BOX_ITEM", "CARD_BOX_DRAFT_SUBJECT", "CARD_BOX_DRAFT_REPLY_SUBJECT"), "subject"),
         "tasks": (("CARD_TODO_TITLE", "CARD_TODO_NOW_TITLE"), "title")}


def plain(title, cfg=None) -> str:
    """The heading of a decision, in the reader's language, on one line."""
    return snapshot_text.one_line(phrases.heading(" ".join(str(title or "").split()), cfg), NAME_MAX)


def request(number, row, fallback, cfg=None) -> str:
    """"request 12: <title>": the title of the request's row (`plan.request_title`), else `fallback` (the decision's own title). The number is at the start and is never cut."""
    title = snapshot_text.one_line(plan.request_title(row), NAME_MAX) if isinstance(row, dict) else ""
    return snapshot_text.one_line(phrases.text("LP_REQUEST", cfg, id=number, title=title or plain(fallback, cfg)), NAME_MAX)


def effect(item: dict, groups=(), owner: bool = False, cfg=None) -> str:
    """The name of an effect for a reader who holds `groups` (and, with `owner`, sent the file the card saves): from its card's lines, else its heading."""
    found = LINES.get(item.get("effect_word"))
    card = (item.get("payload") or {}).get("card")
    if found and phrases.card_valid(card):
        keys, field = found
        shown = phrases.card_without_private(card, owner, groups)
        for key in keys:
            values = [fields.get(field) for line, fields in shown if line == key]
            name = snapshot_text.one_line(values[0], NAME_MAX) if values and values[0] is not None else ""
            if name not in ("", "-"):
                if len(values) > 1:
                    more = phrases.text("NW_ITEMS_MORE", cfg, n=len(values) - 1)
                    name = snapshot_text.one_line(values[0], NAME_MAX - len(more) - 1) + " " + more
                return name
    return plain(item.get("title"), cfg)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
