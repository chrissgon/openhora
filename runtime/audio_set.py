#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The set of sounds a video uses, and the hash the person approves (package VQ-P5-2). Pure: no file is read, no store is opened and no provider is called, so the step kind
(runtime/step_media.py, limit L30: it imports no module that calls a provider) and the operation that approves (runtime/ops_audio.py `video_audio_approve`) share one definition of the
document and of its hash and no copy has to be compared.

The set document is `{"version": 1, "task", "audio", "items"}`: `audio` is the review's sound choices as they are (`review["audio"]`: the bed, the effects by event, the effects left out,
the added effects), and `items` holds, for every library item the choices name, `{id, kind, sha256, licence, source}` sorted by id: what the file is (its hash), what kind of sound it is, and
what the person said of its licence (and `credit`, the credit line a CC BY sound from an online source asks for, only when it has one). The approval hash is the sha256 of the document's canonical JSON (keys sorted, no spaces, no escaping of non-ASCII characters): it moves when a choice, a
file, a licence or a source moves. The approval itself, `audio-approved.json` of the recording, is `{hash, at, task, items}` and is written by the operation only.

`prefill` (VQ-P5-4a) is the one function that fills a new review's `audio` from the sound guide; the set document and its hash are unchanged by it (an item's `description` and `role` are not in the set document).

A review that names no sound (`has_choices` false) needs no approval and the step adds nothing to the edit list or to the render's arguments.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import hashlib
import json

VERSION = 1
ITEM_KEYS = ("id", "kind", "sha256", "licence", "source")


def has_choices(audio) -> bool:
    """Whether the review's `audio` names a sound: a bed, an effect for an event, or an added effect. `sfx_off` alone leaves out rows of nothing and is not a choice."""
    if not isinstance(audio, dict):
        return False
    return bool(audio.get("bed") or any(audio.get("sfx_by_event", {}).values()) or audio.get("sfx"))


def names(audio) -> list:
    """The library items the choices name, each once, sorted: the bed, the event effects and the added effects."""
    found = set()
    if isinstance(audio, dict):
        if isinstance(audio.get("bed"), dict):
            found.add(audio["bed"]["item"])
        found.update(v for v in (audio.get("sfx_by_event") or {}).values() if isinstance(v, str))
        found.update(r["item"] for r in audio.get("sfx") or [])
    return sorted(found)


def prefill(guide: dict, items) -> dict:
    """The `audio` of a new video's review, filled from the sound guide (`guide`, checked by runtime/sound_guide.py) and the library's items (a list of dicts with `id`, `kind` and `role`)
    (package VQ-P5-4a, decision D1): `bed` is `{"item": id}` when the guide's default bed role is held by a music item, `sfx_by_event[event]` is the id of the sfx item that holds the
    event's default role. Nothing held is nothing filled: `{}`. Pure; it reads no file and decides nothing the person has not yet seen, since the set is approved by its hash."""
    held = {}
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("role"), str):
            held[(item["role"], item.get("kind"))] = item["id"]
    out = {}
    role = guide["defaults"]["bed"]
    if role is not None and (role, "music") in held:
        out["bed"] = {"item": held[(role, "music")]}
    events = {event: held[(role, "sfx")] for event, role in guide["defaults"]["events"].items() if role is not None and (role, "sfx") in held}
    if events:
        out["sfx_by_event"] = events
    return out


def set_document(task, audio: dict, items: dict) -> dict:
    """The document the person approves: `items` is {id: the library item (a dict with at least ITEM_KEYS)} for every name in `names(audio)`; an item the choices name and `items` lacks is a
    KeyError, which the caller turns into its own refusal first."""
    return {"version": VERSION, "task": task, "audio": audio, "items": [_row(items[n]) for n in names(audio)]}


def _row(item: dict) -> dict:
    """An item as the set document holds it: `ITEM_KEYS`, and `credit` only when the item has one (VQ-P5-3b, a CC BY sound from an online source), so the document, and the hash
    the person approved, of a set of the person's own files and of CC0 sounds is what it was before."""
    row = {k: item[k] for k in ITEM_KEYS}
    if item.get("credit"):
        row["credit"] = item["credit"]
    return row


def canonical(doc) -> bytes:
    return json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def set_hash(doc: dict) -> str:
    """The sha256 of the set document's canonical JSON: the hash an approval binds."""
    return hashlib.sha256(canonical(doc)).hexdigest()


def rows_hash(rows) -> str:
    """The sha256 of the sounds' licence rows `[{id, kind, sha256, source, licence}]` as the delivery document holds them (canonical JSON): the delivery's body and card say it, and this computer's
    page (`video-credits`) shows it beside the lines, so the person can see that the lines are the ones the delivery names."""
    return hashlib.sha256(canonical(list(rows))).hexdigest()


LOUDNESS_MODES = ("linear", "limited", "dynamic", "silent")      # = providers/renderer/_media.py sound_passes `mode`
MEASURED_KEYS = {"mode", "input_i", "input_tp", "limiter"}


def _finite(value) -> bool:
    return type(value) in (int, float) and value == value and abs(value) <= 1000


def check_measured(value) -> dict:
    """The renderer's `loudness_measured` (providers/renderer/_render.py `loudness_summary`) as a clean copy, or ValueError. The shape is closed: `mode` is always there and one of
    LOUDNESS_MODES; `input_i` and `input_tp` (the mix measured before the master, in LUFS and dBTP) are there exactly when the mode is not `silent`; `limiter` {gain_db, limit_db} is
    optional and only for a mode that went through the limiter (`limited`, `dynamic`)."""
    if not isinstance(value, dict) or not set(value) <= MEASURED_KEYS or value.get("mode") not in LOUDNESS_MODES:
        raise ValueError("measured")
    silent = value["mode"] == "silent"
    if silent == ("input_i" in value) or silent == ("input_tp" in value):
        raise ValueError("measured")
    out = {"mode": value["mode"]}
    for key in ("input_i", "input_tp"):
        if key in value:
            if not _finite(value[key]):
                raise ValueError("measured")
            out[key] = value[key]
    if "limiter" in value:
        lim = value["limiter"]
        if value["mode"] not in ("limited", "dynamic") or not isinstance(lim, dict) or set(lim) != {"gain_db", "limit_db"} or not all(_finite(v) for v in lim.values()):
            raise ValueError("measured")
        out["limiter"] = {"gain_db": lim["gain_db"], "limit_db": lim["limit_db"]}
    return out


def approval_matches(doc: dict, approved) -> bool:
    """Whether `approved` (the file `audio-approved.json`) is the approval of this document: its hash is the document's and its task is the document's."""
    return isinstance(approved, dict) and approved.get("hash") == set_hash(doc) and approved.get("task") == doc["task"] and type(approved.get("task")) is int


if __name__ == "__main__":
    import sys
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
