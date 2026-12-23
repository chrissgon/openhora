#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The one rule for a person's text in a one-line field of a card (decision W0-D8; package W-FRAME, chrissgon/openhora#964): what the card shows is what the person approves, and no
character of a title, a place, a subject or a file name can make it look like something else. The documents of the writes to the person's own accounts use it (runtime/calendar_document.py,
tasks_document.py, send_document.py, mailbox_document.py, files_document.py), and their step kinds, which normalise BEFORE the writer's dry run, the document, its key and its hash:
the card, the hash and the bytes sent hold the same text. A card that is stored already is never changed.

  typed(text)          the person's own words in their normal form: NFC (an `e` and a combining accent become one letter), every Unicode space a plain space, a run of spaces one space
  typed_name(text)     the same for a file name, where a run of spaces stays as the person wrote it
  problem(text)        whether a text the person typed is refused: marks or joined consonants that pile up on one letter (`stacked`), a mark on nothing (at the start or after a space), or a character that draws
                       nothing. It reads the normal form, so a text that is only not normalised is never a problem
  stacked(text)        the first of the three alone: what a stored text of a service is refused for at the write
  service(text, max)   another person's text, read from a service, for the card: never refused. The normal form, without the characters that draw nothing, the marks on nothing and the marks
                       over the limit on one letter; cut at `max`. It is shown and compared, and never written back: the write names the item by its id
  dropped(text)        whether `service` takes anything out of the text (not the cut, not a space): the card of a subject says so

A mark is a character of the categories Mn and Me, counted after NFC. A spacing mark (Mc) is a letter's own width, so it is not one. How many marks one letter takes is decided by Unicode
properties alone, the category, the combining class and the script (`_own`): a vowel or tone sign of the letter's own script is a part of how the script is written, so a letter takes up to
SIGNS_MAX different ones, all its marks counted; every other mark, an accent above or below first of all, and a sign said twice, can pile up over the next line of a card (two at most). The emoji presentation selector (U+FE0F) is a mark and is not in the list of what
draws nothing: it is a part of ordinary emoji. Control, format, separator, surrogate and private-use characters are refused by each kind and by phrases.card_valid.

Standard library only, no other module of runtime/. Runs on Python 3.9.
"""
from __future__ import annotations

import sys
import unicodedata

MARKS_MAX = 2      # marks on one letter after NFC that are not signs of the letter's own script: the third is refused (W0-D8)
# All the marks on one letter together, when the letter is of one of these scripts and the marks past the second are different signs of that script (W0-D8 as amended by W-FRAME). They are the
# scripts whose signs were drawn and measured not to cover the next line of a card; a script that is not here has the limit of two (Thai, Lao, Tibetan, Arabic and Lepcha signs pile up).
SIGNS_MAX = {**dict.fromkeys(("MYANMAR", "HEBREW", "DEVANAGARI", "GURMUKHI", "BENGALI", "GUJARATI", "ORIYA", "TAMIL", "TELUGU", "KANNADA", "MALAYALAM", "SINHALA", "JAVANESE", "BALINESE",
                                "SUNDANESE", "CHAM", "LIMBU", "THAANA", "TAI THAM"), 4), "KHMER": 3}
# Consonants joined to one letter by a virama (combining class 9). Khmer and Javanese draw each one under the last, down over the next lines of a card, so they take as many as were measured
# to stay clear of them; there the marks of the whole stack are counted together. The other scripts draw them beside or once below.
JOINED_MAX = {"KHMER": 2, "JAVANESE": 1}
JOINED_ELSEWHERE = 4
# Letters, marks and symbols that draw nothing: the combining grapheme joiner, the Hangul fillers, the Khmer inherent vowels, the Mongolian selectors, the blank braille pattern, the musical null notehead
BLANK = frozenset("\u034f\u115f\u1160\u17b4\u17b5\u180b\u180c\u180d\u180f\u2800\u3164\uffa0\U0001d159")

JOINERS = "\u200c\u200d"      # the zero-width joiners, parts of an emoji and of Persian and Indic words, where a kind accepts them: neither a letter a mark can sit on nor the end of a run of marks

REFUSED = "a letter with too many marks on it or letters under it, a mark on no letter, or a character that shows nothing"      # what `problem` finds, as a reason says it


def draws_nothing(c: str) -> bool:
    """Whether `c` is one of BLANK or a code point Unicode keeps for characters that are ignored when drawn and has not assigned."""
    n = ord(c)
    return c in BLANK or n == 0x2065 or 0xFFF0 <= n <= 0xFFF8 or (0xE0000 <= n <= 0xE0FFF and unicodedata.category(c) == "Cn")


def _mark(c: str) -> bool:
    return unicodedata.category(c) in ("Mn", "Me")


def _any_mark(c: str) -> bool:
    return unicodedata.category(c)[0] == "M"


VIRAMA = 9      # the combining class of the sign that joins two consonants


def _script(c: str) -> str:
    """The script of a letter or a sign, as its Unicode name starts with it (Python has no Script property): `MYANMAR`; two words for `TAI THAM` and `TAI LE`. "" for none."""
    words = unicodedata.name(c, "").split(" ")
    return " ".join(words[:2]) if words[0] == "TAI" else words[0]


def _own(mark: str, base: str) -> bool:
    """Whether `mark` is a sign of the script of the letter `base`: category Mn, a combining class that is not an accent's (200 and more: below 220, above 230 and
    their neighbours), and the letter's script. A mark of the Inherited
    script (its name starts with COMBINING), an enclosing mark (Me) and a sign of another script are not, and any mark that fits no group is not."""
    return unicodedata.category(mark) == "Mn" and unicodedata.combining(mark) < 200 and unicodedata.category(base)[0] == "L" and _script(mark) == _script(base)


class _Run:
    """The marks on the letter being read, and the consonants joined to it. `takes(c)` counts `c` and says whether the letter still takes it; what it does not take is not counted."""

    def __init__(self):
        self.base, self.marks, self.others, self.joined, self.virama = " ", [], 0, 0, False

    def takes(self, c: str) -> bool:
        if c in JOINERS:
            return True
        after, self.virama = self.virama, unicodedata.combining(c) == VIRAMA
        if after and unicodedata.category(c) == "Lo" and _script(c) == _script(self.base):
            if self.joined >= JOINED_MAX.get(_script(c), JOINED_ELSEWHERE):
                return False
            self.joined += 1
            if _script(c) in JOINED_MAX:
                self.marks = [m for m in self.marks if unicodedata.combining(m) != VIRAMA]      # it joined the two letters and is not drawn
                return True
        elif not _any_mark(c):
            self.joined = 0
        if not _mark(c):
            self.marks, self.others = [], 0
            self.base = self.base if _any_mark(c) else c      # after a spacing mark the letter is still the one before it
            return True
        marks, others = [*self.marks, c], self.others + (not _own(c, self.base))
        limit = SIGNS_MAX.get(_script(self.base), MARKS_MAX) if len(set(marks)) == len(marks) else MARKS_MAX
        if len(marks) > limit or others > MARKS_MAX:
            return False
        self.marks, self.others = marks, others
        return True


def _spaces(text: str) -> str:
    return "".join(" " if unicodedata.category(c) == "Zs" else c for c in text)


def typed_name(text: str) -> str:
    return _spaces(unicodedata.normalize("NFC", text))


def typed(text: str) -> str:
    out = []
    for c in typed_name(text):
        if not (c == " " and out and out[-1] == " "):
            out.append(c)
    return "".join(out)


def stacked(text: str) -> bool:
    run = _Run()
    return not all([run.takes(c) for c in unicodedata.normalize("NFC", text)])


def problem(text: str) -> bool:
    before, seen = " ", False
    for c in typed_name(text):
        if draws_nothing(c) or (before == " " and _any_mark(c)):
            return True
        if c not in JOINERS:
            before, seen = c, seen or c != " "
    return stacked(text) or (not seen and any(c in JOINERS for c in text))


def _shown(text: str) -> str:
    """One pass of `service` over a text in NFC with plain spaces."""
    out, run = [], _Run()
    for c in unicodedata.normalize("NFC", "".join(c for c in text if not draws_nothing(c))):
        if _any_mark(c) and next((o for o in reversed(out) if o not in JOINERS), " ") == " ":
            continue
        if not run.takes(c):
            while not _any_mark(c) and unicodedata.combining(out[-1]) == VIRAMA:      # a consonant too many goes with the virama that joins it
                out.pop()
        elif not (c == " " and (not out or out[-1] == " ")):
            out.append(c)
    return unicodedata.normalize("NFC", "".join(out))


def service(text: str, maximum: int) -> str:
    text = typed_name(text)
    while True:      # a character taken out can bring the marks around it together, so until nothing changes; each pass is shorter
        shown = _shown(text)
        if shown == text:
            text = text[:maximum].rstrip(" ")
            return text if text.strip(" " + JOINERS) else ""
        text = shown


def dropped(text: str) -> bool:
    return service(text, 4 * len(text) + 1) != typed(text).strip(" ")      # NFC never makes a text four times longer: no cut here


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
