#!/usr/bin/env python3
"""Check the director's edit proposal against the admitted vocabulary, the transcript and the script, offline.

Deterministic checks only: it never judges taste, never opens a link and never reads the recording. It checks that the
proposal is a list of the review's closed edits, that every word index, beat, block, transition, effect, sound item and
parameter is one the run can accept, that every edit has a one-line `why`, that no figure appears on screen that the
speaker did not say and the script did not write, and that no two inserts sit on the same words.

Usage:
  python3 check_edit.py --proposal <edit-proposal.json> --vocabulary <vocabulary.json> --transcript <transcript.json>
                        --script <content file> [--library <library index json>] [--fonts <font allow-list json>]

  --proposal    the proposal: {"version": 1, "edits": [...], "gaps": [...], "assumptions": [...]} (see assets/edit-proposal.template.json)
  --vocabulary  references/vocabulary.json of this skill (written by gen_vocabulary.py)
  --transcript  the run's transcript.json (words with their times); a word's index is its position in `words`
  --script      the post's content file; its ```script block gives the beats, their presets and their on-screen text
  --library     the sound library index ({"items": [{"id", "kind"}]}), a scratch file made from the list the task quotes. Without it
                every audio edit is `library_missing`; with it an id the library lacks is `item_not_in_library`
  --fonts       the allow-list of font ids the run passes ({"fonts": [{"id", "weight"}]}, a list of ids, or {id: weight}). Without it
                every `font` edit is `font_unchecked`; with it an id not in it is `font_unknown`

Errors (each {"code", "index", "field"}; `index` is the edit's position or null; no refused text is ever printed):
  proposal_bad, op_not_allowed, key_not_allowed, field_missing, bad_field, why_missing, word_out_of_range, word_order,
  beat_unknown (a beat with no preset, or an animation's beat named before the edit that creates it), block_unknown, block_not_addable, params_bad, params_unknown, params_missing, params_picture,
  params_too_long, params_bad_value, show_refused, search_refused, bad_choice, bad_zoom, bad_font_weight, transition_unknown,
  transition_needs_beat, transition_not_drawable, transition_anchor, transition_anchor_taken, transition_not_at_insert, effect_unknown,
  effect_overlap, caption_block_unknown, caption_twice, slot_unknown, too_many_slots, library_missing, item_not_in_library, item_kind,
  font_unchecked, font_unknown, sfx_id_taken, look_unknown (a `grade` look the vocabulary lacks), grade_twice (two looks for the whole video), lut_grade_overlap (two looks on words that
  touch), figure_not_spoken, forbidden_character (a control or format character in any text parameter), overlap, placeholder_text, gap_bad, too_many_edits
Warnings (same form): picture_contained, insert_length, insert_dense, punch_short, punch_long, effect_short, sfx_dense,
  sfx_on_every_cut, transition_kinds_mixed, show_missing, sticker_used, emoji_text

Figures: this file is the one definition of a figure, of "said" and of where a card's text comes from. A figure is digits or number words
(Portuguese, English, Spanish; 0 to 999,999), brought to one canonical text: "dois mil", "2000" and "2.000" are 2000, "1,5" is 1.5 and never 15,
"2" "000" side by side is 2000. A text holding a figure the speech and the script's text both lack is `figure_not_spoken`.
`marks` has one {"index", "origin"} for each `animation` edit that carries a text: `spoken` (the text, number-normalised, is a span of the
transcript's, or its figures are spoken figures), `own` (a span of a script beat's on-screen or value text, or its figures are figures of those)
or `new` (anything else; with a figure, also an error). The worst of the texts of an animation is its origin.
The marks are for display only: they say where a card's text comes from and decide nothing. The refusal is `figure_not_spoken`, which works per text: each text of an
animation (every `params` text, every item of a list, `show`) is checked on its own against the speech and the script, whatever the animation's mark says; a `spoken`
mark is never a permission for a figure. Multipliers make another figure ("3 milhoes", "one million", "R$ 3 mi", "3k" are never 3), "tres e meio" is 3.5.

Output: one JSON object on stdout: {"ok", "summary", "errors", "warnings", "marks", "counts"}. Diagnostics of a usage error go to
stderr. Exit codes: 0 no errors, 1 errors found, 2 usage error or an unreadable input (nothing is checked).
Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from decimal import Decimal
from pathlib import Path

WHY_MAX = 160
EDITS_MAX = 400
READ_MAX = 4 * 1024 * 1024
PARAMS_BYTES_MAX = 8 * 1024
SLOT_ID = re.compile(r"a[1-9][0-9]?")
ITEM_ID = re.compile(r"[a-z0-9-]{1,32}")
FONT_ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,47}")
SFX_ID = re.compile(r"s[1-9][0-9]?")
SEARCH = re.compile(r"[A-Za-z][A-Za-z' -]{1,59}")
KEY_LINE = re.compile(r"^([a-z][a-z0-9_-]{0,31}):(?: (.*))?$")
FENCE = re.compile(r"^```([\w-]*)\s*$")
PLACEHOLDER = re.compile(r"\b(?:todo|tbd|lorem|ipsum|placeholder|pending|xxx+)\b|\[\.{3}\]|\[[^\]]{0,20}\]|\.{3,}\s*$", re.I)
EMOJI = re.compile("[←-⇿⌀-⏿☀-➿⬀-⯿\U0001f000-\U0001faff]")
INSERT_SECONDS = (0.3, 5.5)       # a held insert: shorter or longer than this draws a warning (rule 1 of direction-rules.md)
INSERTS_PER_MINUTE_MAX = 2.0
SFX_PER_MINUTE_MAX = 2.0
PICTURE_CONTAIN = ("oh:cutaway", "oh:screenshot", "oh:split")      # a picture fitted inside the frame leaves empty space around it (rule 7 of direction-rules.md)
PUNCH_SECONDS_MAX = 3.5


class Usage(Exception):
    pass


def read_json(path: str, what: str):
    try:
        p = Path(path)
        if p.stat().st_size > READ_MAX:
            raise Usage(f"{what} is too large")
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Usage(f"{what} is unreadable") from e


def is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf")


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


# --- figures: the one definition of "a figure", "said" and "where a card's text comes from" (P8e reads it from here) ---------------------------------------------
# A figure is a number: digits (with their separators read for what they are) or number words of Portuguese, English or Spanish, from 0 to 999,999. Both forms
# are brought to one canonical text before anything is compared: "dois mil", "2000", "2.000" and "2,000" are "2000"; "1,5" is "1.5", never "15".
NUMBER_TABLE = {
    "U": {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9,
          "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
          "uno": 1, "un": 1, "dos": 2, "cuatro": 4, "siete": 7, "ocho": 8, "nueve": 9},
    "T": {"dez": 10, "onze": 11, "doze": 12, "treze": 13, "catorze": 14, "quatorze": 14, "quinze": 15, "dezesseis": 16, "dezasseis": 16, "dezessete": 17,
          "dezassete": 17, "dezoito": 18, "dezenove": 19, "dezanove": 19,
          "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
          "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19},
    "X": {"vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60, "setenta": 70, "oitenta": 80, "noventa": 90,
          "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
          "veinte": 20, "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "ochenta": 80},
    "C": {"veintiuno": 21, "veintiun": 21, "veintiuna": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25, "veintiseis": 26,
          "veintisiete": 27, "veintiocho": 28, "veintinueve": 29},
    "H": {"cem": 100, "cento": 100, "duzentos": 200, "duzentas": 200, "trezentos": 300, "trezentas": 300, "quatrocentos": 400, "quatrocentas": 400,
          "quinhentos": 500, "quinhentas": 500, "seiscentos": 600, "seiscentas": 600, "setecentos": 700, "setecentas": 700, "oitocentos": 800, "oitocentas": 800,
          "novecentos": 900, "novecentas": 900,
          "cien": 100, "ciento": 100, "doscientos": 200, "doscientas": 200, "trescientos": 300, "trescientas": 300, "cuatrocientos": 400, "cuatrocientas": 400,
          "quinientos": 500, "quinientas": 500, "seiscientos": 600, "seiscientas": 600, "setecientos": 700, "setecientas": 700, "ochocientos": 800, "ochocientas": 800,
          "novecientos": 900, "novecientas": 900},
    "M": {"hundred": 100},
    "K": {"mil": 1000, "thousand": 1000},
    "Z": {"zero": 0, "cero": 0},
}
NUMBER_CLASS = {w: (cls, v) for cls, words in NUMBER_TABLE.items() for w, v in words.items()}
CONNECTORS = frozenset({"e", "y", "and"})
# Words that are also everyday words ("um dia", "one thing", "dos" for "of the"): alone they are not a figure on a card; in the speech they count as said (a speaker's "um" may
# be a one), and they join a longer number ("vinte e um", "one hundred") as any other word.
# Multipliers of a figure (folded words): "3 milhoes", "one million", "dois bilhoes", "mil millones" (a thousand millions: `mil` composes first), and the abbreviations that follow
# a digit literal. "e meio", "and a half" and "y medio" add a half.
MULTIPLIERS = {"milhao": 10 ** 6, "milhoes": 10 ** 6, "bilhao": 10 ** 9, "bilhoes": 10 ** 9, "million": 10 ** 6, "millions": 10 ** 6, "billion": 10 ** 9, "billions": 10 ** 9,
               "millon": 10 ** 6, "millones": 10 ** 6}
ABBREVIATIONS = {"k": 1000, "mi": 10 ** 6, "bi": 10 ** 9}
HALVES = (("e", "meio"), ("e", "meia"), ("and", "a", "half"), ("y", "medio"), ("y", "media"))
AMBIGUOUS = frozenset({"um", "uma", "one", "un", "uno", "una", "once", "dos"})
ITEM = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+")


def canon_digits(lit: str) -> str:
    """The canonical text of a digit literal: a separator followed by exactly three digits is a thousands mark ("2.000", "2,000", "1.500.000"), any other is the decimal
    point ("1,5" is "1.5"); with both marks the last one is the decimal point. A Portuguese reader may take "1,500" for one and a half, an English reader for fifteen
    hundred: it is read as 1500, as the transcriber writes thousands; "1,5" and "1,50" are decimals."""
    seps = [c for c in lit if c in ".,"]
    if not seps:
        return str(int(lit))
    parts = re.split(r"[.,]", lit)
    if len(set(seps)) == 2:
        return str(int("".join(parts[:-1]))) + "." + parts[-1]
    if all(len(p) == 3 for p in parts[1:]) and len(parts[0]) <= 3 and not parts[0].startswith("0"):
        return str(int("".join(parts)))
    if len(seps) == 1:
        return str(int(parts[0])) + "." + parts[1]
    return str(int("".join(parts)))


def compose_words(words: list, k: int):
    """(value, number of words used, the words used are one ambiguous word) for the number that starts at words[k], or None. Words are folded. Groups of
    hundreds, tens and units compose ("vinte e cinco", "twenty-five", "cento e vinte"), `mil` and `thousand` close a group ("dois mil e um"); a word that cannot
    continue the number starts the next one ("dois tres" is two figures)."""
    total = group = 0
    has_h = has_t = has_u = had_k = False
    used, j, first = 0, k, True
    while j < len(words):
        step = 0
        w = words[j]
        if not first and w in CONNECTORS and j + 1 < len(words) and words[j + 1] in NUMBER_CLASS:
            step, w = 1, words[j + 1]
        if w not in NUMBER_CLASS:
            break
        cls, val = NUMBER_CLASS[w]
        if cls == "Z":
            if not first:
                break
            return 0, 1, False
        if cls == "U" and not has_u:
            group, has_u = group + val, True
        elif cls == "T" and not has_t and not has_u:
            group, has_t, has_u = group + val, True, True
        elif cls == "X" and not has_t and not has_u:
            group, has_t = group + val, True
        elif cls == "C" and not has_t and not has_u:
            group, has_t, has_u = group + val, True, True
        elif cls == "H" and not (has_h or has_t or has_u):
            group, has_h = group + val, True
        elif cls == "M" and not has_h and not has_t and (not has_u or group < 10):
            group, has_h, has_u = (group or 1) * 100, True, False
        elif cls == "K" and not had_k:
            total, group, had_k = total + (group or 1) * 1000, 0, True
            has_h = has_t = has_u = False
        else:
            break
        used += step + 1
        j += step + 1
        first = False
    if used == 0:
        return None
    return total + group, used, used == 1 and words[k] in AMBIGUOUS


def plain(text: str) -> str:
    """The text without accents, case kept (the abbreviations `M` and `B` are told from `m` and `b` by their case)."""
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))


def plain_number(d: Decimal) -> str:
    return str(int(d)) if d == d.to_integral_value() else format(d.normalize(), "f")


def multiplier_after(low: list, raw: list, k: int, digits: bool):
    """(factor, tokens used) of a multiplier word at low[k], or (1, 0). After a digit literal also `mil`/`thousand` and the abbreviations `k`, `mi`, `bi`, and
    `M` and `B` in capitals ("R$ 3 mi", "3k", "3M"); after number words only the words ("tres milhoes"). A multiplier makes another figure: "3 milhoes" is 3000000, never 3."""
    if k >= len(low):
        return Decimal(1), 0
    w = low[k]
    if w in MULTIPLIERS:
        return Decimal(MULTIPLIERS[w]), 1
    if digits:
        if w in ABBREVIATIONS or (raw[k] in ("M", "B") and w in ("m", "b")):
            return Decimal(ABBREVIATIONS.get(w, 10 ** 6 if w == "m" else 10 ** 9)), 1
    return Decimal(1), 0


def half_after(low: list, k: int):
    """Tokens used by "e meio", "and a half" or "y medio" at low[k], else 0."""
    for pattern in HALVES:
        if low[k:k + len(pattern)] == list(pattern):
            return len(pattern)
    return 0


def figure_items(text: str) -> list:
    """The items of a text: ("w", folded word) and ("n", canonical figure, ambiguous). Number words are composed into one figure, with no upper limit once a
    multiplier word follows ("tres milhoes"); a digit literal may be followed by `mil`, a multiplier word or an abbreviation ("2 mil", "1,5 milhao", "3k"); "e meio" adds a half
    ("tres e meio" is 3.5); two digit literals side by side that read as one number with a thousands mark ("2" "000") are joined."""
    raw = [m.group(0) for m in ITEM.finditer(plain(text))]
    low = [t.lower() for t in raw]
    out, k = [], 0
    while k < len(raw):
        t = low[k]
        if t[0].isdigit():
            canon, used = canon_digits(t), 1
            nxt = low[k + 1] if k + 1 < len(raw) else ""
            if re.fullmatch(r"\d{1,3}", t) and re.fullmatch(r"\d{3}", nxt):
                canon, used = str(int(t + nxt)), 2
            value = Decimal(canon)
            factor, more = multiplier_after(low, raw, k + used, True)
            if more == 0 and nxt in NUMBER_TABLE["K"] and value < 1000 and used == 1:      # "2 mil", "1,5 mil"
                factor, more = Decimal(1000), 1
            used += more
            half = half_after(low, k + used)
            value = value * factor + (Decimal("0.5") * (factor if more and factor >= 10 ** 6 else 1) if half else 0)
            used += half
            out.append(("n", plain_number(value), False))
            k += used
            continue
        got = compose_words(low, k) if t in NUMBER_CLASS else None
        if got is None:
            out.append(("w", t))
            k += 1
            continue
        value, used, ambiguous = Decimal(got[0]), got[1], got[2]
        factor, more = multiplier_after(low, raw, k + used, False)
        if more:
            used, ambiguous = used + more, False
        half = half_after(low, k + used)
        if half:
            value = value * factor + Decimal("0.5") * (factor if more and factor >= 10 ** 6 else 1)
            used, ambiguous = used + half, False
        else:
            value = value * factor
        out.append(("n", plain_number(value), ambiguous))
        k += used
    return out


def strict_tokens(text: str) -> list:
    """The comparable tokens of a text: words, and each figure as `#<canonical>`; an ambiguous number word alone stays a word."""
    tokens = []
    for item in figure_items(text):
        tokens.append(item[1] if item[0] == "w" else "#" + item[1])
    return tokens


def text_figures(text: str, loose: bool = False) -> set:
    """The canonical figures of a text; an ambiguous number word alone is one only when `loose` (the speech and the script's own text)."""
    return {i[1] for i in figure_items(text) if i[0] == "n" and (loose or not i[2])}


def has_span(tokens: list, inner: list) -> bool:
    n = len(inner)
    return n > 0 and any(tokens[a:a + n] == inner for a in range(len(tokens) - n + 1))


def origin_of(text: str, speech_tokens: list, speech_figures: set, script_texts: list, script_figures: set):
    """(origin, unsaid figures) of one text a card shows. `spoken`: the text, number-normalised, is a span of the speech, or its figures are all spoken figures. `own`:
    it is a span of a script beat's on-screen or value text, or its figures are figures of those texts (all figures spoken or written count). `new`: anything else.
    The unsaid figures are the text's figures that the speech and the script's texts both lack; a text that holds any is never `spoken` or `own`."""
    tokens, figures = strict_tokens(text), text_figures(text)
    unsaid = sorted(figures - speech_figures - script_figures)
    if unsaid or not tokens:
        return "new", unsaid
    if has_span(speech_tokens, tokens) or (figures and figures <= speech_figures):
        return "spoken", []
    if any(has_span(strict_tokens(s), tokens) for s in script_texts) or (figures and figures <= script_figures):
        return "own", []
    if figures and figures <= speech_figures | script_figures:
        return "own", []
    return "new", []
# --- end of figures ------------------------------------------------------------------------------------------------------------------------------------------


def parse_script(text: str) -> list:
    """The beats of the first ```script block of the content file: [{"beat": int, "preset": str|None, "on-screen": str, "value": str}]."""
    inside, lines = False, []
    for raw in text.splitlines():
        m = FENCE.match(raw)
        if m and not inside and m.group(1) == "script":
            inside = True
            continue
        if inside and m and m.group(1) == "":
            break
        if inside:
            lines.append(raw)
    beats, cur = [], None
    for raw in lines:
        m = KEY_LINE.match(raw.strip())
        if not m:
            continue
        key, value = m.group(1), (m.group(2) or "").strip()
        if key == "beat":
            if value.isdigit():
                cur = {"beat": int(value), "preset": None, "on-screen": "", "value": ""}
                beats.append(cur)
            else:
                cur = None
        elif cur is not None and key in ("preset", "on-screen", "value"):
            cur[key] = value
    return beats


class Check:
    def __init__(self, vocab, transcript, beats, library, fonts=None):
        self.v, self.beats, self.library, self.fonts = vocab, beats, library, fonts
        self.words = transcript.get("words") if isinstance(transcript, dict) else None
        if not isinstance(self.words, list) or not all(isinstance(w, dict) and isinstance(w.get("text"), str) for w in self.words):
            raise Usage("transcript has no words")
        self.n = len(self.words)
        self.errors, self.warnings = [], []
        self.slots_all = set()
        self.insert_starts = set()
        self.beat_presets = {b["beat"]: b["preset"] for b in beats if b["preset"]}      # the beats the review's edits may name: the runtime takes only those with a preset
        self.dropped = set()
        self.animations = []      # (index, from, to, block)
        self.slots = {}           # slot id -> True when the animation is a layout
        self.anim_preset = {}     # slot id -> the preset of the block of the animation that creates it
        self.marks = []           # [{"index", "origin"}] of the animations that carry a text
        self.slot_searches = set()
        self.transition_anchors, self.transition_kinds = set(), set()
        self.sfx_ids = set()
        self.grades = []
        self.look_spans, self.video_grades = [], 0      # VQ-P10b: the spans of `grade` edits on words, and how many `grade` edits are for the whole video
        self.captions = 0
        self.sfx_count = 0
        self.events = {}
        self.script_texts = [t for b in beats for t in (b["on-screen"], b["value"]) if t]
        self.script_figures = set()
        for t in self.script_texts:
            self.script_figures |= text_figures(t, loose=True)
        speech = " ".join(w["text"] for w in self.words)
        self.speech_tokens = strict_tokens(speech)
        self.speech_figures = text_figures(speech, loose=True)

    # reporting
    def err(self, code, index=None, field=""):
        self.errors.append({"code": code, "index": index, "field": field})

    def warn(self, code, index=None, field=""):
        self.warnings.append({"code": code, "index": index, "field": field})

    # shared checks
    def word(self, i, edit, key, required=True):
        if key not in edit:
            if required:
                self.err("field_missing", i, key)
            return None
        v = edit[key]
        if not is_int(v):
            self.err("bad_field", i, key)
            return None
        if not 0 <= v < self.n:
            self.err("word_out_of_range", i, key)
            return None
        return v

    def span(self, i, edit):
        a, b = self.word(i, edit, "word_from"), self.word(i, edit, "word_to")
        if a is not None and b is not None and a > b:
            self.err("word_order", i, "word_to")
            return None
        return (a, b) if a is not None and b is not None else None

    def seconds(self, span):
        s, e = self.words[span[0]].get("start"), self.words[span[1]].get("end")
        return round(e - s, 3) if is_num(s) and is_num(e) else None

    def beat(self, i, value, field, animation=True):
        """A beat an edit may name: a script beat with a preset, or (when `animation`) the beat 1000 + k of an `animation` edit placed earlier in the list, as the runtime
        takes them in the order of the edits."""
        base = self.v["limits"]["animation_beat_base"]
        ok = is_int(value) and (value in self.beat_presets or (animation and value > base and f"a{value - base}" in self.slots_all))
        if not ok or value in self.dropped:
            self.err("beat_unknown", i, field)
            return None
        return value

    def item(self, i, value, kind, field="item"):
        if not isinstance(value, str) or not ITEM_ID.fullmatch(value):
            self.err("bad_field", i, field)
            return
        if self.library is None:
            self.err("library_missing", i, field)
            return
        found = self.library.get(value)
        if found is None:
            self.err("item_not_in_library", i, field)
        elif found != kind:
            self.err("item_kind", i, field)

    def gain(self, i, edit):
        if "gain_db" in edit:
            lo, hi = self.v["audio"]["gain_db"]
            if not is_num(edit["gain_db"]) or not lo <= edit["gain_db"] <= hi:
                self.err("bad_choice", i, "gain_db")

    # ops
    def run(self, proposal):
        if not isinstance(proposal, dict) or proposal.get("version") != 1 or not isinstance(proposal.get("edits"), list):
            self.err("proposal_bad", None, "proposal")
            return
        for key in set(proposal) - {"version", "edits", "gaps", "assumptions"}:
            self.err("key_not_allowed", None, key)
        edits = proposal["edits"]
        if len(edits) > EDITS_MAX:
            self.err("too_many_edits", None, "edits")
            return
        self.slots_all = set()
        for e in edits:      # a script beat the overlay edits drop plays nothing: transitions and sounds may not name it
            if isinstance(e, dict) and e.get("op") == "overlay" and e.get("dropped") is True and is_int(e.get("beat")):
                self.dropped.add(e["beat"])
        starts = {e.get("word_from") for e in edits if isinstance(e, dict) and e.get("op") == "animation" and is_int(e.get("word_from"))}
        self.insert_starts = starts
        for i, e in enumerate(edits):
            self.edit(i, e)
        self.after()
        gaps = proposal.get("gaps", [])
        if not isinstance(gaps, list):
            self.err("gap_bad", None, "gaps")
        else:
            for k, g in enumerate(gaps):
                if not (isinstance(g, dict) and set(g) == {"asked", "nearest"} and isinstance(g["asked"], str) and 1 <= len(g["asked"].strip()) <= 200
                        and (g["nearest"] is None or isinstance(g["nearest"], str))):
                    self.err("gap_bad", None, f"gaps[{k}]")
                elif g["nearest"] is not None and g["nearest"] not in self.v["blocks"] and g["nearest"] not in self.v["looks"]["ids"]:      # a look counts as an admitted block for Stop rule 4
                    self.err("block_unknown", None, f"gaps[{k}].nearest")
        notes = proposal.get("assumptions", [])
        if not isinstance(notes, list) or not all(isinstance(a, str) and 0 < len(a) <= 300 for a in notes):
            self.err("proposal_bad", None, "assumptions")

    def edit(self, i, e):
        allowed_ops = self.v["ops"]["allowed"]
        if not isinstance(e, dict) or e.get("op") not in allowed_ops:
            self.err("op_not_allowed", i, "op")
            return
        op = e["op"]
        for key in sorted(set(e) - {"op"} - set(allowed_ops[op])):
            self.err("key_not_allowed", i, key)
        why = e.get("why")
        if not isinstance(why, str) or not 1 <= len(why.strip()) <= WHY_MAX:
            self.err("why_missing", i, "why")
        getattr(self, "op_" + op)(i, e)

    def op_anchor(self, i, e):
        self.beat(i, e.get("beat"), "beat", animation=False)
        self.span(i, e)

    def op_overlay(self, i, e):
        if not (is_int(e.get("beat")) and e["beat"] in self.beat_presets):
            self.err("beat_unknown", i, "beat")
        if not isinstance(e.get("dropped"), bool):
            self.err("bad_field", i, "dropped")

    def op_animation(self, i, e):
        block = e.get("block")
        spec = self.v["blocks"].get(block) if isinstance(block, str) else None
        if spec is None:
            self.err("block_unknown", i, "block")
        elif block not in self.v["addable"]:
            self.err("block_not_addable", i, "block")
            spec = None
        span = self.span(i, e)
        params = e.get("params")
        texts = []
        if not isinstance(params, dict):
            self.err("params_bad", i, "params")
        elif spec is not None:
            self.params(i, params, spec, texts)
        layout = spec is not None and bool(spec["picture_params"])
        for key in ("show", "search", "want"):
            if key in e and spec is not None and not layout:
                self.err("key_not_allowed", i, key)
        if layout:
            show = e.get("show")
            lo, hi = self.v["limits"]["show"]
            if "show" not in e:
                self.warn("show_missing", i, "show")
            elif not isinstance(show, str) or not lo <= len(show) <= hi or show != show.strip() \
                    or any(unicodedata.category(ch) in self.v["limits"]["refused_categories"] for ch in show):
                self.err("show_refused", i, "show")
            else:
                texts.append(show)
            if ("search" in e) != ("want" in e):
                self.err("key_not_allowed", i, "want" if "search" in e else "search")
            elif "search" in e:
                s = e["search"]
                if not isinstance(s, str) or s != s.strip() or not SEARCH.fullmatch(s) or len(s.split()) > self.v["limits"]["search_words"]:
                    self.err("search_refused", i, "search")
                if e["want"] not in ("image", "clip"):
                    self.err("bad_choice", i, "want")
        k = len(self.animations) + 1
        self.slots_all.add(f"a{k}")
        self.anim_preset[f"a{k}"] = spec["preset"] if spec is not None else None
        if layout:
            self.slots[f"a{k}"] = True
            if "search" in e and "want" in e:
                self.slot_searches.add(f"a{k}")
                if len(self.slot_searches) > self.v["limits"]["slots_max"]:
                    self.err("too_many_slots", i, "search")
        origins = []
        for text in texts:
            if PLACEHOLDER.search(text):
                self.err("placeholder_text", i, "params")
            if EMOJI.search(text):
                self.warn("emoji_text", i, "params")
            origin, unsaid = origin_of(text, self.speech_tokens, self.speech_figures, self.script_texts, self.script_figures)
            if unsaid:
                self.err("figure_not_spoken", i, "params")
            origins.append(origin)
        if origins:      # the worst of the texts of the animation: any `new` makes it `new`, else any `own` makes it `own`
            self.marks.append({"index": i, "origin": "new" if "new" in origins else "own" if "own" in origins else "spoken"})
        if block == "oh:sticker":
            self.warn("sticker_used", i, "block")
        if block in PICTURE_CONTAIN and isinstance(params, dict) and params.get("fit") == "contain":
            self.warn("picture_contained", i, "params.fit")
        if span:
            for j, a, b, _ in self.animations:
                if span[0] <= b and a <= span[1]:
                    self.err("overlap", i, "word_from")
                    break
            self.animations.append((i, span[0], span[1], block))
            sec = self.seconds(span)
            if sec is not None and not INSERT_SECONDS[0] <= sec <= INSERT_SECONDS[1]:
                self.warn("insert_length", i, "word_to")
        else:
            self.animations.append((i, -1, -2, block))

    def params(self, i, params, spec, texts):
        if len(json.dumps(params, ensure_ascii=False).encode("utf-8")) > PARAMS_BYTES_MAX:
            self.err("params_too_long", i, "params")
            return
        for key, value in params.items():
            ps = spec["params"].get(key)
            field = f"params.{key}"
            if ps is None:
                self.err("params_unknown", i, field)
                continue
            if key in spec["picture_params"]:
                self.err("params_picture", i, field)
                continue
            kind = ps["type"]
            if kind == "text":
                if not isinstance(value, str) or not value.strip():
                    self.err("params_bad_value", i, field)
                    continue
                if any(unicodedata.category(ch) in self.v["limits"]["refused_categories"] for ch in unicodedata.normalize("NFC", value)):
                    self.err("forbidden_character", i, field)      # the renderer's `clean_text`: a control, format, separator, surrogate, private-use or unassigned character
                    continue
                items = value.split(" | ") if ps.get("max_items", 1) > 1 else [value]
                if len(items) > ps.get("max_items", 1) or any(len(t) > ps.get("max", 10 ** 6) for t in items):
                    self.err("params_too_long", i, field)
                if len(items) > 1 and any(not t.strip() or t != t.strip() for t in items):      # the renderer cleans each item of a list: an empty or padded one is refused
                    self.err("params_bad_value", i, field)
                if "pattern" in ps and not all(re.fullmatch(ps["pattern"], t) for t in items):
                    self.err("params_bad_value", i, field)
                texts.extend(items)
            elif kind == "choice":
                if value not in ps["values"]:
                    self.err("params_bad_value", i, field)
            elif kind == "icon":
                if value not in self.v["icons"]:
                    self.err("params_bad_value", i, field)
            elif kind == "color":
                if value not in self.v["palette"]:
                    self.err("params_bad_value", i, field)
        for key, ps in spec["params"].items():
            if ps.get("required") and key not in spec["picture_params"] and key not in params:
                self.err("params_missing", i, f"params.{key}")

    def op_effect(self, i, e):
        kind = e.get("kind")
        if kind not in self.v["effects"]["kinds"]:
            self.err("effect_unknown", i, "kind")
        span = self.span(i, e)
        if not span or kind not in self.v["effects"]["kinds"]:
            return
        sec = self.seconds(span)
        if kind == "punch":
            if sec is not None and sec < self.v["effects"]["punch_min_seconds"]:
                self.warn("punch_short", i, "word_to")
            if sec is not None and sec > PUNCH_SECONDS_MAX:
                self.warn("punch_long", i, "word_to")
        elif sec is not None and sec < self.v["effects"]["grade_min_seconds"]:
            self.warn("effect_short", i, "word_to")
        if kind in self.v["effects"]["overlay_grades"]:
            if any(span[0] <= b and a <= span[1] for a, b in self.grades):
                self.err("effect_overlap", i, "word_from")
            self.grades.append(span)

    def op_grade(self, i, e):
        """A colour look (VQ-P10b): `look` alone is the look of the whole video (at most one); with `word_from` and `word_to` it is that look on those words, and two such spans never
        touch. The same refusals the review makes: an unknown look, a span with one end, spans that overlap, too many spans."""
        looks = self.v["looks"]
        known = isinstance(e.get("look"), str) and e["look"] in looks["ids"]
        if not known:
            self.err("look_unknown", i, "look")
        if ("word_from" in e) != ("word_to" in e):
            self.err("field_missing", i, "word_to" if "word_from" in e else "word_from")
            return
        if "word_from" not in e:
            self.video_grades += 1
            if self.video_grades > 1:
                self.err("grade_twice", i, "look")
            return
        span = self.span(i, e)
        if not span:
            return
        if any(span[0] <= b and a <= span[1] for a, b in self.look_spans):
            self.err("lut_grade_overlap", i, "word_from")
        self.look_spans.append(span)
        if len(self.look_spans) > looks["max_spans"]:
            self.err("too_many_edits", i, "word_from")
        sec = self.seconds(span)
        if known and sec is not None and sec < self.v["effects"]["grade_min_seconds"]:
            self.warn("effect_short", i, "word_to")

    def op_slot_grade(self, i, e):
        """The picture of an added layout takes the look of its words. A proposal only adds, so `follow` is `true`."""
        self.slot_of(i, e)
        if e.get("follow") is not True:
            self.err("bad_choice", i, "follow")

    def op_transition(self, i, e):
        kind = e.get("kind")
        if kind not in self.v["transitions"]["kinds"]:
            self.err("transition_unknown", i, "kind")
        if ("word" in e) == ("beat" in e):
            self.err("transition_anchor", i, "word")
            return
        if "word" in e:
            if kind in self.v["transitions"]["page_kinds"]:
                self.err("transition_needs_beat", i, "word")
            w = self.word(i, e, "word")
            anchor = ("word", w)
            if w is not None and w not in self.insert_starts:
                self.err("transition_not_at_insert", i, "word")
        else:
            b = self.beat(i, e.get("beat"), "beat")
            anchor = ("beat", b)
            if b is not None and kind in self.v["transitions"]["page_kinds"]:      # a page kind is drawn by the cutaway page only (_edl.check_transitions)
                preset = self.beat_presets.get(b) if b in self.beat_presets else self.anim_preset.get(f"a{b - self.v['limits']['animation_beat_base']}")
                if preset != self.v["transitions"]["page_beat_preset"]:
                    self.err("transition_not_drawable", i, "kind")
        if anchor[1] is not None:
            if anchor in self.transition_anchors:
                self.err("transition_anchor_taken", i, anchor[0])
            self.transition_anchors.add(anchor)
        if kind in self.v["transitions"]["kinds"]:
            self.transition_kinds.add(kind)

    def op_caption(self, i, e):
        self.captions += 1
        if self.captions > 1:
            self.err("caption_twice", i, "op")
        if not {"block", "position"} & set(e):
            self.err("field_missing", i, "block")
        if "block" in e and e["block"] not in self.v["caption_blocks"]:
            self.err("caption_block_unknown", i, "block")
        if "position" in e and e["position"] not in self.v["caption"]["positions"]:
            self.err("bad_choice", i, "position")

    def op_zoom(self, i, e):
        z = self.v["zoom"]
        if not {"mode", "factor", "push_in"} & set(e):
            self.err("field_missing", i, "mode")
        if "mode" in e and e["mode"] not in z["modes"]:
            self.err("bad_zoom", i, "mode")
        if "factor" in e and not (is_num(e["factor"]) and 1 <= e["factor"] <= z["max"]):
            self.err("bad_zoom", i, "factor")
        if "push_in" in e and not (is_num(e["push_in"]) and e["push_in"] >= 0):
            self.err("bad_zoom", i, "push_in")
        f, p = e.get("factor", z["factor"]), e.get("push_in", z["push_in"])
        if is_num(f) and is_num(p) and p >= 0 and f * (1 + p) > z["max"]:
            self.err("bad_zoom", i, "push_in")

    def op_font(self, i, e):
        f = self.v["fonts"]
        if e.get("role") not in f["roles"]:
            self.err("bad_choice", i, "role")
        if not isinstance(e.get("id"), str) or not FONT_ID.fullmatch(e["id"]):
            self.err("bad_field", i, "id")
        elif self.fonts is None:
            self.err("font_unchecked", i, "id")
        elif e["id"] not in self.fonts:
            self.err("font_unknown", i, "id")
        if "weight" in e and e["weight"] not in f["weights"]:
            self.err("bad_font_weight", i, "weight")

    def slot_of(self, i, e):
        slot = e.get("slot")
        if not isinstance(slot, str) or not SLOT_ID.fullmatch(slot) or not self.slots.get(slot):
            self.err("slot_unknown", i, "slot")
            return None
        return slot

    def op_slot(self, i, e):
        self.slot_of(i, e)
        if e.get("choice") not in ("keyword", "none", "stock"):
            self.err("bad_choice", i, "choice")

    def op_slot_search(self, i, e):
        slot = self.slot_of(i, e)
        s = e.get("search")
        if not isinstance(s, str) or s != s.strip() or not SEARCH.fullmatch(s) or len(s.split()) > self.v["limits"]["search_words"]:
            self.err("search_refused", i, "search")
        if e.get("want") not in ("image", "clip"):
            self.err("bad_choice", i, "want")
        if slot:
            self.slot_searches.add(slot)
            if len(self.slot_searches) > self.v["limits"]["slots_max"]:
                self.err("too_many_slots", i, "slot")

    def op_audio_bed(self, i, e):
        if "item" not in e:
            self.err("field_missing", i, "item")
        else:
            self.item(i, e["item"], "music")
        self.gain(i, e)
        if "dropouts" in e and e["dropouts"] not in self.v["audio"]["dropouts"]:
            self.err("bad_choice", i, "dropouts")

    def op_audio_event(self, i, e):
        ev = e.get("event")
        if ev not in self.v["audio"]["events"]:
            self.err("bad_choice", i, "event")
        if "item" not in e:
            self.err("field_missing", i, "item")
        else:
            self.item(i, e["item"], "sfx")
        if ev is not None:
            self.events[ev] = i

    def op_audio_sfx_add(self, i, e):
        ident = e.get("id")
        if not isinstance(ident, str) or not SFX_ID.fullmatch(ident):
            self.err("bad_field", i, "id")
        elif ident in self.sfx_ids:
            self.err("sfx_id_taken", i, "id")
        else:
            self.sfx_ids.add(ident)
        self.item(i, e.get("item"), "sfx")
        if ("word" in e) == ("beat" in e):
            self.err("field_missing", i, "word")
        elif "word" in e:
            self.word(i, e, "word")
        else:
            self.beat(i, e.get("beat"), "beat")
        self.gain(i, e)
        self.sfx_count += 1

    def after(self):
        last = self.words[-1].get("end") if self.words else None
        minutes = (last / 60.0) if is_num(last) and last > 0 else None
        if minutes and minutes >= 1 / 3.0:
            if len(self.animations) / minutes > INSERTS_PER_MINUTE_MAX:
                self.warn("insert_dense", None, "edits")
            if self.sfx_count / minutes > SFX_PER_MINUTE_MAX:
                self.warn("sfx_dense", None, "edits")
        if "cut" in self.events:
            self.warn("sfx_on_every_cut", self.events["cut"], "event")
        if len(self.transition_kinds) > 1:
            self.warn("transition_kinds_mixed", None, "kind")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Check the director's edit proposal offline.", formatter_class=argparse.RawDescriptionHelpFormatter,
                                epilog="Output: {ok, summary, errors, warnings, marks, counts}. `marks` ([{index, origin}]: spoken, own or new, for each animation that carries a text) is for "
                                       "display only; the refusal is `figure_not_spoken`, which works per text (every params text, list item and `show` is checked on its own against the "
                                       "speech and the script). Exit 0 no errors, 1 errors found, 2 usage error.")
    p.add_argument("--proposal", required=True)
    p.add_argument("--vocabulary", required=True)
    p.add_argument("--transcript", required=True)
    p.add_argument("--script", required=True)
    p.add_argument("--library")
    p.add_argument("--fonts")
    a = p.parse_args(argv)
    try:
        vocab = read_json(a.vocabulary, "vocabulary")
        transcript = read_json(a.transcript, "transcript")
        try:
            script_text = Path(a.script).read_text(encoding="utf-8")
        except OSError as e:
            raise Usage("script is unreadable") from e
        library = None
        if a.library:
            lib = read_json(a.library, "library")
            items = lib.get("items") if isinstance(lib, dict) else None
            if not isinstance(items, list):
                raise Usage("library has no items")
            library = {it["id"]: it.get("kind") for it in items if isinstance(it, dict) and isinstance(it.get("id"), str)}
        fonts = None
        if a.fonts:
            found = read_json(a.fonts, "fonts")
            rows = found.get("fonts") if isinstance(found, dict) and isinstance(found.get("fonts"), list) else found if isinstance(found, list) else None
            if rows is not None:
                fonts = {r["id"] if isinstance(r, dict) else r for r in rows if isinstance(r, str) or (isinstance(r, dict) and isinstance(r.get("id"), str))}
            elif isinstance(found, dict) and all(isinstance(k, str) for k in found):
                fonts = set(found)
            else:
                raise Usage("fonts has no list of ids")
        check = Check(vocab, transcript, parse_script(script_text), library, fonts)
        try:
            proposal = read_json(a.proposal, "proposal")
        except Usage:
            proposal = None
        check.run(proposal)
    except Usage as e:
        print(f"usage: {e}", file=sys.stderr)
        return 2
    except (KeyError, TypeError) as e:
        print(f"usage: an input has an unexpected shape ({type(e).__name__})", file=sys.stderr)
        return 2
    ok = not check.errors
    codes = sorted({e["code"] for e in check.errors})
    summary = ("ok: " if ok else f"{len(check.errors)} error(s) ({', '.join(codes)}): ") + f"{len(check.warnings)} warning(s)"
    print(json.dumps({"ok": ok, "summary": summary, "errors": check.errors, "warnings": check.warnings,
                      "marks": check.marks,
                      "counts": {"edits": len(proposal["edits"]) if isinstance(proposal, dict) and isinstance(proposal.get("edits"), list) else 0,
                                 "animations": len(check.animations)}}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
