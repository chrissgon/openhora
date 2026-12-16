#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The caption review of a recording (amendment A4 of the short-video plan): what the person sees of the transcript, and how
the words they change are re-mapped onto word indices. Pure functions: no file is read or written, no provider is called, no
model is involved. The step kind (runtime/step_media.py) keeps the files; the edit operation (runtime/ops_media_edit.py) calls these.

Three documents, all under <data_dir>/media/<id>/ (never in the project, in git, in the documents mirror or in a run copy):

  transcript.json         what the transcriber wrote; never changed
  transcript.edited.json  the same words as the person left them: a copy of the transcript whose words also carry `origin`
                          ([first, last] index of the transcript.json words each one stands for), `edited` and, for a segment,
                          `source` ("transcriber" or "edited"). It is a transcript for every rule of the plan (the credential
                          scan, the consent setting, retention).
  review.json             what the person decided: the retakes they confirmed, the beats they anchored to a word range, the
                          overlays they dropped, the choice for an asset slot with no file, the face box, the cover's offset, the
                          animations they added (a catalogue block, its parameters as the renderer's checker accepted them, and an
                          origin word range)

The person changes WORDS, never times. An edit is a closed object, `edits()` below lists them; a key that names a time
(`start`, `end`, `time`...) is refused, not ignored. Times are code's:

  edit    a word's text changes, its time stays. A text with spaces is a split.
  split   one word becomes several; the word's time is shared out by their lengths and each part is flagged `estimated`.
  merge   adjacent words (of one segment) become one; it starts where the first starts and ends where the last ends.
  delete  the word is not in the captions.

`animation` adds a review-only beat (VD15): a block of the catalogue over a word range, its parameters checked by the caller's `animate`
(the renderer's own checker, runtime/media_animation.py); `{"op": "animation", "id": "a2", "remove": true}` removes one. The step kind
appends them to beats.json after alignment; the post file is never changed.

`effect` adds a review effect (V9a-3) over a word range: `punch` (a step in the zoom), or a grade, `flash`, `dip`, `mono` or `tint`, which changes
the colour of the picture for a few frames or seconds. Their times are the renderer's (frame-exact, in `_edl.resolve_timeline`); the person gives
words only. `{"op": "effect", "id": "e2", "remove": true}` removes one; `{"op": "effect", "id": "p3", "remove": true}` drops the script's punch of
beat 3 (kept in `dropped_punches`, so a later alignment does not bring it back). The step kind writes them into beats.json after alignment.

`transition` adds a transition at a join (P1b): `{"op": "transition", "kind": K, "word": i}` puts one of glitch, bloom, zoom_blur, blur_to_card or dip at
the cut before edited word i when that word opens a shot, else on its first frame; `{"op": "transition", "kind": K, "beat": n}` puts one on the entry of
script beat n (or of the added animation `a<k>`, as beat 1000 + k), and only there a page kind (slide, zoom) is drawn. At most 99, one per anchor;
`{"op": "transition", "id": "t1", "remove": true}` removes one. Their frames are the renderer's; the person gives a place and a kind. The step kind writes
them into beats.json after alignment.

`caption`, `zoom` and `font` are the video's own choices (P2a), kept in the review and passed to the renderer's `base` as flags (runtime/step_media.py): `{"op": "caption",
"block": "hf:caption-pill-karaoke", "position": "center"}` names the caption block the engine draws (a catalogue block of kind caption) and where it sits; `{"op": "zoom",
"mode": "none", "factor": 1.2, "push_in": 0}` sets any of the camera's three numbers for this video (the check is the filter's range: factor 1 to 10, push in 0 or more, the
two together at most 10); `{"op": "font", "role": "display", "id": "<allow-list id>", "weight": 700}` sets one allow-listed font for one role (display, text or mono) for this
video only, the identity is not changed. Each is cleared with `"clear": true` (a font with its `role`) and a video that chooses nothing is drawn as before.

`audio_bed`, `audio_event`, `audio_sfx_add`, `audio_sfx_remove` and `audio_sfx_off` are the video's sound choices (VQ-P5-2), kept in `review["audio"]` (`{}` when the person chose none) and
turned into the edit list's `audio` section by the step kind (runtime/step_media.py `_align`): `{"op": "audio_bed", "item": "calm-loop", "gain_db": -20}` puts a music bed under the speech (`item`
null removes it; `dropouts` is `turns`, the default, or `none`), `{"op": "audio_event", "event": "cut", "item": "whoosh"}` gives every cut, card, keyword or transition one sound effect (`item`
null clears it), `{"op": "audio_sfx_add", "id": "s1", "item": "pop", "word": 12}` (or `"beat": 3`) adds one effect at a word or at a beat (`audio_sfx_remove` removes it) and `{"op": "audio_sfx_off",
"id": "cut-2", "off": true}` leaves out one default row. An `item` is the id of a sound of the project's audio library (runtime/audio_library.py, passed in by the caller as `audio_items`, {id: kind}):
it must be there, `music` for the bed and `sfx` for the rest (`audio_item_unknown`, `audio_kind`). A word anchor is kept in the numbering of transcript.json, as a transition's is. The compressor
(`duck`) and the loudness are not the person's here: they stay the renderer's defaults and the project's `media.loudness`. `view` shows the current choices and the library's items by kind; the list of the
default rows with their frames needs the renderer's timeline, so it is not shown here: it is the render's `audio_drawn` after a render (and the draft of VQ-P11 will show it).

Captions are written AS SPOKEN (a speaker's contractions and slang stay as said): nothing here normalises a spelling. The one change a text goes
through is the renderer's own hardening (NFC, none of the characters of the categories Cc, Cf, Zl, Zp, Cs, Co, Cn, at most
40 characters, no space inside a word).

Indices. After an edit the words are numbered again (the renderer reads a word's index as its position). So that what the
person decided survives, every decision is kept in the numbering of transcript.json (`origin`): a confirmed retake and an
anchor are origin ranges, and `span_current` finds the words of the edited transcript that stand for an origin range.

A refusal is a CaptionError with a closed `code` and the name of the field; the text that was refused is never in it.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import copy
import math
import re
import unicodedata

SCHEMA_VERSION = 1
REVIEW_VERSION = 1
MAX_EDITS = 500
WORD_CHARS_MAX = 40            # providers/renderer/renderer-presets.json limits.word_chars_max, the renderer checks it again
WORDS_MAX = 4000               # limits.words_max
FRAME = (1080, 1920)           # the output frame, for the face box
REFUSED_CATEGORIES = {"Cc", "Cf", "Zl", "Zp", "Cs", "Co", "Cn"}
COVER_MAX_MS = 600_000
# A key of an edit that would carry a time. The operation has no field for one, so a person's request that names one is a
# mistake worth a clear refusal, not a silently ignored key.
TIME_KEYS = {"start", "end", "time", "times", "t", "at", "ts", "duration", "seconds", "second", "ms", "offset", "timestamp",
             "from_time", "to_time", "begin", "finish"}
OPS = {
    "edit": {"index", "text"},
    "delete": {"index"},
    "merge": {"from", "to", "text"},
    "split": {"index", "parts"},
    "retake": {"id", "confirmed"},
    "anchor": {"beat", "word_from", "word_to", "clear"},
    "overlay": {"beat", "dropped"},
    "slot": {"slot", "choice"},
    "slot_search": {"slot", "search", "want"},
    "slot_asset": {"slot", "pick", "clear"},
    "face_box": {"x", "y", "w", "h", "clear"},
    "cover": {"offset_ms"},
    "theme": {"choice"},
    "animation": {"id", "block", "params", "word_from", "word_to", "remove", "show", "search", "want"},
    "effect": {"id", "kind", "word_from", "word_to", "remove"},
    "transition": {"id", "kind", "word", "beat", "remove"},
    "caption": {"block", "position", "clear"},
    "zoom": {"mode", "factor", "push_in", "clear"},
    "font": {"role", "id", "weight", "clear"},
    "audio_bed": {"item", "gain_db", "dropouts"},
    "audio_event": {"event", "item"},
    "audio_sfx_add": {"id", "item", "word", "beat", "gain_db"},
    "audio_sfx_remove": {"id"},
    "audio_sfx_off": {"id", "off"},
    "grade": {"look", "clear", "word_from", "word_to", "id"},
    "slot_grade": {"slot", "follow"},
}
WORD_OPS = ("edit", "delete", "merge", "split")
SLOT_CHOICES = ("keyword", "none", "stock")      # `stock` (V9b-3a): the picture comes from the media set the person approves (runtime/media_stock.py); with no approved pick it reads as `none`
WANT_KINDS = ("image", "clip")
SEARCH = re.compile(r"[A-Za-z][A-Za-z' -]{1,59}")      # = providers/stock/_stock.py SEARCH (a test compares); at most SEARCH_WORDS words
SEARCH_WORDS = 6
SHOW = (3, 80)                 # the length of the words that say what a slot shows
SLOT_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")      # = providers/renderer/_vocab.py SLOT_ID
PICK = re.compile(r"[a-z][a-z0-9]{1,30}:(?:[A-Za-z0-9_-]{1,64}|q-[0-9a-f]{12})")      # "<source>:<item>", or "<source>:q-<sha12>" for a file of the quarantine
STOCK_SLOTS_MAX = 6            # the slots of one video that take a picture or a clip from the media set
THEME_CHOICES = ("identity", "default")   # the colours and fonts of the project's identity (runtime/theme.py), or the renderer's own default
LAYOUT_KEYS = {"asset_param", "more_params", "pic_kind", "show", "search", "want"}      # the keys an added layout (a picture block) carries beyond an overlay's
CAPTION_POSITIONS = ("bottom", "center")      # = providers/renderer/renderer-presets.json caption.positions (a test compares)
ZOOM_MODES = ("alternate", "none")            # = renderer-presets.json zoom.modes (a test compares)
ZOOM_MAX = 10.0                               # validity: ffmpeg zoompan's range, = providers/renderer/_edl.py ZOOM_MAX (a test compares)
ZOOM_DEFAULTS = {"factor": 1.1, "push_in": 0.02}      # = renderer-presets.json zoom.factor and zoom.push_in, for a caller that gives none (a test compares)
FONT_ROLES = ("display", "text", "mono")      # = renderer-presets.json theme.font_roles (a test compares)
FONT_ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,47}")      # = providers/renderer/_assets.py FONT_ID (a test compares)
FONT_WEIGHTS = tuple(range(100, 1000, 100))   # = what _edl.build_base accepts
FONT_WEIGHT_DEFAULT = 500
ANIMATIONS_MAX = 99            # validity ceiling: the animations one review may add, ids a1 to a99 (the usual count is BEATS_MAX: a video past it is drawn and the render reports advice)
BEATS_MAX = 12                 # = shared/references/video-presets.json limits.beats_max: the usual number of overlays and layouts in one beats.json, a default (a test compares)
BEATS_CEILING = 99             # validity ceiling: overlays and layouts in one beats.json, and the script punches p1 to p99 (= providers/renderer/_edl.py BEATS_CEILING; a test compares)
EFFECT_KINDS = ("punch", "flash", "dip", "mono", "tint")      # = providers/renderer/_edl.py EFFECT_KINDS (a test compares)
GRADE_KINDS = ("flash", "dip", "mono", "tint")
OVERLAY_GRADES = ("flash", "dip", "tint")      # = providers/renderer/_edl.py OVERLAY_GRADES (a test compares): the grades drawn on one colour layer
EFFECTS_MAX = 99               # validity: the review effects one review may add (= _edl.py EFFECTS_MAX; the script's own punches are counted apart)
EFFECT_ID = re.compile(r"e[1-9][0-9]?")      # = _edl.py EFFECT_ID
TRANSITION_KINDS = ("glitch", "bloom", "zoom_blur", "blur_to_card", "dip", "slide", "zoom")      # = providers/renderer/_edl.py TRANSITION_KINDS (a test compares)
PAGE_TRANSITIONS = ("slide", "zoom")      # = _edl.py PAGE_TRANSITIONS: drawn by the cutaway page for one beat, so only a beat can carry one
TRANSITIONS_MAX = 99           # validity: the transitions at joins one review may hold (= _edl.py TRANSITIONS_MAX; the id format t1-t99)
TRANSITION_ID = re.compile(r"t[1-9][0-9]?")      # = _edl.py TRANSITION_ID
LUT_GRADES_MAX = 99            # validity: the looks over words one review may hold (= providers/renderer/_edl.py LUT_GRADES_MAX; the id format g1-g99; a test compares)
LUT_GRADE_ID = re.compile(r"g[1-9][0-9]?")      # = _edl.py LUT_GRADE_ID
LOOK_NAME = re.compile(r"[a-z][a-z0-9-]{0,31}")      # = providers/renderer/_lut_grade.py NAME (a test compares)
PUNCH_ID = re.compile(r"p([1-9][0-9]?)")      # the id of the script's punch of beat N
ANIMATION_ID = re.compile(r"a([1-9][0-9]?)")
ANIMATION_BEAT_BASE = 1000     # an added animation's `beat` in beats.json is 1000 + its number: never a script beat's number
BLOCK_NAME = re.compile(r"(oh|hf):[a-z][a-z0-9-]{0,39}")      # = providers/renderer/_blocks.py NAME (a test reads that file as text and compares)
PRESET_NAME = re.compile(r"[a-z][a-z0-9_]{0,31}")             # = _blocks.py PRESET
PARAM_NAME = re.compile(r"[a-z][a-z0-9_]{0,31}")              # = _blocks.py PARAM_NAME
AUDIO_EVENTS = ("cut", "card", "keyword", "transition")      # = providers/renderer/edl.schema.json audio.sfx_by_event (a test compares)
AUDIO_ITEM = re.compile(r"[a-z0-9-]{1,32}")      # = runtime/audio_library.py ID
AUDIO_KIND = {"bed": "music", "sfx": "sfx"}      # the kind of library item each place takes
AUDIO_GAIN = (-60, 12)      # validity: = edl.schema.json audio gain_db (HyperFrames' ceiling)
AUDIO_DROPOUTS = ("turns", "none")      # what `audio_bed` takes for `dropouts`; "none" is stored as []
SFX_ID = re.compile(r"s[1-9][0-9]?")      # = edl.schema.json audio.sfx id
SFX_OFF_ID = re.compile(r"(?:cut|card|keyword|transition)-[A-Za-z0-9_-]{1,32}")      # a default row: `cut-<k>`, `card-<beat id>`, `keyword-<beat id>`, `transition-<transition id>`
SFX_MAX = 99      # validity: = edl.schema.json audio.sfx and sfx_off maxItems
PARAMS_MAX = 12                                               # = _blocks.py: at most 12 parameters a block
PARAM_TEXT_MAX = 240                                          # = the longest text parameter _blocks.py allows


class CaptionError(Exception):
    """A refusal with a closed `code` and the name of the field. The refused text is never in the message."""

    def __init__(self, code: str, field: str = ""):
        super().__init__(f"{code}:{field}" if field else code)
        self.code = code
        self.field = field


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


# --- the documents -----------------------------------------------------------------------------------------------------


def new_review() -> dict:
    """The review state of a recording nobody has reviewed yet."""
    return {"version": REVIEW_VERSION, "revision": 0, "confirmed_retakes": [], "kept_retakes": [], "anchors": {}, "dropped_beats": [],
            "empty_slots": {}, "face_box": None, "cover_offset_ms": 0,
            "theme": "identity", "animations": [], "effects": [], "dropped_punches": [],
            "transitions": [], "slot_searches": {}, "slot_assets": {}, "caption": {}, "zoom": {}, "fonts": {}, "audio": {},
            "lut_grade": None, "lut_grades": [], "slot_follow": {}}


def check_review(value) -> dict:
    """The review document as stored, or a CaptionError: the shape the operations read back, closed."""
    if not isinstance(value, dict) or value.get("version") != REVIEW_VERSION or not _is_int(value.get("revision")):
        raise CaptionError("review_unreadable", "review")
    base = new_review()
    if set(value) - set(base):
        raise CaptionError("review_unreadable", "review")
    out = dict(base, **value)
    for key in ("confirmed_retakes", "kept_retakes"):      # the person's decisions on the rule's proposals: cut here, kept here
        if not isinstance(out[key], list):
            raise CaptionError("review_unreadable", key)
        for item in out[key]:
            if not (isinstance(item, dict) and set(item) - {"seconds"} == {"id", "from", "to"} and isinstance(item["id"], str)
                    and _is_int(item["from"]) and _is_int(item["to"]) and 0 <= item["from"] <= item["to"]
                    and (item.get("seconds") is None or (isinstance(item["seconds"], (int, float)) and not isinstance(item["seconds"], bool)
                                                         and 0 <= item["seconds"] < 3600))):
                raise CaptionError("review_unreadable", key)
    if not isinstance(out["anchors"], dict) or not all(
            isinstance(k, str) and k.isdigit() and isinstance(v, list) and len(v) == 2 and all(_is_int(i) and i >= 0 for i in v) and v[0] <= v[1]
            for k, v in out["anchors"].items()):
        raise CaptionError("review_unreadable", "anchors")
    if not isinstance(out["dropped_beats"], list) or not all(_is_int(i) and i > 0 for i in out["dropped_beats"]):
        raise CaptionError("review_unreadable", "dropped_beats")
    if not isinstance(out["empty_slots"], dict) or not all(isinstance(k, str) and v in SLOT_CHOICES for k, v in out["empty_slots"].items()):
        raise CaptionError("review_unreadable", "empty_slots")
    _check_stock(out["slot_searches"], out["slot_assets"])
    if out["face_box"] is not None:
        check_face_box(out["face_box"], "face_box")
    if not _is_int(out["cover_offset_ms"]) or not 0 <= out["cover_offset_ms"] <= COVER_MAX_MS:
        raise CaptionError("review_unreadable", "cover_offset_ms")
    if out["theme"] not in THEME_CHOICES:
        raise CaptionError("review_unreadable", "theme")
    _check_animations(out["animations"])
    _check_effects(out["effects"], out["dropped_punches"])
    _check_transitions(out["transitions"])
    _check_choices(out["caption"], out["zoom"], out["fonts"])
    _check_audio(out["audio"])
    _check_looks(out["lut_grade"], out["lut_grades"], out["slot_follow"])
    return out


def _check_looks(video, spans, follow) -> None:
    """The stored looks (VQ-P10b), closed, or CaptionError("review_unreadable", <the key>): the video's look (a name or None), the spans of words with their own look (rows
    {id, look, from, to} in origin numbering, ids g1 to g99 once each, sorted by the id's number) and the slots that follow the look (slot id to True)."""
    if video is not None and not (isinstance(video, str) and LOOK_NAME.fullmatch(video)):
        raise CaptionError("review_unreadable", "lut_grade")
    if not isinstance(spans, list) or len(spans) > LUT_GRADES_MAX:
        raise CaptionError("review_unreadable", "lut_grades")
    seen = set()
    for row in spans:
        if not (isinstance(row, dict) and set(row) == {"id", "look", "from", "to"} and isinstance(row["id"], str) and LUT_GRADE_ID.fullmatch(row["id"])
                and row["id"] not in seen and isinstance(row["look"], str) and LOOK_NAME.fullmatch(row["look"])
                and _is_int(row["from"]) and _is_int(row["to"]) and 0 <= row["from"] <= row["to"]):
            raise CaptionError("review_unreadable", "lut_grades")
        seen.add(row["id"])
    if [int(r["id"][1:]) for r in spans] != sorted(int(r["id"][1:]) for r in spans):
        raise CaptionError("review_unreadable", "lut_grades")
    if not isinstance(follow, dict) or len(follow) > STOCK_SLOTS_MAX + ANIMATIONS_MAX or not all(
            isinstance(k, str) and SLOT_ID.fullmatch(k) and v is True for k, v in follow.items()):
        raise CaptionError("review_unreadable", "slot_follow")


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check_choices(caption, zoom, fonts) -> None:
    """The stored caption, zoom and font choices, closed, or CaptionError("review_unreadable", <the key>)."""
    if not isinstance(caption, dict) or set(caption) - {"block", "position"} \
            or ("block" in caption and not (isinstance(caption["block"], str) and BLOCK_NAME.fullmatch(caption["block"]))) \
            or ("position" in caption and caption["position"] not in CAPTION_POSITIONS):
        raise CaptionError("review_unreadable", "caption")
    if not isinstance(zoom, dict) or set(zoom) - {"mode", "factor", "push_in"} \
            or ("mode" in zoom and zoom["mode"] not in ZOOM_MODES) \
            or ("factor" in zoom and not (_number(zoom["factor"]) and 1 <= zoom["factor"] <= ZOOM_MAX)) \
            or ("push_in" in zoom and not (_number(zoom["push_in"]) and zoom["push_in"] >= 0)):
        raise CaptionError("review_unreadable", "zoom")
    if not isinstance(fonts, dict) or not all(
            role in FONT_ROLES and isinstance(spec, dict) and set(spec) == {"id", "weight"} and isinstance(spec["id"], str) and FONT_ID.fullmatch(spec["id"])
            and _is_int(spec["weight"]) and spec["weight"] in FONT_WEIGHTS for role, spec in fonts.items()):
        raise CaptionError("review_unreadable", "fonts")


def _gain(value) -> bool:
    return _number(value) and AUDIO_GAIN[0] <= value <= AUDIO_GAIN[1]


def _check_audio(audio) -> None:
    """The stored sound choices, closed, or CaptionError("review_unreadable", "audio"): `{}` or any of `bed` ({item, gain_db?, dropouts?: "turns" or []}), `sfx_by_event` (event: item, none
    of them null and none empty), `sfx_off` (sorted, none twice, at most SFX_MAX) and `sfx` ({id, item, word | beat, gain_db?}, by id number, at most SFX_MAX)."""
    bad = CaptionError("review_unreadable", "audio")
    if not isinstance(audio, dict) or set(audio) - {"bed", "sfx_by_event", "sfx_off", "sfx"}:
        raise bad
    if "bed" in audio:
        bed = audio["bed"]
        if not (isinstance(bed, dict) and "item" in bed and set(bed) <= {"item", "gain_db", "dropouts"} and isinstance(bed["item"], str) and AUDIO_ITEM.fullmatch(bed["item"])
                and ("gain_db" not in bed or _gain(bed["gain_db"])) and ("dropouts" not in bed or bed["dropouts"] == "turns" or bed["dropouts"] == [])):
            raise bad
    if "sfx_by_event" in audio:
        events = audio["sfx_by_event"]
        if not (isinstance(events, dict) and events and set(events) <= set(AUDIO_EVENTS) and all(isinstance(v, str) and AUDIO_ITEM.fullmatch(v) for v in events.values())):
            raise bad
    if "sfx_off" in audio:
        off = audio["sfx_off"]
        if not (isinstance(off, list) and off and len(off) <= SFX_MAX and all(isinstance(i, str) and SFX_OFF_ID.fullmatch(i) for i in off) and off == sorted(set(off))):
            raise bad
    if "sfx" in audio:
        rows = audio["sfx"]
        if not (isinstance(rows, list) and rows and len(rows) <= SFX_MAX):
            raise bad
        seen = set()
        for row in rows:
            if not (isinstance(row, dict) and {"id", "item"} <= set(row) and (set(row) - {"id", "item", "gain_db"}) in ({"word"}, {"beat"})):
                raise bad
            if not (isinstance(row["id"], str) and SFX_ID.fullmatch(row["id"])) or row["id"] in seen or not (isinstance(row["item"], str) and AUDIO_ITEM.fullmatch(row["item"])):
                raise bad
            seen.add(row["id"])
            if "gain_db" in row and not _gain(row["gain_db"]):
                raise bad
            if "word" in row and not (_is_int(row["word"]) and row["word"] >= 0):
                raise bad
            if "beat" in row and not (_is_int(row["beat"]) and (0 < row["beat"] <= BEATS_CEILING or ANIMATION_BEAT_BASE < row["beat"] <= ANIMATION_BEAT_BASE + ANIMATIONS_MAX)):
                raise bad
        if [r["id"] for r in rows] != sorted((r["id"] for r in rows), key=lambda i: int(i[1:])):
            raise bad


def check_search(value, where: str) -> str:
    """The search words a person gave for a slot: 1 to SEARCH_WORDS words of ASCII letters (the rule of the stock class), else CaptionError("search_refused")."""
    if not isinstance(value, str) or value != value.strip() or not SEARCH.fullmatch(value) or len(value.split()) > SEARCH_WORDS:
        raise CaptionError("search_refused", where)
    return value


def check_show(value, where: str) -> str:
    """The words that say what a slot shows (`show`): SHOW characters, printable, no control or format character."""
    if not isinstance(value, str) or not SHOW[0] <= len(value) <= SHOW[1] or value != value.strip() \
            or any(unicodedata.category(ch) in REFUSED_CATEGORIES for ch in value):
        raise CaptionError("show_refused", where)
    return value


def _check_stock(searches, assets) -> None:
    """The stored slot searches and picks, closed, or CaptionError("review_unreadable", "slot_searches" or "slot_assets")."""
    bad = CaptionError("review_unreadable", "slot_searches")
    if not isinstance(searches, dict) or len(searches) > STOCK_SLOTS_MAX:
        raise bad
    for slot, found in searches.items():
        if not (isinstance(slot, str) and SLOT_ID.fullmatch(slot) and isinstance(found, dict) and set(found) == {"search", "want"}
                and found["want"] in WANT_KINDS):
            raise bad
        try:
            check_search(found["search"], "slot_searches")
        except CaptionError:
            raise bad from None
    bad = CaptionError("review_unreadable", "slot_assets")
    if not isinstance(assets, dict) or len(assets) > STOCK_SLOTS_MAX:
        raise bad
    for slot, pick in assets.items():
        if not (isinstance(slot, str) and SLOT_ID.fullmatch(slot) and isinstance(pick, str) and PICK.fullmatch(pick)):
            raise bad


def _check_effects(items, dropped) -> None:
    """The stored effects and the script punches the person dropped, closed, or CaptionError("review_unreadable", "effects")."""
    bad = CaptionError("review_unreadable", "effects")
    if not isinstance(items, list) or len(items) > EFFECTS_MAX or not isinstance(dropped, list) or len(dropped) > BEATS_CEILING:
        raise bad
    seen = set()
    for item in items:
        if not (isinstance(item, dict) and set(item) == {"id", "kind", "from", "to"}):
            raise bad
        if not (isinstance(item["id"], str) and EFFECT_ID.fullmatch(item["id"])) or item["id"] in seen or item["kind"] not in EFFECT_KINDS:
            raise bad
        seen.add(item["id"])
        if not (_is_int(item["from"]) and _is_int(item["to"]) and 0 <= item["from"] <= item["to"]):
            raise bad
    if not all(_is_int(beat) and 0 < beat <= BEATS_CEILING for beat in dropped) or len(set(dropped)) != len(dropped):
        raise bad


def _check_transitions(items) -> None:
    """The stored transitions, closed, or CaptionError("review_unreadable", "transitions"): an id, a kind and exactly one anchor, an origin `word` or a `beat`
    number (a script beat 1 to BEATS_CEILING, or 1000 + an added animation's number). A page kind has a beat, never a word."""
    bad = CaptionError("review_unreadable", "transitions")
    if not isinstance(items, list) or len(items) > TRANSITIONS_MAX:
        raise bad
    seen = set()
    for item in items:
        if not (isinstance(item, dict) and set(item) in ({"id", "kind", "word"}, {"id", "kind", "beat"})):
            raise bad
        if not (isinstance(item["id"], str) and TRANSITION_ID.fullmatch(item["id"])) or item["id"] in seen or item["kind"] not in TRANSITION_KINDS:
            raise bad
        seen.add(item["id"])
        if "word" in item:
            if not (_is_int(item["word"]) and item["word"] >= 0) or item["kind"] in PAGE_TRANSITIONS:
                raise bad
        elif not (_is_int(item["beat"]) and (0 < item["beat"] <= BEATS_CEILING or ANIMATION_BEAT_BASE < item["beat"] <= ANIMATION_BEAT_BASE + ANIMATIONS_MAX)):
            raise bad


def _check_animations(items) -> None:
    """The stored animations, closed, or CaptionError("review_unreadable", "animations")."""
    bad = CaptionError("review_unreadable", "animations")
    if not isinstance(items, list) or len(items) > ANIMATIONS_MAX:
        raise bad
    seen = set()
    for item in items:
        base = {"id", "block", "preset", "params", "from", "to"}
        if not (isinstance(item, dict) and base <= set(item) <= base | LAYOUT_KEYS and (not set(item) & LAYOUT_KEYS or "asset_param" in item)):
            raise bad
        if not (isinstance(item["id"], str) and ANIMATION_ID.fullmatch(item["id"])) or item["id"] in seen:
            raise bad
        if "asset_param" in item:      # an added layout (V9b-3a): the parameter its picture fills, and the words that say what it shows and what to search
            if item.get("pic_kind", "layout") not in ("overlay", "layout"):
                raise bad
            try:
                if not (isinstance(item["asset_param"], str) and PARAM_NAME.fullmatch(item["asset_param"]) and isinstance(item["params"], dict)
                        and item["asset_param"] not in item["params"]):
                    raise bad
                if "more_params" in item:      # the picture parameters after the first (P4e): distinct names, none the first, none typed, each slot id `<id>-<param>` a valid slot id
                    more = item["more_params"]
                    if not (isinstance(more, list) and 0 < len(more) <= PARAMS_MAX - 1 and len(set(more)) == len(more)
                            and all(isinstance(m, str) and PARAM_NAME.fullmatch(m) and m != item["asset_param"] and m not in item["params"] and SLOT_ID.fullmatch(f"{item['id']}-{m}")
                                    for m in more)):
                        raise bad
                if "show" in item:
                    check_show(item["show"], "animations")
                if ("search" in item) != ("want" in item) or (item.get("want") is not None and item["want"] not in WANT_KINDS):
                    raise bad
                if "search" in item:
                    check_search(item["search"], "animations")
            except CaptionError:
                raise bad from None
        seen.add(item["id"])
        if not (isinstance(item["block"], str) and BLOCK_NAME.fullmatch(item["block"])):
            raise bad
        if not (isinstance(item["preset"], str) and PRESET_NAME.fullmatch(item["preset"])):
            raise bad
        params = item["params"]
        if not isinstance(params, dict) or len(params) > PARAMS_MAX:
            raise bad
        for key, value in params.items():
            if not (isinstance(key, str) and PARAM_NAME.fullmatch(key)):
                raise bad
            if isinstance(value, str):
                if len(value) > PARAM_TEXT_MAX:
                    raise bad
            elif isinstance(value, bool) or not isinstance(value, (int, float)) or (isinstance(value, float) and not math.isfinite(value)):
                raise bad
        if not (_is_int(item["from"]) and _is_int(item["to"]) and 0 <= item["from"] <= item["to"]):
            raise bad


def start_edited(transcript: dict) -> dict:
    """transcript.edited.json before the first edit: the transcript's words, each standing for itself."""
    doc = copy.deepcopy(transcript)
    for word in doc["words"]:
        word["origin"] = [word["index"], word["index"]]
        word["edited"] = False
    for seg in doc["segments"]:
        seg["source"] = "transcriber"
    doc["facts"] = dict(doc.get("facts") or {}, edited=True, revision=0)
    return doc


def check_edited(doc) -> dict:
    """The edited transcript as stored, or a CaptionError."""
    try:
        if doc.get("schema_version") != SCHEMA_VERSION or not isinstance(doc.get("words"), list) or not isinstance(doc.get("segments"), list):
            raise ValueError
        for pos, w in enumerate(doc["words"]):
            if w["index"] != pos or not isinstance(w["text"], str) or not (isinstance(w["origin"], list) and len(w["origin"]) == 2):
                raise ValueError
    except (AttributeError, KeyError, TypeError, ValueError):
        raise CaptionError("edited_unreadable", "transcript.edited") from None
    return doc


# --- text ------------------------------------------------------------------------------------------------------------


def harden_word(value, field: str, max_chars: int = WORD_CHARS_MAX) -> str:
    """One word as NFC, or a CaptionError. No space inside, none of the refused categories, not empty, not longer than
    max_chars; never cut, never respelled."""
    if not isinstance(value, str):
        raise CaptionError("not_text", field)
    value = unicodedata.normalize("NFC", value)
    for ch in value:
        if unicodedata.category(ch) in REFUSED_CATEGORIES:
            raise CaptionError("forbidden_character", field)
    value = value.strip()
    if not value:
        raise CaptionError("empty_text", field)
    if any(ch.isspace() for ch in value):
        raise CaptionError("space_in_word", field)
    if len(value) > max_chars:
        raise CaptionError("text_too_long", field)
    return value


def words_of(text, field: str, max_chars: int = WORD_CHARS_MAX) -> list:
    """The words of a text the person typed: split at whitespace, each hardened. A text with none is refused."""
    if not isinstance(text, str):
        raise CaptionError("not_text", field)
    for ch in text:   # a control character is refused whole, before str.split() would have taken it for a separator
        if unicodedata.category(ch) in REFUSED_CATEGORIES:
            raise CaptionError("forbidden_character", field)
    parts = unicodedata.normalize("NFC", text).split()
    if not parts:
        raise CaptionError("empty_text", field)
    return [harden_word(p, field, max_chars) for p in parts]


def check_face_box(box, field: str) -> dict:
    """A face box {x, y, w, h} in frame pixels: whole numbers, a positive size, inside the 1080 x 1920 frame."""
    if not isinstance(box, dict) or set(box) != {"x", "y", "w", "h"} or not all(_is_int(v) for v in box.values()):
        raise CaptionError("bad_face_box", field)
    if box["w"] <= 0 or box["h"] <= 0 or box["x"] < 0 or box["y"] < 0 or box["x"] + box["w"] > FRAME[0] or box["y"] + box["h"] > FRAME[1]:
        raise CaptionError("bad_face_box", field)
    return {k: box[k] for k in ("x", "y", "w", "h")}


# --- origin and current indices ------------------------------------------------------------------------------------------


def span_current(words: list, o_from: int, o_to: int):
    """(first, last) index of the edited words whose origin range meets [o_from, o_to], or None when every word that stood for
    that range was deleted."""
    hit = [w["index"] for w in words if w["origin"][0] <= o_to and w["origin"][1] >= o_from]
    return (min(hit), max(hit)) if hit else None


def origin_span(words: list, c_from: int, c_to: int) -> tuple:
    """(first, last) index of transcript.json that the edited words c_from..c_to stand for."""
    chosen = words[c_from:c_to + 1]
    return min(w["origin"][0] for w in chosen), max(w["origin"][1] for w in chosen)


def prosody_current(prosody: dict, edited: dict) -> dict:
    """The intonation (`prosody.json`, one row for each word of transcript.json, keyed by its raw index `i`) for the words of the EDITED transcript, one row for each, keyed by its current index.
    A word that stands for one raw word takes that word's row; a merged word (origin [a, b]) takes the row of its loudest origin word (`loud_db`, the first on a tie) with `emphasis` true when any of
    them had it; the parts of a split word share the row of their origin word. `pause_after_ms` is computed again from the edited times as the provider computes it: the next word's start minus this
    word's end, in milliseconds, 0 for the last word, never negative. The counts of `facts` follow the rows; everything else in `facts` stays. A CaptionError `prosody_unreadable` when a row the
    words stand for is missing or the document is not the provider's shape."""
    bad = CaptionError("prosody_unreadable", "prosody")
    try:
        by_index = {row["i"]: row for row in prosody["words"]}
        words = edited["words"]
        rows = []
        for k, w in enumerate(words):
            first, last = w["origin"]
            origin = [by_index[i] for i in range(first, last + 1)]
            chosen = max(origin, key=lambda r: r["loud_db"])      # max keeps the first of equal values
            pause = max(0, round((words[k + 1]["start"] - w["end"]) * 1000)) if k + 1 < len(words) else 0
            rows.append(dict(chosen, i=k, emphasis=any(r["emphasis"] for r in origin), pause_after_ms=pause))
        facts = dict(prosody.get("facts") or {})
    except (KeyError, TypeError, ValueError, AttributeError):
        raise bad from None
    if not isinstance(prosody.get("facts"), dict):
        raise bad
    facts.update(words=len(rows), voiced_words=sum(r["pitch"] != "none" for r in rows), unvoiced_words=sum(r["pitch"] == "none" for r in rows), emphasis_words=sum(bool(r["emphasis"]) for r in rows))
    return dict(prosody, words=rows, facts=facts)


# --- the edits -----------------------------------------------------------------------------------------------------------


def _check_keys(edit: dict, where: str) -> str:
    if not isinstance(edit, dict) or not isinstance(edit.get("op"), str):
        raise CaptionError("bad_edit", where)
    if TIME_KEYS & set(edit):
        raise CaptionError("time_not_accepted", where)
    op = edit["op"]
    if op not in OPS:
        raise CaptionError("unknown_edit", where)
    if set(edit) - OPS[op] - {"op"}:
        raise CaptionError("unknown_field", where)
    return op


def _index(value, n: int, where: str, field: str = "index") -> int:
    if not _is_int(value) or not 0 <= value < n:
        raise CaptionError("bad_index", f"{where}.{field}")
    return value


def apply_edits(edited: dict, review: dict, edits, *, revision, proposals: dict, beats, slots, limits=None, animate=None, punches=None, stock=None,
                caption_blocks=None, zoom_defaults=None, font_ids=None, audio_items=None, looks=None) -> tuple:
    """(edited transcript, review, counts) after `edits`, or a CaptionError with nothing changed (both inputs are copied).

    edited      the current transcript.edited.json
    review      the current review.json
    edits       a list of closed objects (OPS); every index is the numbering the person last read, `revision` of it
    revision    the review's revision the person read; another is refused (`stale_revision`), because the indices moved
    proposals   {retake id: (first, last)} of transcript.json, from the proposal edit list
    beats       the beat numbers that have a preset (an anchor and a dropped overlay name one of these)
    slots       the slot ids of the script (a choice for an empty slot names one of these)
    limits      {"word_chars_max", "words_max"} (the renderer's own, read by the caller); defaults above
    animate     the check of an added animation: `animate(block, params, where)` returns {"block", "preset", "params"} (the
                parameters as the renderer's checker accepted them) or raises a CaptionError; None refuses every `animation`
                edit (`animation_unavailable`)
    punches     the beat numbers the script asked a punch for (an `effect` edit that drops `p<beat>` names one of these); None accepts any beat
                number from 1 to BEATS_CEILING (the step ignores a drop that names no punch)
    stock       {slot id: the picks (`<source>:<item>`) of the media set's candidates for that slot} (V9b-3a): a `slot_asset` edit names one of them; None means no
                set was found, so every pick is refused (`asset_not_found`)
    caption_blocks  the names of the catalogue's caption blocks the engine draws (P2a): a `caption` edit names one of them; None refuses every block (`caption_unavailable`)
    zoom_defaults   {"factor", "push_in"} the renderer's own defaults (ZOOM_DEFAULTS when None): the combined bound of a `zoom` edit is checked on the merged values
    font_ids        {allow-list font id: its weight} (a set of ids is read as weight 500 each): a `font` edit names one of them; None refuses every id (`unknown_font`)
    audio_items     {library item id: its kind, `music` or `sfx`} (VQ-P5-2): an `audio_*` edit that names an item takes one of them, of the kind the place needs; None means an empty library
                    (`audio_item_unknown`)
    looks       the set of look ids the renderer's presets hold (VQ-P10b): a `grade` edit names one of them; None refuses every `grade` (`look_unavailable`)
    counts      {"edited", "split", "merged", "deleted"}: how many words each kind of edit touched; never a text."""
    limits = dict({"word_chars_max": WORD_CHARS_MAX, "words_max": WORDS_MAX}, **(limits or {}))
    review = check_review(review)
    if revision != review["revision"]:
        raise CaptionError("stale_revision", "revision")
    if not isinstance(edits, list) or not edits or len(edits) > MAX_EDITS:
        raise CaptionError("bad_edit", "edits")
    words = edited["words"]
    n = len(words)
    chars = limits["word_chars_max"]
    actions, decisions = {}, []
    for k, edit in enumerate(edits):
        where = f"edits[{k}]"
        op = _check_keys(edit, where)
        if op in WORD_OPS:
            _plan_word_edit(op, edit, where, n, words, chars, actions)
        else:
            decisions.append((op, edit, where))
    out_review = copy.deepcopy(review)
    for op, edit, where in decisions:
        _decide(op, edit, where, words, out_review, proposals, beats, slots, animate, punches, stock, (caption_blocks, zoom_defaults, font_ids), audio_items, looks)
    out, counts = _rebuild(edited, actions, limits)
    _check_grades_apart(out["words"], out_review)
    _check_transitions_apart(out["words"], out_review)
    _check_lut_grades_apart(out["words"], out_review)
    out_review["revision"] += 1
    out["facts"] = dict(out.get("facts") or {}, edited=True, revision=out_review["revision"])
    return out, out_review, counts


def _claim(actions: dict, indices, where: str) -> None:
    for i in indices:
        if i in actions:
            raise CaptionError("overlapping_edits", where)


def _plan_word_edit(op: str, edit: dict, where: str, n: int, words: list, chars: int, actions: dict) -> None:
    if op == "merge":
        first, last = _index(edit.get("from"), n, where, "from"), _index(edit.get("to"), n, where, "to")
        if first >= last:
            raise CaptionError("bad_index", f"{where}.to")
        if len({words[i]["segment"] for i in range(first, last + 1)}) != 1:
            raise CaptionError("merge_across_segments", where)
        text = None if edit.get("text") is None else harden_word(edit["text"], f"{where}.text", chars)
        if text is None:   # the words joined are one word: it is held to the same bound as any word, before "done", not after
            text = harden_word("".join(words[i]["text"] for i in range(first, last + 1)), f"{where}.to", chars)
        _claim(actions, range(first, last + 1), where)
        actions[first] = ("merge", last, text)
        for i in range(first + 1, last + 1):
            actions[i] = ("absorbed", first, None)
        return
    i = _index(edit.get("index"), n, where)
    _claim(actions, [i], where)
    if op == "delete":
        actions[i] = ("delete", None, None)
    elif op == "edit":
        parts = words_of(edit.get("text"), f"{where}.text", chars)
        actions[i] = ("edit" if len(parts) == 1 else "split", parts, None)
    else:   # split
        parts = edit.get("parts")
        if not isinstance(parts, list) or len(parts) < 2 or len(parts) > 20:
            raise CaptionError("bad_edit", f"{where}.parts")
        actions[i] = ("split", [harden_word(p, f"{where}.parts", chars) for p in parts], None)


def animation_slots(item: dict) -> list:
    """The slot ids of an added layout, the first one its own id: `a<n>`, then `a<n>-<param>` for each of its `more_params` (P4e). [] for an animation with no picture."""
    return [item["id"]] + [f"{item['id']}-{p}" for p in item.get("more_params", [])] if "asset_param" in item else []


def stock_slot_ids(review: dict, slots) -> set:
    """The slot ids a picture can be asked for: the script's slots and the added layouts' (`a<n>` and `a<n>-<param>`)."""
    return set(slots) | {s for a in review["animations"] for s in animation_slots(a)}


def _stock_slot(value, where: str, slots, review: dict) -> str:
    if not isinstance(value, str) or value not in stock_slot_ids(review, slots):
        raise CaptionError("unknown_slot", f"{where}.slot")
    return value


def _decide(op: str, edit: dict, where: str, words: list, review: dict, proposals: dict, beats, slots, animate=None, punches=None, stock=None, choices=(None, None, None),
            audio_items=None, looks=None) -> None:
    if op == "retake":
        rid = edit.get("id")
        if not isinstance(rid, str) or rid not in proposals or type(edit.get("confirmed")) is not bool:
            raise CaptionError("unknown_retake", where)
        cut = [r for r in review["confirmed_retakes"] if r["id"] != rid]
        kept = [r for r in review["kept_retakes"] if r["id"] != rid]
        first, last = proposals[rid][0], proposals[rid][1]
        entry = {"id": rid, "from": first, "to": last}
        if len(proposals[rid]) > 2 and proposals[rid][2] is not None:
            entry["seconds"] = proposals[rid][2]
        (cut if edit["confirmed"] else kept).append(entry)       # "Keep it" is recorded too: the rule's default is not asked again
        review["confirmed_retakes"] = sorted(cut, key=lambda r: (r["from"], r["id"]))
        review["kept_retakes"] = sorted(kept, key=lambda r: (r["from"], r["id"]))
    elif op == "anchor":
        beat = edit.get("beat")
        if not _is_int(beat) or beat not in beats:
            raise CaptionError("unknown_beat", f"{where}.beat")
        if edit.get("clear") is True and set(edit) == {"op", "beat", "clear"}:
            review["anchors"].pop(str(beat), None)
            return
        if "clear" in edit:
            raise CaptionError("unknown_field", where)
        n = len(words)
        first, last = _index(edit.get("word_from"), n, where, "word_from"), _index(edit.get("word_to"), n, where, "word_to")
        if first > last:
            raise CaptionError("bad_index", f"{where}.word_to")
        review["anchors"][str(beat)] = list(origin_span(words, first, last))
    elif op == "overlay":
        beat = edit.get("beat")
        if not _is_int(beat) or beat not in beats or type(edit.get("dropped")) is not bool:
            raise CaptionError("unknown_beat", f"{where}.beat")
        dropped = set(review["dropped_beats"])
        dropped.add(beat) if edit["dropped"] else dropped.discard(beat)
        review["dropped_beats"] = sorted(dropped)
    elif op == "slot_search":
        slot = _stock_slot(edit.get("slot"), where, slots, review)
        if edit.get("want") not in WANT_KINDS:
            raise CaptionError("bad_choice", f"{where}.want")
        found = {"search": check_search(edit.get("search"), f"{where}.search"), "want": edit["want"]}
        if slot not in review["slot_searches"] and len(review["slot_searches"]) >= STOCK_SLOTS_MAX:
            raise CaptionError("too_many_slots", where)
        review["slot_searches"][slot] = found
    elif op == "slot_asset":
        slot = _stock_slot(edit.get("slot"), where, slots, review)
        if edit.get("clear") is True and set(edit) == {"op", "slot", "clear"}:
            review["slot_assets"].pop(slot, None)
            return
        if "clear" in edit:
            raise CaptionError("unknown_field", where)
        pick = edit.get("pick")
        if not isinstance(pick, str) or not PICK.fullmatch(pick):
            raise CaptionError("bad_choice", f"{where}.pick")
        if pick not in ((stock or {}).get(slot) or ()):
            raise CaptionError("asset_not_found", f"{where}.pick")
        if slot not in review["slot_assets"] and len(review["slot_assets"]) >= STOCK_SLOTS_MAX:
            raise CaptionError("too_many_slots", where)
        review["slot_assets"][slot] = pick
    elif op == "slot":
        slot, choice = edit.get("slot"), edit.get("choice")
        if not isinstance(slot, str) or slot not in stock_slot_ids(review, slots):
            raise CaptionError("unknown_slot", f"{where}.slot")
        if choice is None:
            review["empty_slots"].pop(slot, None)
        elif choice in SLOT_CHOICES:
            review["empty_slots"][slot] = choice
            if choice != "stock":      # the picture is not wanted any more: the pick goes, and with it the approval of the set (runtime/ops_media_edit.py voids it)
                review["slot_assets"].pop(slot, None)
        else:
            raise CaptionError("bad_choice", f"{where}.choice")
    elif op == "face_box":
        if edit.get("clear") is True and set(edit) == {"op", "clear"}:
            review["face_box"] = None
        elif "clear" in edit:
            raise CaptionError("unknown_field", where)
        else:
            review["face_box"] = check_face_box({k: edit.get(k) for k in ("x", "y", "w", "h")}, where)
    elif op == "cover":
        offset = edit.get("offset_ms")
        if not _is_int(offset) or not 0 <= offset <= COVER_MAX_MS:
            raise CaptionError("bad_cover", f"{where}.offset_ms")
        review["cover_offset_ms"] = offset
    elif op == "theme":
        if edit.get("choice") not in THEME_CHOICES:
            raise CaptionError("bad_choice", f"{where}.choice")
        review["theme"] = edit["choice"]
    elif op == "animation":
        _decide_animation(edit, where, words, review, beats, animate)
    elif op == "effect":
        _decide_effect(edit, where, words, review, punches)
    elif op == "transition":
        _decide_transition(edit, where, words, review, beats)
    elif op == "grade":
        _decide_grade(edit, where, words, review, looks)
    elif op == "slot_grade":
        if set(edit) != {"op", "slot", "follow"}:
            raise CaptionError("bad_edit", where)
        slot = _stock_slot(edit["slot"], where, slots, review)
        if type(edit["follow"]) is not bool:
            raise CaptionError("bad_follow", f"{where}.follow")
        if edit["follow"]:
            review["slot_follow"][slot] = True
        else:
            review["slot_follow"].pop(slot, None)
    elif op in ("caption", "zoom", "font"):
        _decide_choice(op, edit, where, review, *choices)
    elif op.startswith("audio_"):
        _decide_audio(op, edit, where, words, review, beats, audio_items)


def _library_item(value, place: str, where: str, audio_items) -> str:
    """The id of a library item for `place` (`bed` takes music, `sfx` a sound effect): `bad_choice` for a value that is not an id, `audio_item_unknown` for one the library does not hold,
    `audio_kind` for one of the other kind."""
    if not isinstance(value, str) or not AUDIO_ITEM.fullmatch(value):
        raise CaptionError("bad_choice", f"{where}.item")
    found = (audio_items or {}).get(value)
    if found is None:
        raise CaptionError("audio_item_unknown", f"{where}.item")
    if found != AUDIO_KIND[place]:
        raise CaptionError("audio_kind", f"{where}.item")
    return value


def _audio_gain(edit: dict, where: str):
    if not _gain(edit["gain_db"]):
        raise CaptionError("bad_gain", f"{where}.gain_db")
    return edit["gain_db"]


def _tidy_audio(audio: dict) -> None:
    """Take out every empty part, so a review with no sound choice holds `{}` and nothing else."""
    for key in ("sfx_by_event", "sfx_off", "sfx"):
        if key in audio and not audio[key]:
            del audio[key]


def _decide_audio(op: str, edit: dict, where: str, words: list, review: dict, beats, audio_items) -> None:
    audio = review["audio"]
    if op == "audio_bed":
        if "item" not in edit:
            raise CaptionError("bad_edit", where)
        if edit["item"] is None:
            if set(edit) != {"op", "item"}:
                raise CaptionError("unknown_field", where)
            audio.pop("bed", None)
            return
        bed = dict(audio.get("bed") or {})
        bed["item"] = _library_item(edit["item"], "bed", where, audio_items)
        if "gain_db" in edit:
            bed["gain_db"] = _audio_gain(edit, where)
        if "dropouts" in edit:
            if edit["dropouts"] not in AUDIO_DROPOUTS:
                raise CaptionError("bad_choice", f"{where}.dropouts")
            bed["dropouts"] = "turns" if edit["dropouts"] == "turns" else []
        audio["bed"] = bed
    elif op == "audio_event":
        if edit.get("event") not in AUDIO_EVENTS or "item" not in edit:
            raise CaptionError("bad_choice", f"{where}.event")
        events = dict(audio.get("sfx_by_event") or {})
        if edit["item"] is None:
            events.pop(edit["event"], None)
        else:
            events[edit["event"]] = _library_item(edit["item"], "sfx", where, audio_items)
        audio["sfx_by_event"] = events
    elif op == "audio_sfx_add":
        rows = list(audio.get("sfx") or [])
        ident = edit.get("id")
        if len(rows) >= SFX_MAX:      # first: with every id s1..s99 taken, any other id would be refused as a bad one and the cap would never be said
            raise CaptionError("too_many_sfx", where)
        if not isinstance(ident, str) or not SFX_ID.fullmatch(ident) or any(r["id"] == ident for r in rows):
            raise CaptionError("bad_choice", f"{where}.id")
        row = {"id": ident, "item": _library_item(edit.get("item"), "sfx", where, audio_items)}
        if ("word" in edit) == ("beat" in edit):
            raise CaptionError("bad_edit", where)
        if "word" in edit:
            row["word"] = origin_span(words, _index(edit["word"], len(words), where, "word"), edit["word"])[0]
        else:
            n, added = edit["beat"], {a["id"] for a in review["animations"]}
            if not _is_int(n) or not (n in beats or (n > ANIMATION_BEAT_BASE and f"a{n - ANIMATION_BEAT_BASE}" in added)):
                raise CaptionError("unknown_beat", f"{where}.beat")
            if n in review["dropped_beats"]:      # a scene the person left out plays nothing: the edit list would lose the effect and the render would stop at `sfx_lost`
                raise CaptionError("unknown_beat", f"{where}.beat")
            row["beat"] = n
        if "gain_db" in edit:
            row["gain_db"] = _audio_gain(edit, where)
        audio["sfx"] = sorted(rows + [row], key=lambda r: int(r["id"][1:]))
    elif op == "audio_sfx_remove":
        if not any(r["id"] == edit.get("id") for r in audio.get("sfx") or []):
            raise CaptionError("unknown_sfx", f"{where}.id")
        audio["sfx"] = [r for r in audio["sfx"] if r["id"] != edit["id"]]
    elif op == "audio_sfx_off":
        ident = edit.get("id")
        if not isinstance(ident, str) or not SFX_OFF_ID.fullmatch(ident) or type(edit.get("off")) is not bool:
            raise CaptionError("bad_choice", f"{where}.id")
        off = set(audio.get("sfx_off") or [])
        if edit["off"] and ident not in off and len(off) >= SFX_MAX:
            raise CaptionError("too_many_sfx", where)
        off.add(ident) if edit["off"] else off.discard(ident)
        audio["sfx_off"] = sorted(off)
    _tidy_audio(audio)


def _decide_choice(op: str, edit: dict, where: str, review: dict, caption_blocks, zoom_defaults, font_ids) -> None:
    """The video's own choices (P2a). `clear` is alone (a font's with its role) and empties the choice; any other edit sets the keys it names and keeps the rest."""
    if op == "font":
        role = edit.get("role")
        if role not in FONT_ROLES:
            raise CaptionError("bad_choice", f"{where}.role")
        if "clear" in edit:
            if edit["clear"] is not True or set(edit) != {"op", "role", "clear"}:
                raise CaptionError("unknown_field", where)
            review["fonts"].pop(role, None)
            return
        known = font_ids if font_ids is not None else {}
        ident = edit.get("id")
        if not isinstance(ident, str) or not FONT_ID.fullmatch(ident) or ident not in known:
            raise CaptionError("unknown_font", f"{where}.id")
        weight = edit.get("weight", known.get(ident, FONT_WEIGHT_DEFAULT) if isinstance(known, dict) else FONT_WEIGHT_DEFAULT)
        if not _is_int(weight) or weight not in FONT_WEIGHTS:
            raise CaptionError("bad_font_weight", f"{where}.weight")
        review["fonts"][role] = {"id": ident, "weight": weight}
        return
    if "clear" in edit:
        if edit["clear"] is not True or set(edit) != {"op", "clear"}:
            raise CaptionError("unknown_field", where)
        review[op] = {}
        return
    given = {k: v for k, v in edit.items() if k != "op"}
    if not given:
        raise CaptionError("bad_choice", where)
    merged = dict(review[op])
    if op == "caption":
        if "block" in given:
            if not isinstance(given["block"], str) or not BLOCK_NAME.fullmatch(given["block"]):
                raise CaptionError("bad_choice", f"{where}.block")
            if caption_blocks is None:
                raise CaptionError("caption_unavailable", f"{where}.block")
            if given["block"] not in caption_blocks:
                raise CaptionError("unknown_caption_block", f"{where}.block")
        if "position" in given and given["position"] not in CAPTION_POSITIONS:
            raise CaptionError("bad_choice", f"{where}.position")
        merged.update(given)
    else:
        if "mode" in given and given["mode"] not in ZOOM_MODES:
            raise CaptionError("bad_zoom", f"{where}.mode")
        if "factor" in given and not (_number(given["factor"]) and 1 <= given["factor"] <= ZOOM_MAX):
            raise CaptionError("bad_zoom", f"{where}.factor")
        if "push_in" in given and not (_number(given["push_in"]) and given["push_in"] >= 0):
            raise CaptionError("bad_zoom", f"{where}.push_in")
        merged.update(given)
        effective = {**ZOOM_DEFAULTS, **(zoom_defaults or {}), **merged}      # the renderer checks the pair again (`_edl.check_zoom`)
        if effective["factor"] * (1 + effective["push_in"]) > ZOOM_MAX:
            raise CaptionError("bad_zoom", f"{where}.push_in")
    review[op] = merged


def _check_grades_apart(words: list, review: dict) -> None:
    """A merge can bring the words of two colour-layer grades (flash, dip, tint) into one word, and the renderer refuses them (`effect_overlap`): the edit that
    would do it is refused here, with nothing changed, so the review never holds what the render would refuse."""
    spans = []
    for item in review["effects"]:
        if item["kind"] in OVERLAY_GRADES:
            now = span_current(words, item["from"], item["to"])
            if now is not None:
                spans.append(now)
    for k, a in enumerate(spans):
        if any(a[0] <= b[1] and b[0] <= a[1] for b in spans[k + 1:]):
            raise CaptionError("effect_overlap", "edits")


def _check_transitions_apart(words: list, review: dict) -> None:
    """A merge can bring the words of two transitions into one word, and the renderer refuses two on one anchor (`transition_anchor_taken`): the edit that would
    do it is refused here, with nothing changed."""
    seen = set()
    for item in review["transitions"]:
        if "word" in item:
            now = span_current(words, item["word"], item["word"])
            if now is not None:
                if now[0] in seen:
                    raise CaptionError("transition_anchor_taken", "edits")
                seen.add(now[0])


def _check_lut_grades_apart(words: list, review: dict) -> None:
    """A merge can bring the words of two looks into one word, and the renderer refuses two looks that touch (`lut_grade_overlap`): the edit that would do it is refused
    here, with nothing changed. A look whose words are all gone stays (the view marks it lost)."""
    spans = []
    for item in review["lut_grades"]:
        now = span_current(words, item["from"], item["to"])
        if now is not None:
            spans.append(now)
    for k, a in enumerate(spans):
        if any(a[0] <= b[1] and b[0] <= a[1] for b in spans[k + 1:]):
            raise CaptionError("lut_grade_overlap", "edits")


def _decide_grade(edit: dict, where: str, words: list, review: dict, looks) -> None:
    """The `grade` edit, in one of four forms: the video's look (`look`), no look on the video (`clear`), a look on words (`look`, `word_from`, `word_to`), or a span's removal
    (`id`, `clear`)."""
    keys = set(edit) - {"op"}
    stored = review["lut_grades"]
    if keys == {"id", "clear"}:
        if edit["clear"] is not True:
            raise CaptionError("bad_edit", where)
        if not isinstance(edit["id"], str) or not any(r["id"] == edit["id"] for r in stored):
            raise CaptionError("unknown_lut_grade", f"{where}.id")
        review["lut_grades"] = [r for r in stored if r["id"] != edit["id"]]
        return
    if keys == {"clear"}:
        if edit["clear"] is not True:
            raise CaptionError("bad_edit", where)
        review["lut_grade"] = None
        return
    if keys not in ({"look"}, {"look", "word_from", "word_to"}):
        raise CaptionError("bad_edit", where)
    if looks is None:
        raise CaptionError("look_unavailable", where)
    if not isinstance(edit["look"], str) or edit["look"] not in looks:
        raise CaptionError("unknown_look", f"{where}.look")
    if keys == {"look"}:
        review["lut_grade"] = edit["look"]
        return
    n = len(words)
    first, last = edit["word_from"], edit["word_to"]
    if not (_is_int(first) and _is_int(last) and 0 <= first <= last < n):
        raise CaptionError("lut_grade_words", where)
    if len(stored) >= LUT_GRADES_MAX:
        raise CaptionError("too_many_lut_grades", where)
    o_from, o_to = origin_span(words, first, last)
    if any(o_from <= r["to"] and r["from"] <= o_to for r in stored):
        raise CaptionError("lut_grade_overlap", where)
    used = {r["id"] for r in stored}
    number = next(k for k in range(1, LUT_GRADES_MAX + 1) if f"g{k}" not in used)
    stored.append({"id": f"g{number}", "look": edit["look"], "from": o_from, "to": o_to})
    stored.sort(key=lambda r: int(r["id"][1:]))


def _decide_transition(edit: dict, where: str, words: list, review: dict, beats) -> None:
    stored = review["transitions"]
    if "id" in edit or "remove" in edit:
        if set(edit) != {"op", "id", "remove"} or edit["remove"] is not True or not isinstance(edit["id"], str):
            raise CaptionError("bad_edit", where)
        if not any(t["id"] == edit["id"] for t in stored):
            raise CaptionError("unknown_transition", f"{where}.id")
        review["transitions"] = [t for t in stored if t["id"] != edit["id"]]
        return
    if set(edit) not in ({"op", "kind", "word"}, {"op", "kind", "beat"}):
        raise CaptionError("bad_edit", where)
    if edit["kind"] not in TRANSITION_KINDS:
        raise CaptionError("unknown_transition", f"{where}.kind")
    if "word" in edit:
        if edit["kind"] in PAGE_TRANSITIONS:
            raise CaptionError("transition_needs_beat", where)
        if not (_is_int(edit["word"]) and 0 <= edit["word"] < len(words)):
            raise CaptionError("transition_words", f"{where}.word")
        anchor = {"word": origin_span(words, edit["word"], edit["word"])[0]}
    else:
        n = edit["beat"]
        added = {a["id"] for a in review["animations"]}
        if not _is_int(n) or not (n in beats or (n > ANIMATION_BEAT_BASE and f"a{n - ANIMATION_BEAT_BASE}" in added)):
            raise CaptionError("unknown_beat", f"{where}.beat")
        anchor = {"beat": n}
    if any(all(t.get(k) == v for k, v in anchor.items()) for t in stored):
        raise CaptionError("transition_anchor_taken", where)
    if len(stored) >= TRANSITIONS_MAX:
        raise CaptionError("too_many_transitions", where)
    used = {t["id"] for t in stored}
    number = next(k for k in range(1, TRANSITIONS_MAX + 1) if f"t{k}" not in used)
    stored.append(dict({"id": f"t{number}", "kind": edit["kind"]}, **anchor))
    stored.sort(key=lambda t: int(t["id"][1:]))


def _decide_effect(edit: dict, where: str, words: list, review: dict, punches) -> None:
    if "id" in edit or "remove" in edit:
        if set(edit) != {"op", "id", "remove"} or edit["remove"] is not True or not isinstance(edit["id"], str):
            raise CaptionError("bad_edit", where)
        rid = edit["id"]
        script = PUNCH_ID.fullmatch(rid)
        if script:      # the script's punch of that beat: dropped, and kept dropped
            beat = int(script.group(1))
            if beat > BEATS_CEILING or (punches is not None and beat not in punches):
                raise CaptionError("unknown_effect", f"{where}.id")
            review["dropped_punches"] = sorted(set(review["dropped_punches"]) | {beat})
            return
        if not any(e["id"] == rid for e in review["effects"]):
            raise CaptionError("unknown_effect", f"{where}.id")
        review["effects"] = [e for e in review["effects"] if e["id"] != rid]
        return
    if set(edit) != {"op", "kind", "word_from", "word_to"}:
        raise CaptionError("bad_edit", where)
    if edit["kind"] not in EFFECT_KINDS:
        raise CaptionError("unknown_effect", f"{where}.kind")
    n = len(words)
    first, last = edit["word_from"], edit["word_to"]
    if not (_is_int(first) and _is_int(last) and 0 <= first <= last < n):
        raise CaptionError("effect_words", where)
    stored = review["effects"]
    if len(stored) >= EFFECTS_MAX:
        raise CaptionError("too_many_effects", where)
    o_from, o_to = origin_span(words, first, last)
    if edit["kind"] in GRADE_KINDS:
        grades = [e for e in stored if e["kind"] in GRADE_KINDS]
        if edit["kind"] in OVERLAY_GRADES and any(g["kind"] in OVERLAY_GRADES and o_from <= g["to"] and g["from"] <= o_to for g in grades):
            raise CaptionError("effect_overlap", where)
    used = {e["id"] for e in stored}
    number = next(k for k in range(1, EFFECTS_MAX + 1) if f"e{k}" not in used)
    stored.append({"id": f"e{number}", "kind": edit["kind"], "from": o_from, "to": o_to})
    stored.sort(key=lambda e: (e["from"], int(e["id"][1:])))


def _decide_animation(edit: dict, where: str, words: list, review: dict, beats, animate) -> None:
    if "id" in edit or "remove" in edit:
        if set(edit) != {"op", "id", "remove"} or edit["remove"] is not True:
            raise CaptionError("bad_edit", where)
        kept = [a for a in review["animations"] if a["id"] == edit["id"]]
        if not kept:
            raise CaptionError("unknown_animation", f"{where}.id")
        review["animations"] = [a for a in review["animations"] if a["id"] != edit["id"]]
        for slot in animation_slots(kept[0]):      # an added layout takes its pictures, their words and their choices with it
            for held in ("slot_searches", "slot_assets", "empty_slots", "slot_follow"):
                review[held].pop(slot, None)
        return
    base = {"op", "block", "params", "word_from", "word_to"}
    if not base <= set(edit) <= base | {"show", "search", "want"}:
        raise CaptionError("bad_edit", where)
    if animate is None:
        raise CaptionError("animation_unavailable", where)
    n = len(words)
    first, last = _index(edit["word_from"], n, where, "word_from"), _index(edit["word_to"], n, where, "word_to")
    if first > last:
        raise CaptionError("bad_index", f"{where}.word_to")
    stored = review["animations"]
    if len(stored) >= ANIMATIONS_MAX or len(stored) + len(set(beats) - set(review["dropped_beats"])) >= BEATS_CEILING:
        raise CaptionError("too_many_animations", where)
    checked = animate(edit["block"], edit["params"], where)
    used = {a["id"] for a in stored}
    number = next(k for k in range(1, ANIMATIONS_MAX + 1) if f"a{k}" not in used)
    o_from, o_to = origin_span(words, first, last)
    item = {"id": f"a{number}", "block": checked["block"], "preset": checked["preset"], "params": checked["params"], "from": o_from, "to": o_to}
    given = {k: edit[k] for k in ("show", "search", "want") if k in edit}
    if checked.get("asset_param"):      # a layout: the parameter that holds its picture, and the words that say what to show and what to search
        item["asset_param"] = checked["asset_param"]
        if checked.get("more_params"):
            item["more_params"] = list(checked["more_params"])
        if checked.get("pic_kind") in ("overlay", "layout"):
            item["pic_kind"] = checked["pic_kind"]
        if "show" in given:
            item["show"] = check_show(given["show"], f"{where}.show")
        if ("search" in given) != ("want" in given):
            raise CaptionError("bad_edit", where)
        if "search" in given:
            if given["want"] not in WANT_KINDS:
                raise CaptionError("bad_choice", f"{where}.want")
            item["search"], item["want"] = check_search(given["search"], f"{where}.search"), given["want"]
            if len(review["slot_searches"]) >= STOCK_SLOTS_MAX:
                raise CaptionError("too_many_slots", where)
            review["slot_searches"][item["id"]] = {"search": item["search"], "want": item["want"]}
    elif given:
        raise CaptionError("bad_edit", where)
    stored.append(item)
    stored.sort(key=lambda a: (a["from"], int(a["id"][1:])))


def _share(start: float, end: float, parts: list) -> list:
    """[(start, end)] for each part: the word's time shared out by the parts' lengths, to the millisecond, in order, the last
    ending where the word ended."""
    total = sum(len(p) for p in parts)
    out, cursor, spent = [], start, 0
    for k, part in enumerate(parts):
        spent += len(part)
        stop = end if k == len(parts) - 1 else round(start + (end - start) * spent / total, 3)
        stop = max(stop, cursor)
        out.append((round(cursor, 3), round(stop, 3)))
        cursor = stop
    return out


def _rebuild(edited: dict, actions: dict, limits: dict) -> tuple:
    old = edited["words"]
    new, counts = [], {"edited": 0, "split": 0, "merged": 0, "deleted": 0}
    i = 0
    while i < len(old):
        act = actions.get(i)
        w = old[i]
        if act is None:
            new.append(dict(w))
            i += 1
            continue
        kind, arg, text = act
        if kind == "delete":
            counts["deleted"] += 1
        elif kind == "edit":
            if arg[0] == w["text"]:   # the same text: nothing changed, so the word is not marked as edited
                new.append(dict(w))
            else:
                new.append(dict(w, text=arg[0], edited=True))
                counts["edited"] += 1
        elif kind == "split":
            for part, (s, e) in zip(arg, _share(w["start"], w["end"], arg)):
                row = {k: v for k, v in w.items() if k != "probability"}
                new.append(dict(row, text=part, start=s, end=e, estimated=True, edited=True))
            counts["split"] += 1
        elif kind == "merge":
            group = old[i:arg + 1]
            row = {k: v for k, v in w.items() if k != "probability"}
            row.update(text=text or "".join(g["text"] for g in group), start=group[0]["start"], end=group[-1]["end"], edited=True,
                       origin=[min(g["origin"][0] for g in group), max(g["origin"][1] for g in group)])
            if any(g.get("estimated") for g in group):
                row["estimated"] = True
            new.append(row)
            counts["merged"] += len(group)
            i = arg
        i += 1
    for word in new:
        if word.get("edited"):
            harden_word(word["text"], "edits", limits["word_chars_max"])
    if not new:
        raise CaptionError("no_words", "edits")
    if len(new) > limits["words_max"]:
        raise CaptionError("too_many_words", "edits")
    for pos, word in enumerate(new):
        word["index"] = pos
    segments = copy.deepcopy(edited["segments"])
    for seg in segments:
        inside = [w for w in new if w["segment"] == seg["index"]]
        emptied = not inside and seg.get("first_word") is not None
        seg["first_word"] = inside[0]["index"] if inside else None
        seg["last_word"] = inside[-1]["index"] if inside else None
        if emptied or any(w.get("edited") for w in inside):
            seg["source"] = "edited"
        if seg["source"] == "edited":
            seg["text"] = " ".join(w["text"] for w in inside)
    return dict(edited, words=new, segments=segments), counts


# --- what the person sees ----------------------------------------------------------------------------------------------------


def retake_ranges(proposal_edl: dict) -> dict:
    """{retake id: (first, last, seconds)} of the words each proposal would drop, in the numbering of transcript.json, and the time
    they take."""
    return {p["id"]: (p["word_from"], p["word_to"], p.get("seconds")) for p in proposal_edl.get("proposals") or []}


def cut_entries(review: dict, proposal_edl: dict) -> list:
    """What is cut in the review's sense: the person's confirmed retakes, plus the proposals whose `default` is `cut` that the person
    did not keep (those carry `rule: True`, a marker that is never stored). A list written before `default` reads as keep."""
    decided = {r["id"] for r in review["confirmed_retakes"]} | {r["id"] for r in review["kept_retakes"]}
    out = list(review["confirmed_retakes"])
    for p in proposal_edl.get("proposals") or []:
        if p.get("default") == "cut" and p["id"] not in decided:
            out.append({"id": p["id"], "from": p["word_from"], "to": p["word_to"], "seconds": p.get("seconds"), "rule": True})
    return out


def _shot_openers(proposal_edl: dict) -> set:
    """The indices (transcript.json numbering) of the words that open a kept range k >= 1 of the proposal edit list: a cut stands before each, so a
    transition on one is drawn at the cut. Computed as the renderer resolves it (`_edl.resolve_transitions`: the frame a word starts on, the range that frame
    falls in, the first word of each range); empty when the edit list has no kept ranges."""
    kept, fps, total = proposal_edl.get("kept"), proposal_edl.get("fps"), proposal_edl.get("out_frames")
    if not (isinstance(kept, list) and len(kept) > 1 and _is_int(fps) and fps > 0 and _is_int(total) and total > 0):
        return set()
    table, pos = [], 0
    for a, b in kept:
        table.append((pos, pos + b - a))
        pos += b - a
    opens = {}
    for w in proposal_edl.get("words") or []:
        frame = min(max(0, int(round(w["start"] * fps))), total - 1)
        k = next((i for i, (first, last) in enumerate(table) if first <= frame < last), len(table) - 1)
        opens.setdefault(k, w["index"])
    return {index for k, index in opens.items() if k >= 1}


def view(edited: dict, review: dict, proposal_edl: dict, proposal_beats: dict, assets: dict, library=None) -> dict:
    """The caption review as the page reads it (`captions-read`): the transcript as caption chunks, the retakes proposed
    (struck through, to confirm or reject), the words whose timing the renderer adjusted, each beat with its matched words and
    score (below the threshold flagged), the words left out of the captions, and what the person has decided. Built from the
    proposal edit list and beats (made on transcript.json before the review) and re-mapped onto the edited words. `assets`
    maps a slot id to the file facts of an upload ({"name", "type", "sha256"}) or None. `library` (VQ-P5-2) is the project's audio items as `audio_library.listing` gives them (id, kind,
    seconds, licence, ...): the view's `audio` block holds the current choices (a choice whose item is no longer in the library is `missing`) and the library's items by kind for the pickers.

    The words are the person's own text. The numbers are counts and indices. The write side takes no time."""
    words = edited["words"]
    norm = proposal_edl.get("normalisation") or {}
    retimed = {r["index"] for r in norm.get("retimed_words") or []}
    unplaced = {u["index"]: u for u in norm.get("unplaced_words") or []}
    dropped_segments = {d["segment"] for d in norm.get("dropped_segments") or []}
    phantom = {i for r in norm.get("phantom_words") or [] for i in range(r["from"], r["to"] + 1)}
    chunk_of = {}
    for number, (a, b) in enumerate((proposal_edl.get("captions") or {}).get("chunks") or []):
        for o in range(a, b + 1):
            chunk_of[o] = number
    opening = _shot_openers(proposal_edl)
    shown = []
    for w in words:
        first, last = w["origin"]
        reasons = []
        if any(o in unplaced for o in range(first, last + 1)):
            reasons.append("unplaced")
        if any(o in phantom for o in range(first, last + 1)):
            reasons.append("phantom")
        if w["segment"] in dropped_segments:
            reasons.append("dropped_segment")
        row = {"index": w["index"], "text": w["text"], "start": w["start"], "end": w["end"], "segment": w["segment"],
               "estimated": bool(w.get("estimated")), "edited": bool(w.get("edited")), "origin": [first, last],
               "timing_adjusted": any(o in retimed for o in range(first, last + 1)),
               "chunk": chunk_of.get(first), "left_out": reasons[0] if reasons else None, "opens_shot": first in opening}
        shown.append(row)
    chunks, run = [], None
    for row in shown:
        if row["chunk"] is None:
            run = None
            continue
        if run is None or run["chunk"] != row["chunk"]:
            run = {"chunk": row["chunk"], "words": []}
            chunks.append(run)
        run["words"].append(row["index"])
    segments = [{"index": s["index"], "source": s.get("source", "transcriber"), "dropped": s["index"] in dropped_segments,
                 "words": [w["index"] for w in words if w["segment"] == s["index"]]} for s in edited["segments"]]
    by_person_cut = {r["id"] for r in review["confirmed_retakes"]}
    by_person_kept = {r["id"] for r in review["kept_retakes"]}
    confirmed = {p["id"] for p in proposal_edl.get("proposals") or []
                 if p["id"] in by_person_cut or (p.get("default") == "cut" and p["id"] not in by_person_kept)} | by_person_cut
    retakes = []
    for p in proposal_edl.get("proposals") or []:
        now = span_current(words, p["word_from"], p["word_to"])
        keep = span_current(words, p["keep_from"], p["keep_from"])
        retakes.append({"id": p["id"], "kind": p["kind"], "seconds": p["seconds"], "word_from": now and now[0], "word_to": now and now[1],
                        "keep_from": keep and keep[0], "confirmed": p["id"] in confirmed, "default": p.get("default") or "keep",
                        "reason": p.get("reason"), "decided": "person" if p["id"] in by_person_cut | by_person_kept else "rule",
                        "start": now and words[now[0]]["start"]})
    threshold = proposal_beats.get("threshold")
    beats = []
    for item in proposal_beats.get("report") or []:
        if not item.get("preset"):
            continue
        beat = item["beat"]
        anchor = review["anchors"].get(str(beat))
        span_o = tuple(anchor) if anchor else (None if item.get("word_from") is None else (item["word_from"], item["word_to"]))
        now = span_current(words, *span_o) if span_o else None
        score = 1.0 if anchor else item.get("score")
        beats.append({"beat": beat, "preset": item["preset"], "score": score,
                      "matched": bool(anchor) or bool(item.get("matched")), "anchored": bool(anchor),
                      "below_threshold": (not anchor) and threshold is not None and score is not None and score < threshold,
                      "reordered": bool(item.get("reordered")) and not anchor, "fallback": item.get("fallback"),
                      "word_from": now and now[0], "word_to": now and now[1], "dropped": beat in review["dropped_beats"]})
    animations = []
    for item in review["animations"]:
        now = span_current(words, item["from"], item["to"])
        meets = now is not None and any(
            not b["dropped"] and b["word_from"] is not None and b["word_to"] is not None
            and b["word_from"] <= now[1] and b["word_to"] >= now[0] for b in beats)
        row = {"id": item["id"], "block": item["block"], "preset": item["preset"], "params": copy.deepcopy(item["params"]),
               "word_from": now and now[0], "word_to": now and now[1], "lost": now is None, "overlaps_beat": meets}
        if "asset_param" in item:      # a layout: its picture slot is the animation's own id
            row.update(slot=item["id"], asset_param=item["asset_param"], show=item.get("show"))
            if item.get("more_params"):
                row["more_params"] = list(item["more_params"])
        animations.append(row)
    effects = []
    for item in review["effects"]:
        now = span_current(words, item["from"], item["to"])
        effects.append({"id": item["id"], "kind": item["kind"], "word_from": now and now[0], "word_to": now and now[1], "lost": now is None})
    known = {b["beat"] for b in beats if not b["dropped"]} | {ANIMATION_BEAT_BASE + int(a["id"][1:]) for a in review["animations"]}
    transitions = []
    for item in review["transitions"]:
        row = {"id": item["id"], "kind": item["kind"]}
        if "word" in item:
            now = span_current(words, item["word"], item["word"])
            row.update(word=now and now[0], lost=now is None)
        else:
            row.update(beat=item["beat"], lost=item["beat"] not in known)
        transitions.append(row)
    dropped_punches = set(review["dropped_punches"])
    punches = []
    for item in proposal_beats.get("punches") or []:      # the script's punches (beats.json `punches` of the proposal), in the edited numbering
        now = span_current(words, item["word_from"], item["word_to"])
        punches.append({"id": f"p{item['beat']}", "beat": item["beat"], "word_from": now and now[0], "word_to": now and now[1],
                        "dropped": item["beat"] in dropped_punches})
    found = review["slot_searches"]
    slot_rows = [{"slot": s["slot"], "beat": s["beat"], "param": s["param"], "type": s["type"], "description": s["description"],
                  "file": assets.get(s["slot"]), "choice": review["empty_slots"].get(s["slot"]),
                  "search": (found.get(s["slot"]) or {}).get("search"), "want": (found.get(s["slot"]) or {}).get("want"),
                  "pick": review["slot_assets"].get(s["slot"]), "follow": s["slot"] in review["slot_follow"],
                  "look": _beat_look(review, words, beats, s["beat"])}
                 for s in proposal_beats.get("slots") or []]
    slot_rows += [{"slot": slot, "beat": None, "param": param, "type": "image|clip", "description": a.get("show") or "",
                   "file": assets.get(slot), "choice": review["empty_slots"].get(slot),
                   "search": (found.get(slot) or {}).get("search"), "want": (found.get(slot) or {}).get("want"),
                   "pick": review["slot_assets"].get(slot), "animation": a["id"], "follow": slot in review["slot_follow"],
                   "look": _span_look(review, words, next((e for e in animations if e["id"] == a["id"]), {}))}
                  for a in review["animations"] if "asset_param" in a for slot, param in zip(animation_slots(a), [a["asset_param"]] + a.get("more_params", []))]
    audio = _audio_view(review, words, library or [], known)
    spans = []
    for item in review["lut_grades"]:
        now = span_current(words, item["from"], item["to"])
        spans.append({"id": item["id"], "look": item["look"], "word_from": now and now[0], "word_to": now and now[1], "lost": now is None})
    unplaced_rows = [{"index": u["index"], "word": (span_current(words, u["index"], u["index"]) or (None,))[0], "start": u["start"],
                      "end": u["end"]} for u in unplaced.values()]
    return {"revision": review["revision"], "words": shown, "chunks": chunks, "segments": segments, "retakes": retakes,
            "beats": beats, "slots": slot_rows, "unplaced": unplaced_rows, "threshold": threshold, "face_box": review["face_box"],
            "cover_offset_ms": review["cover_offset_ms"], "theme": review["theme"], "caption": review["caption"], "zoom": review["zoom"],
            "fonts": review["fonts"], "animations": animations,
            "looks": {"video": review["lut_grade"], "spans": spans}, "effects": effects, "punches": punches, "transitions": transitions, "audio": audio,
            "counts": {"words": len(words), "edited": sum(1 for w in shown if w["edited"]), "estimated": sum(1 for w in shown if w["estimated"]),
                       "timing_adjusted": sum(1 for w in shown if w["timing_adjusted"]), "unplaced": len(unplaced_rows),
                       "retakes": len(retakes), "confirmed": len(confirmed), "beats": len(beats),
                       "below_threshold": sum(1 for b in beats if b["below_threshold"]),
                       "animations": len(review["animations"]), "effects": len(review["effects"]),
                       "transitions": len(review["transitions"])}}


def _span_look(review: dict, words: list, row: dict):
    """The look a cutaway over the words of `row` ({"word_from", "word_to"}) is predicted to take (`slot_look`), None when the row has no words."""
    if not row or row.get("word_from") is None or row.get("word_to") is None:
        return None
    return slot_look(review, words, row["word_from"], row["word_to"])


def _beat_look(review: dict, words: list, beats: list, beat):
    """The predicted look of the cutaway of script beat `beat`, from the view's beat row of that beat."""
    row = next((b for b in beats if b["beat"] == beat), None)
    return _span_look(review, words, row or {})


def _audio_view(review: dict, words: list, library: list, known: set) -> dict:
    """The `audio` block of the view: the choices (`bed`, `events`, `off`, `sfx`), each item marked `missing` when the library no longer holds it, and `library`, the items by kind."""
    held = {i["id"]: i["kind"] for i in library}
    audio = review["audio"]
    bed = audio.get("bed")
    sfx = []
    for row in audio.get("sfx") or []:
        out = {"id": row["id"], "item": row["item"], "gain_db": row.get("gain_db"), "missing": row["item"] not in held}
        if "word" in row:
            now = span_current(words, row["word"], row["word"])
            out.update(word=now and now[0], beat=None, lost=now is None)
        else:
            out.update(word=None, beat=row["beat"], lost=row["beat"] not in known)
        sfx.append(out)
    return {"bed": None if bed is None else {"item": bed["item"], "gain_db": bed.get("gain_db"), "dropouts": bed.get("dropouts", "turns"), "missing": bed["item"] not in held},
            "events": {e: {"item": audio["sfx_by_event"][e], "missing": audio["sfx_by_event"][e] not in held} if e in (audio.get("sfx_by_event") or {}) else None for e in AUDIO_EVENTS},
            "off": list(audio.get("sfx_off") or []), "sfx": sfx,
            "library": {kind: [{k: i[k] for k in ("id", "kind", "seconds", "licence")} for i in library if i["kind"] == kind] for kind in ("music", "sfx")}}


# --- what the later steps are given -------------------------------------------------------------------------------------------


RETAKE_GROWTH_SECONDS = 2.0     # a new proposal may take this much more time than the one the person confirmed
RETAKE_OVERLAP = 0.5            # ... and must contain the confirmed words, or cover more than this share of them


def confirmed_ids(review: dict, edited: dict, new_proposals: list) -> tuple:
    """(ids to confirm in the final base list, the confirmations that found no proposal). The base list is made again on the
    edited words, so its proposals may differ from the ones the person saw. A new proposal carries a confirmation over only when
    the transcript.json words it drops contain the confirmed range, or cover more than half of it, and it takes no more than 2 s
    longer than the confirmed one did: an edit never turns a confirmed retake into a much larger cut. A confirmation that no
    proposal carries is returned (the step stops there, and the retake is shown unconfirmed when the captions open again)."""
    words = edited["words"]
    ids, met = [], set()
    for p in new_proposals:
        o_first, o_last = origin_span(words, p["word_from"], p["word_to"])
        for k, r in enumerate(review["confirmed_retakes"]):
            overlap = min(o_last, r["to"]) - max(o_first, r["from"]) + 1
            if overlap <= 0:
                continue
            contains = o_first <= r["from"] and o_last >= r["to"]
            if not (contains or overlap / (r["to"] - r["from"] + 1) > RETAKE_OVERLAP):
                continue
            was, now = r.get("seconds"), p.get("seconds")
            if was is not None and now is not None and now > was + RETAKE_GROWTH_SECONDS:
                continue
            met.add(k)
            if p["id"] not in ids:
                ids.append(p["id"])
    return ids, [r for k, r in enumerate(review["confirmed_retakes"]) if k not in met]


def drop_confirmations(review: dict, lost: list) -> dict:
    """The review without the confirmations in `lost`, one revision later: the retake shows unconfirmed when the captions open."""
    gone = {r["id"] for r in lost}
    out = copy.deepcopy(review)
    out["confirmed_retakes"] = [r for r in out["confirmed_retakes"] if r["id"] not in gone]
    out["revision"] += 1
    return out


def reconcile(edited: dict, review: dict) -> dict:
    """The review that goes with the edited transcript. The two files are written one after the other (edited first), so a crash
    can leave the transcript one revision ahead: the person's words are in it, and the decisions of that last batch are the only
    thing lost, so the review takes the transcript's revision. Any other disagreement is a CaptionError."""
    have, want = review["revision"], (edited.get("facts") or {}).get("revision", 0)
    if have == want:
        return review
    if want == have + 1:
        return dict(review, revision=want)
    raise CaptionError("review_disagrees", "review")


def anchors_current(review: dict, edited: dict, live: set) -> tuple:
    """({beat: (first, last)} in the edited numbering, lost beats). An anchor is moved to the edited words that stand for it and
    shrunk to the words that are live in the final edit list (a word a confirmed retake or the renderer left out cannot start or
    end a beat); a beat left with none is lost."""
    words = edited["words"]
    out, lost = {}, []
    for beat, (o_from, o_to) in sorted(review["anchors"].items(), key=lambda kv: int(kv[0])):
        now = span_current(words, o_from, o_to)
        inside = [i for i in range(now[0], now[1] + 1) if i in live] if now else []
        if inside:
            out[int(beat)] = (inside[0], inside[-1])
        else:
            lost.append(int(beat))
    return out, lost


def transitions_current(review: dict, edited: dict, live: set, beats: dict) -> tuple:
    """([{"id", "kind", "word"} or {"id", "kind", "beat"}] in the edited numbering and beats.json's own ids, lost ids). A word anchor goes to the first of the
    edited words that stand for its origin word and is live in the final edit list; a beat anchor goes to the `id` of the entry of beats.json (`overlays` or
    `layouts`, after the person's drops) whose `beat` is its number. An anchor with no such word or entry is lost. Sorted by id number. These are the rows
    of beats.json `transitions`."""
    words = edited["words"]
    ids = {}
    for entry in (beats.get("overlays") or []) + (beats.get("layouts") or []):
        ids.setdefault(entry.get("beat"), entry.get("id"))
    out, lost = [], []
    for item in review["transitions"]:
        if "word" in item:
            now = span_current(words, item["word"], item["word"])
            inside = [i for i in range(now[0], now[1] + 1) if i in live] if now else []
            anchor = {"word": inside[0]} if inside else None
        else:
            anchor = {"beat": ids[item["beat"]]} if item["beat"] in ids else None
        if anchor is None:
            lost.append(item["id"])
        else:
            out.append(dict({"id": item["id"], "kind": item["kind"]}, **anchor))
    out.sort(key=lambda t: int(t["id"][1:]))
    return out, lost


def animations_current(review: dict, edited: dict, live: set) -> tuple:
    """([{"id", "block", "preset", "params", "word_from", "word_to"}] in the edited numbering, lost ids). Each added animation is moved to
    the edited words that stand for its origin range and shrunk to the words that are live in the final edit list, as an anchor is
    (anchors_current); one left with no live word is lost. Sorted by word_from, then by number."""
    words = edited["words"]
    out, lost = [], []
    for item in review["animations"]:
        now = span_current(words, item["from"], item["to"])
        inside = [i for i in range(now[0], now[1] + 1) if i in live] if now else []
        if inside:
            row = {"id": item["id"], "block": item["block"], "preset": item["preset"], "params": copy.deepcopy(item["params"]),
                   "word_from": inside[0], "word_to": inside[-1]}
            if "asset_param" in item:
                row["asset_param"], row["pic_kind"] = item["asset_param"], item.get("pic_kind", "layout")
                if item.get("more_params"):      # the other pictures: their parameter, their slot and the search words that say what each shows (the slot row's description)
                    row["more"] = [{"param": p, "slot": slot, "words": [(review["slot_searches"].get(slot) or {}).get("search")]}
                                   for p, slot in zip(item["more_params"], animation_slots(item)[1:])]
                row["words"] = [item[k] for k in ("show", "search") if isinstance(item.get(k), str)]      # what the person said the picture shows, else the search words: the slot's description
            out.append(row)
        else:
            lost.append(item["id"])
    out.sort(key=lambda a: (a["word_from"], int(a["id"][1:])))
    return out, lost


def effects_current(review: dict, edited: dict, live: set) -> tuple:
    """([{"id", "kind", "word_from", "word_to"}] in the edited numbering, lost ids): each review effect moved to the edited words that stand for its
    origin range and shrunk to the words that are live in the final edit list, as an animation is (`animations_current`); one left with no live word is
    lost. Sorted by word_from, then by number. These are the rows of beats.json `effects`."""
    words = edited["words"]
    out, lost = [], []
    for item in review["effects"]:
        now = span_current(words, item["from"], item["to"])
        inside = [i for i in range(now[0], now[1] + 1) if i in live] if now else []
        if inside:
            out.append({"id": item["id"], "kind": item["kind"], "word_from": inside[0], "word_to": inside[-1]})
        else:
            lost.append(item["id"])
    out.sort(key=lambda e: (e["word_from"], int(e["id"][1:])))
    return out, lost


def lut_grades_current(review: dict, edited: dict, live: set) -> tuple:
    """([{"id", "look", "word_from", "word_to"}] in the edited numbering, lost ids): each look over words moved to the edited words that stand for its origin range and
    shrunk to the words that are live in the final edit list, as an effect is (`effects_current`); one left with no live word is lost. Sorted by word_from, then by number.
    These are the rows of beats.json `lut_grades`."""
    words = edited["words"]
    out, lost = [], []
    for item in review["lut_grades"]:
        now = span_current(words, item["from"], item["to"])
        inside = [i for i in range(now[0], now[1] + 1) if i in live] if now else []
        if inside:
            out.append({"id": item["id"], "look": item["look"], "word_from": inside[0], "word_to": inside[-1]})
        else:
            lost.append(item["id"])
    out.sort(key=lambda r: (r["word_from"], int(r["id"][1:])))
    return out, lost


def slot_look(review: dict, words: list, first: int, last: int):
    """The look a cutaway over the current words `first` to `last` is predicted to take, or None. Each word has the look of the span that meets its origin range, else the
    video's look; the words are weighted by their length in time (`end` minus `start`, in whole milliseconds); the look with the most weight wins, and on a tie the one whose first word comes
    earlier. A prediction for the page only: the render's own rule over the frames (`_edl.cutaway_looks`) decides."""
    weight, order = {}, []
    for w in words[first:last + 1]:
        look = next((r["look"] for r in review["lut_grades"] if w["origin"][0] <= r["to"] and w["origin"][1] >= r["from"]), review["lut_grade"])
        if look is None:
            continue
        if look not in weight:
            order.append(look)
        weight[look] = weight.get(look, 0) + max(0, round((w["end"] - w["start"]) * 1000))      # whole milliseconds: no float noise in a tie
    return max(order, key=lambda k: (weight[k], -order.index(k))) if order else None


def audio_current(review: dict, edited: dict, live: set, beats: dict) -> tuple:
    """([{"id", "item", "word"|"beat", "gain_db"?}] as the edit list's `audio.sfx` reads them, lost ids). A word anchor goes to the first of the edited words that stand for its origin
    word and is live in the final edit list (the index of the edit list's `words`); a beat anchor goes to the `id` of the entry of beats.json (`overlays` or `layouts`, after the person's
    drops and the added animations) whose `beat` is its number. A row with no such word or entry is lost. By id number."""
    words = edited["words"]
    ids = {}
    for entry in (beats.get("overlays") or []) + (beats.get("layouts") or []):
        ids.setdefault(entry.get("beat"), entry.get("id"))
    out, lost = [], []
    for row in review["audio"].get("sfx") or []:
        if "word" in row:
            now = span_current(words, row["word"], row["word"])
            inside = [i for i in range(now[0], now[1] + 1) if i in live] if now else []
            anchor = {"word": inside[0]} if inside else None
        else:
            anchor = {"beat": ids[row["beat"]]} if row["beat"] in ids else None
        if anchor is None:
            lost.append(row["id"])
        else:
            out.append(dict({"id": row["id"], "item": row["item"]}, **anchor, **({"gain_db": row["gain_db"]} if "gain_db" in row else {})))
    out.sort(key=lambda r: int(r["id"][1:]))
    return out, lost
