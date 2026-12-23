#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The limit of a text a person sends (INBOUND-TEXT-CAP, issue #1070): the one place that says whether it is too long, asked before anything reads the words.

The limit is a number of characters, the project's `text_limit` (runtime/project_config.py): DEFAULT with no key, from FLOOR to CEILING. A longer text is never cut: it is refused
whole, with a sentence that says how long it is, what the limit is, that nothing was done and what to do.

Two lengths are bound. The text as it was typed, and the text as the readers of a line fold it (lower case, no accent: `natural_time.normalise`), where one character may become up to
eighteen (U+FDFA). The folded text may be FOLD times the limit: a Korean syllable folds to two or three letters, so a bound equal to the limit would refuse a plain Korean text.

  limit_of(cfg)               the limit of a loaded configuration
  length(text)                the characters of a text, with the blanks at its ends out and a line end counted once
  folded_length(text)         the characters of the folded text
  problem(text, limit)        None, or {"why": "long" | "folded", "n", "max"}; for "folded", `n` is what the text counts as against the same limit
  longer(n, limit)            the same answer for a text of `n` characters that did not come (a provider that says only its length)
  refusal(text, cfg, way)     None, or the sentence that refuses the text: `problem` against the project's own limit, then `sentence`
  sentence(found, cfg, way)   the sentence of a problem, in the project's language; `way` is one of WAYS: what the person can do there

What is NOT a person's line keeps its own limit and never comes here: the content of a file, mail that is read, documents, what a skill writes, the edited text of an approval.

It reads no file, no store and no setting by itself, and never prints or logs a text. Standard library only, plus the phrase table. Runs on Python 3.9: python3 runtime/person_text.py --help
"""
from __future__ import annotations

import os
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phrases  # noqa: E402  (the same folder: the sentences)

DEFAULT = 8000          # characters: the maintainer's decision of 2026-12-23
FLOOR = 1000            # below it a typed command with its hash, a reminder or a short e-mail would not fit
CEILING = 20000         # the reading of the worst line grows with the line, and the bridge waits for it (the decision entry has the measure)
FOLD = 3                # the folded text may be this many times the limit
WAYS = {"files": "TEXT_LIMIT_WAY_FILES", "parts": "TEXT_LIMIT_WAY_PARTS", "project": "TEXT_LIMIT_WAY_PROJECT"}
# an app that takes files, one that does not, and the shells of this computer


def limit_of(cfg) -> int:
    return (cfg or {}).get("text_limit") or DEFAULT


def length(text: str) -> int:
    return len(text.replace("\r\n", "\n").strip())


def folded_length(text: str) -> int:
    """len(natural_time.normalise(text)[0]), without the text: the accents and the format characters are out, a character that folds to several counts as each of them.
    One character at a time, as there: a whole text of marks out of order is slow to normalise."""
    if text.isascii():
        return len(text)
    return sum(1 for ch in text for c in unicodedata.normalize("NFKD", ch) if not unicodedata.combining(c) and unicodedata.category(c) != "Cf")


def problem(text, limit: int):
    if not isinstance(text, str):
        return None
    found = longer(length(text), limit)
    if found is not None:
        return found          # the folding of a text of any size is never begun
    folded = folded_length(text.strip())
    if folded > FOLD * limit:
        return {"why": "folded", "n": -(-folded // FOLD), "max": limit}
    return None


def longer(n: int, limit: int):
    return {"why": "long", "n": n, "max": limit} if n > limit else None


def sentence(found: dict, cfg=None, way: str = "project") -> str:
    point = phrases.text("TEXT_LIMIT_POINT", cfg)          # the mark between thousands
    n, most = (f"{found[key]:,}".replace(",", point) for key in ("n", "max"))
    return phrases.text("TEXT_TOO_LONG" if found["why"] == "long" else "TEXT_TOO_LONG_FOLDED", cfg, n=n, max=most) + " " + phrases.text(WAYS[way], cfg)


def refusal(text, cfg=None, way: str = "project"):
    found = problem(text, limit_of(cfg))
    return None if found is None else sentence(found, cfg, way)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
