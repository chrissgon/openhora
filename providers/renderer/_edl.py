"""The edit list: the base list code builds, its check, and the timeline the render draws.

The edit list (the file `base` writes) is renderer-neutral. It holds frame ranges, word indices, preset names, typed
parameter values, slot ids and theme tokens, and nothing a renderer would run: no filter text, no path, no URL, no
caption text a person did not say, no ASS override. `beats.json` (the file `align` writes) holds the beats'
overlays and layouts by word index. `check` validates both, `resolve_timeline` turns them into frame ranges.

Every document is closed: a key that is not listed is refused. Standard library only.
"""
from __future__ import annotations

import math
import re

import _advice
import _blocks
import _media
import _redact
from _align import norm_tokens, token_sim
from _retakes import KINDS as RETAKE_KINDS, REASONS as RETAKE_REASONS, detect_retakes
import _layout
import _lut_grade
from _layout import zones  # noqa: F401  (moved: `_edl.zones` is still the name callers and tests use)
from _text import Refusal, clean_text
from _timeline import (build_words, caption_chunks, check_transcript, retime_misplaced, kept_ranges, normalise_words, find_phantoms, out_frames_of)
from _vocab import HEX_COLOR, check_params, load_data, script_section, slot_params

EDL_SCHEMA_VERSION = 2     # 2: zoom.anchor_y is required and normalisation lists retimed_words and unplaced_words (and, optionally, phantom_words)
BEATS_SCHEMA_VERSION = 1
SHA256 = re.compile(r"[0-9a-f]{64}")
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
MENTION = re.compile(r"(?<![\w@])@[\w.]{1,30}")
EDL_KEYS = {"schema_version", "fps", "size", "source", "kept", "out_frames", "words", "captions", "theme", "normalisation", "face_box", "zoom",
            "proposals", "audio", "lut_grade"}
EDL_REQUIRED = EDL_KEYS - {"audio", "lut_grade"}      # `audio` (the sound mix, VQ-P5) and `lut_grade` (the video's look, VQ-P10a) are the optional keys: a list written before them has none
PROPOSAL_REQUIRED = {"id", "kind", "word_from", "word_to", "keep_from", "seconds", "confirmed"}
PROPOSAL_KEYS = PROPOSAL_REQUIRED | {"default", "reason"}      # `default` and `reason` are optional: a list written before them reads as `keep`
RETAKE_MODES = ("auto", "propose")
SOURCE_KEYS = {"sha256", "duration", "width", "height", "has_audio", "color_matrix"}
BUCKET_KINDS = {"overlays": ("overlay", "effect"), "layouts": ("layout",)}      # an effect beat (`aside`) sits with the overlays: it keeps the speaker on screen
BEATS_REQUIRED = {"schema_version", "threshold", "overlays", "layouts", "slots", "report", "unmatched", "fallbacks"}
BEATS_KEYS = BEATS_REQUIRED | {"script", "punches", "effects", "transitions", "lut_grades"}      # `script`, `punches`, `effects`, `transitions` and `lut_grades` are optional: a beats file without them stays valid, schema_version 1
PUNCH_KEYS = {"beat", "word_from", "word_to", "score"}               # a script punch: the beat's number and the words it was aligned to
EFFECT_KEYS = {"id", "kind", "word_from", "word_to"}                 # a review effect (V9a-3)
EFFECT_KINDS = ("punch", "flash", "dip", "mono", "tint")
GRADE_KINDS = ("flash", "dip", "mono", "tint")                       # the effects that change the colour of the base picture
OVERLAY_GRADES = ("flash", "dip", "tint")                            # the grades drawn as one colour laid over the picture (the page's `#fx`); mono is a filter
EFFECT_ID = re.compile(r"e[1-9][0-9]?")
EFFECTS_MAX = 99                # validity: a closed document; the id format e1-e99, read by runtime/step_media.py (the script's punches are counted apart)
BEATS_CEILING = 99              # validity: a closed document, the ids go up to 99 (runtime/step_media.py); the vocabulary's `limits.beats_max` is the default, and a video past it gets advice
PUNCHES_CEILING = 99            # validity: a closed document, the script's punch ids are p1 to p99
ZOOM_MAX = 10.0                 # validity: ffmpeg zoompan's zoom range is 1 to 10
PUNCH_SHORT_SECONDS = 0.4       # a punch clipped to less than this is drawn all the same, with advice (`punch_short`); one with no frame left is not
TRANSITION_KEYS = {"id", "kind", "word", "beat"}                     # a transition row (P1a): exactly one of `word` and `beat`
FFMPEG_TRANSITIONS = ("glitch", "bloom", "zoom_blur", "blur_to_card", "dip")      # drawn by ffmpeg over the composed picture, under the captions
PAGE_TRANSITIONS = ("slide", "zoom")                                 # drawn by the cutaway page, for one beat
TRANSITION_KINDS = FFMPEG_TRANSITIONS + PAGE_TRANSITIONS
TRANSITION_ID = re.compile(r"t[1-9][0-9]?")
TRANSITIONS_MAX = 99            # validity: a closed document, the id format t1-t99 (runtime/step_media.py)
BACKDROPS = ("blur", "none")      # the `backdrop` choice of a layout (P4b; the carousel, P4d, is the one preset that declares it: the picture card and the title card draw over the sharp shot since 2026-11-28): `blur` is drawn by ffmpeg at [base]; `none` leaves the sharp shot. A solid colour was removed on 2026-11-28 (the maintainer: only the blur and no background)
AUDIO_KEYS = {"bed", "sfx_by_event", "sfx", "sfx_off", "loudness"}      # the edit list's `audio` section (VQ-P5), every key optional
AUDIO_BED_KEYS = {"item", "gain_db", "duck", "dropouts"}
AUDIO_DUCK_KEYS = {"depth_db", "threshold_db", "ratio", "attack_ms", "release_ms"}
AUDIO_SFX_KEYS = {"id", "item", "word", "beat", "gain_db"}
AUDIO_LOUDNESS_KEYS = {"integrated_lufs", "true_peak_db"}
SFX_EVENTS = ("cut", "card", "keyword", "transition")      # the event kinds that may have a default effect
AUDIO_ITEM = re.compile(r"[a-z0-9-]{1,32}")                 # a library id: the file's name in the container's job folder
SFX_ID = re.compile(r"s[1-9][0-9]?")
SFX_OFF_ID = re.compile(r"cut-[1-9][0-9]{0,4}|(card|keyword)-[a-z0-9][a-z0-9_-]{0,31}|transition-t[1-9][0-9]?")      # the default rows' ids (`resolve_audio`)
SFX_MAX = 99                    # validity: a closed document, the id format s1-s99
DROPOUTS_MAX = 99               # validity: a list of word indices, one bounded filter segment each
AUDIO_RANGES = {"gain_db": (-60, 12), "depth_db": (0, 40), "threshold_db": (-60, 0), "ratio": (1, 20), "attack_ms": (0.01, 2000), "release_ms": (0.01, 9000),
                "integrated_lufs": (-30, -5), "true_peak_db": (-9, 0)}      # validity: ffmpeg's own ranges (sidechaincompress, loudnorm) and the HyperFrames gain ceiling
ENTRY_REQUIRED = {"id", "beat", "preset", "params", "word_from", "word_to", "score"}
ENTRY_KEYS = ENTRY_REQUIRED | {"role", "emphasis", "block"}      # the beat's role and emphasis from the script, and the block that draws it, all optional
SCRIPT_KEYS = {"title", "loop"}
SLOT_KEYS = {"slot", "beat", "param", "type", "description", "lut_follow"}      # `lut_follow` (VQ-P10a): whether the picture or clip of the slot follows the look; absent is false
SLOT_REQUIRED = SLOT_KEYS - {"lut_follow"}
LUT_GRADE_KEYS = {"id", "look", "word_from", "word_to"}                 # a span of a look over words (VQ-P10a)
LUT_GRADE_ID = re.compile(r"g[1-9][0-9]?")
LUT_GRADES_MAX = 99             # validity: a closed document, the id format g1-g99
LUT_ADJUST_RANGE = {"exposure": (-2, 2)}      # validity: the registry's normaliser's ranges; every other key of an `adjust` is -1 to 1
NORMALISATION_KEYS = {"words", "dropped_words", "dropped_segments", "zero_length_words", "spread_runs", "estimated_words", "clamped_starts", "retimed_words", "unplaced_words",
                      "phantom_words"}


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def closed(obj, keys: set, field: str, required=None) -> None:
    if not isinstance(obj, dict):
        raise Refusal("not_object", field)
    extra = set(obj) - keys
    if extra:
        raise Refusal("unknown_key", "%s.%s" % (field, sorted(extra)[0]))
    for k in (keys if required is None else required):
        if k not in obj:
            raise Refusal("missing_key", "%s.%s" % (field, k))


def theme_defaults(data: dict) -> dict:
    t = data["theme"]
    return {"colors": dict(t["colors"]),
            "fonts": {r: {"id": "default", "weight": t["default_font_weight"][r]} for r in t["font_roles"]}}


def union(boxes: list) -> dict:
    left, top = min(b["x"] for b in boxes), min(b["y"] for b in boxes)
    right, bottom = max(b["x"] + b["w"] for b in boxes), max(b["y"] + b["h"] for b in boxes)
    return {"x": left, "y": top, "w": right - left, "h": bottom - top}


def check_face(data: dict, face, field: str = "face_box", zoom=None, advice=None) -> dict:
    """A face box {x, y, w, h} in frame pixels, inside the frame (at least 100 px each way). The room it leaves above it for a card and below it for a
    caption is no refusal any more (the maintainer's principle of 2026-11-24): a room under `zones.card_min_height` or `zones.caption_min_height` is added to
    `advice` (a list of `_advice`, when given) as `card_room_small` or `caption_room_small`, and `_layout.zones` clamps the band to its minimum. With `zoom`
    (the edit list's zoom block) the room is measured on the box at its largest, when a range is drawn at the zoom factor with the whole push-in: the picture
    grows about the zoom's fixed point, so the face's box grows and moves."""
    closed(face, {"x", "y", "w", "h"}, field)
    if not all(_int(face[k]) for k in "xywh") or face["w"] < 100 or face["h"] < 100 or face["x"] < 0 or face["y"] < 0 \
            or face["x"] + face["w"] > data["frame"]["width"] or face["y"] + face["h"] > data["frame"]["height"]:
        raise Refusal("bad_face_box", field)
    worst = face
    if zoom is not None:
        w, h = data["frame"]["width"], data["frame"]["height"]
        anchor = _media.anchor_point(face, zoom["anchor_y"])
        top = zoom["factor"] if zoom["mode"] == "alternate" else 1.0
        most = top * (1.0 + zoom["push_in"])
        worst = union([face, _media.zoomed_box(face, top, most, anchor, w, h)])
    if advice is not None:
        room = _layout.rooms(data, worst)
        if room["card"] < data["zones"]["card_min_height"]:
            _advice.add(advice, "card_room_small", max(0, room["card"]), data["zones"]["card_min_height"])
        if room["caption"] < data["zones"]["caption_min_height"]:
            _advice.add(advice, "caption_room_small", max(0, room["caption"]), data["zones"]["caption_min_height"])
    return face


def range_faces(edl: dict, data: dict) -> list:
    """For each kept range: (first output frame, last output frame + 1, the face box as it lands in that range)."""
    w, h = data["frame"]["width"], data["frame"]["height"]
    anchor = _media.anchor_point(edl["face_box"], edl["zoom"]["anchor_y"])
    rows, pos = [], 0
    for k, (a, b) in enumerate(edl["kept"]):
        z0, z1 = _media.zoom_levels(edl["zoom"], k, b - a, edl["fps"])
        rows.append((pos, pos + b - a, _media.zoomed_box(edl["face_box"], z0, z1, anchor, w, h)))
        pos += b - a
    return rows


def span_face(edl: dict, data: dict, start_frame: int, end_frame: int, punches=()) -> dict:
    """The face box over a span of output frames: the union of its boxes in the kept ranges the span touches, so that a card or a
    caption that lives through a zoom change stays clear of the face in every range. `punches` (the rows `resolve_effects` made, each with
    its `face`) that the span touches add the face as the punch draws it."""
    boxes = [box for a, b, box in range_faces(edl, data) if a < end_frame and start_frame < b]
    boxes += [p["face"] for p in punches if p["start_frame"] < end_frame and start_frame < p["end_frame"]]
    return union(boxes or [edl["face_box"]])


def parse_face_box(text: str) -> dict:
    parts = text.split(",")
    if len(parts) != 4 or not all(p.strip().lstrip("-").isdigit() for p in parts):
        raise Refusal("bad_face_box", "face_box")
    x, y, w, h = (int(p) for p in parts)
    return {"x": x, "y": y, "w": w, "h": h}


# ---------------------------------------------------------------- the base list

def build_base(transcript_doc, analysis: dict, data: dict, fonts: dict, fps=None, gap=None, pad_head=None, pad_tail=None,
               caption_position="bottom", colors=None, font_flags=None, face_box=None, zoom_mode=None, zoom_factor=None,
               push_in=None, confirm=(), long_cut=None, wordless_max=None, anchor_y=None, keep=(), retake_mode="auto", advice=None,
               caption_block=None) -> tuple:
    """The code-generated base edit list from a transcript and an analysis. No model.

    Silence is the cut signal (`analysis["silences"]`; `None` when the recording has no audio, then the word gaps
    decide); the words only protect speech. Retakes are found by rule (`_retakes`) and written into the list as proposals, each with
    a `default` (`cut` or `keep`) and a `reason`. `retake_mode` `auto` cuts every proposal whose default is `cut` except those named in
    `keep`, and those named in `confirm`; `propose` cuts only `confirm`. An id in both `keep` and `confirm` is refused. A cut of `long_cut` seconds or more
    also takes the wordless sound of more than `wordless_max` seconds at its edges. `face_box` is {x, y, w, h} in
    frame pixels (the person gives it once per recording; a default is used otherwise). `zoom_mode` is `alternate` (every
    second kept range is drawn at `zoom_factor`, about a fixed point: the face's centre, `anchor_y` of the box's height down
    from its top) or `none`; `push_in` is a slow extra zoom over each kept range of 5 s or more (0 for none).

    `fonts` maps an allow-listed font id to its row. `colors` is {token: #RRGGBB}; `font_flags` is {role: (id, weight)};
    a font id that is not allow-listed falls back to `default`, and the fallback is returned in the second value
    (the notes the caller prints: they are the approval card's "font used"). `caption_block` is the caption block the person chose (`<ns>:<name>`, P2a);
    None writes no key, so the engine's default draws."""
    frame, limits, cuts, zoom_cfg = data["frame"], data["limits"], data["cuts"], data["zoom"]
    fps = fps or frame["fps"]
    if not _int(fps) or not frame["fps_min"] <= fps <= frame["fps_max"]:
        raise Refusal("bad_fps", "fps")
    gap = cuts["gap"] if gap is None else gap
    pad_head = cuts["pad_head"] if pad_head is None else pad_head
    pad_tail = cuts["pad_tail"] if pad_tail is None else pad_tail
    facts = analysis.get("facts") if isinstance(analysis, dict) else None
    if not isinstance(facts, dict) or not _num(facts.get("duration")) or not SHA256.fullmatch(str(facts.get("sha256"))):
        raise Refusal("analysis_schema", "analysis")
    for key in ("width", "height"):
        if not _int(facts.get(key)) or not 0 < facts[key] < 100000:
            raise Refusal("analysis_schema", "analysis.facts." + key)
    silences = analysis.get("silences")
    if silences is not None:
        if not isinstance(silences, list) or len(silences) > 20000:
            raise Refusal("analysis_schema", "analysis.silences")
        for s in silences:
            if not isinstance(s, dict) or not _num(s.get("start")) or not _num(s.get("end")) or not 0 <= s["start"] <= s["end"] <= facts["duration"] + 1:
                raise Refusal("analysis_schema", "analysis.silences")
    tr = check_transcript(transcript_doc, limits)
    duration = float(facts["duration"])
    if not 0 < duration <= limits["input_seconds_max"] + 1:
        raise Refusal("analysis_schema", "analysis.duration")
    if tr["duration"] > duration + 1.0:
        raise Refusal("transcript_longer_than_recording", "transcript")
    sil = None if silences is None else [(s["start"], s["end"]) for s in silences]
    # a transcriber's repetition hallucination in a silence (a run of zero-length words that repeats the words just before it): never spoken, dropped
    # before anything else reads the words: no island range, no caption, no retake evidence. Their indices stay (nothing is renumbered)
    # and the runs are listed in `normalisation.phantom_words` for the review.
    runs = find_phantoms(tr["words"], sil, cuts["phantom_max_seconds"], cuts["phantom_run_min"], cuts["phantom_edge_seconds"], cuts["phantom_repeat_min"])
    words, report = normalise_words(tr["words"], tr["segments"], duration, {i for run in runs for i in run})
    report["phantom_words"] = [{"from": run[0], "to": run[-1], "count": len(run)} for run in runs]
    live = [w for w in words if not w["dropped"]]
    if not live:
        raise Refusal("no_words", "transcript")
    if retake_mode not in RETAKE_MODES:
        raise Refusal("bad_choice", "retakes")
    proposals = detect_retakes(live, tr["language"], data["retakes"], sil)
    both = sorted(set(confirm) & set(keep))
    if both:
        raise Refusal("retake_conflict", both[0][:32])
    unknown = sorted((set(confirm) | set(keep)) - {p["id"] for p in proposals})
    if unknown:
        raise Refusal("unknown_proposal", unknown[0][:32])
    cut_ids = set(confirm)
    if retake_mode == "auto":
        cut_ids |= {p["id"] for p in proposals if p["default"] == "cut"} - set(keep)
    forced = []
    by_index = {w["index"]: w for w in live}
    for p in proposals:
        if p["id"] not in cut_ids:
            continue
        p["confirmed"] = True
        first, last = by_index[p["word_from"]], by_index[p["word_to"]]
        keep = by_index[p["keep_from"]]
        # The words of a confirmed retake count nowhere in the cut planning: the cut runs from the end of the last word that stays before
        # it plus that word's tail pad, never later than the retake's first word starts, to the first word that stays after it less
        # its head pad.
        before = [w for w in live if w["index"] < p["word_from"] and not w["dropped"]]
        lo = first["start"]
        if before:
            lo = min(before[-1]["end"] + pad_tail, first["start"])
        hi = keep["start"] - pad_head
        if hi > lo:
            forced.append((lo, hi))
        for w in live:
            if p["word_from"] <= w["index"] <= p["word_to"]:
                w["dropped"] = True
    kept_words = [w for w in live if not w["dropped"]]
    if not kept_words:
        raise Refusal("nothing_kept", "transcript")
    long_cut = cuts["long_cut"] if long_cut is None else long_cut
    wordless_max = cuts["wordless_max"] if wordless_max is None else wordless_max
    if not _num(long_cut) or not _num(wordless_max) or long_cut < 0 or wordless_max < 0:
        raise Refusal("bad_cut_setting", "cuts")
    retimed, unplaced = retime_misplaced(live, sil)           # `live` still holds the words of the confirmed retakes, flagged dropped: walls          # before the cuts are planned: they protect each word where it is said
    gone = {w["index"] for w in unplaced}
    kept_words = [w for w in kept_words if w["index"] not in gone]
    if not kept_words:
        raise Refusal("nothing_kept", "transcript")
    kept = kept_ranges(kept_words, duration, fps, sil, pad_head, pad_tail, cuts["min_cut"], cuts["min_kept"], gap, forced, long_cut, wordless_max,
                       cuts["wordless_keep"])
    if not kept:
        raise Refusal("nothing_kept", "transcript")
    if len(kept) > limits["kept_ranges_max"]:
        raise Refusal("too_many_cuts", "kept")
    out_words = build_words(words, kept, fps, gone)
    if not out_words:
        raise Refusal("nothing_kept", "transcript")
    report["retimed_words"] = retimed
    report["unplaced_words"] = [{"index": w["index"], "start": round(w["start"], 3), "end": round(w["end"], 3)} for w in unplaced]
    cap = data["caption"]
    if caption_position not in cap["positions"]:
        raise Refusal("bad_choice", "caption_position")
    if caption_block is not None and not (isinstance(caption_block, str) and _blocks.NAME.fullmatch(caption_block)):
        raise Refusal("bad_caption_block", "caption_block")
    theme = theme_defaults(data)
    palette = set(data["theme"]["colors"])
    for token, value in (colors or {}).items():
        if token not in palette:
            raise Refusal("unknown_token", "color.%s" % token)
        if not isinstance(value, str) or not HEX_COLOR.fullmatch(value):
            raise Refusal("bad_color", "color.%s" % token)
        theme["colors"][token] = value.upper()
    notes = []
    for role, (font_id, weight) in (font_flags or {}).items():
        if role not in data["theme"]["font_roles"]:
            raise Refusal("bad_font_role", "font.%s" % role)
        if weight not in range(100, 1000, 100):
            raise Refusal("bad_font_weight", "font.%s" % role)
        if font_id in fonts:
            theme["fonts"][role] = {"id": font_id, "weight": weight}
        else:
            notes.append({"role": role, "asked": font_id, "used": "default", "reason": "not in the font allow-list"})
    mode = zoom_cfg["default_mode"] if zoom_mode is None else zoom_mode
    factor = zoom_cfg["factor"] if zoom_factor is None else zoom_factor
    zoom = {"mode": mode, "factor": factor, "push_in": zoom_cfg["push_in"] if push_in is None else push_in,
            "anchor_y": zoom_cfg["anchor_y"] if anchor_y is None else anchor_y}
    check_zoom(data, zoom)
    face = check_face(data, dict(data["face_box_default"] if face_box is None else face_box), "face_box", zoom, advice)
    edl = {"schema_version": EDL_SCHEMA_VERSION, "fps": fps, "size": [frame["width"], frame["height"]],
           "source": {"sha256": facts["sha256"], "duration": round(duration, 3), "width": facts["width"], "height": facts["height"],
                      "has_audio": bool(facts["has_audio"]),
                      "color_matrix": "auto" if facts.get("color_space") not in (None, "unknown", "bt709") else "bt709"},
           "kept": kept, "out_frames": out_frames_of(kept), "words": out_words,
           "captions": {"position": caption_position, "chunks": caption_chunks(out_words, cap["max_words"], cap["max_chars"], cap["pause"])},
           "theme": theme, "normalisation": report, "face_box": face, "zoom": zoom, "proposals": proposals}
    if caption_block is not None:
        edl["captions"]["block"] = caption_block
    return edl, notes


def check_zoom(data: dict, zoom, field: str = "zoom") -> None:
    cfg = data["zoom"]
    closed(zoom, {"mode", "factor", "push_in", "anchor_y"}, field)
    if zoom["mode"] not in cfg["modes"]:
        raise Refusal("bad_choice", field + ".mode")
    if not _num(zoom["factor"]) or not math.isfinite(zoom["factor"]) or not 1.0 <= zoom["factor"] <= ZOOM_MAX:
        raise Refusal("bad_zoom", field + ".factor")
    if not _num(zoom["push_in"]) or not math.isfinite(zoom["push_in"]) or zoom["push_in"] < 0 \
            or zoom["factor"] * (1 + zoom["push_in"]) > ZOOM_MAX:
        raise Refusal("bad_zoom", field + ".push_in")
    if not _num(zoom["anchor_y"]) or not 0 <= zoom["anchor_y"] <= 1:
        raise Refusal("bad_zoom", field + ".anchor_y")


# ---------------------------------------------------------------- checks

def scan_texts(texts: list) -> None:
    """Refuse a text shaped like a credential, with the formats of scripts/redact.py. The match is never echoed."""
    for field, text in texts:
        if (_redact.token_label(text) or _redact.secret_values(text) or _redact.ASSIGN_RE.search(text)
                or _redact.URL_CREDENTIAL_RE.search(text)):
            raise Refusal("credential_shaped", field)


def mentions_of(texts: list) -> list:
    found = []
    for _, text in texts:
        for m in MENTION.findall(text):
            if m not in found:
                found.append(m)
    return found


def check_edl(edl, data: dict, vocab: dict, fonts: dict, platform=None) -> dict:
    """Validate the base list. Returns {texts: [(field, text)], mentions: []} for the caller's scans, and `advice` (rows of `_advice`) when the face box leaves
    little room; raises Refusal."""
    advice = []
    limits, frame = data["limits"], data["frame"]
    closed(edl, EDL_KEYS, "edl", EDL_REQUIRED)
    if edl["schema_version"] == 1:
        raise Refusal("edl_schema_outdated", "edl")      # a version 1 list has no zoom.anchor_y: make it again with `base`
    if edl["schema_version"] != EDL_SCHEMA_VERSION:
        raise Refusal("schema_version", "edl")
    fps = edl["fps"]
    if not _int(fps) or not frame["fps_min"] <= fps <= frame["fps_max"]:
        raise Refusal("bad_fps", "edl.fps")
    if edl["size"] != [frame["width"], frame["height"]]:
        raise Refusal("bad_size", "edl.size")
    src = edl["source"]
    closed(src, SOURCE_KEYS, "edl.source")
    if not SHA256.fullmatch(str(src["sha256"])) or not _num(src["duration"]) or src["duration"] <= 0 \
            or not isinstance(src["has_audio"], bool) or src["color_matrix"] not in ("bt709", "auto") \
            or not _int(src["width"]) or not _int(src["height"]):
        raise Refusal("bad_source", "edl.source")
    kept = edl["kept"]
    if not isinstance(kept, list) or not kept or len(kept) > limits["kept_ranges_max"]:
        raise Refusal("bad_kept", "edl.kept")
    last, total_src = 0, int(math.floor(src["duration"] * fps + 1e-6))
    for k, r in enumerate(kept):
        if not (isinstance(r, list) and len(r) == 2 and all(_int(x) for x in r)) or not 0 <= r[0] < r[1] or r[0] < last or r[1] > total_src:
            raise Refusal("bad_kept", "edl.kept[%d]" % k)
        last = r[1]
    if edl["out_frames"] != out_frames_of(kept) or not 0 < edl["out_frames"] <= limits["frames_max"]:
        raise Refusal("bad_out_frames", "edl.out_frames")
    if platform is not None:
        max_s = (platform.get("video") or {}).get("max_seconds")
        if max_s is not None and edl["out_frames"] > math.ceil(max_s * fps):
            raise Refusal("longer_than_platform", "edl.out_frames")
        if platform.get("post", {}).get("shape") != "video_with_caption":
            raise Refusal("platform_has_no_video", "platform")
    words = edl["words"]
    if not isinstance(words, list) or not words or len(words) > limits["words_max"]:
        raise Refusal("bad_words", "edl.words")
    prev_index, prev_start, texts = -1, 0.0, []
    out_seconds = edl["out_frames"] / fps
    for k, w in enumerate(words):
        closed(w, {"index", "text", "start", "end", "estimated"}, "edl.words[%d]" % k, {"index", "text", "start", "end"})
        if not _int(w["index"]) or w["index"] <= prev_index:
            raise Refusal("word_index", "edl.words[%d]" % k)
        if not _num(w["start"]) or not _num(w["end"]) or w["start"] < prev_start - 1e-6 or w["end"] < w["start"] \
                or w["end"] > out_seconds + 0.5:
            raise Refusal("word_time", "edl.words[%d]" % k)
        if "estimated" in w and w["estimated"] is not True:
            raise Refusal("word_estimated", "edl.words[%d]" % k)
        if clean_text(w["text"], limits["word_chars_max"], "edl.words[%d]" % k) != w["text"]:
            raise Refusal("text_not_clean", "edl.words[%d]" % k)
        prev_index, prev_start = w["index"], w["start"]
        texts.append(("edl.words[%d]" % k, w["text"]))
    index_set = {w["index"] for w in words}
    caps = edl["captions"]
    closed(caps, {"position", "chunks", "block"}, "edl.captions", required={"position", "chunks"})
    if "block" in caps and not (isinstance(caps["block"], str) and _blocks.NAME.fullmatch(caps["block"])):
        raise Refusal("bad_caption_block", "edl.captions.block")
    if caps["position"] not in data["caption"]["positions"]:
        raise Refusal("bad_choice", "edl.captions.position")
    last_to = -1
    if not isinstance(caps["chunks"], list) or not caps["chunks"]:
        raise Refusal("bad_chunks", "edl.captions.chunks")
    for k, c in enumerate(caps["chunks"]):
        if not (isinstance(c, list) and len(c) == 2 and all(_int(x) for x in c)) or c[0] > c[1] or c[0] <= last_to \
                or c[0] not in index_set or c[1] not in index_set:
            raise Refusal("bad_chunks", "edl.captions.chunks[%d]" % k)
        last_to = c[1]
    theme = edl["theme"]
    closed(theme, {"colors", "fonts"}, "edl.theme")
    palette = set(data["theme"]["colors"])
    if not isinstance(theme["colors"], dict) or set(theme["colors"]) != palette:
        raise Refusal("bad_theme", "edl.theme.colors")
    for token, value in theme["colors"].items():
        if not isinstance(value, str) or not HEX_COLOR.fullmatch(value):
            raise Refusal("bad_color", "edl.theme.colors.%s" % token)
    if not isinstance(theme["fonts"], dict) or set(theme["fonts"]) != set(data["theme"]["font_roles"]):
        raise Refusal("bad_theme", "edl.theme.fonts")
    for role, f in theme["fonts"].items():
        closed(f, {"id", "weight"}, "edl.theme.fonts.%s" % role)
        if f["id"] != "default" and f["id"] not in fonts:
            raise Refusal("font_not_allowed", "edl.theme.fonts.%s" % role)
        if f["weight"] not in range(100, 1000, 100):
            raise Refusal("bad_font_weight", "edl.theme.fonts.%s" % role)
    norm = edl["normalisation"]
    closed(norm, NORMALISATION_KEYS, "edl.normalisation", NORMALISATION_KEYS - {"phantom_words"})      # phantom_words is optional: an older list has none
    for k, run in enumerate(norm.get("phantom_words", [])):
        field = "edl.normalisation.phantom_words[%d]" % k
        if k >= 2000 or not isinstance(run, dict):
            raise Refusal("bad_normalisation", field)
        closed(run, {"from", "to", "count"}, field)
        if not all(_int(run[x]) and run[x] >= 0 for x in ("from", "to", "count")) or run["to"] < run["from"] or run["count"] < 1:
            raise Refusal("bad_normalisation", field)
    for key, shape in (("retimed_words", {"index", "from", "to"}), ("unplaced_words", {"index", "start", "end"})):
        rows = norm[key]
        if not isinstance(rows, list) or len(rows) > 2000:
            raise Refusal("bad_normalisation", "edl.normalisation." + key)
        for k, p in enumerate(rows):
            field = "edl.normalisation.%s[%d]" % (key, k)
            closed(p, shape, field)
            vals = [p["from"], p["to"]] if key == "retimed_words" else [[p["start"], p["end"]]]
            if not _int(p["index"]) or p["index"] < 0 or not all(isinstance(v, list) and len(v) == 2 and all(_num(x) for x in v) for v in vals):
                raise Refusal("bad_normalisation", field)
    check_face(data, edl["face_box"], "edl.face_box", edl["zoom"], advice)
    check_zoom(data, edl["zoom"], "edl.zoom")
    props = edl["proposals"]
    if not isinstance(props, list) or len(props) > 100:
        raise Refusal("bad_proposals", "edl.proposals")
    seen = set()
    for k, p in enumerate(props):
        field = "edl.proposals[%d]" % k
        closed(p, PROPOSAL_KEYS, field, PROPOSAL_REQUIRED)
        if not isinstance(p["id"], str) or not ID.fullmatch(p["id"]) or p["id"] in seen or p["kind"] not in RETAKE_KINDS \
                or ("default" in p and p["default"] not in ("cut", "keep")) or ("reason" in p and p["reason"] not in RETAKE_REASONS) \
                or not all(_int(p[x]) and p[x] >= 0 for x in ("word_from", "word_to", "keep_from")) or p["word_from"] > p["word_to"] \
                or p["keep_from"] <= p["word_to"] or not _num(p["seconds"]) or not isinstance(p["confirmed"], bool):
            raise Refusal("bad_proposals", field)
        seen.add(p["id"])
        live_in = [i for i in range(p["word_from"], p["word_to"] + 1) if i in index_set]
        if p["confirmed"] and live_in:
            raise Refusal("confirmed_drop_still_drawn", field)
    if "audio" in edl:
        check_audio(edl["audio"], edl, index_set)
    if "lut_grade" in edl:      # the video's look (VQ-P10a): a closed row naming a look of the presets
        closed(edl["lut_grade"], {"look"}, "edl.lut_grade")
        check_lut_grade_config(data)
        if not isinstance(edl["lut_grade"]["look"], str) or edl["lut_grade"]["look"] not in data["lut_grades"]["looks"]:
            raise Refusal("bad_lut_grade", "edl.lut_grade.look")
    if "audio" in edl or (edl.get("source") or {}).get("has_audio"):      # every render with sound reads the loudness defaults (the master), not only one with a section
        check_audio_config(data)
    scan_texts([("transcript", " ".join(w["text"] for w in words))])
    scan_texts(texts)
    return dict({"texts": texts, "mentions": mentions_of(texts), "indices": index_set}, **({"advice": _advice.rows(advice)} if advice else {}))


def check_role_emphasis(obj: dict, vocab: dict, field: str) -> None:
    """`role` and `emphasis`, when present, are values of the vocabulary's closed lists (version 2 of the file)."""
    script = script_section(vocab)
    for key, listed in (("role", "roles"), ("emphasis", "emphasis")):
        if key in obj and (script is None or obj[key] not in script[listed]):
            raise Refusal("bad_" + key, "%s.%s" % (field, key))


def check_script_object(obj, vocab: dict) -> list:
    """The `script` object of beats.json: closed keys, a bounded hardened title, a boolean loop. Returns the texts to scan."""
    script = script_section(vocab)
    closed(obj, SCRIPT_KEYS, "beats.script", required=())
    if script is None:
        raise Refusal("script_without_vocabulary", "beats.script")
    texts = []
    if "title" in obj:
        if clean_text(obj["title"], script["limits"]["title_max"], "beats.script.title") != obj["title"]:
            raise Refusal("text_not_clean", "beats.script.title")
        texts.append(("beats.script.title", obj["title"]))
    if "loop" in obj and not isinstance(obj["loop"], bool):
        raise Refusal("bad_loop", "beats.script.loop")
    return texts


def check_beats(beats, edl, vocab: dict) -> dict:
    """Validate beats.json against the base list and the vocabulary. Returns {texts, mentions}, and `advice` (rows of `_advice`) when a creative choice goes past a
    default (more scenes or punches than the vocabulary's `limits.beats_max`, a second aside, a punch on an aside, a text over its `max`); raises Refusal
    only past a validity ceiling (BEATS_CEILING, PUNCHES_CEILING, the text ceiling) or for a malformed document."""
    advice = []
    closed(beats, BEATS_KEYS, "beats", BEATS_REQUIRED)
    if beats["schema_version"] != BEATS_SCHEMA_VERSION or not _num(beats["threshold"]) or not 0 < beats["threshold"] <= 1:
        raise Refusal("schema_version", "beats")
    index_set = {w["index"] for w in edl["words"]}
    texts, seen_ids, slot_ids_used = [], set(), set()
    total = 0
    for bucket in ("overlays", "layouts"):
        entries = beats[bucket]
        if not isinstance(entries, list):
            raise Refusal("not_list", "beats.%s" % bucket)
        for k, e in enumerate(entries):
            field = "beats.%s[%d]" % (bucket, k)
            total += 1
            closed(e, ENTRY_KEYS, field, ENTRY_REQUIRED)
            check_role_emphasis(e, vocab, field)
            if "block" in e and (not isinstance(e["block"], str) or not _blocks.NAME.fullmatch(e["block"])):
                raise Refusal("bad_block", field + ".block")
            if not isinstance(e["id"], str) or not ID.fullmatch(e["id"]) or e["id"] in seen_ids:
                raise Refusal("bad_id", field)
            seen_ids.add(e["id"])
            if not _int(e["beat"]) or e["beat"] < 1:
                raise Refusal("bad_beat", field)
            if e["preset"] not in vocab["presets"] or vocab["presets"][e["preset"]]["kind"] not in BUCKET_KINDS[bucket]:
                raise Refusal("bad_preset", field)
            clean = check_params(vocab, e["preset"], e["params"], field + ".params", _blocks.PARAM_TEXT_MAX, advice, e["id"])
            if clean != e["params"]:
                raise Refusal("text_not_clean", field + ".params")
            for name in slot_params(vocab, e["preset"]):
                if name in e["params"]:
                    slot_ids_used.add(e["params"][name])
            for name, value in e["params"].items():
                if isinstance(value, str):
                    texts.append((field + ".params." + name, value))
            if not _int(e["word_from"]) or not _int(e["word_to"]) or e["word_from"] > e["word_to"] \
                    or e["word_from"] not in index_set or e["word_to"] not in index_set:
                raise Refusal("bad_word_range", field)
            if not _num(e["score"]) or not 0 <= e["score"] <= 1:
                raise Refusal("bad_score", field)
    if total > BEATS_CEILING:
        raise Refusal("too_many_beats", "beats")
    if total > vocab["limits"]["beats_max"]:
        _advice.add(advice, "beats_over_default", total, vocab["limits"]["beats_max"])
    if not isinstance(beats["slots"], list):
        raise Refusal("not_list", "beats.slots")
    slot_seen = set()
    for k, s in enumerate(beats["slots"]):
        closed(s, SLOT_KEYS, "beats.slots[%d]" % k, SLOT_REQUIRED)
        if "lut_follow" in s and not isinstance(s["lut_follow"], bool):
            raise Refusal("bad_lut_follow", "beats.slots[%d].lut_follow" % k)
        if not isinstance(s["slot"], str) or not ID.fullmatch(s["slot"]) or s["slot"] in slot_seen:
            raise Refusal("bad_slot", "beats.slots[%d]" % k)
        slot_seen.add(s["slot"])
        clean_text(s["description"], vocab["limits"]["slot_description_max"], "beats.slots[%d].description" % k)
        texts.append(("beats.slots[%d].description" % k, s["description"]))
    if not slot_ids_used <= slot_seen:
        raise Refusal("slot_without_description", "beats.slots")
    for key in ("report", "fallbacks", "unmatched"):
        if not isinstance(beats[key], list):
            raise Refusal("not_list", "beats.%s" % key)
    for k, item in enumerate(beats["report"]):
        if isinstance(item, dict):
            check_role_emphasis(item, vocab, "beats.report[%d]" % k)
    if "script" in beats:
        texts.extend(check_script_object(beats["script"], vocab))
    check_punches(beats.get("punches", []), index_set, vocab, advice)
    check_effects(beats.get("effects", []), index_set)
    check_lut_grades(beats.get("lut_grades", []), index_set)
    if "transitions" in beats:
        check_transitions(beats["transitions"], index_set, {e["id"]: e["preset"] for e in beats["overlays"] + beats["layouts"]})
    if edl.get("audio"):
        check_audio_beats(edl["audio"], edl, beats, vocab)
    # the script checker's rules of an effect preset (`aside`), held again here: at most one in a video, and never with a punch on its beat
    effect_beats = [e["beat"] for e in beats["overlays"] if vocab["presets"][e["preset"]]["kind"] == "effect"]
    asides = [e["id"] for e in beats["overlays"] if e["beat"] in effect_beats]
    if len(effect_beats) > 1:
        for i in asides:
            _advice.add(advice, "aside_repeated", len(effect_beats), 1, i)
    for e in beats["overlays"]:
        if e["beat"] in effect_beats:
            punched = sum(1 for p in beats.get("punches", []) if p.get("beat") == e["beat"]) + (1 if e.get("emphasis") == "punch" else 0)
            if punched:
                _advice.add(advice, "aside_with_punch", punched, 0, e["id"])
    scan_texts(texts)
    return dict({"texts": texts, "mentions": mentions_of(texts)}, **({"advice": _advice.rows(advice)} if advice else {}))


def _word_span(e: dict, index_set: set, field: str) -> None:
    if not _int(e["word_from"]) or not _int(e["word_to"]) or e["word_from"] > e["word_to"] \
            or e["word_from"] not in index_set or e["word_to"] not in index_set:
        raise Refusal("bad_word_range", field)


def check_punches(punches, index_set: set, vocab: dict, advice=None) -> None:
    """The script's punches in beats.json: closed rows of a beat number, a word range of the edit list and a score, one per beat."""
    if not isinstance(punches, list):
        raise Refusal("not_list", "beats.punches")
    if len(punches) > PUNCHES_CEILING:
        raise Refusal("too_many_punches", "beats.punches")
    if len(punches) > vocab["limits"]["beats_max"] and advice is not None:
        _advice.add(advice, "punches_over_default", len(punches), vocab["limits"]["beats_max"])
    seen = set()
    for k, p in enumerate(punches):
        field = "beats.punches[%d]" % k
        closed(p, PUNCH_KEYS, field)
        if not _int(p["beat"]) or p["beat"] < 1 or p["beat"] in seen:
            raise Refusal("bad_beat", field)
        seen.add(p["beat"])
        _word_span(p, index_set, field)
        if not _num(p["score"]) or not 0 <= p["score"] <= 1:
            raise Refusal("bad_score", field)


def check_effects(effects, index_set: set) -> None:
    """The review effects in beats.json: at most EFFECTS_MAX, each a closed row of an id (`e1` to `e99`, once), a kind and a word range;
    two colour-layer grades (flash, dip, tint) never share a word (`effect_overlap`): they are drawn on one layer. Mono is a filter and may share."""
    if not isinstance(effects, list):
        raise Refusal("not_list", "beats.effects")
    if len(effects) > EFFECTS_MAX:
        raise Refusal("too_many_effects", "beats.effects")
    seen, grades = set(), []
    for k, e in enumerate(effects):
        field = "beats.effects[%d]" % k
        closed(e, EFFECT_KEYS, field)
        if not isinstance(e["id"], str) or not EFFECT_ID.fullmatch(e["id"]) or e["id"] in seen:
            raise Refusal("bad_id", field)
        seen.add(e["id"])
        if e["kind"] not in EFFECT_KINDS:
            raise Refusal("bad_effect", field)
        _word_span(e, index_set, field)
        if e["kind"] in GRADE_KINDS:
            if e["kind"] in OVERLAY_GRADES and any(g["kind"] in OVERLAY_GRADES and e["word_from"] <= g["word_to"]
                                                   and g["word_from"] <= e["word_to"] for g in grades):
                raise Refusal("effect_overlap", field)
            grades.append(e)


def check_lut_grade_config(data: dict) -> None:
    """The looks of the presets' `lut_grades` (VQ-P10a): only what the cube and the mask need (validity), the ranges of the registry's normaliser, which clamps where we
    refuse. A breach is `bad_lut_grade_config` naming `lut_grades.<path>`. Nothing here limits how many spans a video has, or where, or which look."""
    cfg = data.get("lut_grades") if isinstance(data, dict) else None

    def bad(path):
        return Refusal("bad_lut_grade_config", "lut_grades." + path if path else "lut_grades")

    def number(v, lo, hi):
        return _num(v) and lo <= v <= hi

    if not isinstance(cfg, dict):
        raise bad("")
    if not _int(cfg.get("lut_size")) or not 2 <= cfg["lut_size"] <= 256:
        raise bad("lut_size")
    picture = cfg.get("picture")
    if not isinstance(picture, dict) or set(picture) != {"seconds_max", "bytes_max"}:
        raise bad("picture")
    for key, top in (("seconds_max", 600), ("bytes_max", 1073741824)):
        if not _int(picture[key]) or not 1 <= picture[key] <= top:
            raise bad("picture." + key)
    looks = cfg.get("looks")
    if not isinstance(looks, dict) or not looks:
        raise bad("looks")
    for name, row in looks.items():
        path = "looks.%s" % name
        if not isinstance(name, str) or not _lut_grade.NAME.fullmatch(name):
            raise bad("looks")
        if not isinstance(row, dict) or set(row) not in ({"adjust", "intensity"}, {"adjust", "intensity", "vignette"}):
            raise bad(path)
        adjust = row["adjust"]
        if not isinstance(adjust, dict) or set(adjust) != set(_lut_grade.KEYS):
            raise bad(path + ".adjust")
        for key in _lut_grade.KEYS:
            lo, hi = LUT_ADJUST_RANGE.get(key, (-1, 1))
            if not number(adjust[key], lo, hi):
                raise bad("%s.adjust.%s" % (path, key))
        if not number(row["intensity"], 0, 1):
            raise bad(path + ".intensity")
        if "vignette" in row:
            vg = row["vignette"]
            if not isinstance(vg, dict) or set(vg) != {"amount", "feather", "midpoint"}:
                raise bad(path + ".vignette")
            for key in ("amount", "feather", "midpoint"):
                if not number(vg[key], 0, 1):
                    raise bad("%s.vignette.%s" % (path, key))


def check_lut_grades(rows, index_set: set) -> None:
    """The looks over words in beats.json (VQ-P10a): at most LUT_GRADES_MAX closed rows of an id (`g1` to `g99`, once), a look of the presets and a word range;
    two rows whose word ranges intersect are `lut_grade_overlap` (the later row is named): a frame has one look."""
    if not isinstance(rows, list):
        raise Refusal("not_list", "beats.lut_grades")
    if len(rows) > LUT_GRADES_MAX:
        raise Refusal("too_many_lut_grades", "beats.lut_grades")
    if not rows:
        return
    looks = None
    seen = set()
    for k, r in enumerate(rows):
        field = "beats.lut_grades[%d]" % k
        closed(r, LUT_GRADE_KEYS, field)
        if not isinstance(r["id"], str) or not LUT_GRADE_ID.fullmatch(r["id"]) or r["id"] in seen:
            raise Refusal("bad_id", field)
        seen.add(r["id"])
        _word_span(r, index_set, field)
        if looks is None:
            data = load_data()
            check_lut_grade_config(data)
            looks = data["lut_grades"]["looks"]
        if not isinstance(r["look"], str) or r["look"] not in looks:
            raise Refusal("bad_lut_grade", field + ".look")
    for k, r in enumerate(rows):
        if any(r["word_from"] <= o["word_to"] and o["word_from"] <= r["word_to"] for o in rows[:k]):
            raise Refusal("lut_grade_overlap", "beats.lut_grades[%d]" % k)


def check_transition_config(data: dict) -> None:
    """The defaults of `transitions.kinds` in the data file: only what a filter or the document needs (validity). A breach is `bad_transition_config` naming
    `transitions.<kind>.<key>`. Nothing here limits how many transitions a video has, or where."""
    cfg = data.get("transitions") if isinstance(data, dict) else None
    width = data["frame"]["width"]
    if not isinstance(cfg, dict) or not isinstance(cfg.get("kinds"), dict) or set(cfg["kinds"]) != set(FFMPEG_TRANSITIONS):
        raise Refusal("bad_transition_config", "transitions.kinds")
    for kind, row in cfg["kinds"].items():
        def bad(key):
            return Refusal("bad_transition_config", "transitions.%s.%s" % (kind, key))
        inten = row.get("intensity")
        if not isinstance(inten, list) or not inten or not all(_num(i) and i >= 0 for i in inten):
            raise bad("intensity")
        if not _int(row.get("lead")) or not 0 <= row["lead"] <= len(inten):
            raise bad("lead")
        top = max(inten)
        if kind == "glitch" and top > 2:
            raise bad("intensity")
        if kind == "dip" and top > 1:
            raise bad("intensity")
        if kind == "bloom":
            if not _int(row.get("threshold")) or not 0 <= row["threshold"] <= 255:
                raise bad("threshold")
            if not _num(row.get("sigma")) or not 0 <= row["sigma"] * top <= 1024:
                raise bad("sigma")
            if not _num(row.get("opacity")) or not 0 <= row["opacity"] * top <= 1:
                raise bad("opacity")
        if kind == "zoom_blur":
            if not _int(row.get("copies")) or not 2 <= row["copies"] <= 32767:
                raise bad("copies")
            if not _num(row.get("spread")) or not 1 <= 1 + row["spread"] * top <= ZOOM_MAX:
                raise bad("spread")
            if not _num(row.get("shift_px")) or not 0 <= row["shift_px"] * top <= width:
                raise bad("shift_px")
        if kind == "blur_to_card":
            if not _num(row.get("sigma")) or not 0 <= row["sigma"] * top <= 1024:
                raise bad("sigma")
            if not _num(row.get("darken")) or not 0 <= row["darken"] * top <= 1:
                raise bad("darken")


# ---------------------------------------------------------------- the sound mix (VQ-P5)

def _audio_number(v, key: str, field: str) -> None:
    lo, hi = AUDIO_RANGES[key]
    if not _num(v) or not lo <= v <= hi:
        raise Refusal("bad_audio", field)


def _audio_item(v, field: str) -> None:
    if not isinstance(v, str) or not AUDIO_ITEM.fullmatch(v):
        raise Refusal("bad_audio", field)


def check_audio(audio, edl: dict, index_set: set) -> None:
    """The edit list's `audio` section: a closed object whose every key is optional (`bed`, `sfx_by_event`, `sfx`, `sfx_off`, `loudness`), validity only (no count,
    length or density cap but the id format's 99 rows). A recording with no sound refuses it as `audio_without_sound`. Every other breach is `bad_audio` naming the
    field. What needs the beats file (a `beat` anchor, the default rows `sfx_off` names) is `check_audio_beats`."""
    field = "edl.audio"
    if not edl["source"]["has_audio"]:
        raise Refusal("audio_without_sound", field)
    closed(audio, AUDIO_KEYS, field, set())
    if "bed" in audio:
        bed = audio["bed"]
        closed(bed, AUDIO_BED_KEYS, field + ".bed", {"item"})
        _audio_item(bed["item"], field + ".bed.item")
        if "gain_db" in bed:
            _audio_number(bed["gain_db"], "gain_db", field + ".bed.gain_db")
        if "duck" in bed:
            closed(bed["duck"], AUDIO_DUCK_KEYS, field + ".bed.duck", set())
            for key, v in bed["duck"].items():
                _audio_number(v, key, "%s.bed.duck.%s" % (field, key))
        if "dropouts" in bed:
            d = bed["dropouts"]
            if d != "turns":
                if not isinstance(d, list) or len(d) > DROPOUTS_MAX or len(set(d)) != len(d) or not all(_int(i) and i in index_set for i in d):
                    raise Refusal("bad_audio", field + ".bed.dropouts")
    if "sfx_by_event" in audio:
        events = audio["sfx_by_event"]
        closed(events, set(SFX_EVENTS), field + ".sfx_by_event", set())
        for key, item in events.items():
            if item is not None:
                _audio_item(item, "%s.sfx_by_event.%s" % (field, key))
    rows = audio.get("sfx", [])
    if not isinstance(rows, list) or len(rows) > SFX_MAX:
        raise Refusal("bad_audio", field + ".sfx")
    seen = set()
    for k, row in enumerate(rows):
        f = "%s.sfx[%d]" % (field, k)
        closed(row, AUDIO_SFX_KEYS, f, {"id", "item"})
        if not isinstance(row["id"], str) or not SFX_ID.fullmatch(row["id"]) or row["id"] in seen:
            raise Refusal("bad_audio", f + ".id")
        seen.add(row["id"])
        _audio_item(row["item"], f + ".item")
        if ("word" in row) == ("beat" in row):
            raise Refusal("bad_audio", f)
        if "word" in row and (not _int(row["word"]) or row["word"] not in index_set):
            raise Refusal("bad_audio", f + ".word")
        if "beat" in row and not isinstance(row["beat"], str):
            raise Refusal("bad_audio", f + ".beat")
        if "gain_db" in row:
            _audio_number(row["gain_db"], "gain_db", f + ".gain_db")
    off = audio.get("sfx_off", [])
    if not isinstance(off, list) or len(off) > SFX_MAX or len(set(map(str, off))) != len(off) \
            or not all(isinstance(i, str) and SFX_OFF_ID.fullmatch(i) for i in off):
        raise Refusal("bad_audio", field + ".sfx_off")
    if "loudness" in audio:
        closed(audio["loudness"], AUDIO_LOUDNESS_KEYS, field + ".loudness", set())
        for key, v in audio["loudness"].items():
            _audio_number(v, key, "%s.loudness.%s" % (field, key))


def default_row_ids(edl: dict, beats: dict, vocab: dict) -> set:
    """The ids of the default effect rows the edit list and the beats could make: `cut-<k>` for each join k, `card-<id>` for each overlay beat that is not a
    keyword, `keyword-<id>` for each keyword beat, `transition-<id>` for each transition row, each only when `sfx_by_event` has an item for its event."""
    events = (edl.get("audio") or {}).get("sfx_by_event") or {}
    names = set()
    if events.get("cut"):
        names |= {"cut-%d" % k for k in range(1, len(edl["kept"]))}
    for e in beats["overlays"]:
        if vocab["presets"][e["preset"]]["kind"] == "overlay":
            event = "keyword" if e["preset"] == "keyword" else "card"
            if events.get(event):
                names.add("%s-%s" % (event, e["id"]))
    if events.get("transition"):
        names |= {"transition-%s" % t["id"] for t in beats.get("transitions") or []}
    return names


def check_audio_beats(audio: dict, edl: dict, beats: dict, vocab: dict) -> None:
    """The parts of the `audio` section that name something of the beats file: an effect's `beat` is the id of an overlay or layout entry, and each id of `sfx_off`
    is a default row that the edit list and the beats could make (`default_row_ids`). A breach is `bad_audio` naming the field. A beat or a row that the timeline
    then drops is not a refusal: its effect is not drawn and is reported."""
    ids = {e["id"] for e in beats["overlays"] + beats["layouts"]}
    for k, row in enumerate(audio.get("sfx", [])):
        if "beat" in row and row["beat"] not in ids:
            raise Refusal("bad_audio", "edl.audio.sfx[%d].beat" % k)
    known = default_row_ids(edl, beats, vocab)
    for k, i in enumerate(audio.get("sfx_off", [])):
        if i not in known:
            raise Refusal("bad_audio", "edl.audio.sfx_off[%d]" % k)


def check_audio_config(data: dict) -> None:
    """The defaults of `audio` in the data file: only what a filter needs (validity). A breach is `bad_audio_config` naming `audio.<key>`. Nothing here limits how many
    effects a video has, how loud its bed is or where an effect lands."""
    cfg = data.get("audio") if isinstance(data, dict) else None
    if not isinstance(cfg, dict):
        raise Refusal("bad_audio_config", "audio")

    def bad(key):
        return Refusal("bad_audio_config", "audio.%s" % key)

    for key in ("bed_gain_db", "sfx_gain_db"):
        if not _num(cfg.get(key)) or not -60 <= cfg[key] <= 12:
            raise bad(key)
    duck = cfg.get("duck")
    if not isinstance(duck, dict) or set(duck) != AUDIO_DUCK_KEYS:
        raise bad("duck")
    for key in AUDIO_DUCK_KEYS:
        lo, hi = AUDIO_RANGES[key]
        if not _num(duck[key]) or not lo <= duck[key] <= hi:
            raise bad("duck." + key)
    drop = cfg.get("dropout")
    if not isinstance(drop, dict) or set(drop) != {"fade_out_seconds", "fade_in_seconds", "ramp_seconds"} \
            or not all(_num(v) and 0 <= v <= 60 for v in drop.values()):
        raise bad("dropout")
    loud = cfg.get("loudness")
    if not isinstance(loud, dict) or set(loud) != {"integrated_lufs", "true_peak_db", "aac_margin_db", "lra"}:
        raise bad("loudness")
    for key in ("integrated_lufs", "true_peak_db"):
        lo, hi = AUDIO_RANGES[key]
        if not _num(loud[key]) or not lo <= loud[key] <= hi:
            raise bad("loudness." + key)
    if not _num(loud["aac_margin_db"]) or not 0 <= loud["aac_margin_db"] <= 6 or not _num(loud["lra"]) or not 1 <= loud["lra"] <= 50:
        raise bad("loudness")


def check_backdrop_config(data: dict) -> None:
    """The defaults of `backdrop.blur` in the data file: only what a filter needs (validity). A breach is `bad_backdrop_config` naming `backdrop.blur.<key>`.
    `sigma` is gblur's range (0 to 1024), `darken` a share (0 to 1), `saturation` 0 to 2 (every coefficient of the colour matrix then stays inside
    colorchannelmixer's range of -2 to 2). Nothing here limits how many blurred spans a video has, or how long, or what is in them."""
    cfg = data.get("backdrop") if isinstance(data, dict) else None
    blur = cfg.get("blur") if isinstance(cfg, dict) else None
    if not isinstance(blur, dict):
        raise Refusal("bad_backdrop_config", "backdrop.blur")
    for key, top in (("sigma", 1024), ("darken", 1), ("saturation", 2)):
        if not _num(blur.get(key)) or not 0 <= blur[key] <= top:
            raise Refusal("bad_backdrop_config", "backdrop.blur.%s" % key)


def resolve_blurs(entries: list, vocab: dict) -> list:
    """The blurred spans of the timeline (P4b): one row {id, start_frame, end_frame} for each kept beat (after the picture-wins and overlap passes, with its
    final frames) whose vocabulary preset declares a `backdrop` parameter and whose value, the beat's own or the preset's default, is `blur`. The speaker's
    shot is blurred, greyed and darkened over exactly those frames, at [base] (`_media.blur_stage`). Rows never overlap: there is one beat track."""
    rows = []
    for e in entries:
        spec = vocab["presets"][e["preset"]]["params"].get("backdrop")
        if spec is not None and e["params"].get("backdrop", spec.get("default")) == "blur":
            rows.append({"id": e["id"], "start_frame": e["start_frame"], "end_frame": e["end_frame"]})
    return rows


def check_transitions(rows, index_set: set, presets: dict) -> None:
    """The transitions in beats.json: at most TRANSITIONS_MAX, each a closed row of an id (`t1` to `t99`, once), a kind and exactly one anchor, a `word` (an
    index of the edit list's words) or a `beat` (the id of an overlay or layout entry). One transition to an anchor. A page kind (slide, zoom) is drawn
    by the cutaway page only: on a word, or on a beat whose preset is not `cutaway`, it is `transition_not_drawable`. `presets` maps each entry id to its preset."""
    if not isinstance(rows, list):
        raise Refusal("not_list", "beats.transitions")
    if len(rows) > TRANSITIONS_MAX:
        raise Refusal("too_many_transitions", "beats.transitions")
    seen, taken = set(), set()
    for k, t in enumerate(rows):
        field = "beats.transitions[%d]" % k
        closed(t, TRANSITION_KEYS, field, {"id", "kind"})
        if not isinstance(t["id"], str) or not TRANSITION_ID.fullmatch(t["id"]) or t["id"] in seen:
            raise Refusal("bad_id", field)
        seen.add(t["id"])
        if t["kind"] not in TRANSITION_KINDS or ("word" in t) == ("beat" in t):
            raise Refusal("bad_transition", field)
        if "word" in t:
            anchor = ("word", t["word"])
            if not _int(t["word"]) or t["word"] not in index_set:
                raise Refusal("bad_transition_anchor", field)
            if t["kind"] in PAGE_TRANSITIONS:
                raise Refusal("transition_not_drawable", field)
        else:
            anchor = ("beat", t["beat"])
            if not isinstance(t["beat"], str) or t["beat"] not in presets:
                raise Refusal("bad_transition_anchor", field)
            if t["kind"] in PAGE_TRANSITIONS and presets[t["beat"]] != "cutaway":
                raise Refusal("transition_not_drawable", field)
        if anchor in taken:
            raise Refusal("transition_anchor_taken", field)
        taken.add(anchor)
    if rows:
        check_transition_config(load_data())


# ---------------------------------------------------------------- the timeline

def match_text_word(words: list, w_from: int, w_to: int, text: str):
    """The index of the first word of the window that is like the first token of `text`, else None."""
    toks = norm_tokens(text)
    if not toks:
        return None
    for w in words:
        if w_from <= w["index"] <= w_to:
            for t in norm_tokens(w["text"]):
                if token_sim(toks[0], t) > 0:
                    return w["index"]
    return None


def range_table(edl: dict) -> list:
    """[(first output frame, last output frame + 1)] of each kept range."""
    table, pos = [], 0
    for a, b in edl["kept"]:
        table.append((pos, pos + b - a))
        pos += b - a
    return table


def _range_of(table: list, frame: int) -> int:
    for k, (first, last) in enumerate(table):
        if first <= frame < last:
            return k
    return len(table) - 1


def _frame_at(seconds: float, fps: int, n: int) -> int:
    """The frame a time falls on: whole frames, inside the video."""
    return min(max(0, int(round(seconds * fps))), n - 1)


def resolve_punches(edl: dict, beats: dict, data: dict, advice=None) -> tuple:
    """(rows, dropped): the script's punches and the review's punch effects as frame spans of the OUTPUT timeline, each inside one kept range.

    A punch spans its words, stretched to `punch.min_seconds` and cut at its range's end. Two punches in one range never
    overlap: the later one starts where the earlier one ends. One left with no frame is dropped (`punch_short`); one left under PUNCH_SHORT_SECONDS is drawn, with advice `punch_short` in `advice`. Its zoom is the range's
    own level at the punch's first frame times `punch.factor`, held for the span and capped at ZOOM_MAX; one that would not zoom in past
    the range's own level is dropped (`punch_capped`). A row: {id, start_frame, end_frame, range, zoom, face}, `face` the face box as the punch draws it."""
    fps, n = edl["fps"], edl["out_frames"]
    cfg, zoom_cfg = data["punch"], data["zoom"]
    by_index = {w["index"]: w for w in edl["words"]}
    table = range_table(edl)
    items = [("p%d" % p["beat"], p["word_from"], p["word_to"]) for p in beats.get("punches") or []]
    items += [(e["id"], e["word_from"], e["word_to"]) for e in beats.get("effects") or [] if e["kind"] == "punch"]
    spans = []
    for pid, w_from, w_to in items:
        sf = _frame_at(by_index[w_from]["start"], fps, n)
        k = _range_of(table, sf)
        ef = max(int(round(by_index[w_to]["end"] * fps)), sf + int(round(cfg["min_seconds"] * fps)))
        ef = min(ef, table[k][1])
        spans.append({"id": pid, "start_frame": sf, "end_frame": ef, "range": k})
    spans.sort(key=lambda r: (r["start_frame"], r["end_frame"], r["id"]))
    rows, dropped, floor = [], [], {}
    anchor = _media.anchor_point(edl["face_box"], edl["zoom"]["anchor_y"])
    w, h = data["frame"]["width"], data["frame"]["height"]
    for r in spans:
        k = r["range"]
        first, last = table[k]
        r["start_frame"] = max(r["start_frame"], floor.get(k, first))
        if r["end_frame"] - r["start_frame"] <= 0:
            dropped.append({"id": r["id"], "reason": "punch_short"})
            continue
        short = (r["end_frame"] - r["start_frame"]) / float(fps) < PUNCH_SHORT_SECONDS - 1e-9
        z0, z1 = _media.zoom_levels(edl["zoom"], k, last - first, fps)
        base = z0 + (z1 - z0) * (r["start_frame"] - first) / float(max(1, last - first - 1))
        zp = round(min(ZOOM_MAX, base * cfg["factor"]), 5)
        if zp <= base + 1e-9:
            dropped.append({"id": r["id"], "reason": "punch_capped"})
            continue
        if short and advice is not None:
            _advice.add(advice, "punch_short", (r["end_frame"] - r["start_frame"]) / float(fps), PUNCH_SHORT_SECONDS, r["id"])
        floor[k] = r["end_frame"]
        rows.append(dict(r, zoom=zp, face=_media.zoomed_box(edl["face_box"], zp, zp, anchor, w, h)))
    return rows, dropped


def resolve_grades(edl: dict, beats: dict, data: dict) -> tuple:
    """(rows, dropped): the review's flash, dip, mono and tint effects as frame spans of the OUTPUT timeline, each inside one kept range.

    A flash or a dip starts at the first frame of its first word and lasts one frame per alpha of `effects.flash_alphas` / `dip_alphas`, each alpha
    clamped to 0-1, cut at its range's end. Mono and tint span their words, at least `grade_min_seconds`, cut at the range's end. A flash, dip or tint that starts inside the one before it is dropped (`grade_overlap`):
    they share one colour layer. A row: {id, kind, start_frame, end_frame, range, alphas (flash, dip) or alpha (tint), color (tint)}."""
    fps, n = edl["fps"], edl["out_frames"]
    cfg = data["effects"]
    by_index = {w["index"]: w for w in edl["words"]}
    table = range_table(edl)
    rows, dropped = [], []
    for e in beats.get("effects") or []:
        kind = e["kind"]
        if kind not in GRADE_KINDS:
            continue
        sf = _frame_at(by_index[e["word_from"]]["start"], fps, n)
        k = _range_of(table, sf)
        row = {"id": e["id"], "kind": kind, "start_frame": sf, "range": k}
        if kind in ("flash", "dip"):
            alphas = [min(1.0, max(0.0, float(a))) for a in cfg[kind + "_alphas"]]
            row["end_frame"] = min(sf + len(alphas), table[k][1])
            row["alphas"] = alphas[:row["end_frame"] - sf]
        else:
            low = int(round(cfg["grade_min_seconds"] * fps))
            length = max(int(round(by_index[e["word_to"]]["end"] * fps)) - sf, low)
            row["end_frame"] = min(sf + length, table[k][1])
            if kind == "tint":
                row["alpha"] = min(1.0, max(0.0, float(cfg["tint_alpha"])))
                row["color"] = edl["theme"]["colors"]["accent"]
        if row["end_frame"] <= row["start_frame"]:
            dropped.append({"id": e["id"], "reason": "grade_short"})
            continue
        rows.append(row)
    rows.sort(key=lambda r: (r["start_frame"], r["end_frame"], r["id"]))
    kept, until = [], 0
    for r in rows:
        if r["kind"] in OVERLAY_GRADES:
            if r["start_frame"] < until:
                dropped.append({"id": r["id"], "reason": "grade_overlap"})
                continue
            until = r["end_frame"]
        kept.append(r)
    return kept, dropped


def resolve_lut_grades(edl: dict, beats: dict, data: dict) -> tuple:
    """(rows, dropped): the looks of the speaker's shot as frame spans of the OUTPUT timeline (VQ-P10a). A row: {id, look, start_frame, end_frame}; the rows are sorted,
    never overlap and lie inside [0, out_frames). The video's look (`edl.lut_grade`) fills every frame outside the spans, one row with the id `video` for each gap.

    A span (`beats.lut_grades`) starts on the frame its first word starts on, or on the cut when that word opens a kept range k >= 1, and never inside a word: it moves forward
    to the first frame that is not inside one (as a transition does), rather than being refused. It ends on the last frame of its last word, at least one frame after its start.
    When a span starts before the one before it ends, that one ends where this one starts, and a span left with no frame is dropped (`lut_grade_overlap`)."""
    fps, n = edl["fps"], edl["out_frames"]
    words = edl["words"]
    by_index = {w["index"]: w for w in words}
    table = range_table(edl)
    opens = {}
    for w in words:
        opens.setdefault(_range_of(table, _frame_at(w["start"], fps, n)), w["index"])
    spans, dropped = [], []
    for r in sorted(beats.get("lut_grades") or [], key=lambda x: int(x["id"][1:])):
        wf, wt = by_index[r["word_from"]], by_index[r["word_to"]]
        k = _range_of(table, _frame_at(wf["start"], fps, n))
        if k >= 1 and opens.get(k) == r["word_from"]:
            j = table[k][0]
        else:
            j = _frame_at(wf["start"], fps, n)
        while j < n - 1 and _inside_word(words, j, fps):
            j += 1
        spans.append({"id": r["id"], "look": r["look"], "start_frame": j, "end_frame": min(n, max(j + 1, int(round(wt["end"] * fps))))})
    spans.sort(key=lambda r: (r["start_frame"], int(r["id"][1:])))
    rows = []
    for r in spans:
        if rows and rows[-1]["end_frame"] > r["start_frame"]:
            rows[-1]["end_frame"] = r["start_frame"]
            if rows[-1]["end_frame"] <= rows[-1]["start_frame"]:
                dropped.append({"id": rows.pop()["id"], "reason": "lut_grade_overlap"})
        rows.append(r)
    video = (edl.get("lut_grade") or {}).get("look")
    if video is None:
        return rows, dropped
    out, at = [], 0
    for r in rows:
        if r["start_frame"] > at:
            out.append({"id": "video", "look": video, "start_frame": at, "end_frame": r["start_frame"]})
        out.append(r)
        at = r["end_frame"]
    if at < n:
        out.append({"id": "video", "look": video, "start_frame": at, "end_frame": n})
    return out, dropped


def followed_slots(beats: dict) -> set:
    """The ids of the slots whose row says `lut_follow: true`: their picture or clip is graded with the look of its beat (VQ-P10a)."""
    return {s["slot"] for s in beats.get("slots") or [] if s.get("lut_follow") is True}


def cutaway_looks(timeline: dict, followed: set, vocab: dict) -> dict:
    """{slot: {look, entry, start_frame, end_frame}} for each followed slot a kept entry draws (every picture or clip parameter of it, VQ-P10a): the look is the
    entry's majority look, the one most of the entry's frames carry, the look that comes first in the entry on a tie. An entry with no graded frame gives no row.
    A slot that two entries use takes the earlier entry's. One look for a picture or a clip, because it is one file."""
    rows = timeline.get("lut_grades") or []
    out = {}
    if not rows or not followed:
        return out
    for e in timeline["beats"]:
        names = [n for n in slot_params(vocab, e["preset"]) if n in e["params"] and e["params"][n] in followed]
        if not names:
            continue
        count, first = {}, {}
        for r in rows:
            lo, hi = max(r["start_frame"], e["start_frame"]), min(r["end_frame"], e["end_frame"])
            if hi > lo:
                count[r["look"]] = count.get(r["look"], 0) + hi - lo
                first.setdefault(r["look"], lo)
        if not count:
            continue
        look = min(count, key=lambda x: (-count[x], first[x]))
        for n in names:
            out.setdefault(e["params"][n], {"look": look, "entry": e["id"], "start_frame": e["start_frame"], "end_frame": e["end_frame"]})
    return out


def _inside_word(words: list, frame: int, fps: int) -> bool:
    """Whether output frame `frame` is inside a word: the half frame at each edge keeps the frame a word starts or ends on out of it (a frame exactly half a frame
    from an edge is outside: the nanosecond of slack is so that the float arithmetic of a time never decides it)."""
    t, half = frame / float(fps), 0.5 / fps + 1e-9
    return any(w["start"] + half < t < w["end"] - half for w in words)


def resolve_transitions(edl: dict, beats: dict, entries: list, data: dict) -> tuple:
    """(rows, dropped): the review's transitions as frame spans of the OUTPUT timeline. `entries` are the timeline's kept beats; a page kind (slide, zoom)
    sets `entry["transition"]` on its beat and an ffmpeg kind on a cutaway beat sets it to `cut`, so the page draws no motion under the effect.

    The anchor frame J: a `word` that opens a kept range k >= 1 is that range's first output frame (the cut), any other word is the frame it starts on; a
    `beat` is that entry's first frame (a beat the timeline dropped drops its row: `transition_beat_dropped`). A transition never starts inside a word (validity:
    a cut never clips speech): J moves forward to the first frame that is not inside one, and the lead frames inside a word are dropped from the front. The
    frames are the kind's `intensity` list from J - lead, cut at the video's start and end. A row that starts before the end of the one before it is dropped
    (`transition_overlap`). A row: {id, kind, start_frame, end_frame, frames: [[frame, intensity], ...], anchor: cut|word|beat} and, for blur_to_card, `color` (the theme's bg).
    A page kind has no frames: start_frame == end_frame, the beat's first."""
    rows_in = beats.get("transitions") or []
    if not rows_in:
        return [], []
    cfg = data["transitions"]["kinds"]
    fps, n = edl["fps"], edl["out_frames"]
    words = edl["words"]
    by_index = {w["index"]: w for w in words}
    table = range_table(edl)
    opens = {}
    for w in words:
        opens.setdefault(_range_of(table, _frame_at(w["start"], fps, n)), w["index"])
    by_id = {e["id"]: e for e in entries}
    spans, dropped, pages = [], [], []
    for t in sorted(rows_in, key=lambda r: int(r["id"][1:])):
        if "beat" in t:
            entry = by_id.get(t["beat"])
            if entry is None:
                dropped.append({"id": t["id"], "reason": "transition_beat_dropped"})
                continue
            if t["kind"] in PAGE_TRANSITIONS:
                pages.append((t, entry))
                continue
            j, anchor = entry["start_frame"], "beat"
        else:
            sf = _frame_at(by_index[t["word"]]["start"], fps, n)
            k = _range_of(table, sf)
            if k >= 1 and opens.get(k) == t["word"]:
                j, anchor, entry = table[k][0], "cut", None
            else:
                j, anchor, entry = sf, "word", None
        while j < n - 1 and _inside_word(words, j, fps):
            j += 1
        row = cfg[t["kind"]]
        first = j - row["lead"]
        cut = 0
        while first + cut < j and (first + cut < 0 or _inside_word(words, first + cut, fps)):
            cut += 1
        frames = [[first + i, float(v)] for i, v in enumerate(row["intensity"]) if i >= cut and 0 <= first + i < n]
        if not frames:
            dropped.append({"id": t["id"], "reason": "transition_overlap"})
            continue
        spans.append({"id": t["id"], "kind": t["kind"], "start_frame": frames[0][0], "end_frame": frames[-1][0] + 1, "frames": frames, "anchor": anchor, "beat": t.get("beat"),
                      "j": j})
    spans.sort(key=lambda r: (r["start_frame"], r["end_frame"], int(r["id"][1:])))
    kept, until = [], 0
    for r in spans:
        if r["start_frame"] < until:
            dropped.append({"id": r["id"], "reason": "transition_overlap"})
            continue
        until = r["end_frame"]
        beat = r.pop("beat")
        j = r.pop("j")
        if "audio" in edl:      # the frame an effect lands on (VQ-P5): only a list with an `audio` section has the key, any other timeline is what it was
            r["anchor_frame"] = j
        if beat is not None and by_id[beat]["preset"] == "cutaway":
            by_id[beat]["transition"] = "cut"
        if r["kind"] == "blur_to_card":
            r["color"] = edl["theme"]["colors"]["bg"]
        kept.append(r)
    for t, entry in pages:
        entry["transition"] = t["kind"]
        row = {"id": t["id"], "kind": t["kind"], "start_frame": entry["start_frame"], "end_frame": entry["start_frame"], "frames": [], "anchor": "beat"}
        if "audio" in edl:
            row["anchor_frame"] = entry["start_frame"]
        kept.append(row)
    kept.sort(key=lambda r: (r["start_frame"], r["end_frame"], int(r["id"][1:])))
    return kept, dropped


def resolve_asides(edl: dict, entries: list, vocab: dict, data: dict) -> tuple:
    """(grades, echoes) of the effect beats (`aside`) of the timeline, from their spans as the beat track left them (words, tail, cut by the next beat).

    The picture: one mono grade row per kept range the span touches, so the grey starts on the beat's first frame and stops on its last, a hard cut at
    each edge whatever the cuts between; drawn by the same rows as the review's mono (the ffmpeg graph).
    The sound: one echo row on the OUTPUT timeline, {id, start_frame, end_frame, in_gain, out_gain, delays, decays}, from `presets.<name>.echo` of the
    beat's `echo` value (the vocabulary's default when the beat has none)."""
    table, grades, echoes = range_table(edl), [], []
    for e in entries:
        if e.get("kind") != "effect":
            continue
        cfg = data["presets"][e["preset"]]
        for k, (first, last) in enumerate(table):
            a, b = max(e["start_frame"], first), min(e["end_frame"], last)
            if a < b:
                grades.append({"id": e["id"], "kind": "mono", "start_frame": a, "end_frame": b, "range": k})
        spec = vocab["presets"][e["preset"]]["params"].get("echo")
        if spec is not None and "echo" in cfg:
            value = e["params"].get("echo", spec.get("default"))
            row = cfg["echo"][value]
            echoes.append({"id": e["id"], "start_frame": e["start_frame"], "end_frame": e["end_frame"], "in_gain": row["in_gain"], "out_gain": row["out_gain"],
                           "delays": list(row["delays"]), "decays": list(row["decays"])})
    return grades, echoes


def resolve_audio(edl: dict, beats: dict, entries: list, transitions: list, data: dict) -> dict:
    """The sound mix on the OUTPUT timeline (VQ-P5): {bed, sfx, dropouts, loudness, dropped}. `entries` are the timeline's kept beats and `transitions` its
    drawn rows (each with `anchor_frame`, which `resolve_transitions` writes when the list has an `audio` section).

    sfx: one row {id, event, item, frame, gain_db} for each default row (an event that has an item in `sfx_by_event`: `cut-<k>` at the first frame of kept range
    k >= 1, `card-<beat id>` at each kept overlay beat's first frame unless it is a keyword, `keyword-<beat id>` at each kept keyword beat's, `transition-<id>`
    at each drawn transition's anchor frame), less the ids of `sfx_off`, plus the rows of `sfx` (a `word`: the frame its start falls on; a `beat`: that beat's
    first frame; a row whose beat the timeline dropped is not drawn and is in `dropped` as `sfx_beat_dropped`), by frame then id.
    dropouts: the bed's silences {start, end} in seconds of the output, flat from `fade_out_seconds` before to `fade_in_seconds` after the first word of each turn
    (`turns`: each change of a beat's `role` between consecutive kept beats that have one; or the listed word indices), cut at the video's ends, overlaps merged.
    bed: {item, gain_db, duck {depth_db, threshold_db, ratio, attack_ms, release_ms}} with the data file's defaults filled in, or None.
    loudness: {integrated_lufs, true_peak_db, aac_margin_db, lra}."""
    audio, cfg = edl["audio"], data["audio"]
    fps, n = edl["fps"], edl["out_frames"]
    by_index = {w["index"]: w for w in edl["words"]}
    table = range_table(edl)
    events = audio.get("sfx_by_event") or {}
    rows = []

    def add(ident, event, item, frame, gain):
        rows.append({"id": ident, "event": event, "item": item, "frame": min(max(0, frame), n - 1), "gain_db": gain})

    if events.get("cut"):
        for k in range(1, len(table)):
            add("cut-%d" % k, "cut", events["cut"], table[k][0], cfg["sfx_gain_db"])
    for e in entries:
        if e.get("kind") != "overlay":
            continue
        event = "keyword" if e["preset"] == "keyword" else "card"
        if events.get(event):
            add("%s-%s" % (event, e["id"]), event, events[event], e["start_frame"], cfg["sfx_gain_db"])
    if events.get("transition"):
        for t in transitions:
            add("transition-%s" % t["id"], "transition", events["transition"], t.get("anchor_frame", t["start_frame"]), cfg["sfx_gain_db"])
    off = set(audio.get("sfx_off", []))
    rows = [r for r in rows if r["id"] not in off]
    kept_by_id = {e["id"]: e for e in entries}
    dropped = []
    for row in audio.get("sfx", []):
        gain = row.get("gain_db", cfg["sfx_gain_db"])
        if "word" in row:
            add(row["id"], "word", row["item"], _frame_at(by_index[row["word"]]["start"], fps, n), gain)
        elif row["beat"] in kept_by_id:
            add(row["id"], "beat", row["item"], kept_by_id[row["beat"]]["start_frame"], gain)
        else:
            dropped.append({"id": row["id"], "reason": "sfx_beat_dropped"})
    rows.sort(key=lambda r: (r["frame"], r["id"]))
    bed, dropouts = None, []
    if audio.get("bed"):
        b = audio["bed"]
        bed = {"item": b["item"], "gain_db": b.get("gain_db", cfg["bed_gain_db"]), "duck": dict(cfg["duck"], **(b.get("duck") or {}))}
        spec = b.get("dropouts", "turns")
        if spec == "turns":
            starts, previous = [], None
            for e in entries:
                if not e.get("role"):
                    continue
                if previous is not None and e["role"] != previous:
                    starts.append(by_index[e["word_from"]]["start"])
                previous = e["role"]
        else:
            starts = [by_index[i]["start"] for i in spec]
        total = n / float(fps)
        windows = sorted((max(0.0, t - cfg["dropout"]["fade_out_seconds"]), min(total, t + cfg["dropout"]["fade_in_seconds"])) for t in starts)
        for a, z in windows:
            if z <= a:
                continue
            if dropouts and a <= dropouts[-1]["end"] + 2 * cfg["dropout"]["ramp_seconds"]:      # two silences whose ramps would touch are one
                dropouts[-1]["end"] = max(dropouts[-1]["end"], z)
            else:
                dropouts.append({"start": a, "end": z})
    return {"bed": bed, "sfx": rows, "dropouts": dropouts, "loudness": dict(cfg["loudness"], **(audio.get("loudness") or {})), "dropped": dropped}


def range_effects(edl: dict, timeline: dict) -> dict:
    """{k: {first, frames, punches: [(a, b, zoom)], grades: [{kind, a, b, alphas, alpha, color}]}} for each kept range number k that a punch or a grade
    touches, in the RANGE's own frame index (a to b, b excluded). The ffmpeg engine's graph draws from this one table. {} when the timeline has no punch and no grade."""
    table, out = range_table(edl), {}

    def slot(k):
        first, last = table[k]
        return out.setdefault(k, {"first": first, "frames": last - first, "punches": [], "grades": []})

    for p in timeline.get("punches") or []:
        first = table[p["range"]][0]
        slot(p["range"])["punches"].append((p["start_frame"] - first, p["end_frame"] - first, p["zoom"]))
    for g in timeline.get("grades") or []:
        first = table[g["range"]][0]
        slot(g["range"])["grades"].append({"kind": g["kind"], "a": g["start_frame"] - first, "b": g["end_frame"] - first, "alphas": g.get("alphas"),
                                           "alpha": g.get("alpha"), "color": g.get("color")})
    return out


def classify_slots(beats: dict, timeline: dict, vocab: dict, slots) -> tuple:
    """(used, dropped_only) for the asset slots handed to a render (V9b-3d). `used` is every slot a beat the timeline kept uses; `dropped_only` is each of `slots`
    that no kept beat uses and a beat the timeline dropped does: its picture is not loaded, not drawn and is reported as `assets_dropped`. A slot of `slots`
    that no beat of `beats` uses at all is in neither (the caller refuses it as `asset_unused`)."""
    names = lambda e: [n for n in slot_params(vocab, e["preset"]) if n in e["params"]]
    used = {e["params"][n] for e in timeline["beats"] for n in names(e)}
    lost = set(timeline["dropped"])
    gone = {e["params"][n] for e in beats["overlays"] + beats["layouts"] if e["id"] in lost for n in names(e)}
    return used, (gone - used) & set(slots)


def resolve_timeline(edl: dict, beats: dict, vocab: dict, data: dict) -> dict:
    """Frame ranges on the output timeline: {captions, beats, dropped, punches, grades, echoes, effects_dropped}.

    A beat starts at its first word and ends `tail` after its last, within the preset's minimum and maximum duration
    and the video's end (a keyword starts at the word that matches its text, when one does). A beat whose words are
    on either side of a cut is one continuous range of OUTPUT frames: the cut part is not on the timeline at all.
    One beat track, and a picture wins (V9b-3e): a picture beat (a layout with an asset slot in its params) keeps its own
    range against every text beat (an overlay, or a layout with no slot) it overlaps. A text beat that starts before the
    picture ends where the picture starts; one that starts inside it starts where the picture ends; one left with no frame
    is dropped and reported (`dropped` and a {id, reason: under_picture} row of `dropped_reasons`), and one whose
    kept side is shorter than its preset's `min_duration` is kept with advice `beat_shorter_than_default` while at least 1 frame is left; one that spans a picture keeps the
    longer side (the earlier on a tie). Then, among what is left, where two beats overlap the earlier one ends
    where the later one starts, and one that is left with no frame is dropped and reported (`overlap`)."""
    advice = []
    fps, n = edl["fps"], edl["out_frames"]
    by_index = {w["index"]: w for w in edl["words"]}
    entries = []
    picture_ids = {e["id"] for e in beats["layouts"] if any(n in e["params"] for n in slot_params(vocab, e["preset"]))}
    for e in beats["overlays"] + beats["layouts"]:
        cfg = data["presets"][e["preset"]]
        start = by_index[e["word_from"]]["start"]
        end = by_index[e["word_to"]]["end"] + cfg["tail"]
        if cfg["anchor"] == "match_text" and "text" in e["params"]:
            i = match_text_word(edl["words"], e["word_from"], e["word_to"], e["params"]["text"])
            if i is not None:
                start = max(start, by_index[i]["start"] - 0.05)
        end = max(end, start + cfg["min_duration"])
        if cfg["max_duration"]:
            end = min(end, start + cfg["max_duration"])
        sf = int(round(start * fps))
        ef = min(max(sf + 1, int(round(end * fps))), n)
        entries.append(dict(e, kind=vocab["presets"][e["preset"]]["kind"], start_frame=sf, end_frame=ef))
    entries.sort(key=lambda x: (x["start_frame"], x["end_frame"]))
    pictures = [e for e in entries if e["id"] in picture_ids]
    under = []
    for t in entries:
        if t["id"] in picture_ids:
            continue
        hit = [p for p in pictures if t["start_frame"] < p["end_frame"] and t["end_frame"] > p["start_frame"]]
        if not hit:
            continue
        lo, hi = min(p["start_frame"] for p in hit), max(p["end_frame"] for p in hit)
        s0, e0 = t["start_frame"], t["end_frame"]
        before = (lo - s0) if s0 < lo else 0
        after = (e0 - hi) if e0 > hi else 0
        least = max(1, int(round(data["presets"][t["preset"]]["min_duration"] * fps)))
        if max(before, after) < 1:                        # nothing left: dropped. Less than the preset's minimum is drawn, with advice
            under.append(t["id"])
            continue
        if max(before, after) < least:
            _advice.add(advice, "beat_shorter_than_default", max(before, after) / float(fps), data["presets"][t["preset"]]["min_duration"], t["id"])
        if before >= after:
            t["end_frame"], t["clipped"] = lo, True
        else:
            t["start_frame"], t["clipped"] = hi, True
    entries = [e for e in entries if e["id"] not in under]
    entries.sort(key=lambda x: (x["start_frame"], x["end_frame"]))
    for cur, nxt in zip(entries, entries[1:]):
        if cur["end_frame"] > nxt["start_frame"]:
            cur["end_frame"] = nxt["start_frame"]
            cur["clipped"] = True
    overlapped = [e["id"] for e in entries if e["end_frame"] <= e["start_frame"]]
    dropped = under + overlapped
    entries = [e for e in entries if e["id"] not in dropped]
    punches, punches_dropped = resolve_punches(edl, beats, data, advice)
    grades, grades_dropped = resolve_grades(edl, beats, data)
    aside_grades, echoes = resolve_asides(edl, entries, vocab, data)      # an aside's grey is a mono grade over its beat; its echo is a row of its own
    if aside_grades:
        grades = sorted(grades + aside_grades, key=lambda r: (r["start_frame"], r["end_frame"], r["id"]))
    transitions, transitions_dropped = resolve_transitions(edl, beats, entries, data)
    blurs = resolve_blurs(entries, vocab)
    if blurs:
        check_backdrop_config(data)
    lut_rows, lut_dropped = [], []
    if "lut_grade" in edl or beats.get("lut_grades"):      # the looks (VQ-P10a): only a list with a look has the key, any other timeline is what it was
        check_lut_grade_config(data)
        lut_rows, lut_dropped = resolve_lut_grades(edl, beats, data)
    mix = None
    if "audio" in edl or (edl.get("source") or {}).get("has_audio"):
        check_audio_config(data)
    if "audio" in edl:      # the sound mix (VQ-P5): only a list with an `audio` section has the key, any other timeline is what it was
        mix = resolve_audio(edl, beats, entries, transitions, data)
        transitions_dropped = transitions_dropped + mix["dropped"]
    for e in entries:
        e["face"] = span_face(edl, data, e["start_frame"], e["end_frame"], punches)
    cap = data["caption"]
    times = []
    for k, (a, b) in enumerate(edl["captions"]["chunks"]):
        start, word_end = by_index[a]["start"], by_index[b]["end"]
        end = word_end + cap["hold"]
        if k + 1 < len(edl["captions"]["chunks"]):
            nxt = by_index[edl["captions"]["chunks"][k + 1][0]]["start"]
            end = nxt if nxt - word_end <= 0.4 else min(end, nxt)
        times.append((start, min(end, n / fps)))
    captions = []
    for (a, b), (s, e) in zip(edl["captions"]["chunks"], times):
        sf = int(round(s * fps))
        ef = min(max(sf + 1, int(round(e * fps))), n)
        if ef <= sf:
            continue
        captions.append({"word_from": a, "word_to": b, "start_frame": sf, "end_frame": ef, "face": span_face(edl, data, sf, ef, punches)})
    out = {"captions": captions, "beats": entries, "dropped": dropped, "punches": punches, "grades": grades, "echoes": echoes,
           "effects_dropped": sorted(punches_dropped + grades_dropped + transitions_dropped + lut_dropped, key=lambda r: r["id"])}
    if transitions:  # only a timeline with a transition has the key: any other is what it always was (S2)
        out["transitions"] = transitions
    if blurs:        # only a timeline with a blurred span has the key (P4b): any other is what it always was (S2)
        out["blurs"] = blurs
    if lut_rows:     # only a timeline with a look has the key (VQ-P10a)
        out["lut_grades"] = lut_rows
    if mix is not None:
        out["audio"] = mix
    if advice:       # only a timeline with a choice past a default has the key: any other is what it always was
        out["advice"] = _advice.rows(advice)
    if dropped:      # every id of `dropped` has one reason row (V9b-3f); the layout passes add theirs (`pip_no_room`, `split_no_room`)
        out["dropped_reasons"] = [{"id": i, "reason": "under_picture"} for i in under] + [{"id": i, "reason": "overlap"} for i in overlapped]
    return out
