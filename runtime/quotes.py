#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""One pair of quotes around a whole line: the one reading of it. A leaf module: it has no subject and imports nothing, so any module may read it (the step engine
included). runtime/natural_writes.py gives both names too.

Standard library only. Runs on Python 3.9: python3 runtime/quotes.py --help
"""
from __future__ import annotations

import sys

QUOTE_PAIRS = (('"', '"'), ("\u201c", "\u201d"), ("\u00ab", "\u00bb"), ("'", "'"), ("\u2018", "\u2019"))


def unquoted(text):
    """What is inside one pair of quotes when the whole line is inside it, else None. The pair is one of QUOTE_PAIRS (the two marks of one family), and what is inside is one line
    that holds no other mark of that family, so two quoted parts, a quote on one side and an apostrophe of the family are no pair."""
    line = text.strip() if isinstance(text, str) else ""
    for first, last in QUOTE_PAIRS:
        if len(line) > 2 and line[0] == first and line[-1] == last:
            inner = line[1:-1]
            if first not in inner and last not in inner and len(inner.splitlines()) == 1:
                return inner
    return None


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
