#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The command word of a typed line: the one reading of `/name`, for every shell (runtime/operations.py `parse_chat`) and for the messaging bridge
(runtime/messaging_inbound.py `parse`, runtime/messaging_bridge.py `queueable`).

The word is read in any case and ends at any blank. `@name` is taken off it by the messaging bridge alone (`unaddressed`), whatever the name: the bridge acts on
nothing but a private chat of a listed sender with its own bot, so there is no other bot such a line could be for.

Standard library only. Runs on Python 3.9: python3 runtime/typed_command.py --help
"""
from __future__ import annotations

import re
import sys

# The blanks the page's `\s` knows (interface/js/app/models/drawer.js `typedDecision`): Python's without U+0085, which the page's `\s` lacks, and U+001C to U+001F, which
# are no blank to it either. So a line the page would send as a sentence is never read here as a command.
BLANK = re.compile(r"[^\S\x1c-\x1f\x85]+")
# The characters of a raw line that are no blank to `BLANK` and that the operations layer takes for one: it turns every C0 control but tab and the line ends, and DEL, into a
# space before it reads a line (runtime/ops_core.py `_text`), and takes U+0085 off the ends. The messaging bridge reads a line before that layer does.
CONTROL = re.compile(r"[\x00-\x08\x0e-\x1f\x7f\x85]")
NAMED = re.compile(r"(/[A-Za-z-]+)@\S*")


def split(line):
    """(the name in lower case, the rest) of a line that starts with `/`, else None."""
    if not isinstance(line, str) or not line.startswith("/"):
        return None
    word, *rest = BLANK.split(line, maxsplit=1)
    return word[1:].lower(), rest[0].strip() if rest else ""


def unaddressed(text: str) -> str:
    """What the messaging bridge reads of a raw line: with a space in the place of each character of `CONTROL`, the ends trimmed, and with no `@name` on its command word."""
    text = CONTROL.sub(" ", text).strip()
    found = NAMED.match(text)
    return found.group(1) + text[found.end():] if found else text


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
