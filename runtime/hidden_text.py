#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The characters of a text that nobody can see, in one closed table (package HIDDEN-CHARS): what the document of a post (runtime/publish_document.py) and
the title and body of a pull request (runtime/effect_pull_request.py) refuse when they are made, before a card exists.

  found(text)     the first character that is refused, as (its place, its code point), or None
  refused(text)   whether there is one

REFUSED is the table of code points that draw nothing: the controls but the line end and the tab, the marks and controls of the text's direction, the
zero-width characters, the fillers and selectors, the tag characters. A code point of the table is quiet only in a place where it has a use, and these are all:

  selector       U+FE0F or U+FE0E, one, right after an emoji or a symbol that has two looks (EMOJI)
  keycap         U+FE0F between a digit, `#` or `*` and U+20E3
  emoji joiner   U+200D between two emoji (the first may end in its selector): a family, a profession
  flag           the tag characters of the flags of England, Scotland and Wales, whole and exact (FLAGS)
  script joiner  U+200C or U+200D, one, right after a letter or a mark of a script that shapes with it (JOINING: Arabic, the Indic scripts...)
  word break     U+200B, one, right after a character of a script written without spaces (UNSPACED: Thai, Lao, Khmer, Myanmar)
  Mongolian      a selector or the vowel separator of Mongolian, one, right after a Mongolian letter

The place is decided by the character before (and after, for an emoji), so two hidden characters in a row are refused everywhere but in those sequences.
A character that is seen is never refused: a blank (a no-break space, an ideographic space), a private-use character (a box, or a font's own drawing), the
number signs of Arabic. Known cost: a direction mark and a soft hyphen of an honest text are refused, because a run of them is as hidden as any other.

The table is written out and does not follow the Unicode version of the Python that runs it, so a text is judged the same everywhere.

Pure: a text in, an answer out. Standard library only. Runs on Python 3.9: python3 runtime/hidden_text.py --help
"""
from __future__ import annotations

import re
import sys
import unicodedata

REFUSED = (
    (0x0000, 0x0008), (0x000B, 0x001F), (0x007F, 0x009F),      # the controls, C0 and C1, but the tab and the line end
    (0x00AD, 0x00AD),                                          # the soft hyphen
    (0x034F, 0x034F),                                          # the combining grapheme joiner
    (0x061C, 0x061C), (0x200E, 0x200F), (0x202A, 0x202E), (0x2066, 0x2069),      # the direction of the text: marks, embeddings, overrides, isolates
    (0x115F, 0x1160), (0x3164, 0x3164), (0xFFA0, 0xFFA0), (0x17B4, 0x17B5),      # fillers of Hangul, the unseen vowels of Khmer
    (0x180B, 0x180F),                                          # the selectors and the vowel separator of Mongolian
    (0x200B, 0x200D), (0x2060, 0x2065), (0xFEFF, 0xFEFF),      # zero-width: space, joiners, word joiner, invisible operators, byte order mark
    (0x2028, 0x2029),                                          # the separators of line and paragraph
    (0x206A, 0x206F),                                          # deprecated format controls
    (0xD800, 0xDFFF),                                          # surrogates: no character at all
    (0xFE00, 0xFE0F),                                          # selectors
    (0xFFF0, 0xFFFB),                                          # unassigned and unseen, and the annotation controls
    (0x13430, 0x1343F), (0x1BCA0, 0x1BCA3), (0x1D173, 0x1D17A),      # format controls of hieroglyphs, shorthand and music
    (0xE0000, 0xE0FFF),                                        # the tag characters, the other selectors, and what is unseen around them
)
EMOJI = ((0x00A9, 0x00A9), (0x00AE, 0x00AE), (0x203C, 0x203C), (0x2049, 0x2049), (0x2122, 0x2122), (0x2139, 0x2139), (0x2190, 0x21FF), (0x2300, 0x23FF),
         (0x2460, 0x24FF), (0x25A0, 0x27BF), (0x2900, 0x297F), (0x2B00, 0x2BFF), (0x3030, 0x3030), (0x303D, 0x303D), (0x3297, 0x3297), (0x3299, 0x3299),
         (0x1F000, 0x1FAFF))      # emoji, their skin tones, and the symbols that have an emoji look
JOINING = ((0x0600, 0x08FF), (0x0900, 0x0DFF), (0x1000, 0x109F), (0x1780, 0x17FF), (0x1800, 0x18AF), (0xA840, 0xA87F), (0xA8E0, 0xA8FF), (0xFB50, 0xFDFF),
           (0xFE70, 0xFEFE), (0x11000, 0x11FFF))      # Arabic, Syriac, N'Ko, the Indic scripts, Myanmar, Khmer, Mongolian, Phags-pa
UNSPACED = ((0x0E00, 0x0EFF), (0x1000, 0x109F), (0x1780, 0x17FF), (0x19E0, 0x19FF))      # Thai, Lao, Myanmar, Khmer
MONGOLIAN = ((0x1820, 0x18AA),)
ZWSP, ZWNJ, ZWJ, TEXT_LOOK, EMOJI_LOOK, KEYCAP = "\u200b", "\u200c", "\u200d", "\ufe0e", "\ufe0f", "\u20e3"
FLAGS = tuple("\U0001f3f4" + "".join(chr(0xE0000 + ord(c)) for c in region) + "\U000e007f" for region in ("gbeng", "gbsct", "gbwls"))


def _class(ranges) -> str:
    return "[" + "".join(f"\\U{first:08x}-\\U{last:08x}" for first, last in ranges) + "]"


HIDDEN = re.compile(_class(REFUSED))


def _in(char: str, ranges) -> bool:
    """Whether `char` (one character, or "" at an end of the text) is seen and in one of the ranges."""
    return bool(char) and not HIDDEN.match(char) and any(first <= ord(char) <= last for first, last in ranges)


def _letter(char: str, ranges) -> bool:
    return _in(char, ranges) and unicodedata.category(char)[0] in "LM"


def _quiet(text: str, at: int) -> bool:
    """Whether the hidden character at `at` is in a place where it has a use (the module's text lists them all)."""
    char, before, after = text[at], text[at - 1:at], text[at + 1:at + 2]
    if char == EMOJI_LOOK and before and before in "0123456789#*":
        return after == KEYCAP
    if char in (TEXT_LOOK, EMOJI_LOOK):
        return _in(before, EMOJI)
    if char == ZWJ and _in(after, EMOJI):
        if before == EMOJI_LOOK:      # a selector is there only after an emoji: it was judged before this one
            before = text[at - 2:at - 1] if at > 1 else ""
        return _in(before, EMOJI)
    if char in (ZWNJ, ZWJ):
        return _letter(before, JOINING)
    if char == ZWSP:
        return _in(before, UNSPACED)
    return "\u180b" <= char <= "\u180f" and _letter(before, MONGOLIAN)


def found(text: str):
    """The first character of `text` that nobody can see and that has no use where it is, as (its place, its code point `U+XXXX`), or None."""
    at = 0
    while True:
        match = HIDDEN.search(text, at)
        if match is None:
            return None
        at = match.start()
        flag = next((f for f in FLAGS if at and text.startswith(f, at - 1)), None)
        if flag:
            at += len(flag) - 1
        elif _quiet(text, at):
            at += 1
        else:
            return at, f"U+{ord(text[at]):04X}"


def refused(text: str) -> bool:
    return found(text) is not None


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
