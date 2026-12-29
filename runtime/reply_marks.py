#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The ordinary Markdown around a label that code reads in a model's text ("Payload file:", "Title:", "Answer:").

A skill asks for `Label: value` and a model may write `**Label:** value`, `**Label: value**` or `- Label: value`: the same words. A reader that takes the plain form
alone refuses good work for two asterisks, and the person is told that it was not understood. label() is the start of a pattern that
takes the marks of emphasis and code around the words and one list mark before them. Nothing else: no other word, no heading and no quote mark (a line
behind `>` is quoted, not said), and what the reader checks of the value stays with the reader.

  MARKS              the marks of emphasis and code, none to six of them
  label(words)       the pattern of a line that begins with the words and a colon, up to the value; no group

Usage (a library): python3 runtime/reply_marks.py --help
Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import re
import sys

MARKS = r"[*_`]{0,6}"      # at most six, so that a long run of marks cannot make a pattern slow
LIST_MARK = r"(?:(?:[-*+]|\d{1,3}[.)])[ \t]+)?"


def label(words: str) -> str:
    """The pattern of the start of a line that says `words` and a colon, with the marks a model may put around them."""
    return rf"[ \t]*{LIST_MARK}{MARKS}{re.escape(words)}{MARKS}[ \t]*:{MARKS}[ \t]*"


def main(argv=None) -> int:
    asked = (argv if argv is not None else sys.argv[1:]) in (["--help"], ["-h"])
    print(__doc__.strip(), file=sys.stdout if asked else sys.stderr)
    return 0 if asked else 2


if __name__ == "__main__":
    sys.exit(main())
