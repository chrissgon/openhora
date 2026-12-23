"""Tests of the closed table of characters nobody can see (runtime/hidden_text.py; package HIDDEN-CHARS): each class is refused, and each honest use of
such a character is quiet. Every text is invented, and every hidden character is written by its escape.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_hidden_text.py
"""
from __future__ import annotations

import sys
import unicodedata

import pytest

import standin_tree as st

hidden_text = st.load("hidden_text")
phrases = st.load("phrases")


def tags(text):
    return "".join(chr(0xE0000 + ord(c)) for c in text)


ENGLAND, SCOTLAND, WALES = ("\U0001f3f4" + tags(region) + "\U000e007f" for region in ("gbeng", "gbsct", "gbwls"))
HIDDEN = {
    "a C1 control": "a\u009bb", "a C0 control": "a\x1bb", "a delete": "a\x7fb", "a carriage return": "a\rb", "a next line": "a\u0085b",
    "a line separator": "a\u2028b", "a paragraph separator": "a\u2029b",
    "a right-to-left override": "pay \u202eevil", "an embedding": "a\u202ab", "a pop": "a\u202cb", "an isolate": "a\u2067b\u2069",
    "a left-to-right mark": "a\u200eb", "a right-to-left mark": "a\u200fb", "an Arabic letter mark between digits": "1\u061c2",
    "two marks beside Hebrew": "\u05d0\u200f\u200f", "a mark beside a hidden one": "\u05d0\u200f\u200b", "a mark after a sign, far from a letter": "\u05d0+\u200f1",
    "an override beside Hebrew": "\u05d0\u202e\u05d1", "an embedding beside Hebrew": "\u202b\u05d0\u202c", "an isolate beside Arabic": "\u2067\u0633\u2069",
    "a tag run": "hello" + tags("approve"), "a language tag": "a\U000e0001b", "a cancel tag alone": "a\U000e007fb",
    "a tag run after a flag": ENGLAND + tags("approve"), "a tag run in a flag": "\U0001f3f4" + tags("gbengx") + "\U000e007f",
    "a flag of another region": "\U0001f3f4" + tags("ustx") + "\U000e007f", "a flag with no end": "\U0001f3f4" + tags("gbeng"),
    "a flag's tags after another emoji": "\U0001f600" + tags("gbeng") + "\U000e007f", "a flag and a second end": WALES + "\U000e007f",
    "a zero-width space": "pay\u200bment", "a non-joiner between Latin letters": "pay\u200cment", "a joiner between Latin letters": "pay\u200dment",
    "a word joiner": "a\u2060b", "a byte order mark": "\ufeffHello", "an invisible times": "a\u2062b", "a soft hyphen": "pay\u00adment",
    "a grapheme joiner": "a\u034fb", "a Hangul filler": "a\u3164b", "a halfwidth filler": "a\uffa0b", "an annotation": "a\ufff9b\ufffac\ufffb",
    "an unassigned unseen one": "a\U000e0fffb", "a surrogate": "a\ud800b",
    "a selector after a letter": "a\ufe0fb", "a selector at the start": "\ufe0fa", "a selector of the other plane": "a\U000e0100b",
    "a run of selectors after an emoji": "\U0001f600" + "\U000e0148\U000e0159", "two selectors after an emoji": "\u2764\ufe0f\ufe0f",
    "another selector after an emoji": "\u2764\ufe01", "a digit with a selector and no keycap": "1\ufe0f2",
    "two joiners between emoji": "\U0001f468\u200d\u200d\U0001f469", "a joiner after an emoji with none after it": "\U0001f468\u200dx",
    "a joiner before an emoji with none before it": "x\u200d\U0001f468", "a joiner after a selector on no emoji": "x\ufe0f\u200d\U0001f468",
    "two non-joiners in Persian": "\u0645\u06cc\u200c\u200c\u062e\u0648\u0627\u0647\u0645", "a non-joiner after an Arabic digit": "\u06f1\u200c\u06f2",
    "a joiner at the start": "\u200dm", "a non-joiner and a joiner in Persian": "\u0645\u200c\u200d\u062e", "a break and a joiner in Khmer": "\u1781\u200b\u200d\u1791", "a break after a heart": "\u2764\ufe0f\u200b\u1791", "a zero-width space in Persian": "\u0645\u06cc\u200b\u062e", "two breaks in Thai": "\u0e01\u200b\u200b\u0e02",
    "a Mongolian selector after a Latin letter": "a\u180bb", "two Mongolian selectors": "\u182d\u180b\u180c", "an unseen vowel of Khmer": "\u1780\u17b4",
    "a Syriac mark between numbers": "Refund 100 \u070f 200 - 900", "a Syriac mark after a Syriac letter": "\u0710\u070f 1", "a Syriac mark before an Arabic letter": "\u070f\u0633",
    "two Syriac marks": "\u070f\u070f\u0710", "a Syriac mark before a Syriac sign": "\u070f\u0700", "a Syriac mark at the end": "\u0710 \u070f", "a direction mark beside a Syriac one": "\u200f\u070f\u0710",
    "a Syriac mark before a Syriac vowel": "100 \u070f\u0740 200 - 900", "a Syriac mark before a small letter over the line": "\u070f\u0711", "a Syriac mark before a letter of the next block": "\u070f\u0750",
    "a direction mark after a Hebrew point on a Latin letter": "if\u05b9\u200f 200 - 900", "one after a point on a sign": "Refund 100 _\u05c5\u200f 200 - 900", "one after two points on a digit": "100\u05b4\u05c5\u200f 200 - 900",
    "one after an Arabic vowel on a digit": "100\u0618\u200f 200 - 900", "one before a point": "100 \u200f\u05b4 200 - 900", "one after a point at the start": "\u05b4\u200f 200 - 900", "one after a point on a hidden one": "\u05d0\u200b\u05b4\u200f",
    "a braille blank between two scissors": "\u2702\u2800\u2702",
    "an object with no object": "a\ufffcb", "a null notehead": "a\U0001d159b", "a null notehead before a stem": "\U0001d159\U0001d165",
    "a blank braille pattern": "a\u2800b", "two blanks in braille": "\u2813\u2800\u2800\u280a", "a blank before braille": "a\u2800\u2813", "a blank after braille": "\u2813\u2800", "a blank braille line": "\u2813\n\u2800\n\u2813",
    "a break after an unseen vowel": "\u1780\u17b5\u200b", "a hidden one after a quiet one": "\u2764\ufe0f ok\u200b",
}
HONEST = {
    "nothing": "", "plain text": "We shipped it.\n\n\t- faster", "accents": "caf\u00e9 na\u00efve \u00e3o \u00c5 \u00df", "accents apart": "a\u0303 e\u0301 c\u0327",
    "an emoji": "\U0001f680 go", "a new emoji": "\U0001fae8\U0001fae9", "a heart": "I \u2764\ufe0f it", "a text look": "\u2764\ufe0e \u2122\ufe0e", "a sun": "\u2600\ufe0f",
    "a selector after a full emoji": "\U0001f600\ufe0f", "a skin tone": "\U0001f44d\U0001f3fd",
    "a family": "\U0001f468\u200d\U0001f469\u200d\U0001f467\u200d\U0001f466", "a heart on fire": "\u2764\ufe0f\u200d\U0001f525", "a rainbow flag": "\U0001f3f3\ufe0f\u200d\U0001f308",
    "a profession with a skin tone": "\U0001f469\U0001f3fd\u200d\U0001f4bb", "a judge": "\U0001f9d1\u200d\u2696\ufe0f", "a couple": "\U0001f469\u200d\u2764\ufe0f\u200d\U0001f48b\u200d\U0001f468",
    "a head that shakes": "\U0001f642\u200d\u2194\ufe0f", "a broken chain": "\u26d3\ufe0f\u200d\U0001f4a5",
    "keycaps": "1\ufe0f\u20e3 2\ufe0f\u20e3 #\ufe0f\u20e3 *\ufe0f\u20e3", "a keycap with no selector": "1\u20e3", "a country's flag": "\U0001f1e7\U0001f1f7",
    "England": ENGLAND, "Scotland": f"Go {SCOTLAND}!", "Wales": WALES, "the three flags": ENGLAND + SCOTLAND + WALES, "a black flag": "\U0001f3f4 \U0001f3f4\u200d\u2620\ufe0f",
    "Persian": "\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645", "a non-joiner at the end of a word": "\u062e\u0627\u0646\u0647\u200c \u0627\u06cc", "an Arabic abbreviation": "1445 \u0647\u200d",
    "Hindi": "\u0915\u094d\u200d\u0937 \u0915\u094d\u200c\u0937", "Sinhala": "\u0dc1\u0dca\u200d\u0dbb\u0dd3", "Malayalam": "\u0d28\u0d4d\u200d",
    "a mark after Hebrew and before a sign": "\u05e9\u05dc\u05d5\u05dd\u200f!", "a mark between a digit and Hebrew": "5\u200e\u05e9", "an Arabic letter mark": "\u0633\u061c1",
    "box drawing": "\u250c\u2500\u2510\n\u2502x\u2502\n\u2514\u2500\u2518\n\u251c\u2500\u2500 src", "a hard hyphen": "e\u2011mail", "an ellipsis": "wait\u2026",
    "dashes and quotes": "\u201cyes\u201d \u2013 it\u2019s \u2014 \u2212 1", "arrows and marks": "a \u2192 b \u2190 c \u2705 \u274c \u26a0\ufe0f \u2714\ufe0f \u2728", "a task list": "- [x] done\n- [ ] not yet\n",
    "a code block": "```py\n\tx = 1\n```", "a table": "| a | b |\n|---|---|\n", "a number in a circle": "\u2460 \u24c2\ufe0f", "a checked box": "\u2611\ufe0f \u2610",
    "a Persian ending after a Latin word": "PDF\u200c\u0647\u0627", "a Persian ending after a number": "\u06f2\u06f0\u200c\u0633\u0627\u0644\u0647 20\u200c\u0633", "one after a quote": "\u00ab\u06a9\u00bb\u200c\u0647\u0627",
    "Khmer after a Latin word": "Facebook\u200b\u1780 2024\u200b\u1786", "Thai after a Latin word": "iPhone\u200b\u0e44\u0e14\u0e49", "an eye in a bubble": "\U0001f441\ufe0e\u200d\U0001f5e8\ufe0e",
    "a letter newer than some Pythons": "\U00011f04\u200c", "Tibetan": "\u0f40\u200b\u0f41", "Javanese": "\ua98f\ua9c0\u200c\ua98f",
    "Hebrew": "\u05e9\u05dc\u05d5\u05dd", "Thai": "\u0e01\u0e34\u0e19\u200b\u0e02\u0e49\u0e32\u0e27", "Khmer": "\u1781\u17d2\u1789\u17bb\u17c6\u200b\u1791\u17c5",
    "Mongolian": "\u182d\u180b\u1820 \u1828\u180e\u1820", "Japanese": "\u6771\u4eac\u3000\u30bf\u30ef\u30fc", "Korean": "\uc548\ub155",
    "blanks that take room": "10\u00a0000 \u202f\u2003", "a private drawing": "\uf8ff", "an Arabic number sign": "\u0600\u0661", "the other number signs": "\u0601\u0661 \u0602 \u0603 \u0604 \u0605 \u06dd\u0661 \u0890 \u0891 \u08e2 \U000110bd \U000110cd",
    "a mark after pointed Hebrew": "\u05e9\u05b8\u05c1\u200f!", "a mark after an Arabic word with vowels": "\u0643\u064f\u062a\u0651\u064e\u200f 1", "a mark between a sign and pointed Hebrew": "(\u200f\u05e9\u05b8",
    "Syriac": "\u072b\u0720\u0721\u0710", "a Syriac abbreviation": "\u070f\u072c\u072b\u0725 1", "one inside a word": "\u0710\u070f\u0712", "one before a letter of the supplement": "\u070f\u0860 \u070f\u074d",
    "braille": "\u2813\u280a\u2800\u281e\u2813\u2811\u2817\u2811", "music": "\U0001d158\U0001d165 \U0001d15f", "a mark of a lost character": "\ufffd",
}


@pytest.mark.parametrize("name", HIDDEN)
def test_a_text_with_a_character_nobody_can_see_is_refused(name):
    assert hidden_text.refused(HIDDEN[name]) is True


@pytest.mark.parametrize("name", HONEST)
def test_an_honest_text_is_quiet(name):
    assert hidden_text.found(HONEST[name]) is None


def test_the_answer_names_the_first_one_by_its_place_and_code_point():
    assert hidden_text.found("\u2764\ufe0f a\u200bb\u202e") == (4, "U+200B") and hidden_text.found(ENGLAND + tags("a")) == (7, "U+E0061")


@pytest.mark.parametrize("text, words", [
    ("We make the pay\u200bment\ntoday, at noon, for you", "We make the payment today at"), ("\u200bHello there", "Hello there"), ("the end.\u202e", "the end"),
    ('say "yes" \u200b now', "say yes now"), ("a \u2764\ufe0f b\u200bc\u202e d", "bc d"), ("\u200b", ""), ("x" * 13 + "\u200b", ""), ("nothing", ""),
    ("look at foo_bar()\u200b here", "look at"), ("foo_bar()\u200b is here", "is here"), ("caf\u00e9 d\u200b\u00e9j\u00e0", "caf\u00e9 d\u00e9j\u00e0"),
    ("ok " + "\u200b" * 199 + " abcdef", "ok"), ("abcdef " + "x " * 100 + "\u200b", " ".join("x" * 15)),
])
def test_the_words_near_the_first_one_are_whole_plain_and_few(text, words):
    assert hidden_text.near(text) == words and len(words) <= hidden_text.NEAR_MAX and not hidden_text.HIDDEN.search(words)


def test_the_sentence_says_where_to_look_and_fits_the_note_of_a_step():
    said = hidden_text.sentence(["fine", None, "one two\u200bthree"])
    assert said == phrases.en("HIDDEN_CHARACTERS_NEAR").format(words="one twothree") and hidden_text.sentence(["fine", None]) is None
    assert len(phrases.en("HIDDEN_CHARACTERS_NEAR").format(words="x" * hidden_text.NEAR_MAX)) <= 200, "a step cuts a reason at 200 characters"
    assert hidden_text.sentence(["\u200b"]) == phrases.en("HIDDEN_CHARACTERS")


AWS, LONG = "AK" + "IAIOSFODNN7ABCDEFG", "sk-" + "ant-" + "api03-" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6"
KEYED = [AWS[:8] + "\u200b" + AWS[8:], LONG[:12] + "\u200b" + LONG[12:], "id\u200b" + AWS, "id\u200b" + AWS[:8] + "\u200b" + AWS[8:], AWS[:8] + "\u200b" + AWS[8:] + "\u200bx",
         "x" + "\u200b" * 192 + "ABCDEFGHIJKLMNOPQRSTUVWX", "x" + "\u200b" * 40 + LONG, "x" + "\u200b" * 190 + LONG, "api_key = abcd1234efgh5678\u200b", "password: hunter2hunter2\u200b"]


@pytest.mark.parametrize("text", KEYED)
@pytest.mark.parametrize("scanned", [True, False])
def test_no_part_of_a_key_is_ever_in_the_sentence_whether_or_not_the_scan_knows_it(monkeypatch, text, scanned):
    if not scanned:      # the words themselves are the protection: the scan is a second one
        monkeypatch.setattr(hidden_text.workcopy, "scan", lambda data: None)
    said = hidden_text.sentence([text])
    clear = hidden_text.HIDDEN.sub("", text)
    assert said and not any(clear[n:n + 6] in said for n in range(len(clear) - 5) if any(c.isdigit() for c in clear[n:n + 6]) or clear[n:n + 6].isupper())


def test_a_text_that_holds_a_key_anywhere_is_refused_with_no_words():
    assert hidden_text.sentence(["pay\u200bment", f"The key: {AWS}"]) == phrases.en("HIDDEN_CHARACTERS")


def test_the_table_holds_every_control_format_and_separator_character_python_knows_but_the_ones_that_are_seen():
    seen = {0x09, 0x0A, 0x110BD, 0x110CD, 0x06DD, 0x08E2, 0x0890, 0x0891, *range(0x0600, 0x0606)}      # the line end, the tab, and the number signs of Arabic and Kaithi
    missed = [f"{code:04X}" for code in range(sys.maxunicode + 1) if unicodedata.category(chr(code)) in ("Cc", "Cf", "Zl", "Zp", "Cs")
              and code not in seen and not hidden_text.HIDDEN.match(chr(code))]
    assert missed == [] and not any(hidden_text.HIDDEN.match(chr(code)) for code in seen)


def test_only_the_three_flags_are_written_with_tag_characters():
    assert set(hidden_text.FLAGS) == {ENGLAND, SCOTLAND, WALES}
