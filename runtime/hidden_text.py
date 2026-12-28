#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The characters of a text that nobody can see, in one closed table (package HIDDEN-CHARS): what the document of a post (runtime/publish_document.py) and
the title and body of a pull request (runtime/effect_pull_request.py) refuse when they are made, before a card exists.

  found(text)     the first character that is refused, as (its place, its code point), or None
  refused(text)   whether there is one
  near(text)      a few plain words of the text around it (letters only, short, nothing hidden): where to look, or ""
  refusal(texts)  what the person reads when one of these texts is refused, as (the key of its phrase, its fields): HIDDEN_CHARACTERS or HIDDEN_CHARACTERS_NEAR, or
                  None. No word is said when the texts, read without their hidden characters, hold what looks like a credential
  sentence(texts) the same as one English sentence

REFUSED is the table of code points that draw nothing: the controls but the line end and the tab, the marks and controls of the text's direction, the
zero-width characters, the fillers and selectors, the tag characters, and the four of HIDDEN-CHARS-2 (some draw a blank, or a box in some fonts).
A code point of the table is quiet only in a place where it has a use, and these are all:

  selector       U+FE0F or U+FE0E, one, right after an emoji or a symbol that has two looks (EMOJI)
  keycap         U+FE0F between a digit, `#` or `*` and U+20E3
  emoji joiner   U+200D between two emoji (the first may end in its selector): a family, a profession
  flag           the tag characters of the flags of England, Scotland and Wales, whole and exact (FLAGS)
  script joiner  U+200C or U+200D, one, right before or right after a letter or a mark of a script that shapes with it (JOINING: Arabic, the Indic scripts...)
  direction mark U+200E, U+200F or U+061C, one, right before a letter of a script written from right to left (RIGHT_TO_LEFT), or right after one with its points and vowels.
                 A point alone does not count: on a Latin letter or a sign it is nearly unseen, and the mark would turn the order
  word break     U+200B, one, right before or right after a character of a script written without spaces (UNSPACED: Thai, Lao, Khmer, Myanmar...)
  Mongolian      a selector or the vowel separator of Mongolian, one, right after a Mongolian letter
  Syriac mark    U+070F right before a Syriac letter (SYRIAC): the line over an abbreviation. Anywhere else it is one more mark of direction
  braille blank  U+2800, one, between two braille patterns that have dots: how braille writes the space between two words

The place is decided by the characters before and after, so two hidden characters in a row are refused everywhere but in those sequences.
A character that is seen is never refused: a blank (a no-break space, an ideographic space), a private-use character (a box, or a font's own drawing), the
number signs of Arabic and Kaithi. The embeddings, the overrides and the isolates of the direction are never quiet.

The table is written out and does not follow the Unicode version of the Python that runs it. What is a letter does; a character that Python does not know
yet counts as one, but not beside a direction mark, where it could be a point.

It reads and writes no file. Standard library only, plus the phrase table and the credential scan of runtime/workcopy.py. Runs on Python 3.9: python3 runtime/hidden_text.py --help
"""
from __future__ import annotations

import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phrases  # noqa: E402  (the same folder)
import workcopy  # noqa: E402  (the credential formats)

REFUSED = (
    (0x0000, 0x0008), (0x000B, 0x001F), (0x007F, 0x009F),      # the controls, C0 and C1, but the tab and the line end
    (0x00AD, 0x00AD),                                          # the soft hyphen
    (0x034F, 0x034F),                                          # the combining grapheme joiner
    (0x070F, 0x070F),                                          # the abbreviation mark of Syriac: outside Syriac it turns the order as U+200F does
    (0x061C, 0x061C), (0x200E, 0x200F), (0x202A, 0x202E), (0x2066, 0x2069),      # the direction of the text: marks, embeddings, overrides, isolates
    (0x115F, 0x1160), (0x3164, 0x3164), (0xFFA0, 0xFFA0), (0x17B4, 0x17B5),      # fillers of Hangul, the unseen vowels of Khmer
    (0x180B, 0x180F),                                          # the selectors and the vowel separator of Mongolian
    (0x200B, 0x200D), (0x2060, 0x2065), (0xFEFF, 0xFEFF),      # zero-width: space, joiners, word joiner, invisible operators, byte order mark
    (0x2028, 0x2029),                                          # the separators of line and paragraph
    (0x206A, 0x206F),                                          # deprecated format controls
    (0xD800, 0xDFFF),                                          # surrogates: no character at all
    (0xFE00, 0xFE0F),                                          # selectors
    (0x2800, 0x2800),                                          # the braille pattern with no dots
    (0xFFF0, 0xFFFC),                                          # unassigned and unseen, the annotation controls, and the object replacement character
    (0x1D159, 0x1D159),                                        # the null notehead of music
    (0x13430, 0x1343F), (0x1BCA0, 0x1BCA3), (0x1D173, 0x1D17A),      # format controls of hieroglyphs, shorthand and music
    (0xE0000, 0xE0FFF),                                        # the tag characters, the other selectors, and what is unseen around them
)
EMOJI = ((0x00A9, 0x00A9), (0x00AE, 0x00AE), (0x203C, 0x203C), (0x2049, 0x2049), (0x2122, 0x2122), (0x2139, 0x2139), (0x2190, 0x21FF), (0x2300, 0x23FF),
         (0x2460, 0x24FF), (0x25A0, 0x27BF), (0x2900, 0x297F), (0x2B00, 0x2BFF), (0x3030, 0x3030), (0x303D, 0x303D), (0x3297, 0x3297), (0x3299, 0x3299),
         (0x1F000, 0x1FAFF))      # emoji, their skin tones, and the symbols that have an emoji look
JOINING = ((0x0600, 0x08FF), (0x0900, 0x0DFF), (0x1000, 0x109F), (0x1780, 0x17FF), (0x1800, 0x18AF), (0xA840, 0xA87F), (0xA8E0, 0xA8FF), (0xFB50, 0xFDFF),
           (0xFE70, 0xFEFE), (0x11000, 0x11FFF), (0x1B00, 0x1BFF), (0xA980, 0xA9DF), (0xAAE0, 0xAAFF), (0xABC0, 0xABFF), (0x10D00, 0x10D3F),
           (0x1E900, 0x1E95F))      # Arabic, Syriac, N'Ko, the Indic scripts, Myanmar, Khmer, Mongolian, Phags-pa, Balinese, Javanese, Meetei Mayek, Rohingya, Adlam
UNSPACED = ((0x0E00, 0x0FFF), (0x1000, 0x109F), (0x1780, 0x17FF), (0x1950, 0x19FF), (0x1A20, 0x1AAF), (0xA9E0, 0xA9FF),
            (0xAA00, 0xAA7F))      # Thai, Lao, Tibetan, Myanmar, Khmer, the Tai scripts, Cham
RIGHT_TO_LEFT = ((0x0590, 0x08FF), (0xFB1D, 0xFDFF), (0xFE70, 0xFEFE), (0x10800, 0x10FFF), (0x1E800, 0x1EFFF))      # Hebrew, Arabic, Syriac, Thaana, N'Ko and the older ones
MONGOLIAN = ((0x1820, 0x18AA),)
SYRIAC = ((0x0710, 0x0710), (0x0712, 0x072F), (0x074D, 0x074F), (0x0860, 0x086A))      # its letters, and not its signs and vowels
BRAILLE = ((0x2801, 0x28FF),)      # the patterns that have dots
MARKS = "\u200e\u200f\u061c"
NEAR_SIDE, NEAR_MAX, WORD_MAX = 200, 30, 12      # characters read on each side of the hidden one, of the words shown, and of one word
PUNCTUATION = ".,;:!?()[]\"'\u201c\u201d\u2018\u2019\u00ab\u00bb\u2026"
ZWSP, ZWNJ, ZWJ, TEXT_LOOK, EMOJI_LOOK, KEYCAP = "\u200b", "\u200c", "\u200d", "\ufe0e", "\ufe0f", "\u20e3"
SYRIAC_MARK, BRAILLE_BLANK = "\u070f", "\u2800"
FLAGS = tuple("\U0001f3f4" + "".join(chr(0xE0000 + ord(c)) for c in region) + "\U000e007f" for region in ("gbeng", "gbsct", "gbwls"))


def _class(ranges) -> str:
    return "[" + "".join(f"\\U{first:08x}-\\U{last:08x}" for first, last in ranges) + "]"


HIDDEN = re.compile(_class(REFUSED))


def _in(char: str, ranges) -> bool:
    """Whether `char` (one character, or "" at an end of the text) is seen and in one of the ranges."""
    return bool(char) and not HIDDEN.match(char) and any(first <= ord(char) <= last for first, last in ranges)


def _letter(char: str, ranges) -> bool:
    return _in(char, ranges) and (unicodedata.category(char)[0] in "LM" or unicodedata.category(char) == "Cn")


def _right_to_left(char: str) -> bool:
    return _in(char, RIGHT_TO_LEFT) and unicodedata.category(char)[0] == "L"


def _base(text: str, at: int) -> str:
    """The character that the points and vowels right before `at` stand on (the one right before it when there is none), or "" at the start of the text."""
    while at and unicodedata.category(text[at - 1])[0] == "M" and not HIDDEN.match(text[at - 1]):
        at -= 1
    return text[at - 1:at] if at else ""


def _quiet(text: str, at: int) -> bool:
    """Whether the hidden character at `at` is in a place where it has a use (the module's text lists them all)."""
    char, before, after = text[at], text[at - 1:at], text[at + 1:at + 2]
    if char == EMOJI_LOOK and before and before in "0123456789#*":
        return after == KEYCAP
    if char in (TEXT_LOOK, EMOJI_LOOK):
        return _in(before, EMOJI)
    if char == ZWJ and _in(after, EMOJI):
        if before and before in (TEXT_LOOK, EMOJI_LOOK):      # a selector is there only after an emoji: it was judged before this one
            before = text[at - 2:at - 1] if at > 1 else ""
        return _in(before, EMOJI)
    if char in (ZWNJ, ZWJ, ZWSP) or char in MARKS:
        if HIDDEN.match(before or " ") or HIDDEN.match(after or " "):      # one: a hidden neighbour is a run
            return False
        if char == ZWSP:
            return _in(before, UNSPACED) or _in(after, UNSPACED)
        if char in MARKS:
            return _right_to_left(_base(text, at)) or _right_to_left(after)
        return _letter(before, JOINING) or _letter(after, JOINING)
    if char == SYRIAC_MARK:
        return _letter(after, SYRIAC)
    if char == BRAILLE_BLANK:
        return _in(before, BRAILLE) and _in(after, BRAILLE)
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


def _plain(word: str) -> str:
    """The word without the punctuation around it when it is only letters and at most WORD_MAX of them, else "": a key, a part of one, a path and an address are not."""
    bare = word.strip(PUNCTUATION)
    return bare if len(bare) <= WORD_MAX and all(unicodedata.category(char)[0] in "LM" for char in bare) else ""


def near(text: str) -> str:
    """The plain words (`_plain`) around the first refused character, on one line, at most NEAR_MAX characters: the word it stands in and those that touch it on
    both sides up to the first that is not plain; when its own word is not plain, those before it, or else those after it. "" when there is none."""
    first = found(text)
    if first is None:
        return ""
    at = first[0]
    before, after = HIDDEN.sub("", text[max(0, at - NEAR_SIDE):at]), HIDDEN.sub("", text[at:at + NEAR_SIDE])
    if at > NEAR_SIDE:      # the reading may have begun or ended inside a word: a digit there makes that word one that is not plain
        before = "0" + before
    if at + NEAR_SIDE < len(text):
        after += "0"
    left, right = before.split(), after.split()
    own = (left.pop() if left and not before[-1].isspace() else "") + (right.pop(0) if right and not after[0].isspace() else "")
    words = [_plain(own)] if _plain(own) else []

    def grow(side, take, put) -> None:
        while side:
            word = _plain(side.pop(take))
            if not word or len(" ".join(words + [word])) > NEAR_MAX:
                return
            words.insert(put(), word)
    grow(left, -1, lambda: 0)
    if not words or not own or _plain(own):      # words on both sides of a word that is left out would read as if they touched
        grow(right, 0, lambda: len(words))
    return " ".join(words)


def refusal(texts):
    """Why these texts are refused, as (the key of the phrase, {field: value}), or None when none is. A text that is None is left out."""
    texts = [text for text in texts if text is not None]
    bad = next((text for text in texts if refused(text)), None)
    if bad is None:
        return None
    words = "" if workcopy.scan(HIDDEN.sub("", "\n".join(texts)).encode("utf-8", errors="replace")) else near(bad)
    return ("HIDDEN_CHARACTERS_NEAR", {"words": words}) if words else ("HIDDEN_CHARACTERS", {})


def sentence(texts):
    """The same as one English sentence, or None."""
    said = refusal(texts)
    return said and phrases.en(said[0]).format(**said[1])


def shown_path(path: str) -> str:
    """A path as a person or a model reads it: it is data, so line breaks and hidden characters are escaped, and one
    that holds what looks like a credential is not printed."""
    if not path:
        return path
    if workcopy.credential_findings(path):
        return "(a path that looks like it holds a credential)"
    if not path.isprintable() or refused(path):
        return path.encode("unicode_escape").decode("ascii")
    return path


def line_path(path: str) -> str:
    """shown_path() for a line a person approves (#1456): a path that holds a space stands in double quotes, so that no
    name reads as words of the line. A name a change set takes holds no quote; one in a refused name is escaped."""
    shown = shown_path(path)
    if " " not in (path or "") or workcopy.credential_findings(path):
        return shown
    return '"' + shown.replace('"', '\\"') + '"'


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
