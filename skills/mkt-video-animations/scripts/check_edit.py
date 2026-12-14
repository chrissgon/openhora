#!/usr/bin/env python3
"""Check the director's edit proposal against the admitted vocabulary, the transcript and the script, offline.

Deterministic checks only: it never judges taste, never opens a link and never reads the recording. It checks that the
proposal is a list of the review's closed edits, that every word index, beat, block, transition, effect, sound item and
parameter is one the run can accept, that every edit has a one-line `why`, that no figure appears on screen that the
speaker did not say and the script did not write, and that no two inserts sit on the same words.

Usage:
  python3 check_edit.py --proposal <edit-proposal.json> --vocabulary <vocabulary.json> --transcript <transcript.json>
                        --script <content file> [--library <library index json>]

  --proposal    the proposal: {"version": 1, "edits": [...], "gaps": [...], "assumptions": [...]} (see assets/edit-proposal.template.json)
  --vocabulary  references/vocabulary.json of this skill (written by gen_vocabulary.py)
  --transcript  the run's transcript.json (words with their times); a word's index is its position in `words`
  --script      the post's content file; its ```script block gives the beats, their presets and their on-screen text
  --library     optional: the project's sound library index ({"items": [{"id", "kind"}]}). Without it every sound item
                is `item_unchecked`, a warning; with it an id the library lacks is `item_not_in_library`, an error

Errors (each {"code", "index", "field"}; `index` is the edit's position or null; no refused text is ever printed):
  proposal_bad, op_not_allowed, key_not_allowed, field_missing, bad_field, why_missing, word_out_of_range, word_order,
  beat_unknown, block_unknown, block_not_addable, params_bad, params_unknown, params_missing, params_picture,
  params_too_long, params_bad_value, show_refused, search_refused, bad_choice, bad_zoom, bad_font_weight, transition_unknown,
  transition_needs_beat, transition_anchor, transition_anchor_taken, transition_not_at_insert, effect_unknown, effect_overlap,
  caption_block_unknown, caption_twice, slot_unknown, too_many_slots, item_not_in_library, item_kind, sfx_id_taken,
  figure_not_spoken, overlap, placeholder_text, gap_bad, too_many_edits
Warnings (same form): item_unchecked, insert_length, insert_dense, punch_short, punch_long, effect_short, sfx_dense,
  sfx_on_every_cut, transition_kinds_mixed, show_missing, sticker_used, emoji_text

Output: one JSON object on stdout: {"ok", "summary", "errors", "warnings", "counts"}. Diagnostics of a usage error go to
stderr. Exit codes: 0 no errors, 1 errors found, 2 usage error or an unreadable input (nothing is checked).
Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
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
DIGITS = re.compile(r"\d+(?:[.,]\d+)*")
KEY_LINE = re.compile(r"^([a-z][a-z0-9_-]{0,31}):(?: (.*))?$")
FENCE = re.compile(r"^```([\w-]*)\s*$")
PLACEHOLDER = re.compile(r"\b(?:todo|tbd|lorem|ipsum|placeholder|pending|xxx+)\b|\[\.{3}\]|\[[^\]]{0,20}\]|\.{3,}\s*$", re.I)
EMOJI = re.compile("[←-⇿⌀-⏿☀-➿⬀-⯿\U0001f000-\U0001faff]")
NUMBER_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
                "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10,
                "uno": 1, "dos": 2, "cuatro": 4, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}
INSERT_SECONDS = (0.3, 5.5)       # a held insert: shorter or longer than this draws a warning (rule 1 of direction-rules.md)
INSERTS_PER_MINUTE_MAX = 2.0
SFX_PER_MINUTE_MAX = 2.0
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


def digit_groups(text: str) -> set:
    return {re.sub(r"\D", "", g) for g in DIGITS.findall(text)}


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
    def __init__(self, vocab, transcript, beats, library):
        self.v, self.beats, self.library = vocab, beats, library
        self.words = transcript.get("words") if isinstance(transcript, dict) else None
        if not isinstance(self.words, list) or not all(isinstance(w, dict) and isinstance(w.get("text"), str) for w in self.words):
            raise Usage("transcript has no words")
        self.n = len(self.words)
        self.errors, self.warnings = [], []
        self.slots_all = set()
        self.insert_starts = set()
        self.beat_presets = {b["beat"]: b["preset"] for b in beats}
        self.dropped = set()
        self.animations = []      # (index, from, to, block)
        self.slots = {}           # slot id -> True when the animation is a layout
        self.slot_searches = set()
        self.transition_anchors, self.transition_kinds = set(), set()
        self.sfx_ids = set()
        self.grades = []
        self.captions = 0
        self.sfx_count = 0
        self.events = {}
        self.said = set()
        for w in self.words:
            self.said |= digit_groups(w["text"])
            if fold(w["text"].strip(".,!?;:\"'")) in NUMBER_WORDS:
                self.said.add(str(NUMBER_WORDS[fold(w["text"].strip(".,!?;:\"'"))]))
        for b in beats:
            self.said |= digit_groups(b["on-screen"]) | digit_groups(b["value"])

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

    def beat(self, i, value, field):
        base = self.v["limits"]["animation_beat_base"]
        ok = is_int(value) and (value in self.beat_presets or (value > base and f"a{value - base}" in self.slots_all))
        if not ok or value in self.dropped:
            self.err("beat_unknown", i, field)
            return None
        return value

    def item(self, i, value, kind, field="item"):
        if not isinstance(value, str) or not ITEM_ID.fullmatch(value):
            self.err("bad_field", i, field)
            return
        if self.library is None:
            self.warn("item_unchecked", i, field)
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
        self.slots_all = {f"a{k}" for k, e in enumerate((e for e in edits if isinstance(e, dict) and e.get("op") == "animation"), 1)}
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
                elif g["nearest"] is not None and g["nearest"] not in self.v["blocks"]:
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
        self.beat(i, e.get("beat"), "beat")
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
            elif not isinstance(show, str) or not lo <= len(show) <= hi or show != show.strip():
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
        if layout:
            self.slots[f"a{k}"] = True
            if "search" in e and "want" in e:
                self.slot_searches.add(f"a{k}")
                if len(self.slot_searches) > self.v["limits"]["slots_max"]:
                    self.err("too_many_slots", i, "search")
        for text in texts:
            if PLACEHOLDER.search(text):
                self.err("placeholder_text", i, "params")
            if EMOJI.search(text):
                self.warn("emoji_text", i, "params")
            for g in digit_groups(text):
                if g not in self.said:
                    self.err("figure_not_spoken", i, "params")
                    break
        if block == "oh:sticker":
            self.warn("sticker_used", i, "block")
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
                items = value.split(" | ") if ps.get("max_items", 1) > 1 else [value]
                if len(items) > ps.get("max_items", 1) or any(len(t) > ps.get("max", 10 ** 6) for t in items):
                    self.err("params_too_long", i, field)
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
            if b is not None and b <= self.v["limits"]["animation_beat_base"] and not self.beat_presets.get(b):
                self.err("transition_not_at_insert", i, "beat")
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
        else:
            self.warn("item_unchecked", i, "id")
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
    p = argparse.ArgumentParser(description="Check the director's edit proposal offline.")
    p.add_argument("--proposal", required=True)
    p.add_argument("--vocabulary", required=True)
    p.add_argument("--transcript", required=True)
    p.add_argument("--script", required=True)
    p.add_argument("--library")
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
        check = Check(vocab, transcript, parse_script(script_text), library)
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
                      "counts": {"edits": len(proposal["edits"]) if isinstance(proposal, dict) and isinstance(proposal.get("edits"), list) else 0,
                                 "animations": len(check.animations)}}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
