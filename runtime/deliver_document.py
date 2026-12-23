#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The document of a delivery, and nothing that delivers: what the step kind `media` builds and the effect kind `deliver` approves. Pure: it
reads no file, opens no store and calls no provider, so the step kind imports it and not the effect module (limit L30's structure, as
runtime/publish_document.py is for `publish`). The effect module (runtime/effect_deliver.py, a later package) is the only code that marks a
render delivered, through runtime/media.py `mark_delivered`.

The document, every key present: `effect` ("deliver"), `version` (1), `task` (the step task that prepared it), `recording` (the store's id,
16 hex characters), `platform`, `post` (the post's file under docs/marketing/content/), `video` (`name` `render-<12 hex>.mp4` equal to the
first 12 characters of its `sha256`, `size`, `duration_ms`), `cover` (null, or `name` `cover-<12 hex>.png`, `sha256`, `size`), `verify`
(`passed`, true, and the `platform` the renderer's check ran for), `blocks` (animation blocks the render mounted: `{id, sha256}`, sorted by id,
at most 64; empty until the block catalogue fills them) and `preview` (null, or `{sha256, size, from_sha256}`; the preview of the render a
messaging card carries, `from_sha256` equal to `video.sha256`: the render itself when it is at most `PREVIEW_MAX_BYTES` (15 MiB), else the copy the
renderer's `preview` verb made (`preview_name` names its file), else null).

Three keys are present only when the video uses licensed or found pictures (V9b-3a, so a video with none keeps the document and the hash it always had): `assets` (one
`{slot, sha256, source, item, licence}` per picture the render drew, sorted by slot, at most 12: the normalised PNG's hash, the library, the item's id and the licence id),
`web` (one `{slot, sha256, page_host, page_sha256}` per asset whose licence nobody checked: the host of its source page and the sha256 of the page's address, never the address,
since a decision's body holds no tool output) and `credits` (the credit lines the licences ask for, which the delivery and the caption carry, at most 12 lines of 600
characters).

Two more keys are present only when the video has sounds (VQ-P5-2, so a video with none keeps the document and the hash it always had): `audio` (one `{id, kind, sha256, source, licence}`
per library item the render mixed, `kind` `music` or `sfx`, sorted by id, at most 100: the file's hash, where it came from and the licence the person stated, as the render recorded them) and
`audio_drawn` (what the renderer says it drew: `sfx` the number of effects placed, `dropouts` the number of silences of the bed, `loudness` `{integrated_lufs, true_peak_db}`; absent when it said
nothing). The body and the card say the counts, the target loudness, the loudness measured before the master with its mode, and how many sounds there are with the sha256 of their rows (as for
the credits), and never an id or a licence: the person's own words stay on this computer's page, where `video-credits` gives them (`sounds`, one line per sound drawn, kept as long as the credits
record, a year, and not only as long as the render's own record), and the interface draws them as text; a messaging card never has them, because a messaging card is the body's English lines and a card that is not the body is hidden.

Two more keys, beside `audio` and only when they hold something (VQ-P5-3b, so a video whose sounds are the person's own or CC0 keeps the document and the hash it had): `audio_credits`
(`{count, sha256}`: how many sounds need a credit, from a CC BY licence, and the sha256 of the list of lines; the text is never in the document, as for a picture) and `audio_warnings` (one
`{source, text}` per source a sound came from whose data file carries a warning, sorted by source: the warning's own sentence, which the body and the card carry once per source).

`check` refuses any other key or type and never echoes content: its `ValueError` names a field. `on_cards` is decision 14: a messaging card may
approve a delivery only when the preview it carries was made from this render. With no preview it is always False.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import re

WORD = "deliver"
VERSION = 1
KEYS = ("blocks", "cover", "effect", "platform", "post", "preview", "recording", "task", "verify", "version", "video")
OPTIONAL_KEYS = ("advice", "assets", "audio", "audio_credits", "audio_drawn", "audio_sha256", "audio_warnings", "credits", "left_out", "scan", "web")      # V9b-3a: present only when the video uses pictures from the media set; `left_out` (V9b-3f) only when the render left something out; `advice` (video P0b) only when an edit went past a default
LEFT_OUT_MAX = 396      # = captions.EFFECTS_MAX + captions.TRANSITIONS_MAX + 2 × captions.BEATS_CEILING (a test compares)
LEFT_OUT_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
# V9b-3f: what the render left out of the video, as closed words. A row is {id, kind, reason}; the words below are the English body's, and each pair is a phrase key
# `CARD_VIDEO_LEFT_OUT_<KIND>_<REASON>` of runtime/phrases_parts/v9b-3f.*.json and p1.*.json (a test compares them), so a phone says it in the project's language.
LEFT_OUT_KIND_WORDS = {"text": "text highlight", "picture": "picture", "effect": "effect"}
LEFT_OUT_BEAT_REASON_WORDS = {"overlap": "another scene starts at the same time", "under_picture": "a picture covers it",
                              "pip_no_room": "no room beside the face", "split_no_room": "no room beside the face"}
LEFT_OUT_EFFECT_REASON_WORDS = {"punch_short": "the zoom is too short", "punch_capped": "the zoom would not get any closer than the shot already is",
                                "grade_short": "the colour change is too short", "grade_overlap": "another colour change covers it", "lut_grade_overlap": "another look covers it",
                                "transition_overlap": "another transition covers it", "transition_beat_dropped": "the scene it opened was left out",
                                "sfx_beat_dropped": "the scene it was placed on was left out"}
# Video P0b: where an edit went past a default, as rows {code, value, default, count, ids?} of the renderer's closed codes (providers/renderer/_advice.py CODES; a test compares).
# The container returns the code and the numbers and never the sentence: these are the English sentences (`{value}` and `{default}` formatted by `advice_number`, `{count}` an
# integer), and each code is a phrase key `CARD_VIDEO_ADVICE_<CODE>` of runtime/phrases_parts/p0b.*.json (a test compares them), so a phone says it in the project's language.
ADVICE_MAX = 24
ADVICE_IDS_MAX = 12
ADVICE_WORDS = {
    "card_room_small": "Cards have {value} px above the face, less than the usual {default} px, so they may cover the face.",
    "caption_room_small": "Captions have {value} px below the face, less than the usual {default} px, so they may cover the face.",
    "caption_below_line": "Captions reach {value} px, below the usual line at {default} px, where the app's buttons may cover them.",
    "drawn_below_line": "An animation draws below its line on {value} frames ({count} times).",
    "block_not_drawn": "An animation drew nothing for {value} frames ({count} times).",
    "caption_not_drawn": "A caption drew no words for {value} frames ({count} times).",
    "face_pixels_changed": "Something drawn changes the face: {value} dB against the usual check of {default} dB.",
    "beats_over_default": "The video has {value} scenes, more than the usual {default}.",
    "punches_over_default": "The script has {value} zoom punches, more than the usual {default}.",
    "aside_repeated": "The video has {value} asides, more than the usual {default}.",
    "aside_with_punch": "{value} zoom punches fall on an aside, which usually has none.",
    "text_over_default": "A text has {value} characters, more than the {default} its animation was made for; it may be cut or shrink.",
    "beat_shorter_than_default": "A scene shows for {value} s, less than its usual {default} s, because a picture covers the rest.",
    "punch_short": "A zoom punch lasts {value} s, less than the usual {default} s.",
    "pip_card_over_face": "A picture card has {value} px below the face, less than the usual {default} px, so it is drawn over the face.",
    "lut_picture_profile": "{count} pictures carry a colour profile the look does not convert, so their colours may differ from the video's.",
    "split_band_over_face": "A split leaves {value} px of caption band clear of the face, less than the usual {default} px, so the captions go over it.",
}
# VQ-P9b-2: what a scan of the finished render read that the edit did not draw (runtime/step_media.py `_scan`, the file `render-scan.json`). The document carries COUNTS AND KINDS ONLY: no
# line, host or scheme read from a frame is ever in the document, its body or its card, because the body is what a messaging card says (runtime/messaging_cards.py). The rows themselves
# are shown on this computer's page by `scan_view`, from the file, quoted and marked "read automatically, not checked". `scan` is present only when there is something to say.
SCAN_REASONS = ("scan_failed", "scan_timeout", "image_not_built")      # = runtime/step_media.py SCAN_REASONS
SCAN_COUNT_MAX = 99
SCAN_KEYS = ("partial", "qr_action", "qr_link", "qr_text", "qr_unreadable", "reason", "status", "texts")
SCAN_WORDS = {      # each key is a phrase key `CARD_VIDEO_RENDER_SCAN_<KEY>` of runtime/phrases_parts/vq-p9b-2.*.json (a test compares them)
    "found": "Read automatically in the video, not drawn by the edit: {texts} text lines and {qr} QR codes. Open the video's card to see them.",
    "kinds": "QR codes by kind: links {link}, actions {action}, text {text}, not readable {unreadable}.",
    "partial": "The reading of the video stopped before its end.",
    "not_checked_scan_failed": "The video was not checked for text and QR codes the edit did not draw: the reading failed.",
    "not_checked_scan_timeout": "The video was not checked for text and QR codes the edit did not draw: the reading took too long.",
    "not_checked_image_not_built": "The video was not checked for text and QR codes the edit did not draw: the reader is not set up yet.",
}
SCAN_ROW_WORDS = {      # the rows of this computer's page, each a phrase key `VID_SCAN_RENDER_<KEY>` (a test compares them)
    "text": "Text read automatically, not checked: \"{line}\" at {time}",
    "qr_link": "QR code with a link to {host}, at {time}",
    "qr_link_no_host": "QR code with a link, at {time}",
    "qr_action": "QR code that starts an action ({scheme}), at {time}",
    "qr_text": "QR code that holds a text code, at {time}",
    "qr_unreadable": "A QR code was found that could not be read.",
}


def scan_summary(scan) -> dict:
    """The counts and kinds of a `render-scan.json` (already cleaned by runtime/step_media.py), or None when there is nothing to say (a checked scan that found nothing and did not stop early)."""
    if not isinstance(scan, dict):
        return None
    if scan.get("status") == "not_checked":
        return {"status": "not_checked", "reason": scan.get("reason"), "partial": False, "texts": 0, "qr_link": 0, "qr_action": 0, "qr_text": 0, "qr_unreadable": 0}
    qr = scan.get("qr") or []
    found = {"status": "checked", "reason": None, "partial": scan.get("partial") is True, "texts": min(len(scan.get("lines") or []), SCAN_COUNT_MAX),
             **{"qr_" + k: min(sum(1 for q in qr if q.get("kind") == k), SCAN_COUNT_MAX) for k in ("link", "action", "text")},
             "qr_unreadable": 1 if "qr_unreadable" in (scan.get("codes") or []) else 0}
    return found if (found["partial"] or found["texts"] or found["qr_link"] or found["qr_action"] or found["qr_text"] or found["qr_unreadable"]) else None


def _check_scan(doc: dict) -> None:
    """`scan`, present only when it holds something: {status, reason, partial, texts, qr_link, qr_action, qr_text, qr_unreadable}, the counts integers of 0 to SCAN_COUNT_MAX."""
    if "scan" not in doc:
        return
    scan = doc["scan"]
    _keys(scan, SCAN_KEYS, "scan")
    if scan["status"] not in ("checked", "not_checked") or type(scan["partial"]) is not bool:
        raise ValueError("scan.status")
    if (scan["reason"] is None) != (scan["status"] == "checked") or (scan["reason"] is not None and scan["reason"] not in SCAN_REASONS):
        raise ValueError("scan.reason")
    for key in ("texts", "qr_link", "qr_action", "qr_text", "qr_unreadable"):
        if type(scan[key]) is not int or not 0 <= scan[key] <= SCAN_COUNT_MAX:
            raise ValueError("scan." + key)
    if scan["status"] == "not_checked" and (scan["partial"] or any(scan[k] for k in ("texts", "qr_link", "qr_action", "qr_text", "qr_unreadable"))):
        raise ValueError("scan")


def scan_qr_total(scan: dict) -> int:
    return scan["qr_link"] + scan["qr_action"] + scan["qr_text"]


def scan_lines(doc: dict) -> list:
    """The card lines of the scan, as [key, {field: text}]: counts and kinds, never a read line, host or scheme. None for a document with no `scan`."""
    scan = doc.get("scan")
    if not scan:
        return []
    if scan["status"] == "not_checked":
        return [["CARD_VIDEO_RENDER_SCAN_NOT_CHECKED_" + scan["reason"].upper(), {}]]
    lines = []
    qr = scan_qr_total(scan)
    if scan["texts"] or qr:
        lines.append(["CARD_VIDEO_RENDER_SCAN_FOUND", {"texts": str(scan["texts"]), "qr": str(qr)}])
    if qr or scan["qr_unreadable"]:
        lines.append(["CARD_VIDEO_RENDER_SCAN_KINDS", {"link": str(scan["qr_link"]), "action": str(scan["qr_action"]), "text": str(scan["qr_text"]), "unreadable": str(scan["qr_unreadable"])}])
    if scan["partial"]:
        lines.append(["CARD_VIDEO_RENDER_SCAN_PARTIAL", {}])
    return lines


def scan_sentences(doc: dict) -> list:
    """The English sentences of `scan_lines`, which the body holds line for line."""
    out = []
    for key, fields in scan_lines(doc):
        word = key[len("CARD_VIDEO_RENDER_SCAN_"):].lower()
        out.append(SCAN_WORDS[word].format(**fields))
    return out


def scan_time(frame, fps) -> str:
    """A frame as m:ss at the render's frame rate."""
    seconds = int(frame // fps) if isinstance(fps, int) and fps > 0 and type(frame) is int and frame >= 0 else 0
    return "%d:%02d" % (seconds // 60, seconds % 60)


def scan_view(scan, say=None) -> list:
    """What this computer's page lists of a scan, one sentence each: a text line quoted and marked "read automatically, not checked" with its time, a QR code by its host (a link),
    its scheme (an action) or "a text code", a "not checked" scan by its reason in plain words. `scan` is the file `render-scan.json` after the step cleaned it; `say(key, **fields)` says a
    phrase key of this module (the page's language), the English sentence by default. Never used on a messaging card."""
    if not isinstance(scan, dict):
        return []
    say = say or (lambda key, **fields: (SCAN_WORDS if key.startswith("CARD_VIDEO_RENDER_SCAN_") else SCAN_ROW_WORDS)[key.lower().replace("card_video_render_scan_", "").replace("vid_scan_render_", "")].format(**fields))
    if scan.get("status") == "not_checked":
        return [say("CARD_VIDEO_RENDER_SCAN_NOT_CHECKED_" + str(scan.get("reason")).upper())] if scan.get("reason") in SCAN_REASONS else []
    fps = scan.get("fps")
    rows = [say("VID_SCAN_RENDER_TEXT", line=row["line"], time=scan_time(row["first_frame"], fps)) for row in scan.get("lines") or []]
    for q in scan.get("qr") or []:
        when = scan_time(q["first_frame"], fps)
        if q["kind"] == "link":
            rows.append(say("VID_SCAN_RENDER_QR_LINK", host=q["host"], time=when) if q.get("host") else say("VID_SCAN_RENDER_QR_LINK_NO_HOST", time=when))
        elif q["kind"] == "action":
            rows.append(say("VID_SCAN_RENDER_QR_ACTION", scheme=q.get("scheme") or "", time=when))
        else:
            rows.append(say("VID_SCAN_RENDER_QR_TEXT", time=when))
    if "qr_unreadable" in (scan.get("codes") or []):
        rows.append(say("VID_SCAN_RENDER_QR_UNREADABLE"))
    if scan.get("partial"):
        rows.append(say("CARD_VIDEO_RENDER_SCAN_PARTIAL"))
    return rows


# VQ-P5-2: the sounds of a video. The document holds each item's id, kind, hash, source and the person's licence words; the body and the card hold counts and the loudness only. Each key is a
# phrase key `CARD_VIDEO_AUDIO_<KEY>` of runtime/phrases_parts/vq-p5-2.*.json (a test compares them).
AUDIO_MAX = 100
AUDIO_KINDS = ("music", "sfx")
AUDIO_ID = re.compile(r"[a-z0-9-]{1,32}")
AUDIO_SOURCE = re.compile(r"[a-z][a-z0-9-]{0,31}")
AUDIO_LICENCE_MAX = 120
AUDIO_WARNING_MAX = 200      # = runtime/media_stock.py WARNING_MAX (a test compares)
AUDIO_COUNT_MAX = 100000
AUDIO_MODES = ("linear", "limited", "dynamic", "silent")      # = audio_set.LOUDNESS_MODES (a test compares); this module imports nothing of the repository


def _finite(value) -> bool:
    return type(value) in (int, float) and value == value and abs(value) <= 1000


def _measured_ok(value) -> bool:
    """The renderer's `loudness_measured` in its closed shape: `mode` always; `input_i` and `input_tp` exactly when the mode is not `silent`; `limiter` {gain_db, limit_db} optional and only for
    `limited` or `dynamic`. The same rule as audio_set.check_measured, which a test compares with this one."""
    if not isinstance(value, dict) or not set(value) <= {"mode", "input_i", "input_tp", "limiter"} or value.get("mode") not in AUDIO_MODES:
        return False
    silent = value["mode"] == "silent"
    if silent == ("input_i" in value) or silent == ("input_tp" in value):
        return False
    if any(k in value and not _finite(value[k]) for k in ("input_i", "input_tp")):
        return False
    if "limiter" in value:
        lim = value["limiter"]
        return value["mode"] in ("limited", "dynamic") and isinstance(lim, dict) and set(lim) == {"gain_db", "limit_db"} and all(_finite(v) for v in lim.values())
    return True


AUDIO_WORDS = {"counts": "Sound: {music} music, {effects} effects", "loudness": "Volume asked for: {lufs}, highest peak {peak}",
               "measured_linear": "Volume measured before the final adjustment: {lufs}, peak {peak}; the adjustment raised or lowered the whole sound equally",
               "measured_limited": "Volume measured before the final adjustment: {lufs}, peak {peak}; the adjustment raised or lowered the whole sound equally and held back the loudest peaks",
               "measured_dynamic": "Volume measured before the final adjustment: {lufs}, peak {peak}; adjusting the whole sound equally was not enough to reach the volume",
               "measured_silent": "Volume measured before the final adjustment: no sound, so nothing was adjusted",
               "licences": "{count} sounds; their licences are on the platform's page, but not yet on one opened on a phone (check code {sha})",
               "credits": "{count} sounds need a credit; the credit text is on the platform's page, but not yet on one opened on a phone (check code {sha})", "warning": "Warning: {text}"}


def _loudness_text(x) -> str:
    return f"{x:.1f}"


def audio_lines(doc: dict) -> list:
    """The card lines of the sounds, as [key, {field: text}]: the counts of music items and of effects (the effects the renderer placed when it said, else the sound-effect items), and the
    loudness when the renderer said it. No id, no licence; the last line says how many sounds there are and the sha256 of their rows (audio_set.rows_hash), and that their licences are on this computer's page. [] for a document with no `audio`."""
    rows = doc.get("audio")
    if not rows:
        return []
    drawn = doc.get("audio_drawn")
    lines = [["CARD_VIDEO_AUDIO_COUNTS", {"music": str(sum(1 for r in rows if r["kind"] == "music")),
                                         "effects": str(drawn["sfx"] if drawn else sum(1 for r in rows if r["kind"] == "sfx"))}]]
    if drawn:
        lines.append(["CARD_VIDEO_AUDIO_LOUDNESS", {"lufs": _loudness_text(drawn["loudness"]["integrated_lufs"]), "peak": _loudness_text(drawn["loudness"]["true_peak_db"])}])
        measured = drawn.get("measured")
        if measured:
            mode = measured["mode"]
            lines.append(["CARD_VIDEO_AUDIO_MEASURED_" + mode.upper(), {} if mode == "silent" else {"lufs": _loudness_text(measured["input_i"]), "peak": _loudness_text(measured["input_tp"])}])
    lines.append(["CARD_VIDEO_AUDIO_LICENCES", {"count": str(len(rows)), "sha": doc["audio_sha256"]}])      # the lines themselves are on this computer's page alone, like the credits'
    if doc.get("audio_credits"):      # VQ-P5-3b: how many sounds need a credit and the sha256 of their lines; the text is never here, as for a picture
        lines.append(["CARD_VIDEO_AUDIO_CREDITS", {"count": str(doc["audio_credits"]["count"]), "sha": doc["audio_credits"]["sha256"]}])
    lines.extend(["CARD_VIDEO_AUDIO_WARNING", {"text": w["text"]}] for w in doc.get("audio_warnings") or [])      # the warning of a source a sound came from, once per source
    return lines


def audio_sentences(doc: dict) -> list:
    """The English sentences of `audio_lines`, which the body holds line for line."""
    return [AUDIO_WORDS[key[len("CARD_VIDEO_AUDIO_"):].lower()].format(**fields) for key, fields in audio_lines(doc)]


def _check_audio(doc: dict) -> None:
    """`audio` and `audio_drawn`, present only when they hold something, `audio_drawn` only beside `audio`."""
    if "audio" not in doc:
        if "audio_drawn" in doc or "audio_sha256" in doc or "audio_credits" in doc or "audio_warnings" in doc:
            raise ValueError("audio_drawn")
        return
    rows = doc["audio"]
    if not isinstance(rows, list) or not rows or len(rows) > AUDIO_MAX:
        raise ValueError("audio")
    if not _sha(doc.get("audio_sha256")):      # the sha256 of the rows (audio_set.rows_hash, computed by the step; a test compares), which the body and the card say
        raise ValueError("audio_sha256")
    previous = None
    for row in rows:
        _keys(row, ("id", "kind", "sha256", "source", "licence"), "audio")
        if not (isinstance(row["id"], str) and AUDIO_ID.fullmatch(row["id"])) or (previous is not None and row["id"] <= previous):
            raise ValueError("audio.id")
        previous = row["id"]
        if row["kind"] not in AUDIO_KINDS:
            raise ValueError("audio.kind")
        if not _sha(row["sha256"]):
            raise ValueError("audio.sha256")
        if not (isinstance(row["source"], str) and AUDIO_SOURCE.fullmatch(row["source"])):
            raise ValueError("audio.source")
        if not (isinstance(row["licence"], str) and 1 <= len(row["licence"]) <= AUDIO_LICENCE_MAX and row["licence"] == row["licence"].strip() and row["licence"].isprintable()):
            raise ValueError("audio.licence")
    if "audio_credits" in doc:      # VQ-P5-3b: the count of credit lines of the sounds and the sha256 of the list (the text is never in the document)
        found = doc["audio_credits"]
        if not (isinstance(found, dict) and set(found) == {"count", "sha256"} and type(found["count"]) is int and 1 <= found["count"] <= len(rows) and _sha(found["sha256"])):
            raise ValueError("audio_credits")
    if "audio_warnings" in doc:      # VQ-P5-3b: one warning per source a sound came from, as that source's data file wrote it, sorted by source
        found, seen = doc["audio_warnings"], {r["source"] for r in rows}
        if not isinstance(found, list) or not found or len(found) > len(seen):
            raise ValueError("audio_warnings")
        previous = None
        for w in found:
            _keys(w, ("source", "text"), "audio_warnings")
            if not (isinstance(w["source"], str) and w["source"] in seen) or (previous is not None and w["source"] <= previous):
                raise ValueError("audio_warnings.source")
            previous = w["source"]
            if not (isinstance(w["text"], str) and 1 <= len(w["text"]) <= AUDIO_WARNING_MAX and w["text"] == w["text"].strip() and w["text"].isprintable()):
                raise ValueError("audio_warnings.text")
    if "audio_drawn" in doc:
        drawn = doc["audio_drawn"]
        _keys(drawn, ("sfx", "dropouts", "loudness") + (("measured",) if "measured" in drawn else ()), "audio_drawn")
        if any(type(drawn[k]) is not int or not 0 <= drawn[k] <= AUDIO_COUNT_MAX for k in ("sfx", "dropouts")):
            raise ValueError("audio_drawn.count")
        _keys(drawn["loudness"], ("integrated_lufs", "true_peak_db"), "audio_drawn.loudness")
        if any(type(v) not in (int, float) or v != v or abs(v) > 1000 for v in drawn["loudness"].values()):
            raise ValueError("audio_drawn.loudness")
        if "measured" in drawn:
            got = drawn["measured"]
            if not _measured_ok(got):
                raise ValueError("audio_drawn.measured")


ASSETS_MAX = 12
SLOT = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
SOURCE = re.compile(r"[a-z][a-z0-9]{1,30}")
ITEM = re.compile(r"[A-Za-z0-9_-]{1,64}")
LICENCE = re.compile(r"[a-z][a-z0-9.-]{1,40}")
HOST = re.compile(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?){1,8}")
CREDIT_MAX = 600      # = runtime/media_stock.py CREDIT_MAX; media_stock.credit_line caps its fields so every line fits

RECORDING = re.compile(r"[0-9a-f]{16}")
SHA256 = re.compile(r"[0-9a-f]{64}")
PLATFORM = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
POST = re.compile(r"docs/marketing/content/[a-z0-9][a-z0-9.-]{0,79}\.md")   # as runtime/publish_document.py CONTENT_PATH
BLOCK_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}:[a-z0-9][a-z0-9_.-]{0,63}")
BLOCKS_MAX = 64
# the largest preview a messaging card carries: under Telegram's 20 MiB and Twilio's 16 MB, read as 16,000,000 bytes or as 16 MiB. A render up to
# this size is its own preview; a larger one gets a copy from the renderer's `preview` verb (V3d), made to fit this size; with neither, the
# delivery is approved in the terminal or on the page. = providers/renderer/renderer-presets.json preview.max_bytes (a test compares)
PREVIEW_MAX_BYTES = 15 << 20
PREVIEW_FILE = "preview-{sha12}.mp4"
TITLE = "Deliver the video"
CLOSING = "Approving marks this exact file downloadable. Nothing is published."


def _int(value, minimum: int) -> bool:
    return type(value) is int and value >= minimum


def _sha(value) -> bool:
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def _keys(value, keys, field: str) -> None:
    if not isinstance(value, dict):
        raise ValueError(field)
    for key in keys:
        if key not in value:
            raise ValueError(f"{field}.{key}")
    if set(value) != set(keys):
        raise ValueError(field)


def check(doc) -> dict:
    """The document, or ValueError naming the first field that is wrong. It never echoes content."""
    if not isinstance(doc, dict):
        raise ValueError("document")
    for key in KEYS:
        if key not in doc:
            raise ValueError(key)
    if set(doc) - set(OPTIONAL_KEYS) != set(KEYS):
        raise ValueError("keys")
    if doc["effect"] != WORD:
        raise ValueError("effect")
    if not _int(doc["version"], 1) or doc["version"] != VERSION:
        raise ValueError("version")
    if not _int(doc["task"], 1):
        raise ValueError("task")
    if not isinstance(doc["recording"], str) or not RECORDING.fullmatch(doc["recording"]):
        raise ValueError("recording")
    if not isinstance(doc["platform"], str) or not PLATFORM.fullmatch(doc["platform"]):
        raise ValueError("platform")
    if not isinstance(doc["post"], str) or not POST.fullmatch(doc["post"]):
        raise ValueError("post")
    video = doc["video"]
    _keys(video, ("name", "sha256", "size", "duration_ms"), "video")
    if not _sha(video["sha256"]):
        raise ValueError("video.sha256")
    if video["name"] != f"render-{video['sha256'][:12]}.mp4":
        raise ValueError("video.name")
    if not _int(video["size"], 1):
        raise ValueError("video.size")
    if not _int(video["duration_ms"], 1):
        raise ValueError("video.duration_ms")
    cover = doc["cover"]
    if cover is not None:
        _keys(cover, ("name", "sha256", "size"), "cover")
        if not _sha(cover["sha256"]):
            raise ValueError("cover.sha256")
        if cover["name"] != f"cover-{cover['sha256'][:12]}.png":
            raise ValueError("cover.name")
        if not _int(cover["size"], 1):
            raise ValueError("cover.size")
    verify = doc["verify"]
    _keys(verify, ("passed", "platform"), "verify")
    if verify["passed"] is not True:
        raise ValueError("verify.passed")
    if verify["platform"] != doc["platform"]:
        raise ValueError("verify.platform")
    blocks = doc["blocks"]
    if not isinstance(blocks, list) or len(blocks) > BLOCKS_MAX:
        raise ValueError("blocks")
    previous = None
    for block in blocks:
        _keys(block, ("id", "sha256"), "blocks")
        if not isinstance(block["id"], str) or not BLOCK_ID.fullmatch(block["id"]):
            raise ValueError("blocks.id")
        if not _sha(block["sha256"]):
            raise ValueError("blocks.sha256")
        if previous is not None and block["id"] <= previous:
            raise ValueError("blocks.order")
        previous = block["id"]
    preview = doc["preview"]
    if preview is not None:
        _keys(preview, ("sha256", "size", "from_sha256"), "preview")
        if not _sha(preview["sha256"]) or not _sha(preview["from_sha256"]):
            raise ValueError("preview.sha256")
        if not _int(preview["size"], 1):
            raise ValueError("preview.size")
        if preview["from_sha256"] != video["sha256"]:
            raise ValueError("preview.from_sha256")
        if preview["sha256"] == video["sha256"] and preview["size"] != video["size"]:
            raise ValueError("preview.size")
    _check_assets(doc)
    _check_audio(doc)
    _check_left_out(doc)
    _check_advice(doc)
    _check_scan(doc)
    return doc


def left_out_reasons(kind) -> dict:
    """The closed reasons of a kind of row, {reason: English words}; an empty dict for a kind that is not one."""
    return LEFT_OUT_EFFECT_REASON_WORDS if kind == "effect" else LEFT_OUT_BEAT_REASON_WORDS if kind in LEFT_OUT_KIND_WORDS else {}


def left_out_key(row: dict) -> str:
    """The phrase key that says one row."""
    return f"CARD_VIDEO_LEFT_OUT_{row['kind'].upper()}_{row['reason'].upper()}"


def _check_left_out(doc: dict) -> None:
    """`left_out`, present only when it holds something: rows {id, kind, reason} of the closed words, sorted by id then kind, none twice."""
    if "left_out" not in doc:
        return
    rows = doc["left_out"]
    if not isinstance(rows, list) or not rows or len(rows) > LEFT_OUT_MAX:
        raise ValueError("left_out")
    previous = None
    for row in rows:
        _keys(row, ("id", "kind", "reason"), "left_out")
        if not (isinstance(row["id"], str) and LEFT_OUT_ID.fullmatch(row["id"])):
            raise ValueError("left_out.id")
        if row["kind"] not in LEFT_OUT_KIND_WORDS:
            raise ValueError("left_out.kind")
        if row["reason"] not in left_out_reasons(row["kind"]):
            raise ValueError("left_out.reason")
        found = (row["id"], row["kind"])
        if previous is not None and found <= previous:
            raise ValueError("left_out")
        previous = found


def advice_number(x) -> str:
    """A number of an advice row as the sentence writes it: an integer when whole, else one decimal."""
    return str(int(x)) if x == int(x) else f"{x:.1f}"


def advice_key(row: dict) -> str:
    """The phrase key that says one advice row."""
    return f"CARD_VIDEO_ADVICE_{row['code'].upper()}"


def advice_fields(row: dict) -> dict:
    """The values a row's sentence can use, as the card says them (every one a text)."""
    return {"value": advice_number(row["value"]), "default": advice_number(row["default"]), "count": str(row["count"])}


def advice_placeholders(code: str) -> set:
    """The fields the English sentence of `code` has: a card line carries exactly those (`phrases.card_valid`)."""
    return set(re.findall(r"\{(\w+)\}", ADVICE_WORDS[code]))


def advice_sentence(row: dict) -> str:
    """The English sentence of one advice row, with its `Advice: ` start."""
    return "Advice: " + ADVICE_WORDS[row["code"]].format(value=advice_number(row["value"]), default=advice_number(row["default"]), count=row["count"])


def _check_advice(doc: dict) -> None:
    """`advice`, present only when it holds something: rows {code, value, default, count[, ids]} of the closed codes, sorted by code, none twice, at most ADVICE_MAX; value and default finite
    numbers, count an integer of 1 or more, ids at most ADVICE_IDS_MAX of the closed id pattern."""
    if "advice" not in doc:
        return
    rows = doc["advice"]
    if not isinstance(rows, list) or not rows or len(rows) > ADVICE_MAX:
        raise ValueError("advice")
    previous = None
    for row in rows:
        if not isinstance(row, dict) or not {"code", "value", "default", "count"} <= set(row) or set(row) - {"code", "value", "default", "count", "ids"}:
            raise ValueError("advice")
        if row["code"] not in ADVICE_WORDS:
            raise ValueError("advice.code")
        if previous is not None and row["code"] <= previous:
            raise ValueError("advice")
        previous = row["code"]
        for key in ("value", "default"):
            n = row[key]
            if type(n) not in (int, float) or n != n or n in (float("inf"), float("-inf")):
                raise ValueError(f"advice.{key}")
        if not _int(row["count"], 1):
            raise ValueError("advice.count")
        ids = row.get("ids", [])
        if not isinstance(ids, list) or len(ids) > ADVICE_IDS_MAX or not all(isinstance(i, str) and LEFT_OUT_ID.fullmatch(i) for i in ids):
            raise ValueError("advice.ids")


def _check_assets(doc: dict) -> None:
    """The three optional keys, closed: each present only when it holds something, `web` naming assets of `assets`."""
    for key in ("assets", "web"):
        if key in doc and (not isinstance(doc[key], list) or not doc[key] or len(doc[key]) > ASSETS_MAX):
            raise ValueError(key)
    slots, unverified, previous = {}, set(), None
    for item in doc.get("assets", []):
        _keys(item, ("slot", "sha256", "source", "item", "licence"), "assets")
        if not (isinstance(item["slot"], str) and SLOT.fullmatch(item["slot"])) or (previous is not None and item["slot"] <= previous) or item["slot"] in slots:
            raise ValueError("assets.slot")
        previous = item["slot"]
        if not _sha(item["sha256"]):
            raise ValueError("assets.sha256")
        if not (isinstance(item["source"], str) and SOURCE.fullmatch(item["source"])) or not (isinstance(item["item"], str) and ITEM.fullmatch(item["item"])):
            raise ValueError("assets.source")
        if not (isinstance(item["licence"], str) and LICENCE.fullmatch(item["licence"])):
            raise ValueError("assets.licence")
        slots[item["slot"]] = item
        if item["licence"] == "unverified":
            unverified.add(item["slot"])
    seen = set()
    for item in doc.get("web", []):
        _keys(item, ("slot", "sha256", "page_host", "page_sha256"), "web")
        if item["slot"] not in unverified or item["slot"] in seen or slots[item["slot"]]["sha256"] != item["sha256"]:
            raise ValueError("web.slot")
        seen.add(item["slot"])
        if not (isinstance(item["page_host"], str) and HOST.fullmatch(item["page_host"])) or not _sha(item["page_sha256"]):
            raise ValueError("web.page")
    if unverified and seen != unverified:
        raise ValueError("web")      # a picture nobody checked is listed with its source page, always
    if "credits" in doc:      # S4: library text (a credit's title and author) is never in the document: it binds the credits by their count and their sha256
        found = doc["credits"]
        if not (isinstance(found, dict) and set(found) == {"count", "sha256"} and type(found["count"]) is int and 1 <= found["count"] <= ASSETS_MAX and _sha(found["sha256"])):
            raise ValueError("credits")


def build(*, task, recording, platform, post, video, cover, verify_platform, blocks=(), preview=None, assets=(), web=(), credits=None, left_out=(), advice=(), scan=None, audio=(), audio_drawn=None, audio_sha256=None, audio_credits=None, audio_warnings=()) -> dict:
    """The document, already passed through `check`. `video` is `{name, sha256, size, duration_ms}`, `cover` is `{name, sha256, size}` or
    None, `blocks` a sequence of `{id, sha256}` and `preview` None or `{sha256, size, from_sha256}`. `assets`, `web` and `credits` (V9b-3a) are added as keys only
    when they hold something: `assets` `{slot, sha256, source, item, licence}`, `web` `{slot, sha256, page_host, page_sha256}`, `credits` `{count, sha256}`: the number of credit lines and the sha256 of the list (the text is never in the document)."""
    doc = {"effect": WORD, "version": VERSION, "task": task, "recording": recording, "platform": platform, "post": post,
           "video": dict(video) if isinstance(video, dict) else video,
           "cover": dict(cover) if isinstance(cover, dict) else cover,
           "verify": {"passed": True, "platform": verify_platform},
           "blocks": [dict(b) if isinstance(b, dict) else b for b in blocks],
           "preview": dict(preview) if isinstance(preview, dict) else preview}
    for key, value in (("assets", assets), ("web", web)):
        if value:
            doc[key] = [dict(v) if isinstance(v, dict) else v for v in value]
    if credits:
        doc["credits"] = dict(credits)
    if audio:      # VQ-P5-2: the sounds the render mixed; a video with none keeps the document and the hash it had
        doc["audio"] = [dict(r) if isinstance(r, dict) else r for r in audio]
        doc["audio_sha256"] = audio_sha256
        if audio_credits:      # VQ-P5-3b: only a video that draws a CC BY sound from an online source; every other video keeps the document and the hash it had
            doc["audio_credits"] = dict(audio_credits)
        if audio_warnings:
            doc["audio_warnings"] = [dict(w) if isinstance(w, dict) else w for w in audio_warnings]
        if audio_drawn:
            doc["audio_drawn"] = {k: (dict(v) if isinstance(v, dict) else v) for k, v in audio_drawn.items()} if isinstance(audio_drawn, dict) else audio_drawn
    if left_out:      # V9b-3f: `{id, kind, reason}` rows of what the render left out; a video that left nothing out keeps the document and the hash it had
        doc["left_out"] = [dict(r) if isinstance(r, dict) else r for r in left_out]
    if advice:      # video P0b: where an edit went past a default; a video that did not keeps the document and the hash it had
        doc["advice"] = [dict(r, ids=list(r["ids"])) if isinstance(r, dict) and isinstance(r.get("ids"), list) else (dict(r) if isinstance(r, dict) else r) for r in advice]
    if scan:      # VQ-P9b-2: counts and kinds only; a video the scan found nothing in keeps the document and the hash it had
        doc["scan"] = dict(scan)
    return check(doc)


def on_cards(doc) -> bool:
    """Decision 14: True only when the document carries a preview made from this very render. The bridge's per-chat rule (the card's file
    confirmed delivered by the provider) does the rest. With no preview it is always False."""
    preview = doc.get("preview") if isinstance(doc, dict) else None
    video = doc.get("video") if isinstance(doc, dict) else None
    return isinstance(preview, dict) and isinstance(video, dict) and preview.get("from_sha256") == video.get("sha256")


def preview_name(doc: dict) -> str:
    """The store's name of the file a document's preview is: the render itself when the preview's sha256 is the render's, else the copy the
    renderer's `preview` verb made, `preview-<12 hex>.mp4` of its own sha256. The document must hold a preview (check it first)."""
    preview, video = doc["preview"], doc["video"]
    if preview["sha256"] == video["sha256"]:
        return video["name"]
    return PREVIEW_FILE.format(sha12=preview["sha256"][:12])


def title(doc: dict) -> str:
    """The fixed title (the platform is the first line of the body), so a phone says it in the project's language."""
    return TITLE


def describe(doc: dict) -> str:
    return f"deliver {doc['video']['name']} ({doc['platform']})"


def summary(doc: dict) -> dict:
    """The closed facts a decision's payload records: words, hashes and numbers."""
    found = {"word": WORD, "platform": doc["platform"], "video_sha256": doc["video"]["sha256"], "size": doc["video"]["size"],
             "duration_ms": doc["video"]["duration_ms"], "blocks": len(doc["blocks"]), "preview": doc["preview"] is not None}
    if doc.get("assets"):      # only a video with pictures adds the keys: the summary of every other video is what it always was
        found.update(assets=len(doc["assets"]), web=len(doc.get("web") or []), credits=doc["credits"]["count"] if doc.get("credits") else 0)
    if doc.get("audio"):
        found["audio"] = len(doc["audio"])
    if doc.get("left_out"):
        found["left_out"] = len(doc["left_out"])
    if doc.get("advice"):
        found["advice"] = len(doc["advice"])
    if doc.get("scan"):
        found["scan"] = doc["scan"]["status"]
    return found


def card_lines(doc: dict, digest: str) -> list:
    """The lines of the body as `[key, {field: text}]`, every value a str: what a messaging card says in the project's language
    (runtime/phrases.py `card_text`). `body` is their English sentences, so the stored body and its hash do not change."""
    video, cover, preview = doc["video"], doc["cover"], doc["preview"]
    mb = f"{video['size'] / 1_000_000:.1f}"
    seconds = f"{video['duration_ms'] / 1000:.1f}"
    lines = [["CARD_VIDEO_PLATFORM", {"platform": doc["platform"]}],
             ["CARD_VIDEO_POST", {"post": doc["post"]}],
             ["CARD_VIDEO_FILE", {"name": video["name"], "mb": mb, "seconds": seconds, "sha": video["sha256"]}]]
    lines.append(["CARD_VIDEO_COVER", {"name": cover["name"], "sha": cover["sha256"]}] if cover else ["CARD_VIDEO_NO_COVER", {}])
    lines.append(["CARD_VIDEO_VERIFIED", {"platform": doc["verify"]["platform"]}])
    if doc["blocks"]:
        lines.extend(["CARD_VIDEO_BLOCK", {"id": b["id"], "sha": b["sha256"]}] for b in doc["blocks"])
    else:
        lines.append(["CARD_VIDEO_NO_BLOCKS", {}])
    lines.append(["CARD_VIDEO_PREVIEW", {"sha": preview["sha256"], "origin": preview["from_sha256"]}] if preview else ["CARD_VIDEO_NO_PREVIEW", {}])
    lines.extend(_asset_card_lines(doc))
    lines.extend(audio_lines(doc))
    lines.extend([left_out_key(r), {"id": r["id"]}] for r in doc.get("left_out") or [])
    lines.extend([advice_key(r), {k: v for k, v in advice_fields(r).items() if k in advice_placeholders(r["code"])}] for r in doc.get("advice") or [])
    lines.extend(scan_lines(doc))
    lines.append(["CARD_VIDEO_DIGEST", {"digest": digest}])
    lines.append(["CARD_VIDEO_CLOSING", {}])
    return lines


def _asset_card_lines(doc: dict) -> list:
    """The lines of the pictures: one per picture, how many credits there are (the text is on this computer's page, never on a phone card: S4), and for each picture nobody
    checked the short warning (its host). No text a library or a web page wrote, and no source page address, is on a card."""
    lines = [["CARD_VIDEO_ASSET", {"slot": a["slot"], "source": a["source"], "licence": a["licence"], "sha": a["sha256"]}] for a in doc.get("assets") or []]
    if doc.get("credits"):
        lines.append(["CARD_VIDEO_CREDITS_COUNT", {"count": str(doc["credits"]["count"]), "sha": doc["credits"]["sha256"]}])
    for w in doc.get("web") or []:
        lines.append(["CARD_VIDEO_WEB", {"host": w["page_host"]}])
    return lines


def body(doc: dict, digest: str) -> str:
    """What the person reads before approving: one fixed line per fact, then the hash of this document and the one sentence that says what
    approving does."""
    video, cover, preview = doc["video"], doc["cover"], doc["preview"]
    lines = [f"Platform: {doc['platform']}",
             f"Post: {doc['post']}",
             f"Video: {video['name']}, {video['size'] / 1_000_000:.1f} MB, {video['duration_ms'] / 1000:.1f} s, check code {video['sha256']}"]
    lines.append(f"Cover: {cover['name']}, check code {cover['sha256']}" if cover else "Cover: no cover")
    lines.append(f"verified for {doc['verify']['platform']}")
    if doc["blocks"]:
        lines.extend(f"Animation: {b['id']}, check code {b['sha256']}" for b in doc["blocks"])
    else:
        lines.append("no animation blocks")
    lines.append(f"preview, check code {preview['sha256']}, made from {preview['from_sha256']}" if preview else "no preview")
    for a in doc.get("assets") or []:
        lines.append(f"Picture: {a['slot']}, {a['source']}, {a['licence']}, check code {a['sha256']}")
    if doc.get("credits"):
        lines.append(f"{doc['credits']['count']} pictures need a credit; the credit text is on the platform's page, but not yet on one opened on a phone (check code {doc['credits']['sha256']})")
    for w in doc.get("web") or []:
        lines.append(f"Found on the web, licence not checked: {w['page_host']}")
    lines.extend(audio_sentences(doc))
    for r in doc.get("left_out") or []:
        lines.append(f"Left out of the video: {r['id']}, {LEFT_OUT_KIND_WORDS[r['kind']]}, {left_out_reasons(r['kind'])[r['reason']]}")
    lines.extend(advice_sentence(r) for r in doc.get("advice") or [])
    lines.extend(scan_sentences(doc))
    lines.append(f"Check code of this delivery: {digest}")
    lines.append(CLOSING)
    return "\n".join(lines)
