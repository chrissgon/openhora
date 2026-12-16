#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The pure parts of the director's proposal (package VQ-P8e; the operation is runtime/ops_media_direct.py): what the model's edits become, and the record the person's review keeps of them.

A proposal is the skill `mkt-video-animations`' file: closed review edits (runtime/captions.py `OPS`) each with a `why`, the words numbered as the transcript the run read numbered them, the animations
counted from 1 in order (`beat: 1000 + k`, `slot: "a<k>"`). Nothing here reads a file, calls a model or writes: it works on the documents it is given.

  - numbering: `to_raw` / `to_current` take an edit's word fields between the numbering of a transcript (edited or raw) and the raw numbering (`origin`), which is what a record keeps, so that a
    proposal made on one state of the words can be applied to a later one (a merge, a split or a delete in between) and a later `--revise` still finds its words.
  - `classify`: the edits are applied one at a time, each alone, to copies of the words and the review, with the checks the person's own edit goes through (`captions.apply_edits` with the keywords of
    `ops_media_edit.edit_kwargs`): an edit the review would refuse is `not applied` with its closed code and field, and no edit depends on one that was refused. An accepted animation maps its number `k`
    to the id the review gave it (`a<n>`), and the later edits that name it (a transition or a sound on its beat, a picture for its slot) are rewritten to that id; a reference to an animation that was
    not accepted is `animation_ref_dropped`. A sound effect takes the smallest free id.
  - the record (`direct.json`): for each edit its review-numbered form with raw words, the id it created, its mark, its cleaned `why`, whether it was applied and, when it was not, its code and field,
    and a sha256 of the value it left in the review (`state_sha256`), so that a later revision removes only what is still the director's (`removals`).

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import captions  # noqa: E402
import workcopy  # noqa: E402

VERSION = 1
WHY_MAX = 160      # = the skill's `why` bound (skills/mkt-video-animations/scripts/check_edit.py WHY_MAX; a test compares)
CODE = re.compile(r"[a-z][a-z0-9_]{0,39}")
FIELD = re.compile(r"[A-Za-z0-9_.\[\]-]{1,80}")
MARKS = ("spoken", "own", "new")      # = what `check_edit.py` prints in `marks`
WORD_PAIR_OPS = ("anchor", "animation", "effect", "grade")      # `word_from` and `word_to` (a `grade` of the whole video has none: it passes unchanged)
WORD_ONE_OPS = ("transition", "audio_sfx_add")      # `word`
BEAT_OPS = ("transition", "audio_sfx_add")      # `beat` may name an animation: 1000 + its number
SLOT_OPS = ("slot", "slot_search", "slot_grade")      # `slot` may name an animation's own slot: `a<k>`
SLOT_OF_ANIMATION = re.compile(r"a([1-9][0-9]?)((?:-[a-z0-9_-]{1,32})?)")
EDIT_FIELD = re.compile(r"^edits\[0\]")


class Refused(Exception):
    """An edit that cannot be applied: a closed `code` and the `field`."""

    def __init__(self, code: str, field: str = ""):
        super().__init__(code)
        self.code, self.field = code, field


class RemovalRefused(Exception):
    """The removals of a revision were refused by the review (`direct_revise_conflict`)."""


def clean_why(text) -> str:
    """A `why` as the review shows it: NFC, every whitespace character a single space, none of the refused categories, one line of at most WHY_MAX characters; "" when it is not text or
    when the credential scan finds anything in it."""
    if not isinstance(text, str):
        return ""
    out = []
    for ch in unicodedata.normalize("NFC", text):
        if ch.isspace():
            out.append(" ")
        elif unicodedata.category(ch) not in captions.REFUSED_CATEGORIES:
            out.append(ch)
    line = " ".join("".join(out).split())[:WHY_MAX].strip()
    return "" if workcopy.scan(line.encode("utf-8")) else line


def closed(code, pattern) -> str:
    """`code` when it is a string of the closed form `pattern`, else ""."""
    return code if isinstance(code, str) and pattern.fullmatch(code) else ""


def sha(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


# --- the numbering of the words ---------------------------------------------------------------------------------------------------------------------


def raw_words(transcript: dict) -> list:
    """The words of `transcript.json` as an edited transcript's, each standing for itself (origin = index)."""
    return captions.start_edited(transcript)["words"]


def to_raw(edit: dict, words: list) -> dict:
    """The edit with its word fields in the numbering of transcript.json: `words` are the words of the transcript the run read (the edited one, or `raw_words` of the raw one). A pair takes the origin range
    its words stand for; a single word takes the first raw index of its word."""
    out = dict(edit)
    op = edit["op"]
    if op in WORD_PAIR_OPS and "word_from" in edit:
        out["word_from"], out["word_to"] = captions.origin_span(words, edit["word_from"], edit["word_to"])
    elif op in WORD_ONE_OPS and "word" in edit:
        out["word"] = captions.origin_span(words, edit["word"], edit["word"])[0]
    return out


def to_current(edit: dict, words: list):
    """The edit (word fields in the raw numbering) with them in the numbering of the edited `words`, or None when every word it stood for was deleted."""
    out = dict(edit)
    op = edit["op"]
    if op in WORD_PAIR_OPS and "word_from" in edit:
        found = captions.span_current(words, edit["word_from"], edit["word_to"])
        if found is None:
            return None
        out["word_from"], out["word_to"] = found
    elif op in WORD_ONE_OPS and "word" in edit:
        found = captions.span_current(words, edit["word"], edit["word"])
        if found is None:
            return None
        out["word"] = found[0]
    return out


# --- what an edit leaves in the review ---------------------------------------------------------------------------------------------------------------


def _ids(review: dict) -> dict:
    audio = review.get("audio") or {}
    return {"animation": {a["id"] for a in review["animations"]}, "effect": {e["id"] for e in review["effects"]}, "transition": {t["id"] for t in review["transitions"]},
            "audio_sfx_add": {r["id"] for r in audio.get("sfx") or []}, "grade": {r["id"] for r in review["lut_grades"]}}


def _row(review: dict, op: str, created):
    holders = {"animation": review["animations"], "effect": review["effects"], "transition": review["transitions"], "audio_sfx_add": (review.get("audio") or {}).get("sfx") or [], "grade": review["lut_grades"]}
    return next((r for r in holders[op] if r["id"] == created), None)


def state_of(review: dict, edit: dict, created=None):
    """The value the review holds where `edit` (review-numbered, raw words) put something, or None when it holds nothing there now. The value of an edit that made a row is the row; the value of a
    whole-video choice is the choice; an overlay's is whether the beat is dropped."""
    op = edit["op"]
    audio = review.get("audio") or {}
    if op in ("animation", "effect", "transition", "audio_sfx_add"):
        return _row(review, op, created)
    if op == "grade":      # a look over words made a row with an id; the video's look has none: its value is the look, or None once cleared
        return _row(review, op, created) if created else review["lut_grade"]
    if op == "slot_grade":
        return review["slot_follow"].get(edit.get("slot"))
    if op in ("caption", "zoom"):
        return review[op] or None
    if op == "font":
        return review["fonts"].get(edit.get("role"))
    if op == "audio_bed":
        return audio.get("bed")
    if op == "audio_event":
        return (audio.get("sfx_by_event") or {}).get(edit.get("event"))
    if op == "overlay":
        return edit.get("beat") in review["dropped_beats"]
    if op == "anchor":
        return review["anchors"].get(str(edit.get("beat")))
    if op == "slot":
        return review["empty_slots"].get(edit.get("slot"))
    if op == "slot_search":
        return review["slot_searches"].get(edit.get("slot"))
    return None


def removal_of(item: dict, review: dict):
    """The review edit that takes `item` (a record item) out again, or None: it was not applied, what it set is gone or is no longer what the director left (the person changed it), or no edit undoes
    that kind (a picture's search words). Only what is still the director's value is ever removed."""
    if not item.get("applied") or item.get("state_sha256") is None:
        return None
    edit, created, op = item["edit"], item.get("created"), item["op"]
    now = state_of(review, edit, created)
    if now is None or sha(now) != item["state_sha256"]:
        return None
    if op in ("animation", "effect", "transition"):
        return {"op": op, "id": created, "remove": True}
    if op == "grade":
        return {"op": "grade", "id": created, "clear": True} if created else {"op": "grade", "clear": True}
    if op == "slot_grade":
        return {"op": "slot_grade", "slot": edit["slot"], "follow": False}
    if op == "audio_sfx_add":
        return {"op": "audio_sfx_remove", "id": created}
    if op in ("caption", "zoom"):
        return {"op": op, "clear": True}
    if op == "font":
        return {"op": "font", "role": edit["role"], "clear": True}
    if op == "audio_bed":
        return {"op": "audio_bed", "item": None}
    if op == "audio_event":
        return {"op": "audio_event", "event": edit["event"], "item": None}
    if op == "overlay":
        return {"op": "overlay", "beat": edit["beat"], "dropped": False} if edit.get("dropped") is True and now is True else None
    if op == "anchor":
        return {"op": "anchor", "beat": edit["beat"], "clear": True}
    if op == "slot":
        return {"op": "slot", "slot": edit["slot"], "choice": None}
    return None


def removals(record, review: dict) -> list:
    """The edits that remove what the last proposal left and is still the director's, each once."""
    out = []
    for item in (record or {}).get("items") or []:
        found = removal_of(item, review)
        if found is not None and found not in out:
            out.append(found)
    return sorted(out, key=lambda e: e["op"] not in SLOT_OPS)      # every removal on a slot goes before the animation removals (a stable sort): removing an animation drops its slot, and a removal after it would be `unknown_slot`


# --- the animation numbers --------------------------------------------------------------------------------------------------------------------------


def animation_numbers(edits: list) -> dict:
    """{index of the edit: k} for every `animation` edit of the proposal, counted as the checker counts them: every one, valid or not, in order, from 1."""
    k, out = 0, {}
    for i, e in enumerate(edits):
        if isinstance(e, dict) and e.get("op") == "animation":
            k += 1
            out[i] = k
    return out


def _rewrite(edit: dict, by_k: dict) -> dict:
    """The edit with the animation numbers it names replaced by the ids the review gave them; Refused `animation_ref_dropped` for a number that was not accepted."""
    out = dict(edit)
    op = edit["op"]
    if op in BEAT_OPS and isinstance(edit.get("beat"), int) and not isinstance(edit["beat"], bool) and edit["beat"] > captions.ANIMATION_BEAT_BASE:
        k = edit["beat"] - captions.ANIMATION_BEAT_BASE
        if k not in by_k:
            raise Refused("animation_ref_dropped", "beat")
        out["beat"] = captions.ANIMATION_BEAT_BASE + int(by_k[k][1:])
    if op in SLOT_OPS and isinstance(edit.get("slot"), str):
        found = SLOT_OF_ANIMATION.fullmatch(edit["slot"])
        if found:
            k = int(found.group(1))
            if k not in by_k:
                raise Refused("animation_ref_dropped", "slot")
            out["slot"] = by_k[k] + found.group(2)
    return out


def _free_sfx(review: dict) -> str:
    taken = {r["id"] for r in (review.get("audio") or {}).get("sfx") or []}
    return next((f"s{n}" for n in range(1, 100) if f"s{n}" not in taken), "s1")


# --- the classification -----------------------------------------------------------------------------------------------------------------------------


def classify(edited: dict, review: dict, candidates: list, kwargs: dict, removing=()) -> dict:
    """Which of `candidates` the review takes. `candidates` is [(index, k or None, edit)] in the proposal's order: the edit with its word fields in the RAW numbering and no `why`; `k` is the
    animation number of an `animation` edit (`animation_numbers`), `index` the edit's place in the proposal. `kwargs` are the keywords of `captions.apply_edits` besides the documents
    (`ops_media_edit.edit_kwargs`); `removing` are the edits a revision applies first (RemovalRefused when the review refuses them).

    Returns {"accepted": [{"index", "op", "edit": review-numbered and current words, "raw": review-numbered and raw words, "created": id or None}], "refused": [{"index", "op", "code", "field"}],
    "review": the review after the removals and every accepted edit, "edited": the words after them}. Nothing is written, nothing is changed in the arguments."""
    words = edited["words"]
    work_e, work_r = edited, review
    if removing:
        try:
            work_e, work_r, _ = captions.apply_edits(work_e, work_r, list(removing), revision=work_r["revision"], **kwargs)
        except captions.CaptionError:
            raise RemovalRefused() from None
    by_k, accepted, refused = {}, [], []
    for index, k, edit in candidates:
        op = edit["op"]
        try:
            current = to_current(edit, words)
            if current is None:
                raise Refused("word_gone", "word_from" if "word_from" in edit else "word")
            current = _rewrite(current, by_k)
            if op == "audio_sfx_add":
                current["id"] = _free_sfx(work_r)
            before = _ids(work_r)
            try:
                work_e2, work_r2, _ = captions.apply_edits(work_e, work_r, [current], revision=work_r["revision"], **kwargs)
            except captions.CaptionError as e:
                raise Refused(e.code, refusal_field(e.code, EDIT_FIELD.sub(f"edits[{index}]", e.field))) from None
        except Refused as e:
            refused.append({"index": index, "op": op, "code": e.code, "field": e.field})
            continue
        work_e, work_r = work_e2, work_r2
        after = _ids(work_r)
        made = sorted(after.get(op, set()) - before.get(op, set()))
        created = made[0] if made else None
        if op == "animation" and created is not None:
            by_k[k] = created
        accepted.append({"index": index, "op": op, "edit": current, "raw": to_raw(current, words), "created": created})
    return {"accepted": accepted, "refused": refused, "review": work_r, "edited": work_e}


# --- the record -------------------------------------------------------------------------------------------------------------------------------------


def make_record(model: str, skill_version: str, skill_sha256: str, runs: int, autonomy: str, items: list, searches=None) -> dict:
    """`searches` is {slot: search words} of every picture search the director ever set that the review still holds as it set it (`searches_of`); it outlives the presses that follow."""
    return {"schema_version": VERSION, "model": model, "skill_version": skill_version, "skill_sha256": skill_sha256, "runs": runs, "autonomy": autonomy, "items": items,
            "searches": dict(searches or {})}


def searches_of(previous, accepted: list, review: dict) -> dict:
    """The picture searches the director set that are still what it set, in `review`: those of the previous record that the review still holds word for word, and those of `accepted` (the edits
    a press applies; `review` is the review after them). The words of a slot the person changed, or that is gone, are the person's now (or nothing) and leave the map."""
    found = dict((previous or {}).get("searches") or {})
    for a in accepted:
        edit = a["edit"]
        if a["op"] == "slot_search" and isinstance(edit.get("slot"), str) and isinstance(edit.get("search"), str):
            found[edit["slot"]] = edit["search"]
        elif a["op"] == "animation" and a.get("created") and isinstance(edit.get("search"), str):
            found[a["created"]] = edit["search"]
    held = review["slot_searches"]
    return {slot: words for slot, words in found.items() if isinstance((held.get(slot) or {}).get("search"), str) and held[slot]["search"] == words}


def refusal_field(code, field):
    """The field a refusal reports: the key a model wrote is never kept or fed back (`key_not_allowed` names it), so it is the closed word `key`; any other field is a path of the edit."""
    return "key" if code == "key_not_allowed" else field


def item_of(accepted: dict, review: dict, mark, why) -> dict:
    """The record's item of an applied edit; `state_sha256` is taken from the review the edit was written to."""
    state = state_of(review, accepted["edit"], accepted["created"])
    return {"index": accepted["index"], "op": accepted["op"], "edit": accepted["raw"], "created": accepted["created"], "mark": mark if mark in MARKS else None, "why": clean_why(why),
            "applied": True, "code": None, "field": None, "state_sha256": None if state is None else sha(state)}


def refused_item(refusal: dict, edit, mark, why) -> dict:
    return {"index": refusal["index"], "op": refusal["op"], "edit": edit, "created": None, "mark": mark if mark in MARKS else None, "why": clean_why(why), "applied": False,
            "code": closed(refusal.get("code"), CODE), "field": closed(refusal.get("field"), FIELD), "state_sha256": None}


def check_record(doc):
    """The record as stored, or None when it is not the form this module writes (a record is never trusted: it is a file of the recording's folder)."""
    try:
        if not (isinstance(doc, dict) and doc.get("schema_version") == VERSION and set(doc) == {"schema_version", "model", "skill_version", "skill_sha256", "runs", "autonomy", "items", "searches"}
                and isinstance(doc["model"], str) and isinstance(doc["skill_version"], str) and isinstance(doc["skill_sha256"], str) and type(doc["runs"]) is int
                and isinstance(doc["autonomy"], str) and isinstance(doc["items"], list) and len(doc["items"]) <= captions.MAX_EDITS
                and isinstance(doc["searches"], dict) and len(doc["searches"]) <= captions.STOCK_SLOTS_MAX
                and all(isinstance(k, str) and isinstance(v, str) for k, v in doc["searches"].items())):
            return None
        for item in doc["items"]:
            if not (isinstance(item, dict) and set(item) == {"index", "op", "edit", "created", "mark", "why", "applied", "code", "field", "state_sha256"}
                    and type(item["index"]) is int and item["op"] in captions.OPS and isinstance(item["edit"], dict) and item["edit"].get("op") == item["op"]
                    and (item["created"] is None or isinstance(item["created"], str)) and (item["mark"] is None or item["mark"] in MARKS) and isinstance(item["why"], str)
                    and type(item["applied"]) is bool and (item["state_sha256"] is None or isinstance(item["state_sha256"], str))
                    and (item["code"] is None or isinstance(item["code"], str)) and (item["field"] is None or isinstance(item["field"], str))):
                return None
    except (KeyError, TypeError):
        return None
    return doc


def present(record, review: dict) -> list:
    """The items of the record that are still in the review as the director left them (what a revision starts from)."""
    return [i for i in (record or {}).get("items") or [] if i.get("applied") and i.get("state_sha256") is not None
            and (lambda now: now is not None and sha(now) == i["state_sha256"])(state_of(review, i["edit"], i.get("created")))]


def current_proposal(record, review: dict, words: list) -> dict:
    """The stored proposal as the run reads it (`current-proposal.json`): the items still the director's, in the numbering of the words the run is given (`words`: the edited words that will be
    bound), the animations counted again from 1 in order, and the edits that name an animation that is gone left out. A `why` is kept as the review shows it."""
    kept = present(record, review)
    by_id, edits, sounds = {}, [], 0
    for item in kept:
        if item["op"] == "animation" and item["created"]:
            by_id[item["created"]] = len(by_id) + 1
    for item in kept:
        edit = to_current(item["edit"], words)
        if edit is None:
            continue
        try:
            edit = _renumber(edit, by_id)
        except Refused:
            continue
        if item["op"] == "audio_sfx_add":
            sounds += 1
            edit["id"] = f"s{sounds}"      # the proposal's own ids are counted again from 1, as the skill's template writes them
        edits.append(dict(edit, why=item["why"]))
    return {"version": 1, "edits": edits, "gaps": [], "assumptions": []}


def _renumber(edit: dict, by_id: dict) -> dict:
    """The review ids of animations in `edit` as proposal numbers (`beat: 1000 + k`, `slot: "a<k>"`); Refused when it names an animation that is not in `by_id`."""
    out = dict(edit)
    op = edit["op"]
    if op in BEAT_OPS and isinstance(edit.get("beat"), int) and edit["beat"] > captions.ANIMATION_BEAT_BASE:
        found = by_id.get(f"a{edit['beat'] - captions.ANIMATION_BEAT_BASE}")
        if found is None:
            raise Refused("animation_ref_dropped", "beat")
        out["beat"] = captions.ANIMATION_BEAT_BASE + found
    if op in SLOT_OPS and isinstance(edit.get("slot"), str):
        found_slot = SLOT_OF_ANIMATION.fullmatch(edit["slot"])
        if found_slot:
            k = by_id.get(f"a{found_slot.group(1)}")
            if k is None:
                raise Refused("animation_ref_dropped", "slot")
            out["slot"] = f"a{k}{found_slot.group(2)}"
    return out


def owns_search(record, slots) -> bool:
    """Whether any of `slots` ([{"slot", "search", ...}], the slots a send names) carries the very search words the director set for that slot, in this press or an earlier one (the record's
    `searches`, kept across presses while the review holds them). Those words come from a model that read the recording, so sending them is a send of recording-derived words and asks for the
    consent (decision P6)."""
    set_by = (record or {}).get("searches") or {}
    return any(isinstance(s, dict) and s.get("search") is not None and set_by.get(s.get("slot")) == s.get("search") for s in slots or [])


def view_items(record, review: dict) -> dict:
    """What the review shows beside the director's items: {id: {"mark", "why"}} for each row the record created that is still in the review, and [{"op", "code", "field"}] for the edits it could
    not apply. An id the person removed is not shown; a row keeps its mark while its id exists."""
    rows, left = {}, []
    ids = set().union(*_ids(review).values())
    for item in (record or {}).get("items") or []:
        if item["applied"] and item["created"] in ids:
            rows[item["created"]] = {"mark": item["mark"], "why": item["why"]}
        elif not item["applied"]:
            left.append({"op": item["op"], "code": item["code"] or "", "field": item["field"] or ""})
    return {"items": rows, "not_applied": left}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
