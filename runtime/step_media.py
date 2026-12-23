#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The step kind `media` (package V1b1-4): a recording in the media store becomes a short video the person approves. The order is VD10's:

  take            reads the post (its `- Network:` line gives the platform, which must have a video entry, and it must hold a script) and binds the recording
                  to this task
  transcribe      the transcriber's `transcribe` verb on the recording (dtw timestamps)
  prosody         a side step (VQ-P8e, the maintainer's answer to STOP-4: always, on this computer): the transcriber's `prosody` verb on the recording and its raw transcript, `prosody.json`, the
                  intonation as closed words and numbers; nothing leaves the computer, so no consent word is asked for computing it (the consent only decides whether a model reads it,
                  runtime/ops_media_recording.py); a failure is `skipped` and `video-direct` then says the intonation could not be computed
  analyse         the renderer's `analyse` verb
  still           a side step: one frame of the recording for the review's face box, while the review is not passed
  retakes         the renderer's `base` on the transcript: the retakes found by rule, a proposal
  align-proposal  the renderer's `align` on the transcript: each beat of the script with its matched words, a proposal
  review          STOP: "Check the captions". The person edits the captions (runtime/ops_media_edit.py), then continues
  remap           the edited transcript is made (or confirmed), hardened and scanned for credentials
  base            the renderer's `base` on the edited transcript, the confirmed retakes cut, the project's theme from its identity
  align           the renderer's `align` on it, the person's anchors over the match, then the person's added animations appended (VD15)
  check           the renderer's `check` (schema, bounds, hardening, credential shapes)
  draft           a side step (VQ-P11): the renderer's `draft` of the same edit, small and fast, `draft-<sha12>.mp4` (a file kind of its own, never a render); an engine that cannot draft, or a
                  draft that fails, is `skipped` with its code and the video goes on: its engine calls, the render's argv and `render.json` are what they were
  draft-review    STOP, only when a draft was made: "Look at the draft". The person's word "render it" is the approval of this draft by its hash and its inputs (runtime/ops_draft.py,
                  runtime/draft_set.py); a change of the captions or the media answers the stop and the video goes back to `remap`, its draft deleted and a new one made after `check`
  render          the renderer's `render`: the file `render-<sha12>.mp4`, verified in a fresh container by the renderer itself
  cover           the renderer's `cover`
  verify          the renderer's `verify` on the stored file against the platform's spec
  preview         a side step: the renderer's `preview` of a render larger than a messaging card carries (at most 15 MiB, V3d)
  document        the delivery document (runtime/deliver_document.py) for the exact render, written through the effect-files service
  deliver         the gate (runtime/steps.py, Gate): it opens an `effect` decision whose hash is the hash of the document; approving it marks that
                  render downloadable (runtime/effect_deliver.py, limit L67). Nothing is published. Its redo is `remap`: an answered delivery (the
                  captions were edited, or the render changed) renders again and asks again.
                  The document's preview is the render itself when it is at most 15 MiB, else the side step's copy, else none; a
                  preview is what lets a messaging app show and approve the delivery (decision 14).

The draft (VQ-P11-2): `draft` hands the engine what `render` hands it (the edit list, the beats, the recording, the approved pictures and sounds, the platform file for the document checks) and
validates the answer as `render` does (the closed shape, the name `draft-<sha12>.mp4` bound to its sha256, the profile `draft`, a stored file with that hash). It writes `draft.json` (the answer's
facts and the hash of the inputs it was drawn from, runtime/draft_set.py) and keeps nothing else. `draft-review` waits only when a draft is in the state; `continue` passes it only when
`draft-approved.json` approves this draft by its sha256 and the inputs hash (`draft_not_approved`; `draft_changed` when an input changed, `draft_missing` when the file is gone), and `render` checks all
of it again with the pictures and sounds it hands over. The final render deletes the draft, its record and its approval. A draft is not a render: nothing here reads a `draft-` name where a `render-`
one is required (`RENDER_NAME` is the one pattern the render's record, the delivery and the effect accept), and the draft's approval is a file of its own that no delivery step reads.

Limit L30, in the structure of this file: it imports no module that calls a provider. The engine (`transcriber:speech` and `renderer:video`, a closed
list of verbs) and the store of recordings are asked of `ctx.services` (`media_engine`, `media_store`; runtime/ops_step_seams.py). Every file name
it gives the engine comes from the store (`store.path`), never built from a data folder here. A result recorded in the task's state is closed words,
numbers and hashes: a transcript, a post or a tool's output is never in it, in a note or in a decision's body.

Arguments (checked when the task is planned): {"media": "<16 hex recording id>", "post": "docs/marketing/content/<name>.md"}. The platform is not an
argument: `take` reads it from the post. The kind is not unattended: the review and the gate are the person's, so it starts when the person starts it,
and it writes no file of the project (its footprint is empty). An asset slot (a picture placed in the video) is a keyword, none, or `stock` (V9b-3a): a picture (or, since V9b-5c, a clip)
from the media set the person chose and approved (runtime/ops_media_stock.py, the folder `stock/` of the recording, read here by `store.read` and `store.path`
alone). The engine is given a picture only when it is in the approved set with the set's current hash, its file hashes to the set's sha256 again, and its licence is in the
accepted tuple or it has its own approval for this task, this sha256 and a source the project still uses (limit L76); anything else stops the step.

The sounds of a video (VQ-P5-2): the person's own music and sound effects, chosen in the caption review (`review["audio"]`, runtime/captions.py) from the project's audio library, are approved by
hash (`audio-approved.json`, runtime/ops_audio.py, the set document of runtime/audio_set.py, which this module imports because it is pure). Continue (`remap`) is refused while the approval does not
hold the set's current hash (`audio_not_approved`), when a file of the library is not the one approved (`audio_changed`) and when the recording has no sound (`audio_without_sound`); `align` writes the
edit list's `audio` section from the review (the bed, the effects by event and the added ones, and `media.loudness` when the project sets one); `render` hands the engine each approved file
(`--audio <id>=<path> --audio-sha256 <id>=<hash>`, by id, after the `--asset` flags) and keeps what it drew, with its licence, for the delivery. The library is read through the media store's seam
(`audio_items`, `audio_path`, `audio_sha256`), never here. A review with no sound choice changes nothing: no `audio` section, no flag, the render as it was.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import audio_set  # noqa: E402  (pure: the sounds' set document and its hash, and the pre-fill from the sound guide)
import captions  # noqa: E402
import deliver_document  # noqa: E402
import draft_set  # noqa: E402  (pure: the draft's record, its inputs and the approval of it)
import publish_document  # noqa: E402
import steps  # noqa: E402
import theme  # noqa: E402
import workcopy  # noqa: E402

KEYS = ("media", "post")
GATE_STEP = "deliver"
ORDER = ("take", "transcribe", "prosody", "analyse", "still", "retakes", "align-proposal", "review", "remap", "base", "align", "check",
         "draft", "draft-review", "render", "cover", "verify", "preview", "scan", "document", GATE_STEP)
DEFAULT_TRANSCRIBER_MODEL = "small"      # the model a project that names none transcribes with: a name pinned in providers/transcriber/models.json (the maintainer's word is pending)
DEFAULT_LANGUAGE = "pt"                  # whisper's code for pt-BR; the project's `media.language` when set (OPEN-8)
ID = re.compile(r"[0-9a-f]{16}")         # = media.ID
NETWORK_LINE = re.compile(r"^- Network:\s*([a-z0-9][a-z0-9-]{0,31})\s*$", re.M | re.I)
SCRIPT_BLOCK = re.compile(r"^```script[ \t]*$", re.M)
SHA256 = re.compile(r"[0-9a-f]{64}")
RENDER_NAME = re.compile(r"render-[0-9a-f]{12}\.mp4")
STILL_NAME = re.compile(r"still-[0-9a-f]{12}\.png")
PREVIEW_NAME = re.compile(r"preview-[0-9a-f]{12}\.mp4")
DRAFT_NAME = draft_set.NAME      # VQ-P11: the draft's file name; never accepted where RENDER_NAME is
DRAFT_PATTERN, DRAFT_JSON, DRAFT_APPROVED = draft_set.NAME_PATTERN, draft_set.RECORD, draft_set.APPROVED      # the store removes a draft by these (= media.DRAFT, media.DRAFT_FILES; a test compares)
DRAFT_BACK = "The captions were changed; a new draft will be made."      # the answer a change of the captions gives the stop `draft-review` (runtime/ops_media_edit.py): the StopRule's `back`
DRAFT_STEP = "draft-review"
DRAFT_NEXT = "open the page, watch the draft and press Render it, or change the captions"
DRAFT_DONE_NEXT = "the draft no longer matches the edit: open the caption review again, so that a new draft is made"
# The patterns the store removes by (media.STILL, media.RENDER, media.COVER, media.PREVIEW), as the strings it compiles.
STILL_PATTERN, RENDER_PATTERN, COVER_PATTERN = r"still-[0-9a-f]{12}\.png", r"render-[0-9a-f]{12}\.mp4", r"cover-[0-9a-f]{12}\.png"
PREVIEW_PATTERN = r"preview-[0-9a-f]{12}\.mp4"
STOCK_SET, STOCK_APPROVED = "stock/set.json", "stock/approved.json"
LOOK_STILLS = "look-stills.json"      # VQ-P10b: the record of the look stills (= media.WORK_NAMES; runtime/ops_media_looks.py writes it); a new face still voids it with the stills
AUDIO_APPROVED = "audio-approved.json"      # VQ-P5-2: the approval of the sounds (= media.WORK_NAMES)
AUDIO_NOT_APPROVED = "Approve the sounds, or clear them, before you continue."      # = the English of the phrase VID_AUDIO_NOT_APPROVED (a test compares)
AUDIO_WITHOUT_SOUND = "remove the music and the sound effects from the caption review, or start a new video from a recording that has sound"
SFX_LOST_NEXT = "open the caption review again and place the sound effect again, or remove it"
AUDIO_DRAWN_KEYS = {"sfx", "dropouts", "loudness"}      # = providers/renderer/_render.py `_audio_summary`
AUDIO_EVENT_KINDS = ("cut", "card", "keyword", "transition", "word", "beat")      # the `event` of a drawn sound effect (= providers/renderer/_edl.py resolve_audio)
STOCK_ASSET = "stock/asset-{sha12}.{ext}"      # `.mp4` for a clip, `.png` for a picture
CLIP_TIMING = {"cutaway": {"tail": 0.2, "min_duration": 1.5, "max_duration": None}}      # = providers/renderer/renderer-presets.json presets.cutaway (a test compares)
CLIP_SECONDS_MAX = 10.0      # = providers/renderer/_media.py CLIP_MAX_SECONDS (a test compares)
CLIP_SPARE_FRAMES = 2      # frames a cutaway ends before its clip does, so the engine holds a frame or meets clip_too_short
CLIP_SHORT_NEXT = "start a new video from this recording and pick a clip at least as long as the first word of its beat"
STOCK_KEYS = ("slot", "show", "search", "source", "item", "kind", "licence", "licence_url", "terms_read_on", "author", "title", "page", "licence_claim", "sha256",
              "width", "height", "seconds", "unverified")      # = runtime/media_stock.py ASSET_KEYS (a test compares)
STOCK_LICENCES = ("pexels-license", "pixabay-content-license", "cc0-1.0", "pdm-1.0", "cc-by-4.0", "cc-by-3.0", "cc-by-2.5", "cc-by-2.0")      # = media_stock.LICENCES_ACCEPTED (a test compares)
STOCK_UNVERIFIED = "unverified"      # = media_stock.UNVERIFIED
STOCK_NOT_APPROVED = "Approve the media set, or clear the picks, before you continue."      # = the English of the phrase VID_STOCK_NOT_APPROVED (a test compares)
PAGE_HOST = re.compile(r"https://([A-Za-z0-9.-]{1,253})(?:[/?#:].*)?", re.S)
POST_LIMIT = 2 * 1024 * 1024
COVER_LIMIT = 16 * 1024 * 1024
STILL_DEFAULT_MS = 1500
STILL_LONG_SILENCE = 2.0
STILL_BEFORE_SPEECH_MS = 300
STILL_EDGE_MS = 100
VOCABULARY = "shared/references/video-presets.json"
TRANSCRIPT, ANALYSIS, EDITED, REVIEW = "transcript.json", "analysis.json", "transcript.edited.json", "review.json"
PROSODY, DIRECT = "prosody.json", "direct.json"      # VQ-P8e: the intonation of the recording (= media.WORK_NAMES) and the record of the director's last proposal (runtime/ops_media_direct.py)
PROPOSAL_EDL, PROPOSAL_BEATS, EDL, BEATS = "proposal.edl.json", "proposal.beats.json", "edl.json", "beats.json"
RENDER_JSON, VERIFY_JSON = "render.json", "verify.json"
SCAN_JSON, SCAN_MEDIA = "render-scan.json", "render-media-scan.json"      # VQ-P9b-2: what the scan of the finished render read (the contract P9b-3 reads), and the lines P9-a read in the pictures, handed to it as declared
SCAN_REASONS = ("scan_failed", "scan_timeout", "image_not_built")      # = deliver_document.SCAN_REASONS (a test compares)
SCAN_CODES = ("text_found", "qr_link", "qr_action", "qr_text", "qr_unreadable", "scan_partial")      # = providers/renderer/_scan.py SCAN_CODES (a test compares)
SCAN_LINE_MAX, SCAN_LINES_MAX, SCAN_QR_MAX, SCAN_QR_TEXT_MAX = 160, 8, 4, 120      # = _scan.LINE_MAX, the answer's 8 lines, _scan.QR_MAX, _scan.QR_TEXT_MAX
SCAN_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9]{1,11}")
SCAN_FRAMES_MAX = 10 ** 7
TIMEOUTS = {"transcribe": 1800 + 120, "prosody": 300 + 60, "analyse": 900 + 60, "retakes": 300, "align-proposal": 300, "base": 300, "align": 300,
            "check": 300, "draft": 900 + 300 + 120, "render": 2400 + 300, "cover": 300, "still": 300, "verify": 300, "preview": 1200, "scan": 600 + 60}
# `draft` 900 + 300 + 120 s: the renderer's own draft limit (900 s), plus the `draft-verify` job (300 s, as the render's own pattern 2400 + 300 adds for its verify), plus the container's start and the copy-out
# of the file (120 s). Measured in the renderer's image at 8 cores on the real-size case: the draft took 230.9 s and the render 705.1 s (0.33), and 0.37 on the short case; the limit is about five times the
# measured draft and a stuck draft still ends well before a render's.
SERVICE_CODES = {"not_configured": "not_configured", "engine_failed": "engine_failed", "refused": "engine_refused", "not_found": "recording_missing",
                 "stale": "recording_missing", "taken": "recording_taken", "delivered": "recording_delivered", "unreadable": "recording_unreadable"}
REVIEW_NEXT = "Edit the captions, then continue."
DRAFT_ON_PAGE_LINE = "The draft can be seen on the platform's page (a page opened on a phone cannot show it yet); answer there, or press Render it."
DRAFT_VERDICT_LINE = "Answer \"continue\" to make the final video from this draft, or change the captions or media to make a new one."
ENGINE_NEXT = {"not_configured": "set up the transcriber and the renderer this project uses (media.renderer in docs/workbench/runtime.json: auto means ffmpeg, the one renderer (the name hyperframes is read as ffmpeg); the README files give the commands, run by you), or name the other renderer there and accept the file, then start the task again"}


def check(args) -> dict:
    """The arguments of a media task, checked."""
    if not isinstance(args, dict) or set(args) != set(KEYS):
        raise steps.StepFailure("bad_args", "args", "", "give the recording and the post")
    rid, post = args.get("media"), args.get("post")
    if not isinstance(rid, str) or not ID.fullmatch(rid):
        raise steps.StepFailure("bad_args", "media", "", "give the recording's id: 16 lowercase hexadecimal characters")
    if not _is_post(post):
        raise steps.StepFailure("bad_args", "post", "", "give a post file docs/marketing/content/<name>.md, with a name of lowercase letters, digits, "
                                "dots and hyphens")
    return {"media": rid, "post": post}


def _is_post(post) -> bool:
    """The rule of the publishing path for a post's file (runtime/publish_document.py content_key): the one source, so the two never differ."""
    try:
        publish_document.content_key(post)
    except Exception:      # an EffectError of the document: the path is not a post's file
        return False
    return True


# --- the services ------------------------------------------------------------------------------------------------------------


def _service(ctx: steps.Context, name: str):
    found = ctx.services.get(name)
    if found is None:
        raise steps.StepFailure("not_configured", name)
    return found


def _asked(call, *args):
    """A service call whose failure is a closed code of the step."""
    try:
        return call(*args)
    except steps.StepFailure:
        raise
    except Exception as e:      # the services raise errors that carry a `code`; anything else is an engine failure
        code = SERVICE_CODES.get(getattr(e, "code", ""), "engine_failed")
        raise steps.StepFailure(code, "media", "media", ENGINE_NEXT.get(code, "")) from None


def _handles(ctx: steps.Context):
    return _service(ctx, "media_store"), _service(ctx, "media_engine"), ctx.args["media"]


def _call(ctx: steps.Context, cls: str, verb: str, args: list) -> dict:
    _, engine, _ = _handles(ctx)
    done = _asked(engine.call, cls, verb, args, TIMEOUTS[verb if verb in TIMEOUTS else "check"])
    return done if isinstance(done, dict) else {}


def _json(store, rid: str, name: str, limit=None):
    """A work file as JSON; a file that is not JSON is `step_output_invalid`."""
    data = _asked(store.read, rid, name) if limit is None else _asked(store.read, rid, name, limit)
    try:
        return json.loads(data.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise steps.StepFailure("step_output_invalid", name[:40]) from None


def _dump(value) -> bytes:
    return (json.dumps(value, indent=1, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")


def _exists(store, rid: str, name: str) -> bool:
    try:
        store.path(rid, name)
    except Exception as e:
        if getattr(e, "code", "") == "not_found":
            return False
        raise steps.StepFailure(SERVICE_CODES.get(getattr(e, "code", ""), "engine_failed"), "media") from None
    return True


def _read(ctx: steps.Context, rel: str, limit: int, field: str, what: str) -> bytes:
    """A file of the project, read with steps.read_file. StepFailure: `<what>_missing`, `<what>_too_large`, protected_path, path_unsafe."""
    try:
        return steps.read_file(ctx, rel, limit)
    except steps.StepFailure as e:
        code = {"missing": f"{what}_missing", "too_large": f"{what}_too_large"}.get(e.code, e.code)
        raise steps.StepFailure(code, field, "", "write the file first, then start this task" if code.endswith("_missing") else "") from None


def _num(value):
    """A number as the engine gave it, or None: never text, never a boolean."""
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


# --- the sounds (VQ-P5-2) -----------------------------------------------------------------------------------------------------


def _audio_items(ctx: steps.Context, store, rid: str, review: dict, state: dict, code: str) -> dict:
    """{id: {"item", "path"}} of the approved sounds the review names, by id. With no sound named it is {} and nothing is read. Otherwise the recording must have sound
    (`audio_without_sound`), the approval must hold the current hash of the set document (this task, the review's choices and each item as the library holds it now: `code`, which is
    `audio_not_approved`) and each file must hash to the sha256 approved (`audio_changed`); a name the library no longer holds is `audio_changed`."""
    audio = review.get("audio") or {}
    if not audio_set.has_choices(audio):
        return {}
    if ((state["steps"].get("analyse") or {}).get("result") or {}).get("has_audio") is not True:
        raise steps.StepFailure("audio_without_sound", "audio", "", AUDIO_WITHOUT_SOUND)
    ids = audio_set.names(audio)
    try:
        held = _asked(store.audio_items, ids)
    except steps.StepFailure:
        raise steps.StepFailure("audio_changed", "audio", "", "approve the sounds again, or clear them") from None
    doc = audio_set.set_document(ctx.task_id, audio, held)
    if not audio_set.approval_matches(doc, _optional_json(store, rid, AUDIO_APPROVED)):
        raise steps.StepFailure(code, "audio", "", AUDIO_NOT_APPROVED)
    out = {}
    for name in ids:
        try:
            same = _asked(store.audio_sha256, held[name]) == held[name]["sha256"]
        except steps.StepFailure:
            same = False
        if not same:
            raise steps.StepFailure("audio_changed", name, "", "approve the sounds again, or clear them")
        out[name] = {"item": held[name], "path": _asked(store.audio_path, held[name])}
    return out


def _audio_section(store, review: dict, edited: dict, live: set, beats: dict, state: dict) -> dict:
    """The edit list's `audio` section from the review: the bed, the effect of each event kind, the effects left out and the added ones (a word anchor in the edit list's numbering, a beat
    anchor as the id of its entry in beats.json), and `loudness` when the project sets one (`media.loudness`; a recording with no sound gets none). {} when there is nothing to say, so the
    edit list of a video with no sound choice is what it always was. An added effect whose anchor is gone is `sfx_lost`."""
    audio, section = review.get("audio") or {}, {}
    if audio_set.has_choices(audio):
        if audio.get("bed"):
            section["bed"] = dict(audio["bed"])
        if audio.get("sfx_by_event"):
            section["sfx_by_event"] = dict(audio["sfx_by_event"])
        if audio.get("sfx_off"):
            section["sfx_off"] = list(audio["sfx_off"])
        rows, lost = captions.audio_current(review, edited, live, beats)
        if lost:
            raise steps.StepFailure("sfx_lost", lost[0], "", SFX_LOST_NEXT)
        if rows:
            section["sfx"] = rows
    loud = _asked(store.setting, "loudness")
    if isinstance(loud, dict) and loud and (section or ((state["steps"].get("analyse") or {}).get("result") or {}).get("has_audio") is True):
        section["loudness"] = dict(loud)
    return section


def _audio_drawn(done: dict, handed: dict):
    """What the renderer says it drew, as the record keeps it, or None when it says nothing: `{"sfx": n, "dropouts": n, "loudness": {integrated_lufs, true_peak_db}, "items": [ids]}`
    (`items`: the ids of the bed and of each effect drawn). A shape that is not the renderer's (a key more or less, an item that was not handed over, a number that is not finite, a
    frame that is not a whole number) is `provider_output_invalid` on `render`."""
    found = done.get("audio_drawn")
    if found is None:
        return None
    bad = steps.StepFailure("provider_output_invalid", "render")
    if not isinstance(found, dict) or set(found) != AUDIO_DRAWN_KEYS or not isinstance(found["sfx"], list) or not isinstance(found["dropouts"], list) or not isinstance(found["loudness"], dict):
        raise bad
    used = set()
    for row in found["sfx"]:
        if not (isinstance(row, dict) and set(row) == {"id", "event", "item", "frame"} and row["event"] in AUDIO_EVENT_KINDS and row["item"] in handed
                and type(row["frame"]) is int and row["frame"] >= 0 and isinstance(row["id"], str) and 1 <= len(row["id"]) <= 64):
            raise bad
        used.add(row["item"])
    for span in found["dropouts"]:
        if not (isinstance(span, list) and len(span) == 2 and all(type(n) is int and n >= 0 for n in span) and span[0] <= span[1]):
            raise bad
    loud = found["loudness"]
    if set(loud) != {"integrated_lufs", "true_peak_db"} or any(_num(loud[k]) is None or loud[k] - loud[k] != 0 for k in loud):
        raise bad
    out = {"sfx": len(found["sfx"]), "dropouts": len(found["dropouts"]), "loudness": {k: loud[k] for k in ("integrated_lufs", "true_peak_db")}, "items": sorted(used)}
    measured = done.get("loudness_measured")      # the mix as measured before the master, and how the master brought it to the target
    if measured is not None:
        try:
            out["measured"] = audio_set.check_measured(measured)
        except ValueError:
            raise bad from None
    return out


# --- the pictures of the media set (V9b-3a) ----------------------------------------------------------------------------------


def stock_hash(found: dict) -> str:
    """The sha256 of the set document of a fetched set: the canonical JSON (keys sorted, no spaces) of {"version", "task", "assets" (the STOCK_KEYS of each, by slot),
    "credits"}. The same bytes as runtime/media_stock.py `set_hash(set_document(found))` (a test compares), which this module cannot import (limit L30)."""
    assets = [{k: a.get(k) for k in STOCK_KEYS} for a in sorted(found.get("assets") or [], key=lambda a: a["slot"])]
    doc = {"version": 1, "task": found.get("task"), "assets": assets, "credits": list(found.get("credits") or [])}
    return hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()


def _optional_json(store, rid: str, name: str):
    """A work file as JSON, or None when it is not there."""
    try:
        return _json(store, rid, name)
    except steps.StepFailure:
        if not _exists(store, rid, name):
            return None
        raise


def _sources_of(config, approved: dict) -> list:
    """The sources the project uses now: `media.stock` when its configuration names it, else the ones the approval was given under (the default list is a property of the
    checkout, which only grows)."""
    found = (config or {}).get("media")
    if not isinstance(found, dict):      # a project with no `media` object uses no stock source
        return []
    listed = found.get("stock")
    return list(listed) if isinstance(listed, list) else [n for n in approved.get("sources") or [] if isinstance(n, str)]


def _sources_now(ctx: steps.Context, approved: dict) -> list:
    return _sources_of(ctx.services.get("config"), approved)


def _stock_set(task_id, store, rid: str, code: str) -> tuple:
    """(the fetched set, its approval) of this task, or StepFailure(code): the set was fetched for this task and the approval holds its current hash."""
    found, approved = _optional_json(store, rid, STOCK_SET), _optional_json(store, rid, STOCK_APPROVED)
    if not isinstance(found, dict) or not isinstance(approved, dict) or found.get("phase") != "fetched" or found.get("task") != task_id \
            or approved.get("task") != task_id or approved.get("hash") != stock_hash(found):
        raise steps.StepFailure(code, "stock", "", STOCK_NOT_APPROVED)
    return found, approved


def _stock_one(task_id, config, store, rid: str, found: dict, approved: dict, slot: str, pick: str, code: str, check_bytes: bool = True) -> dict:
    """{"asset", "path"} of one pick, or StepFailure: the pick is an asset of the set fetched for this task, its licence is in STOCK_LICENCES or is `unverified` with its own approval
    (this task, this sha256, a source the project still uses), and the file hashes to the set's sha256 again. The one check a render and the look stills both make. With `check_bytes` False
    (the review view, which only names what a press would draw) no file is read or hashed, and "path" is None."""
    refuse = lambda field: steps.StepFailure(code, field, "", STOCK_NOT_APPROVED)      # noqa: E731
    own = approved.get("unverified") if isinstance(approved.get("unverified"), dict) else {}
    asset = next((a for a in found.get("assets") or [] if isinstance(a, dict) and a.get("slot") == slot), None)
    if asset is None or "%s:%s" % (asset.get("source"), asset.get("item")) != pick or not isinstance(asset.get("sha256"), str) or not SHA256.fullmatch(asset["sha256"]):
        raise refuse(slot)
    if asset.get("licence") == STOCK_UNVERIFIED:
        given = own.get(slot)
        if not (isinstance(given, dict) and given.get("sha256") == asset["sha256"] and given.get("task") == task_id) or asset.get("source") not in _sources_of(config, approved):
            raise refuse(slot)
    elif asset.get("licence") not in STOCK_LICENCES:
        raise refuse(slot)
    name = STOCK_ASSET.format(sha12=asset["sha256"][:12], ext="mp4" if asset.get("kind") == "clip" else "png")
    if not check_bytes:
        return {"asset": asset, "path": None}
    try:
        same = _asked(store.sha256, rid, name) == asset["sha256"]
    except steps.StepFailure:
        same = False
    if not same:
        raise steps.StepFailure("asset_changed", slot, "", "fetch the pictures again and approve the media set again")
    return {"asset": asset, "path": _asked(store.path, rid, name)}


def stock_pick(task_id, config, store, rid: str, slot: str, pick: str, code: str = "asset_not_approved", check_bytes: bool = True) -> dict:
    """The checks of `_stock_assets` for one slot (the caption review's look stills draw only a picture the render would be given): {"asset", "path"} or StepFailure. `check_bytes` False skips
    the hashing of the file (the render path never does)."""
    found, approved = _stock_set(task_id, store, rid, code)
    return _stock_one(task_id, config, store, rid, found, approved, slot, pick, code, check_bytes)


def _stock_assets(ctx: steps.Context, store, rid: str, review: dict, code: str) -> dict:
    """{slot: {"asset", "path"}} of the approved pictures and clips of the review's picks. With no pick it is {} and nothing is read. Otherwise every pick must be an asset of the
    set that was fetched for this task, the set's approval must hold its current hash, each file must hash to the set's sha256 again, and each licence must be in
    STOCK_LICENCES or be `unverified` with its own approval (this task, this sha256, a source the project still uses). Anything else is `StepFailure(code)`: `media_not_approved`
    before the step goes on (Continue), `asset_not_approved` when the engine would be given a picture."""
    picks = review.get("slot_assets") or {}
    if not picks:
        return {}
    found, approved = _stock_set(ctx.task_id, store, rid, code)
    config = ctx.services.get("config")
    return {slot: _stock_one(ctx.task_id, config, store, rid, found, approved, slot, pick, code) for slot, pick in sorted(picks.items())}


def _used_slots(beats: dict) -> set:
    """The slot ids the layouts of a beats.json hold in their parameters: what the renderer will ask a picture for."""
    return {v for e in beats.get("layouts") or [] if isinstance(e, dict) for v in (e.get("params") or {}).values() if isinstance(v, str)}


def _page_parts(page) -> tuple:
    """(host, sha256 of the page text) of an open-web asset's source page, or ("", "") when it holds no https address."""
    found = PAGE_HOST.fullmatch(page) if isinstance(page, str) else None
    return (found.group(1).lower(), hashlib.sha256(page.encode("utf-8")).hexdigest()) if found else ("", "")


# --- the steps ---------------------------------------------------------------------------------------------------------------


def has_script(text: str) -> bool:
    """Whether a post file has a ```script block, the beats of a short video (a text post has none)."""
    return bool(SCRIPT_BLOCK.search(text or ""))


def _post_text(ctx: steps.Context) -> str:
    raw = _read(ctx, ctx.args["post"], POST_LIMIT, "post", "post")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise steps.StepFailure("post_not_text", "post") from None


def _take(ctx: steps.Context, state: dict) -> dict:
    store, _, rid = _handles(ctx)
    text = _post_text(ctx)
    found = NETWORK_LINE.search(text)
    if not found:
        raise steps.StepFailure("no_platform", "post", "", "add a `- Network: <platform>` line to the post's header, then start this task again")
    platform = found.group(1).lower()
    data = _asked(store.platform_file, platform)
    if not isinstance(data, dict) or "video" not in data:
        raise steps.StepFailure("platform_has_no_video", "post", "", "this platform has no video entry in its data file")
    if not has_script(text):
        raise steps.StepFailure("no_script", "post", "", "write the script first (the flow short-video), then record it")
    _asked(store.bind, rid, ctx.task_id)
    return {"platform": platform, "bound": True}


def _platform(state: dict) -> str:
    return state["steps"]["take"]["result"]["platform"]


def _transcribe(ctx: steps.Context, state: dict) -> dict:
    store, _, rid = _handles(ctx)
    model = _asked(store.setting, "transcriber_model") or DEFAULT_TRANSCRIBER_MODEL
    language = _asked(store.setting, "language") or DEFAULT_LANGUAGE
    raw, out = _asked(store.raw, rid), _asked(store.path, rid, TRANSCRIPT, False)
    _call(ctx, "transcriber:speech", "transcribe", ["--in", raw, "--model", str(model), "--language", str(language), "--timestamps", "dtw",
                                                    "--out", out, "--max-seconds", "300"])
    doc = _json(store, rid, TRANSCRIPT)
    if not isinstance(doc, dict) or not isinstance(doc.get("words"), list) or not doc["words"]:
        raise steps.StepFailure("transcript_invalid", "transcript")
    return {"words": len(doc["words"])}


def _prosody_due(state: dict) -> bool:
    return steps.step_status(state, "transcribe") == "done" and steps.step_status(state, "review") != "done"


def _prosody(ctx: steps.Context, state: dict) -> dict:
    """The intonation of the recording, computed on this computer from the RAW transcript (the provider checks one row for each raw word, keyed by the index). Answers the number of rows only."""
    store, _, rid = _handles(ctx)
    raw, transcript = _asked(store.raw, rid), _asked(store.path, rid, TRANSCRIPT)
    _call(ctx, "transcriber:speech", "prosody", ["--in", raw, "--transcript", transcript, "--out", _asked(store.path, rid, PROSODY, False), "--timeout", "300", "--max-seconds", "300"])
    doc = _json(store, rid, PROSODY)
    if not isinstance(doc, dict) or not isinstance(doc.get("words"), list) or not doc["words"]:
        raise steps.StepFailure("prosody_invalid", "prosody")
    return {"words": len(doc["words"])}


def _analyse(ctx: steps.Context, state: dict) -> dict:
    store, _, rid = _handles(ctx)
    done = _call(ctx, "renderer:video", "analyse", ["--in", _asked(store.raw, rid), "--out", _asked(store.path, rid, ANALYSIS, False)])
    return {"duration": _num(done.get("duration")), "silences": _num(done.get("silences")), "has_audio": done.get("has_audio") is True}


def _still_due(state: dict) -> bool:
    return steps.step_status(state, "analyse") == "done" and steps.step_status(state, "review") != "done"


def still_offset(analysis: dict) -> int:
    """Where in the recording the still is taken, in milliseconds: about a second and a half in, but just before the first speech when the
    recording opens with a long silence, and always inside the recording. A field of the wrong shape is a ValueError."""
    duration = analysis["facts"]["duration"]
    if type(duration) not in (int, float) or not 0 < duration < 10 ** 6:
        raise ValueError("duration")
    at = STILL_DEFAULT_MS
    for silence in analysis.get("silences") or []:
        start, end = silence["start"], silence["end"]
        if type(start) not in (int, float) or type(end) not in (int, float):
            raise ValueError("silences")
        if start <= 0.1:
            if end - start >= STILL_LONG_SILENCE - 1e-6 and end < duration:
                at = int(end * 1000) - STILL_BEFORE_SPEECH_MS
            break
    return max(0, min(at, int(duration * 1000) - STILL_EDGE_MS))


def _still(ctx: steps.Context, state: dict) -> dict:
    store, _, rid = _handles(ctx)
    at = still_offset(_json(store, rid, ANALYSIS))
    done = _call(ctx, "renderer:video", "still", ["--in", _asked(store.raw, rid), "--at-ms", str(at), "--out", _asked(store.folder, rid)])
    name = os.path.basename(str(done.get("name") or ""))
    if not STILL_NAME.fullmatch(name):
        raise steps.StepFailure("provider_output_invalid", "still")
    return {"name": name}


def _counts(edl: dict) -> dict:
    norm = edl.get("normalisation") or {}
    return {"retimed": len(norm.get("retimed_words") or []), "unplaced": len(norm.get("unplaced_words") or []),
            "dropped_segments": len(norm.get("dropped_segments") or [])}


def _retakes(ctx: steps.Context, state: dict) -> dict:
    store, _, rid = _handles(ctx)
    done = _call(ctx, "renderer:video", "base", ["--transcript", _asked(store.path, rid, TRANSCRIPT), "--analysis", _asked(store.path, rid, ANALYSIS),
                                                  "--out", _asked(store.path, rid, PROPOSAL_EDL, False), "--retakes", "propose"])
    edl = _json(store, rid, PROPOSAL_EDL)
    return {"proposals": len(edl.get("proposals") or []), "cut_by_rule": sum(1 for p in edl.get("proposals") or [] if p.get("default") == "cut"),
            "kept_ranges": _num(done.get("kept_ranges")), "out_seconds": _num(done.get("out_seconds")),
            **_counts(edl)}


def _post_path(ctx: steps.Context) -> str:
    """The post's path for the renderer: read once more through the engine's own reader first, so a link put in place since `take` is refused."""
    _read(ctx, ctx.args["post"], POST_LIMIT, "post", "post")
    return os.path.join(os.path.realpath(ctx.project), *ctx.args["post"].split("/"))


def _beat_args(ctx: steps.Context, transcript: str, out: str) -> list:
    store, _, _ = _handles(ctx)
    flags = ["--post", _post_path(ctx), "--transcript", transcript, "--checker", _asked(store.checker), "--vocabulary", _asked(store.reference, VOCABULARY),
            "--out", out]
    return flags


def _align_proposal(ctx: steps.Context, state: dict) -> dict:
    store, _, rid = _handles(ctx)
    done = _call(ctx, "renderer:video", "align", _beat_args(ctx, _asked(store.path, rid, TRANSCRIPT), _asked(store.path, rid, PROPOSAL_BEATS, False)))
    return {"beats": _num(done.get("beats")), "overlays": _num(done.get("overlays")), "layouts": _num(done.get("layouts")),
            "unmatched": len(done.get("unmatched") or [])}


def _below_threshold(beats: dict) -> int:
    return sum(1 for r in beats.get("report") or [] if r.get("preset") and not r.get("matched") and "fallback" not in r)


def _review_decision(ctx: steps.Context, state: dict) -> dict:
    """The question "Check the captions": fixed lines with counts, never a word of the transcript."""
    store, _, rid = _handles(ctx)
    beats = _json(store, rid, PROPOSAL_BEATS)
    still = (state["steps"].get("still") or {}).get("result") or {}
    cut = sum(1 for p in _json(store, rid, PROPOSAL_EDL).get("proposals") or [] if p.get("default") == "cut")
    note = _prefill_sounds(store, rid, state)
    lines = [f"{state['steps']['transcribe']['result']['words']} words were transcribed.",
             f"In {_below_threshold(beats)} parts, what was said matches the script poorly.",
             "A picture was made to show where the face is." if STILL_NAME.fullmatch(str(still.get("name") or "")) else "No picture was made to show where the face is.",
             f"{cut} repeated take{'' if cut == 1 else 's'} will be cut by rule; open the captions to keep one."] + ([note] if note else []) + [REVIEW_NEXT]
    return {"title": "Check the captions", "body": "\n".join(lines)}


PREFILLED_LINE = "The sounds were filled in from the sound guide: look at them and change what you like before you approve them."
GUIDE_UNUSABLE_LINE = "The sound guide could not be read, so no sounds were filled in."


def _prefill_sounds(store, rid: str, state: dict):
    """The one place a new video's review is first written with sounds in it (VQ-P5-4a, decision D1): when the video first waits at the caption review and no `review.json` exists, the review's
    `audio` is filled from the sound guide and the library (audio_set.prefill) and the review is stored. A review that exists is never filled again, so a choice the person removed is never put
    back. Nothing is filled for a recording with no sound, for a library that holds no role of the guide, or when the checkout has no guide. Returns the line the question shows (the fill was made,
    or the guide could not be read), else None. The set is not approved by this: the person approves it by its hash before the video continues."""
    if _exists(store, rid, REVIEW) or ((state["steps"].get("analyse") or {}).get("result") or {}).get("has_audio") is not True:
        return None
    try:
        guide = store.sound_guide()
    except Exception as e:      # the service's own closed code: a checkout with no guide fills nothing and says nothing; a guide that does not match says so
        return None if getattr(e, "code", "") == "not_found" else GUIDE_UNUSABLE_LINE
    try:
        audio = audio_set.prefill(guide, store.audio_listing())
    except Exception:      # a library that cannot be read fills nothing; the approval of the sounds meets the same error where it matters
        return None
    if not audio:
        return None
    made = _asked(store.write_new, rid, REVIEW, _dump(captions.check_review(dict(captions.new_review(), audio=audio))))      # create-if-absent: a review that appeared since the check is left alone
    return PREFILLED_LINE if made is not None else None


def _load_review(store, rid: str) -> dict:
    if not _exists(store, rid, REVIEW):
        return captions.new_review()
    return captions.check_review(_json(store, rid, REVIEW))


def _remap(ctx: steps.Context, state: dict) -> dict:
    """The edited transcript the later steps read: the person's, or the transcript itself when nothing was edited, hardened word by word and
    scanned for credentials. It removes nothing: the review and the edited transcript hold the person's work."""
    store, _, rid = _handles(ctx)
    review = _load_review(store, rid)
    _stock_assets(ctx, store, rid, review, "media_not_approved")      # Continue: a pick that is not approved (or a web picture with no approval of its own) stops here
    _audio_items(ctx, store, rid, review, state, "audio_not_approved")      # Continue: a sound that is not approved, a file that changed, a recording with no sound stops here (VQ-P5-2)
    if _exists(store, rid, EDITED):
        edited = captions.check_edited(_json(store, rid, EDITED))
    else:
        edited = captions.start_edited(_json(store, rid, TRANSCRIPT))
    for word in edited["words"]:
        try:
            captions.harden_word(word["text"], "word")
        except captions.CaptionError as e:
            raise steps.StepFailure(e.code, "transcript.edited") from None
    if workcopy.scan(" ".join(w["text"] for w in edited["words"]).encode("utf-8")):
        raise steps.StepFailure("credential_in_transcript", "transcript.edited")
    _asked(store.write, rid, EDITED, _dump(edited))
    return {"words": len(edited["words"]), "edited": sum(1 for w in edited["words"] if w.get("edited")),
            "estimated": sum(1 for w in edited["words"] if w.get("estimated"))}


def _face_args(review: dict) -> list:
    box = (review or {}).get("face_box")
    found = ["--face-box", "{x},{y},{w},{h}".format(**box)] if box else []
    return found


def _choice_args(review: dict) -> list:
    """The flags of the video's own choices (P2a: the caption block and position, the camera's mode, factor and push-in), only those the review holds: no choice, no flag."""
    args = []
    for key, flag in (("block", "--caption-block"), ("position", "--caption-position")):
        if key in review["caption"]:
            args += [flag, review["caption"][key]]
    for key, flag in (("mode", "--zoom"), ("factor", "--zoom-factor"), ("push_in", "--push-in")):
        if key in review["zoom"]:
            args += [flag, str(review["zoom"][key])]
    return args


def _identity(ctx: steps.Context):
    """The text of the project's identity, or None when there is none (steps.read_file's `missing`)."""
    try:
        data = steps.read_file(ctx, "docs/brand/identity.md", theme.IDENTITY_LIMIT)
    except steps.StepFailure as e:
        if e.code == "missing":
            return None
        raise steps.StepFailure(e.code, "identity") from None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise steps.StepFailure("theme_unreadable", "identity") from None


def _base(ctx: steps.Context, state: dict) -> dict:
    store, _, rid = _handles(ctx)
    edited = captions.check_edited(_json(store, rid, EDITED))
    review = _load_review(store, rid)
    flags, record = theme.theme_from_text(_identity(ctx), _asked(store.root), review["theme"] == "default")
    flags, record = theme.with_fonts(flags, record, review["fonts"], _asked(store.root))
    out = _asked(store.path, rid, EDL, False)
    args = ["--transcript", _asked(store.path, rid, EDITED), "--analysis", _asked(store.path, rid, ANALYSIS), "--out", out, "--retakes", "propose"] + _face_args(review) + _choice_args(review) + flags
    done = _call(ctx, "renderer:video", "base", args)
    confirm, by_rule, unmatched = [], 0, 0
    entries = captions.cut_entries(review, _json(store, rid, PROPOSAL_EDL))      # what the person saw as cut: theirs and the rule's
    if entries:
        confirm, lost = captions.confirmed_ids(dict(review, confirmed_retakes=entries), edited, _json(store, rid, EDL).get("proposals") or [])
        unmatched = sum(1 for r in lost if r.get("rule"))
        by_rule = sum(1 for r in entries if r.get("rule")) - unmatched
        lost = [r for r in lost if not r.get("rule")]      # a rule's own proposal that an edit made stale is counted and never cut; it stops nothing
        if lost:      # the retake the person confirmed is no longer there: it is shown unconfirmed when the captions open again
            edited["facts"] = dict(edited.get("facts") or {}, revision=review["revision"] + 1)
            _asked(store.write, rid, EDITED, _dump(edited))
            _asked(store.write, rid, REVIEW, _dump(captions.drop_confirmations(review, lost)))
            raise steps.StepFailure("retake_lost", "retakes", "", "open the caption review again and confirm the retake again")
        if confirm:
            done = _call(ctx, "renderer:video", "base", args + [x for i in confirm for x in ("--confirm", i)])
    edl = _json(store, rid, EDL)
    return {"kept_ranges": _num(done.get("kept_ranges")), "out_seconds": _num(done.get("out_seconds")), "retakes_confirmed": len(confirm), "retakes_by_rule": by_rule, "retakes_unmatched": unmatched,
            "face_box": "set" if review["face_box"] else "default", "theme": {"source": record.get("source"), "reason": record.get("reason")},
            **({"caption": dict(review["caption"])} if review["caption"] else {}), **({"zoom": dict(edl.get("zoom") or review["zoom"])} if review["zoom"] else {}),
            **({"fonts": dict(review["fonts"])} if review["fonts"] else {}), **_counts(edl)}


SLOT_FALLBACK = "a picture"      # the description when the person gave neither `show` nor search words that fit the renderer's limits (`slot_description_min`, `slot_description_max`, read from the vocabulary file)


def _catalogue_blocks(store) -> dict:
    """The blocks of the project's catalogue, read as data through the media store seam (`store.catalogue()`; a step module imports no module that calls a provider, limit L30): the
    one source of an added animation's kind and picture kinds, review-only presets included (the shared vocabulary file holds none of them). A catalogue that cannot be read
    (`catalogue_unreadable`, `catalogue_stale`) is `step_output_invalid` with the field `catalogue`."""
    try:
        return store.catalogue()["blocks"]
    except Exception as e:      # media_animation.CatalogueError, by its code: the class cannot be imported here
        if getattr(e, "code", "") in ("catalogue_unreadable", "catalogue_stale"):
            raise steps.StepFailure("step_output_invalid", "catalogue") from None
        raise


def _slot_row(store, entry: dict, a: dict, blocks: dict, slot=None, param=None, words=None) -> dict:
    """The row of beats.json `slots` for an added layout or picture overlay drawn with its approved picture, made as the renderer's aligner makes its own
    (providers/renderer/_align.py build_beats): `slot` is the entry's id, `beat` its beat, `param` the picture parameter, `type` the picture kinds of the added animation's block read
    from `blocks` (the catalogue's entries) joined with `|`, `description` what the person said the picture shows (`show`), else the search words, else SLOT_FALLBACK, inside the
    vocabulary file's limits (`slot_description_min`, `slot_description_max`). A block the catalogue does not hold is `step_output_invalid` with the field `catalogue`. `slot`,
    `param` and `words` name another picture of the same animation (`a["more"]`, P4e): the row is made for that slot and parameter, with that slot's own search words."""
    slot, param, words = slot or entry["id"], param or a["asset_param"], a.get("words") if words is None else words
    try:
        spec = blocks[a["block"]]["params"][param]
        kinds = spec["type"] if isinstance(spec["type"], list) else [spec["type"]]
    except (KeyError, TypeError):
        raise steps.StepFailure("step_output_invalid", "catalogue") from None
    where = _asked(store.reference, VOCABULARY)
    try:
        with open(where, "rb") as f:
            vocab = json.loads(f.read())
        low, high = vocab["limits"]["slot_description_min"], vocab["limits"]["slot_description_max"]
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        raise steps.StepFailure("step_output_invalid", "vocabulary") from None
    kinds = [k for k in kinds if k in ("image", "clip")]
    words = next((w.strip() for w in words or [] if isinstance(w, str) and low <= len(w.strip()) <= high), SLOT_FALLBACK)
    return {"slot": slot, "beat": entry["beat"], "param": param, "type": "|".join(kinds), "description": words}


def _add_slot_row(store, beats: dict, entry: dict, a: dict, blocks: dict, slot=None, param=None, words=None) -> None:
    rows = beats.setdefault("slots", [])
    if not any(isinstance(r, dict) and r.get("slot") == (slot or entry["id"]) for r in rows):
        rows.append(_slot_row(store, entry, a, blocks, slot, param, words))


def fit_clip_entries(beats: dict, edl: dict, clips: dict) -> list:
    """Lower `word_to` of each entry of `beats` whose slot holds an approved clip, when its beat would outlast the clip, to the last word whose beat fits the clip with
    CLIP_SPARE_FRAMES frames to spare (V9b-5c). `clips` is `{slot: seconds}`. Edits `beats` in place and returns the slots shortened, in the order met. The beat's length is the
    renderer's (providers/renderer/_edl.py resolve_timeline): the last word's end plus `tail`, at least `min_duration`, at most `max_duration`; a later beat or the video's
    end can only shorten it. A preset outside CLIP_TIMING is `asset_type`; a beat whose first word alone does not fit is `clip_too_short`."""
    fps = edl["fps"]
    words = {w["index"]: w for w in edl["words"]}
    order = sorted(words)
    shortened = []
    for bucket in ("layouts", "overlays"):
        for e in beats.get(bucket) or []:
            slot = (e.get("params") or {}).get("asset")
            if slot not in clips:
                continue
            t = CLIP_TIMING.get(e["preset"])
            if t is None:
                raise steps.StepFailure("asset_type", slot)
            frames = int(round(min(clips[slot], CLIP_SECONDS_MAX) * fps))
            room = (frames - CLIP_SPARE_FRAMES) / fps
            start = words[e["word_from"]]["start"]

            def span(to, start=start, t=t):
                end = max(words[to]["end"] + t["tail"], start + t["min_duration"])
                if t["max_duration"]:
                    end = min(end, start + t["max_duration"])
                return end - start

            if span(e["word_to"]) <= room + 1e-9:
                continue
            fits = [i for i in order if e["word_from"] <= i <= e["word_to"] and span(i) <= room + 1e-9]
            if not fits:
                raise steps.StepFailure("clip_too_short", slot, "", CLIP_SHORT_NEXT)
            e["word_to"] = max(fits)
            shortened.append(slot)
    return shortened


def _align(ctx: steps.Context, state: dict) -> dict:
    store, _, rid = _handles(ctx)
    edited = captions.check_edited(_json(store, rid, EDITED))
    review = _load_review(store, rid)
    edl, proposal = _json(store, rid, EDL), _json(store, rid, PROPOSAL_BEATS)
    live = {w["index"] for w in edl.get("words") or []}
    anchors, lost = captions.anchors_current(review, edited, live)
    if lost:
        raise steps.StepFailure("anchor_lost", f"beat{lost[0]}", "", "open the caption review again and anchor the beat again")
    placed, gone = captions.animations_current(review, edited, live)
    if gone:
        raise steps.StepFailure("animation_lost", gone[0], "", "open the caption review again and place the animation again, or remove it")
    effects, vanished = captions.effects_current(review, edited, live)
    if vanished:
        raise steps.StepFailure("effect_lost", vanished[0], "", "open the caption review again and place the effect again, or remove it")
    grades, faded = captions.lut_grades_current(review, edited, live)
    if faded:
        raise steps.StepFailure("lut_grade_lost", faded[0], "", "open the caption review again and place the look again, or remove it")
    stock = _stock_assets(ctx, store, rid, review, "media_not_approved")
    args = _beat_args(ctx, _asked(store.path, rid, EDITED), _asked(store.path, rid, BEATS, False)) + ["--edl", _asked(store.path, rid, EDL)]
    for slot in proposal.get("slots") or []:      # a slot with an approved picture is left to the renderer; an empty one is the person's choice (`stock` with no pick reads as none), else none
        if slot["slot"] in stock:
            continue
        choice = review["empty_slots"].get(slot["slot"], "none")
        args += ["--empty-slot", f"{slot['slot']}={'none' if choice == 'stock' else choice}"]
    for beat, (first, last) in sorted(anchors.items()):
        args += ["--anchor", f"{beat}={first}-{last}"]
    done = _call(ctx, "renderer:video", "align", args)
    beats = _json(store, rid, BEATS)
    dropped = set(review["dropped_beats"])
    if dropped:
        beats["overlays"] = [e for e in beats.get("overlays") or [] if e.get("beat") not in dropped]
        beats["layouts"] = [e for e in beats.get("layouts") or [] if e.get("beat") not in dropped]
    if placed:
        blocks = _catalogue_blocks(store)
        added = beats.setdefault("overlays", [])
        for a in placed:
            entry = {"id": a["id"], "beat": captions.ANIMATION_BEAT_BASE + int(a["id"][1:]), "preset": a["preset"], "params": a["params"],
                     "block": a["block"], "word_from": a["word_from"], "word_to": a["word_to"], "score": 1.0}
            if a.get("asset_param"):      # an added layout: drawn only with its approved picture (its slot is its id), else not at all
                if a["id"] not in stock:
                    continue
                entry["params"] = dict(a["params"], **{a["asset_param"]: a["id"]})
                _add_slot_row(store, beats, entry, a, blocks)
                for other in a.get("more") or []:      # the other pictures (P4e): each is put in the params and given its slot row only when it has an approved pick, so the beat is drawn with the pictures there are
                    if other["slot"] in stock:
                        entry["params"][other["param"]] = other["slot"]
                        _add_slot_row(store, beats, entry, a, blocks, other["slot"], other["param"], other["words"])
                beats.setdefault("overlays" if a.get("pic_kind") == "overlay" else "layouts", []).append(entry)
                continue
            if (blocks.get(a["block"]) or {}).get("kind") == "layout":      # a text-only layout (no picture parameter) is a layout, not an overlay: the renderer refuses a layout preset in `overlays`
                beats.setdefault("layouts", []).append(entry)
            elif a["block"] in blocks:
                added.append(entry)
            else:
                raise steps.StepFailure("step_output_invalid", "catalogue")
    skipped = set(review["dropped_punches"])      # the script's punches the person dropped stay dropped, whatever the alignment finds
    kept_punches = [p for p in beats.get("punches") or [] if p.get("beat") not in skipped]
    changed = len(kept_punches) != len(beats.get("punches") or [])
    if changed:
        if kept_punches:
            beats["punches"] = kept_punches
        else:
            beats.pop("punches", None)
    if effects:
        beats["effects"] = effects
    if grades:
        beats["lut_grades"] = grades      # the looks over words (VQ-P10b); a video with none keeps the file it had
    followed = 0
    for row in beats.get("slots") or []:      # a cutaway that follows the look: `lut_follow` true on its row, never false (absent is false)
        if row.get("slot") in review["slot_follow"]:
            row["lut_follow"] = True
            followed += 1
    transitions, adrift = captions.transitions_current(review, edited, live, beats)      # after the drops and the added animations: a beat anchor names an entry that is left
    if adrift:
        raise steps.StepFailure("transition_lost", adrift[0], "", "open the caption review again and place the transition again, or remove it")
    if transitions:
        beats["transitions"] = transitions
    section = _audio_section(store, review, edited, live, beats, state)      # VQ-P5-2: after the drops and the added animations: a beat anchor names an entry that is left
    want = {"look": review["lut_grade"]} if review["lut_grade"] else None      # the video's look (VQ-P10b)
    if section != (edl.get("audio") or {}) or edl.get("lut_grade") != want:      # written only when it moved, once: a video with no sound choice and no look keeps the edit list it had
        edl = {k: v for k, v in edl.items() if k not in ("audio", "lut_grade")}
        if section:
            edl["audio"] = section
        if want:
            edl["lut_grade"] = want
        _asked(store.write, rid, EDL, _dump(edl))
    clips = {s: a["asset"]["seconds"] if isinstance(a["asset"].get("seconds"), (int, float)) and not isinstance(a["asset"]["seconds"], bool) else 0
             for s, a in stock.items() if a["asset"].get("kind") == "clip"}
    trimmed = []
    if clips:      # a cutaway ends with its clip (V9b-5c): the set was made at the edit list's rate, and no beat may outlast its clip
        if (_optional_json(store, rid, STOCK_SET) or {}).get("clip_fps") != edl["fps"]:
            raise steps.StepFailure("clip_fps_changed", sorted(clips)[0], "", "fetch the picks again and approve the media set again")
        trimmed = fit_clip_entries(beats, edl, clips)
    if dropped or placed or changed or effects or transitions or trimmed or grades or followed:
        _asked(store.write, rid, BEATS, _dump(beats))
    found = {"beats": _num(done.get("beats")), "overlays": len(beats.get("overlays") or []), "layouts": len(beats.get("layouts") or []),
             "unmatched": len([b for b in done.get("unmatched") or [] if b not in dropped]), "anchored": len(anchors), "dropped": len(dropped),
             "animations": len(placed), "punches": len(beats.get("punches") or []), "effects": len(effects)}
    if transitions:
        found["transitions"] = len(transitions)      # only a video with a transition adds the key
    if section:
        found["audio"] = {"bed": bool(section.get("bed")), "events": len(section.get("sfx_by_event") or {}), "sfx": len(section.get("sfx") or []), "loudness": "loudness" in section}      # only a video with an audio section adds the key
    if review["lut_grade"] or grades or followed:
        found["looks"] = {"video": bool(review["lut_grade"]), "spans": len(grades), "followed": followed}      # only a video with a look or a follow adds the key
    if stock:
        found["pictures"] = len(stock)      # the approved pictures; only a video that has some adds the key
    if clips:
        found["clips"], found["clips_shortened"] = len(clips), len(trimmed)      # only a video that draws a clip adds the keys
    return found


def _check(ctx: steps.Context, state: dict) -> dict:
    store, _, rid = _handles(ctx)
    done = _call(ctx, "renderer:video", "check", ["--edl", _asked(store.path, rid, EDL), "--beats", _asked(store.path, rid, BEATS),
                                                   "--vocabulary", _asked(store.reference, VOCABULARY),
                                                   "--platform-file", _asked(store.platform_path, _platform(state))])
    return {"ok": True, "out_seconds": _num(done.get("out_seconds"))}


def _edit_flags(store, rid: str, state: dict, pictures: dict, sounds: dict) -> list:
    """The flags `render` and `draft` share: the edit list, the beats, the recording, the folder, the platform file (for the render's own document checks), the vocabulary, then each
    approved picture a beat draws and each approved sound, by id, with the sha256 the approval recorded (the engine checks it at intake)."""
    flags = ["--edl", _asked(store.path, rid, EDL), "--beats", _asked(store.path, rid, BEATS),
             "--in", _asked(store.raw, rid), "--out", _asked(store.folder, rid),
             "--platform-file", _asked(store.platform_path, _platform(state)),
             "--vocabulary", _asked(store.reference, VOCABULARY)]
    for slot, found in sorted(pictures.items()):
        flags += ["--asset", f"{slot}={found['path']}", "--asset-sha256", f"{slot}={found['asset']['sha256']}"]
    for name, found in sorted(sounds.items()):
        flags += ["--audio", f"{name}={found['path']}", "--audio-sha256", f"{name}={found['item']['sha256']}"]
    return flags


# --- the draft (VQ-P11-2) -----------------------------------------------------------------------------------------------------


def _file_sha(store, rid: str, name: str):
    """The sha256 of a work file, or None when it is not there."""
    return _asked(store.sha256, rid, name) if _exists(store, rid, name) else None


def _now_files(store, rid: str) -> dict:
    """The parts of a draft's inputs that a file of the recording's folder tells, as they are now (draft_set.FILE_KEYS)."""
    return {"edl": _asked(store.sha256, rid, EDL), "beats": _asked(store.sha256, rid, BEATS), "stock_approval": _file_sha(store, rid, STOCK_APPROVED),
            "audio_approval": _file_sha(store, rid, AUDIO_APPROVED), "transcript": _file_sha(store, rid, EDITED), "review": _file_sha(store, rid, REVIEW)}


def _draft_inputs(store, rid: str, state: dict, pictures: dict, sounds: dict) -> dict:
    """The inputs a draft is drawn from, as draft_set.inputs_doc holds them: the edit list and the beats as stored, the approved pictures and sounds handed over, the files that approve the media
    set and the sounds, the edited transcript and the review, and the vocabulary and the platform file the draft is handed."""
    now = _now_files(store, rid)
    return draft_set.inputs_doc(now["edl"], now["beats"],
                                [{"slot": slot, "sha256": found["asset"]["sha256"]} for slot, found in pictures.items()],
                                [{"id": name, "sha256": found["item"]["sha256"]} for name, found in sounds.items()],
                                now["stock_approval"], now["audio_approval"], now["transcript"], now["review"],
                                _asked(store.reference_sha256, VOCABULARY), _asked(store.platform_sha256, _platform(state)))


def _draft_record(store, rid: str):
    """`draft.json` as the step wrote it, or a StepFailure `draft_missing` when it is not there or is not that."""
    found = _optional_json(store, rid, DRAFT_JSON)
    if not draft_set.check_record(found):
        raise steps.StepFailure("draft_missing", "draft", "", DRAFT_DONE_NEXT)
    return found


def _draft_held(store, rid: str, inputs=None) -> dict:
    """The record of the draft when the person's word holds: `draft-approved.json` approves this draft's sha256 and its inputs hash, the file is still the one that was drawn, and the files that
    tell the inputs are what they were (with `inputs`, every part of them). `draft_missing` (no record, no file), `draft_not_approved` (no approval of this draft), `draft_changed` (an input or the file
    changed). The check of the person's word on a draft; it reads a draft and never a render."""
    record = _draft_record(store, rid)
    if not _exists(store, rid, record["name"]) or _asked(store.sha256, rid, record["name"]) != record["sha256"]:
        raise steps.StepFailure("draft_missing", "draft", "", DRAFT_DONE_NEXT)
    if not draft_set.approval_matches(_optional_json(store, rid, DRAFT_APPROVED), record):
        raise steps.StepFailure("draft_not_approved", "draft", "", DRAFT_NEXT)
    if draft_set.changed_files(record, _now_files(store, rid)) or (inputs is not None and inputs != record["inputs"]):
        raise steps.StepFailure("draft_changed", "draft", "", DRAFT_DONE_NEXT)
    return record


def _render_of_these_inputs(store, rid: str, inputs_sha: str) -> bool:
    """Whether `render.json` names a render that is in the recording's folder, whole, and that was made under a draft with these inputs (its `draft_inputs_sha256`)."""
    record = _optional_json(store, rid, RENDER_JSON)
    if not isinstance(record, dict) or record.get("draft_inputs_sha256") != inputs_sha:
        return False
    name, digest = record.get("name"), record.get("sha256")
    return isinstance(name, str) and bool(RENDER_NAME.fullmatch(name)) and isinstance(digest, str) and _exists(store, rid, name) and _asked(store.sha256, rid, name) == digest


def _draft_due(state: dict) -> bool:
    """The draft is made after `check` and before the review of it, once a cycle: not again after it was done or skipped (a redo prepares it again), and never once the render is done."""
    return steps.step_status(state, "check") == "done" and steps.step_status(state, "draft") not in ("done", "skipped") and steps.step_status(state, "render") != "done"


def _draft(ctx: steps.Context, state: dict) -> dict:
    """A side step: the renderer's `draft` of the edit `render` will make. An engine that cannot draft (`draft_unsupported`) and any failure is `skipped` with its code, and the video goes on
    as before (decision 4 of VQ-P11): the review shows the storyboard alone and the render starts with no wait."""
    store, engine, rid = _handles(ctx)
    pictures = _drawn_pictures(ctx, store, rid, "asset_not_approved")
    review = _load_review(store, rid)
    sounds = _audio_items(ctx, store, rid, review, state, "audio_not_approved")
    flags = _edit_flags(store, rid, state, pictures, sounds)
    try:
        done = engine.call("renderer:video", "draft", flags, TIMEOUTS["draft"])
    except steps.StepFailure:
        raise
    except Exception as e:      # the engine's own failure: a closed code (a refusal that names `draft_unsupported` keeps that word)
        code = getattr(e, "code", "")
        if code == "refused" and str(getattr(e, "reason", "")).split(" ")[0] == "draft_unsupported":
            raise steps.StepFailure("draft_unsupported", "draft") from None
        raise steps.StepFailure(SERVICE_CODES.get(code, "engine_failed"), "draft", "media") from None
    done = done if isinstance(done, dict) else {}
    name, digest = str(done.get("file") or ""), done.get("sha256")
    if os.path.basename(str(done.get("path") or "")) != name:
        raise steps.StepFailure("provider_output_invalid", "draft")
    if not DRAFT_NAME.fullmatch(name) or not isinstance(digest, str) or not SHA256.fullmatch(digest) or name[6:18] != digest[:12]:      # never a render's name: a `render-` name is refused here
        raise steps.StepFailure("provider_output_invalid", "draft")
    if done.get("profile") != "draft" or done.get("verified") is not True or done.get("platform_checked") is not True:
        raise steps.StepFailure("provider_output_invalid", "draft")
    size = done.get("bytes")
    output = done.get("output") if isinstance(done.get("output"), dict) else {}
    seconds = _num(output.get("duration")) or _num(done.get("out_seconds"))
    if type(size) is not int or size < 1 or seconds is None or seconds <= 0:
        raise steps.StepFailure("provider_output_invalid", "draft")
    _asked(store.path, rid, name)      # the file is in the recording's folder
    if _asked(store.sha256, rid, name) != digest:
        raise steps.StepFailure("draft_differs", "draft")
    record = draft_set.make_record(name, digest, size, seconds, _draft_inputs(store, rid, state, pictures, sounds))
    _asked(store.write, rid, DRAFT_JSON, _dump(record))
    return {"name": name, "sha256": digest, "size": size, "inputs_sha256": record["inputs_sha256"]}


def _draft_review_due(state: dict) -> bool:
    """The person is asked about the draft only when one was made."""
    return steps.step_status(state, "draft") == "done"


def _draft_review_decision(ctx: steps.Context, state: dict) -> dict:
    """The question "Look at the draft": fixed lines, never a word of the transcript."""
    lines = ["A draft of the edit is ready: smaller and faster than the final video.",
             "Watch it on the platform's page (a page opened on a phone cannot show it yet), or in this chat when this app may send videos.",
             "If it is right, make the final video. To change something, change the captions: a new draft is made."]
    store, _, rid = _handles(ctx)
    return {"title": "Look at the draft", "body": "\n".join(lines), "payload": {"draft_sha256": _draft_record(store, rid)["sha256"], "inputs_sha256": _draft_record(store, rid)["inputs_sha256"]}}      # the question names the draft and the inputs its `continue` is the word for


def _draft_ready(ctx: steps.Context, state: dict, found: dict):
    """The check when the person answered `continue` at `draft-review`, from any channel: the answer is the person's word on the draft the question's payload names (its sha256 and its inputs
    hash). When that draft is no longer the current record (a new one was made, the record or the file is gone) or an input changed since it was drawn, nothing is failed: BACK sends the video to
    `remap`, which makes a new draft and asks again. Otherwise the approval is written, bound to that draft and inputs, as `video-draft-approve` writes it."""
    store, _, rid = _handles(ctx)
    record = _optional_json(store, rid, DRAFT_JSON)
    if not draft_set.check_record(record) or not _exists(store, rid, record["name"]) or _asked(store.sha256, rid, record["name"]) != record["sha256"]:
        return steps.BACK
    if not store.draft_seen_by((found or {}).get("actor")):      # VQ-P11-2: the word counts only from someone who could see the draft: the terminal, the page on this computer, or a messaging sender who holds the preview
        return steps.Ask(DRAFT_ON_PAGE_LINE)
    named = (found or {}).get("payload") or {}
    if named.get("draft_sha256") != record["sha256"] or named.get("inputs_sha256") != record["inputs_sha256"] or draft_set.changed_files(record, _now_files(store, rid)):
        return steps.BACK
    if not draft_set.approval_matches(_optional_json(store, rid, DRAFT_APPROVED), record):
        _asked(store.write, rid, DRAFT_APPROVED, _dump(draft_set.make_approval(record, ctx.now(), ctx.task_id)))
    _draft_held(store, rid)
    return None


def _forget_draft(store, rid: str) -> None:
    """Delete the draft, its record and its approval once the final render exists (decision 1 of VQ-P11). A removal that fails leaves them to the store's retention, which removes a draft whose render exists."""
    try:
        store.remove(rid, [DRAFT_PATTERN, DRAFT_JSON, DRAFT_APPROVED])
    except Exception:      # the render is made and recorded: a draft left behind is swept by media.purge
        pass


def _blocks_of(done: dict) -> list:
    """The blocks the renderer drew, as the delivery document holds them: a list of {id, sha256} sorted by id, at most BLOCKS_MAX."""
    found = done.get("blocks")
    if not isinstance(found, dict) or len(found) > deliver_document.BLOCKS_MAX:
        raise steps.StepFailure("provider_output_invalid", "blocks")
    out = []
    for key in sorted(found):
        if not isinstance(key, str) or not deliver_document.BLOCK_ID.fullmatch(key) or not isinstance(found[key], str) or not SHA256.fullmatch(found[key]):
            raise steps.StepFailure("provider_output_invalid", "blocks")
        out.append({"id": key, "sha256": found[key]})
    return out


def _drawn_pictures(ctx: steps.Context, store, rid: str, code: str) -> dict:
    """{slot: {"asset", "path"}} of the approved pictures the beats of this video draw (the layouts' slots): the approval is checked here again, `asset_not_approved` for a
    picture the set's current approval does not cover."""
    review = _load_review(store, rid)
    approved = _stock_assets(ctx, store, rid, review, code)
    if not approved:
        return {}
    used = _used_slots(_json(store, rid, BEATS))
    return {slot: found for slot, found in approved.items() if slot in used}


def _render(ctx: steps.Context, state: dict) -> dict:
    store, _, rid = _handles(ctx)
    pictures = _drawn_pictures(ctx, store, rid, "asset_not_approved")
    review = _load_review(store, rid)
    sounds = _audio_items(ctx, store, rid, review, state, "audio_not_approved")      # VQ-P5-2: the approval is checked again here, as a picture's is
    flags = _edit_flags(store, rid, state, pictures, sounds)
    held_inputs = None
    if steps.step_status(state, "draft") == "done":      # VQ-P11: a draft was made for this edit, so the person's word on it is checked again here, with the inputs this call hands over; a draft that is gone or no longer the edit's sends the video back to `remap` (KIND.restarts)
        inputs = _draft_inputs(store, rid, state, pictures, sounds)
        held_inputs = draft_set.inputs_hash(inputs)
        try:
            _draft_held(store, rid, inputs)
        except steps.StepFailure as failure:
            if failure.code not in ("draft_missing", "draft_not_approved", "draft_changed") or not _render_of_these_inputs(store, rid, held_inputs):
                raise      # the word is gone and no render of these inputs is there: back to `remap`
            # a process died after the render and before its step was saved, and a pass of the retention took the draft: the render that is there was made from these inputs, so the edit is not redone
    done = _call(ctx, "renderer:video", "render", flags)
    name, digest = os.path.basename(str(done.get("path") or "")), done.get("sha256")
    if not RENDER_NAME.fullmatch(name) or not isinstance(digest, str) or not SHA256.fullmatch(digest) or name[7:19] != digest[:12]:
        raise steps.StepFailure("render_missing", "render")
    if done.get("verified") is not True:
        raise steps.StepFailure("render_not_verified", "render")
    _asked(store.path, rid, name)      # the file is in the recording's folder
    output = done.get("output") if isinstance(done.get("output"), dict) else {}
    seconds = _num(output.get("duration")) or _num(done.get("out_seconds"))
    size = done.get("bytes")
    if type(size) is not int or size < 1 or seconds is None or seconds <= 0:
        raise steps.StepFailure("provider_output_invalid", "render")
    left_out_pictures = _assets_dropped(done, pictures)      # a picture whose beat the timeline dropped was not drawn: not in the record, not in the delivery (V9b-3d)
    handed = dict(pictures)      # every picture handed over, drawn or not: a dropped beat's kind is read from it
    pictures = {slot: found for slot, found in pictures.items() if slot not in left_out_pictures}
    blocks_sha = done.get("blocks_sha256")
    record = {"name": name, "sha256": digest, "size": size, "duration_ms": max(1, int(round(seconds * 1000))), "blocks": _blocks_of(done),
              "blocks_sha256": blocks_sha if isinstance(blocks_sha, str) and SHA256.fullmatch(blocks_sha) else None}
    if held_inputs is not None:      # VQ-P11-2: the inputs of the draft the render was made under (a video with no draft keeps `render.json` as it was)
        record["draft_inputs_sha256"] = held_inputs
    if pictures:      # what this render drew, kept with it: the delivery's assets and credits come from here, never from a set changed since
        found = _optional_json(store, rid, STOCK_SET) or {}
        credit_of = found.get("credit_of") if isinstance(found.get("credit_of"), dict) else {}
        drawn = []
        for slot, got in sorted(pictures.items()):
            a = got["asset"]
            row = {"slot": slot, "sha256": a["sha256"], "source": a["source"], "item": a["item"], "licence": a["licence"]}
            if a["licence"] == STOCK_UNVERIFIED:
                row["page_host"], row["page_sha256"] = _page_parts(a.get("page"))
            if isinstance(credit_of.get(slot), str) and credit_of[slot]:
                row["credit"] = credit_of[slot]
            drawn.append(row)
        record["assets"] = drawn
    if sounds:      # what this render mixed, kept with it: the delivery's sound rows and licences come from here, never from a library changed since
        drawn = _audio_drawn(done, sounds)
        heard = set(sounds) if drawn is None else set(drawn["items"]) | ({review["audio"]["bed"]["item"]} if (review["audio"].get("bed") or {}).get("item") else set())
        record["audio"] = [{k: sounds[name]["item"][k] for k in ("id", "kind", "sha256", "source", "licence")} | ({"credit": sounds[name]["item"]["credit"]} if sounds[name]["item"].get("credit") else {})
                           for name in sorted(heard)]      # VQ-P5-3b: `credit` only for a CC BY sound from an online source, so the record of a video of CC0 and own sounds is what it was
        online = sorted({r["source"] for r in record["audio"] if r["source"] != "own"})
        found = _asked(store.source_warnings, online) if online else {}      # the warning of a source a sound came from, as its data file says it now: kept with the render, once per source
        if found:
            record["audio_warnings"] = [{"source": name, "text": found[name]} for name in sorted(found)]
        if drawn is not None:
            record["audio_drawn"] = {k: drawn[k] for k in ("sfx", "dropouts", "loudness", "measured") if k in drawn}
    effects = _effects_dropped(done)
    left_out = _left_out(done, _json(store, rid, BEATS), handed, effects)      # V9b-3f: what the render left out, in one list for the delivery and the person
    if left_out:
        record["left_out"] = left_out
    advice = _advice(done)      # video P0b: where the edit went past a default, as closed rows; the render is not refused and the host says the sentence
    if advice:
        record["advice"] = advice
    _asked(store.write, rid, RENDER_JSON, _dump(record))
    _asked(store.keep_sounds, ctx.task_id, rid, record.get("audio") or [], *([record["audio_warnings"]] if record.get("audio_warnings") else []))      # VQ-P5-2: the licence rows outlive the render's record, as the credits do
    result = {"sha256": digest, "size": size}
    if sounds:
        result["sounds"] = len(record["audio"])      # only a video with sound choices adds the key
    if pictures:
        result["pictures"] = len(pictures)
    if left_out_pictures:      # the person is told as for `effects_dropped` (the step result; nothing else shows either): the render is not refused
        result["pictures_dropped"] = left_out_pictures
    if effects:      # an effect the renderer did not draw (too short, capped, overlapping): the person is told, the render is not refused
        result["effects_dropped"] = effects
    if left_out:
        result["left_out"] = left_out
    if advice:
        result["advice"] = advice
    return result


def _left_out(done: dict, beats: dict, handed: dict, effects: list) -> list:
    """What the render left out of the video (V9b-3f), rows {id, kind, reason} sorted by id: a beat of its `beats_dropped_reasons` (an id of the beats.json and a reason of the
    closed list; anything else, or an id twice, is `provider_output_invalid` on `render`), `kind` `picture` for a layout whose parameters name a picture this call handed over
    and `text` for any other beat, and an effect of `effects_dropped` with its reason, kind `effect`."""
    rows = done.get("beats_dropped_reasons")
    found = []
    if rows is not None:
        if not isinstance(rows, list):
            raise steps.StepFailure("provider_output_invalid", "render")
        layouts = {e["id"]: e for e in beats.get("layouts") or [] if isinstance(e, dict) and isinstance(e.get("id"), str)}
        known = set(layouts) | {e["id"] for e in beats.get("overlays") or [] if isinstance(e, dict) and isinstance(e.get("id"), str)}
        seen = set()
        for row in rows:
            if not (isinstance(row, dict) and set(row) == {"id", "reason"} and isinstance(row["id"], str) and row["id"] in known and row["id"] not in seen
                    and row["reason"] in BEAT_LEFT_OUT_REASONS):
                raise steps.StepFailure("provider_output_invalid", "render")
            seen.add(row["id"])
            params = (layouts[row["id"]].get("params") or {}) if row["id"] in layouts else {}
            picture = any(isinstance(v, str) and v in handed for v in params.values())
            found.append({"id": row["id"], "kind": "picture" if picture else "text", "reason": row["reason"]})
    found += [{"id": r["id"], "kind": "effect", "reason": r["reason"]} for r in effects]
    return sorted(found, key=lambda r: (r["id"], r["kind"]))[:deliver_document.LEFT_OUT_MAX]


def _assets_dropped(done: dict, handed: dict) -> list:
    """The render's `assets_dropped`: the slots, of those this call handed over, whose picture the engine did not draw (its beat was left out of the timeline), sorted. A value that is
    not a list of strings, a slot that was not handed over or one named twice is `provider_output_invalid` on `render`; no field is none."""
    rows = done.get("assets_dropped")
    if rows is None:
        return []
    if not isinstance(rows, list) or any(not isinstance(slot, str) or slot not in handed for slot in rows) or len(set(rows)) != len(rows):
        raise steps.StepFailure("provider_output_invalid", "render")
    return sorted(rows)


ADVICE_CODES = ("aside_repeated", "aside_with_punch", "beat_shorter_than_default", "beats_over_default", "block_not_drawn", "caption_below_line", "caption_not_drawn",
                "caption_room_small", "card_room_small", "drawn_below_line", "face_pixels_changed", "lut_picture_profile", "pip_card_over_face", "punch_short", "punches_over_default",
                "split_band_over_face", "text_over_default")      # = providers/renderer/_advice.py CODES (a test compares)


def _advice(done: dict) -> list:
    """The render's `advice` as closed rows {code, value, default, count[, ids]}, sorted by code: a code of ADVICE_CODES, once; value and default finite numbers; count an integer of 1 or more;
    at most 12 ids of the closed id pattern; at most 24 rows. Anything else is `provider_output_invalid` on `render` (the host never echoes what a container wrote)."""
    rows = done.get("advice")
    if rows is None:
        return []
    bad = steps.StepFailure("provider_output_invalid", "render")
    if not isinstance(rows, list) or len(rows) > deliver_document.ADVICE_MAX:
        raise bad
    found, seen = [], set()
    for row in rows:
        if not isinstance(row, dict) or not {"code", "value", "default", "count"} <= set(row) or set(row) - {"code", "value", "default", "count", "ids"}:
            raise bad
        if row["code"] not in ADVICE_CODES or row["code"] in seen:
            raise bad
        seen.add(row["code"])
        if any(_num(row[k]) is None or row[k] - row[k] != 0 for k in ("value", "default")) or type(row["count"]) is not int or row["count"] < 1:
            raise bad
        ids = row.get("ids", [])
        if not isinstance(ids, list) or len(ids) > deliver_document.ADVICE_IDS_MAX or not all(isinstance(i, str) and deliver_document.LEFT_OUT_ID.fullmatch(i) for i in ids):
            raise bad
        clean = {"code": row["code"], "value": row["value"], "default": row["default"], "count": row["count"]}
        if ids:
            clean["ids"] = list(ids)
        found.append(clean)
    return sorted(found, key=lambda r: r["code"])


EFFECT_ID_OUT = re.compile(r"[petsg][0-9]{1,2}")      # `p`unch, `e` grade, `t`ransition, (VQ-P5) `s`ound effect and (VQ-P10a) `g` look ids; the renderer's own
EFFECT_REASONS = ("punch_short", "punch_capped", "grade_short", "grade_overlap", "lut_grade_overlap", "transition_overlap", "transition_beat_dropped", "sfx_beat_dropped")
BEAT_LEFT_OUT_REASONS = ("overlap", "under_picture", "pip_no_room", "split_no_room")      # the renderer's closed list for a beat it left out (V9b-3f)


def _effects_dropped(done: dict) -> list:
    """The render's `effects_dropped` as closed rows {id, reason} (an id of the shape `p3`, `e2`, `t4` or `s1`, a reason of the renderer's closed list); anything else is left out."""
    rows = done.get("effects_dropped")
    found = []
    for row in rows if isinstance(rows, list) else []:
        if isinstance(row, dict) and isinstance(row.get("id"), str) and EFFECT_ID_OUT.fullmatch(row["id"]) and row.get("reason") in EFFECT_REASONS:
            found.append({"id": row["id"], "reason": row["reason"]})
    return found


def _cover(ctx: steps.Context, state: dict) -> dict:
    store, _, rid = _handles(ctx)
    render = _json(store, rid, RENDER_JSON)
    _forget_draft(store, rid)      # VQ-P11: the final render exists and its step is saved (this step runs after it), so the draft, its record and the word on it are deleted; a process that died after the render and before its save finds the draft still there
    offset = _load_review(store, rid)["cover_offset_ms"]
    temporary = f"cover-{render['sha256'][:12]}.png"      # the engine writes here; the store then names the file by its own hash (the document's rule)
    _call(ctx, "renderer:video", "cover", ["--in", _asked(store.path, rid, render["name"]), "--offset-ms", str(offset),
                                           "--out", _asked(store.path, rid, temporary, False)])
    name = _asked(store.settle_cover, rid, temporary)
    data = _asked(store.read, rid, name, COVER_LIMIT)
    if not data:
        raise steps.StepFailure("cover_missing", "cover")
    return {"name": name, "size": len(data)}


def _verify(ctx: steps.Context, state: dict) -> dict:
    store, _, rid = _handles(ctx)
    render, platform = _json(store, rid, RENDER_JSON), _platform(state)
    done = _call(ctx, "renderer:video", "verify", ["--in", _asked(store.path, rid, render["name"]), "--platform-file", _asked(store.platform_path, platform),
                                                   "--sha256", render["sha256"], "--edl", _asked(store.path, rid, EDL)])
    if done.get("ok") is not True:
        raise steps.StepFailure("verify_failed", "render")
    _asked(store.write, rid, VERIFY_JSON, _dump({"passed": True, "platform": platform}))
    return {"passed": True}


def _preview_due(state: dict) -> bool:
    """The preview is made after the render is verified and before the document is written, only for a render larger than a messaging card
    carries (deliver_document.PREVIEW_MAX_BYTES), and not again after it was skipped in this cycle (a redo prepares it again)."""
    if steps.step_status(state, "verify") != "done" or steps.step_status(state, "document") == "done" or steps.step_status(state, "preview") == "skipped":
        return False
    size = ((state["steps"].get("render") or {}).get("result") or {}).get("size")
    return type(size) is int and size > deliver_document.PREVIEW_MAX_BYTES


def _preview(ctx: steps.Context, state: dict) -> dict:
    """A side step: the renderer's `preview` of the verified render, re-read from the store and hashed here. A failure is `skipped` and the
    document then has no preview (the delivery is approved in the terminal or on the page)."""
    store, _, rid = _handles(ctx)
    render = _json(store, rid, RENDER_JSON)
    flags = ["--in", _asked(store.path, rid, render["name"]), "--sha256", render["sha256"], "--out", _asked(store.folder, rid)]
    done = _call(ctx, "renderer:video", "preview", flags)
    name, digest, size = os.path.basename(str(done.get("name") or "")), done.get("sha256"), done.get("bytes")
    if not PREVIEW_NAME.fullmatch(name) or not isinstance(digest, str) or not SHA256.fullmatch(digest) or name[8:20] != digest[:12]:
        raise steps.StepFailure("provider_output_invalid", "preview")
    if done.get("from_sha256") != render["sha256"] or type(size) is not int or size < 1:
        raise steps.StepFailure("provider_output_invalid", "preview")
    if size > deliver_document.PREVIEW_MAX_BYTES:
        raise steps.StepFailure("preview_too_large", "preview")
    data = _asked(store.read, rid, name, deliver_document.PREVIEW_MAX_BYTES)
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise steps.StepFailure("preview_differs", "preview")
    return {"name": name, "sha256": digest, "size": size, "from_sha256": render["sha256"]}


# --- the scan of the finished render (VQ-P9b-2) --------------------------------------------------------------------------------


def _scan_due(state: dict) -> bool:
    """The scan runs after the render is verified and before the document is written, once a cycle. It warns and never refuses: its own failure is written as `not_checked`."""
    return steps.step_status(state, "verify") == "done" and steps.step_status(state, "document") != "done"


def _scan_int(value, high=SCAN_FRAMES_MAX):
    return value if type(value) is int and 0 <= value <= high else None


def _scan_media(ctx: steps.Context, store, rid: str, render: dict) -> dict:
    """The lines and codes P9-a read in the pictures THIS render drew (its own record of them, never a set changed since), in the shape the renderer's declared file reads:
    {"assets": [{"slot", "text": {"lines"}, "qr"}]}. Empty when no picture was drawn or none was scanned."""
    wanted = {row["slot"]: row["sha256"] for row in render.get("assets") or [] if isinstance(row, dict) and isinstance(row.get("slot"), str) and isinstance(row.get("sha256"), str)}
    if not wanted:
        return {}
    found = getattr(_service(ctx, "media_store"), "stock_scan", None)
    entries = found(rid) if callable(found) else {}
    rows = [{"slot": slot, "text": {"lines": list(entries[sha].get("text", {}).get("lines") or [])}, "qr": list(entries[sha].get("qr") or [])}
            for slot, sha in sorted(wanted.items()) if isinstance(entries.get(sha), dict)]
    return {"assets": rows} if rows else {}


def _scan_clean(done, render: dict, fps: int):
    """The renderer's answer to `scan --render`, rebuilt as the closed file of the contract: the host already checked it, and this copies only the closed fields it expects and refuses
    anything else (None), so a line is a text of at most 160 characters with its frames and nothing the engine added reaches the file."""
    if not isinstance(done, dict) or done.get("ok") is not True or done.get("sha256") != render["sha256"]:
        return None
    codes, partial = done.get("codes"), done.get("partial")
    text, qr = done.get("text"), done.get("qr")
    if not isinstance(codes, list) or type(partial) is not bool or not isinstance(text, dict) or not isinstance(qr, list):
        return None
    if any(c not in SCAN_CODES for c in codes) or partial != ("scan_partial" in codes):
        return None
    lines, chars = [], 0
    for row in text.get("lines") if isinstance(text.get("lines"), list) else []:
        line = row.get("line") if isinstance(row, dict) else None
        a, b = (_scan_int(row.get("first_frame")), _scan_int(row.get("last_frame"))) if isinstance(row, dict) else (None, None)
        if not isinstance(line, str) or not 1 <= len(line) <= SCAN_LINE_MAX or not line.isprintable() or a is None or b is None or b < a or len(lines) >= SCAN_LINES_MAX:
            return None
        chars += len(line)
        lines.append({"line": line, "first_frame": a, "last_frame": b})
    rows = []
    for q in qr:
        if not isinstance(q, dict) or q.get("kind") not in ("link", "action", "text") or len(rows) >= SCAN_QR_MAX:
            return None
        host, scheme, said = q.get("host"), q.get("scheme"), q.get("text")
        a, b, n = _scan_int(q.get("first_frame")), _scan_int(q.get("last_frame")), _scan_int(q.get("frames"))
        if a is None or b is None or b < a or n is None or n < 1:
            return None
        if (host is not None and not (isinstance(host, str) and deliver_document.HOST.fullmatch(host))) or (scheme is not None and not (isinstance(scheme, str) and SCAN_SCHEME.fullmatch(scheme))):
            return None
        if said is not None and not (isinstance(said, str) and len(said) <= SCAN_QR_TEXT_MAX and said.isprintable()):
            return None
        rows.append({"kind": q["kind"], "host": host if q["kind"] == "link" else None, "scheme": scheme if q["kind"] == "action" else None,
                     "text": said if q["kind"] == "text" else None, "first_frame": a, "last_frame": b, "frames": n})
    if chars > 600:
        return None
    return {"schema": 1, "render": render["name"], "sha256": render["sha256"], "status": "checked", "reason": None, "partial": partial, "codes": sorted(set(codes)),
            "lines": lines, "qr": rows, "fps": fps}


def _scan_not_checked(render: dict, reason: str, fps) -> dict:
    return {"schema": 1, "render": render["name"], "sha256": render["sha256"], "status": "not_checked", "reason": reason, "partial": False, "codes": [], "lines": [], "qr": [],
            "fps": fps if type(fps) is int and 0 < fps <= 240 else 30}


def _scan(ctx: steps.Context, state: dict) -> dict:
    """A side step: the renderer's `scan --render` of the verified render, written as `render-scan.json` (the contract of the scan's delivery rows). Never fails the task and never
    refuses the delivery: any failure is written as `not_checked` with the closed reason `scan_failed`, `scan_timeout` or `image_not_built`."""
    store, engine, rid = _handles(ctx)
    render = _json(store, rid, RENDER_JSON)
    fps, written = None, None
    try:
        fps = _json(store, rid, EDL).get("fps")
        media_scan = _scan_media(ctx, store, rid, render)
        flags = ["--render", _asked(store.path, rid, render["name"]), "--sha256", render["sha256"], "--edl", _asked(store.path, rid, EDL),
                 "--beats", _asked(store.path, rid, BEATS), "--vocabulary", _asked(store.reference, VOCABULARY)]
        if media_scan:
            _asked(store.write, rid, SCAN_MEDIA, _dump(media_scan))
            flags += ["--media-scan", _asked(store.path, rid, SCAN_MEDIA)]
        done = engine.call("renderer:video", "scan", flags, TIMEOUTS["scan"])
        written = _scan_clean(done, render, fps) if type(fps) is int and 0 < fps <= 240 else None
        reason = None if written else "scan_failed"
    except Exception as e:      # a warning tool: whatever went wrong is a closed reason, never a failed delivery
        code, why = getattr(e, "code", ""), getattr(e, "reason", "")
        reason = "image_not_built" if code == "not_configured" else "scan_timeout" if why == "timeout" else "scan_failed"
    if written is None:
        written = _scan_not_checked(render, reason, fps)
    try:
        _asked(store.write, rid, SCAN_JSON, _dump(written))
    except Exception:      # the file cannot be kept: the document then says nothing of the scan
        return {"status": "not_checked", "reason": "scan_failed", "kept": False}
    return {"status": written["status"], "reason": written["reason"]}


def scan_checked(got, render: dict):
    """A `render-scan.json` read back: the contract's shape, the render's name and sha256 and the closed form again, or None when it is not this render's or not closed."""
    if not isinstance(got, dict) or got.get("schema") != 1 or got.get("sha256") != render["sha256"] or got.get("render") != render["name"]:
        return None
    if got.get("status") == "not_checked":
        return got if got.get("reason") in SCAN_REASONS else None
    again = _scan_clean({"ok": True, "sha256": got.get("sha256"), "codes": got.get("codes"), "partial": got.get("partial"), "text": {"lines": got.get("lines")}, "qr": got.get("qr")},
                        render, got.get("fps")) if got.get("status") == "checked" and type(got.get("fps")) is int and 0 < got["fps"] <= 240 else None
    return again if again == got else None


def _scan_file(ctx: steps.Context, store, rid: str, render: dict):
    """`render-scan.json` of THIS render, read again and checked (`scan_checked`), or None when it is not there."""
    try:
        got = _json(store, rid, SCAN_JSON)
    except steps.StepFailure:
        return None
    return scan_checked(got, render)


def _document(ctx: steps.Context, state: dict) -> dict:
    store, _, rid = _handles(ctx)
    files = _service(ctx, "effect_files")
    render, verify = _json(store, rid, RENDER_JSON), _json(store, rid, VERIFY_JSON)
    cover = (state["steps"].get("cover") or {}).get("result") or {}
    held = {"name": cover["name"], "sha256": _asked(store.sha256, rid, cover["name"]), "size": cover["size"]} if cover.get("name") else None
    # The preview a messaging card carries (decision 14): the renderer's copy when the side step made one from this render, else the render
    # itself when it is small enough, else none (the delivery is then approved in the terminal or on the page).
    made = state["steps"].get("preview") or {}
    copy = made.get("result") if made.get("status") == "done" else None
    if isinstance(copy, dict) and copy.get("from_sha256") == render["sha256"]:
        preview = {"sha256": copy["sha256"], "size": copy["size"], "from_sha256": render["sha256"]}
    elif render["size"] <= deliver_document.PREVIEW_MAX_BYTES:
        preview = {"sha256": render["sha256"], "size": render["size"], "from_sha256": render["sha256"]}
    else:
        preview = None
    assets, web, credits = [], [], []
    sounds = [{k: r[k] for k in ("id", "kind", "sha256", "source", "licence")} for r in render.get("audio") or []]      # the document's rows are these five keys; a credit's text stays out of it
    sound_credits = [r["credit"] for r in render.get("audio") or [] if isinstance(r.get("credit"), str)]
    for row in render.get("assets") or []:      # the pictures this render drew, as the render recorded them (a set changed since cannot reach the delivery)
        assets.append({k: row[k] for k in ("slot", "sha256", "source", "item", "licence")})
        if row["licence"] == STOCK_UNVERIFIED:
            web.append({"slot": row["slot"], "sha256": row["sha256"], "page_host": row.get("page_host", ""), "page_sha256": row.get("page_sha256", "")})
        if isinstance(row.get("credit"), str):
            credits.append(row["credit"])
    doc = deliver_document.build(task=ctx.task_id, recording=rid, platform=_platform(state), post=ctx.args["post"],
                                 video={k: render[k] for k in ("name", "sha256", "size", "duration_ms")}, cover=held,
                                 verify_platform=verify["platform"], blocks=render.get("blocks") or [], preview=preview,
                                 assets=assets, web=web, left_out=render.get("left_out") or [], advice=render.get("advice") or [], scan=deliver_document.scan_summary(_scan_file(ctx, store, rid, render)),
                                 audio=sounds, audio_drawn=render.get("audio_drawn"), audio_sha256=audio_set.rows_hash(sounds) if sounds else None,
                                 audio_credits={"count": len(sound_credits), "sha256": hashlib.sha256(json.dumps(sound_credits, ensure_ascii=False).encode("utf-8")).hexdigest()} if sound_credits else None,
                                 audio_warnings=render.get("audio_warnings") or [],
                                 credits={"count": len(credits), "sha256": hashlib.sha256(json.dumps(credits, ensure_ascii=False).encode("utf-8")).hexdigest()} if credits else None)      # S4: the text stays out
    return {"effect_sha256": _asked(files.write, ctx.task_id, int(state.get("cycle", 0)), doc)}


def _open(ctx: steps.Context, state: dict) -> dict:
    """The effect decision of the gate: the document read back by the hash `document` recorded, its preview and its hash."""
    recorded = state["steps"]["document"]["result"]["effect_sha256"]
    doc = _service(ctx, "effect_files").read(ctx.task_id, int(state.get("cycle", 0)), recorded)
    deliver_document.check(doc)
    return {"title": deliver_document.title(doc)[:200], "body": deliver_document.body(doc, recorded), "payload_sha256": recorded,
            "payload": {"effect": deliver_document.summary(doc), "card": deliver_document.card_lines(doc, recorded)}}


# --- what a step prepared again removes ---------------------------------------------------------------------------------------


def _cleaner(*names):
    def clean(ctx: steps.Context, state: dict) -> None:
        store, _, rid = _handles(ctx)
        _asked(store.remove, rid, list(names))
    return clean


CLEANUP = {"transcribe": (TRANSCRIPT, PROSODY), "prosody": (PROSODY,), "analyse": (ANALYSIS,), "still": (STILL_PATTERN, LOOK_STILLS), "retakes": (PROPOSAL_EDL,),
           "draft": (DRAFT_PATTERN, DRAFT_JSON, DRAFT_APPROVED),      # VQ-P11: a draft of an edit that starts over goes with it, with its record and the word on it
           "align-proposal": (PROPOSAL_BEATS, EDITED, REVIEW, AUDIO_APPROVED, DIRECT),      # new words start the review over (and the sounds' approval and the director's record with it)
           "base": (EDL,), "align": (BEATS,), "render": (RENDER_PATTERN, RENDER_JSON), "cover": (COVER_PATTERN,), "verify": (VERIFY_JSON,),
           "preview": (PREVIEW_PATTERN,), "scan": (SCAN_JSON, SCAN_MEDIA)}

EXECUTORS = {"take": _take, "transcribe": _transcribe, "prosody": _prosody, "analyse": _analyse, "still": _still, "retakes": _retakes, "align-proposal": _align_proposal,
             "remap": _remap, "base": _base, "align": _align, "check": _check, "draft": _draft, "render": _render, "cover": _cover, "verify": _verify,
             "preview": _preview, "scan": _scan, "document": _document}

KIND = steps.register(steps.Kind(
    name="media",
    order=ORDER,
    executors=EXECUTORS,
    stops=("review", "draft-review"),
    decisions={"review": _review_decision, "draft-review": _draft_review_decision},
    stop_rules={"draft-review": steps.StopRule(due=_draft_review_due, back=("remap", DRAFT_BACK), ready=_draft_ready, verdict_line=DRAFT_VERDICT_LINE)},
    restarts={("render", "draft_missing"): "remap", ("render", "draft_changed"): "remap", ("render", "draft_not_approved"): "remap"},      # the person's word on a draft that is gone or no longer the edit's: a new draft, not a failure
    side_steps={"still": _still_due, "prosody": _prosody_due, "draft": _draft_due, "preview": _preview_due, "scan": _scan_due},
    cleanup={name: _cleaner(*names) for name, names in CLEANUP.items()},
    gates={GATE_STEP: steps.Gate(word=deliver_document.WORD, open=_open, redo="remap")},
    footprint=lambda args: (),
    check=check,
    unattended=False,
    errors=(captions.CaptionError, theme.ThemeError),
))


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
