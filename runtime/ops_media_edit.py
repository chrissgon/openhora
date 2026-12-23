#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The caption edit of a new video, and the way back from the delivery approval (package V1b1-4; the command and the route that call it are V1b2's).

`edit(ctx, task_id, revision, edits)` applies the person's closed edits (runtime/captions.py) to the words of a recording whose task is a step task of the
kind `media` (runtime/step_media.py), in one of two places:

  review   the task waits at the caption review: the edit writes `transcript.edited.json` and then `review.json`, and answers nothing
  gate     the task waits at the delivery approval: the edit does the same and answers the open delivery decision `answered` by code, under the decision's
           lock (a concurrent approval of the same decision waits, or this edit waits for it). The task is then `ready` with no open decision (the store's rule for an answered decision); the kind is not unattended, so when the person
           starts it again the engine finds the answered decision, prepares `remap` again (the gate's redo) and renders again, which gives a new hash
           and a new approval: the old approval can never pass the new gate.

`view(ctx, task_id)` reads the same files and writes nothing: the caption review as the person reads it (words, chunks, proposed retakes, beats, and the revision an edit must name).

The sounds (VQ-P5-2): an `audio_*` edit names an item of the project's audio library (runtime/audio_library.py, read here for its ids and kinds); an edit that changes the review's `audio` voids the approval
of the sounds (`audio-approved.json`), so a sound that was not approved is never mixed.

A pick of a picture for a slot (`slot_asset`) is one of the candidates the media set found for it (runtime/ops_media_stock.py); a pick that changes voids the approval of the media set, so a picture
that was not approved is never drawn. An edit that changes nothing is refused before anything is written or answered. The files it writes are the person's work: the engine's cleanup never
removes them. An added animation's parameters are checked by the renderer's own checker (`block-params`, through runtime/media_animation.py and
`MediaEngine`), a process on this computer; nothing here reaches the network.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import contextlib
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import audio_library  # noqa: E402
import captions  # noqa: E402
import draft_set  # noqa: E402
import media_animation  # noqa: E402
import media_stock  # noqa: E402
import ops_core as core  # noqa: E402
import ops_step_effects  # noqa: E402
import ops_step_seams  # noqa: E402
import ops_steps  # noqa: E402
import ops_waits  # noqa: E402
import phrases  # noqa: E402
import sound_guide  # noqa: E402
import step_media  # noqa: E402
import steps  # noqa: E402
import theme  # noqa: E402
import workcopy  # noqa: E402

KIND = step_media.KIND.name
BACK_ANSWER = "The captions were changed; the video will be rendered again and shown for a new approval."
DRAFT_BACK = step_media.DRAFT_BACK      # the answer of an edit at the draft: the stop's own `back` words (runtime/step_media.py), so the video goes back to `remap` and a new draft is made
WAITING_ONLY = "the captions can be edited only while the video waits at the caption review, at the draft or at the delivery approval"
DRAFT_STEP = step_media.DRAFT_STEP
TRANSCRIPT, EDITED, REVIEW = "transcript.json", "transcript.edited.json", "review.json"
PROPOSAL_EDL, PROPOSAL_BEATS = "proposal.edl.json", "proposal.beats.json"
AUDIO_APPROVED = step_media.AUDIO_APPROVED      # the approval of the sounds a video uses (runtime/ops_audio.py `video_audio_approve`)
PRESETS = ("providers", "renderer", "renderer-presets.json")


def _json(store, rid: str, name: str, default=None):
    try:
        return json.loads(store.read(rid, name).decode("utf-8"))
    except ops_step_seams.StepServiceError as e:
        if e.code == "not_found" and default is not None:
            return default
        raise core.OpsError(f"the file {name} cannot be read ({e.code})", 1) from None
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise core.OpsError(f"the file {name} cannot be read", 1) from None


def _limits(root: str) -> dict:
    """The renderer's own limits on a word, so the review refuses what the renderer would; the defaults of runtime/captions.py when the file cannot be read."""
    try:
        with open(os.path.join(root, *PRESETS), encoding="utf-8") as f:
            found = json.load(f)["limits"]
        return {"word_chars_max": int(found["word_chars_max"]), "words_max": int(found["words_max"])}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _zoom_defaults(root: str) -> dict:
    """The renderer's own zoom factor and slow push-in, so that the review checks the pair as `base` will; {} (the defaults of runtime/captions.py) when the file cannot be read."""
    try:
        with open(os.path.join(root, *PRESETS), encoding="utf-8") as f:
            found = json.load(f)["zoom"]
        return {"factor": float(found["factor"]), "push_in": float(found["push_in"])}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _look_ids(root: str):
    """The ids of the renderer's looks in the order of the presets (VQ-P10b), or None when the presets cannot be read or hold no `lut_grades` (every `grade` edit is then refused `look_unavailable`)."""
    try:
        with open(os.path.join(root, *PRESETS), encoding="utf-8") as f:
            found = json.load(f)["lut_grades"]["looks"]
        if not isinstance(found, dict) or not all(isinstance(k, str) for k in found):
            return None
        return list(found)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _looks(root: str):
    """The set of look ids the presets hold, or None: what `captions.apply_edits` takes as `looks`."""
    ids = _look_ids(root)
    return None if ids is None else set(ids)


def look_name(look: str, cfg=None) -> str:
    """The name of a look as the person reads it (the phrase `VID_LOOK_<ID>`), or the id when the phrase table has none."""
    try:
        return phrases.text("VID_LOOK_" + look.upper().replace("-", "_"), cfg)
    except KeyError:
        return look


def _font_ids(root: str):
    """{id: weight} of the renderer's font allow-list, or None when it cannot be read (every font choice is then refused)."""
    try:
        return theme.font_weights(root)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _candidates(data_dir: str, rid: str) -> dict:
    """{slot: {pick}} of the candidates the media set found, or {} when there is none (every pick is then refused)."""
    try:
        found = media_stock.read_doc(data_dir, rid, media_stock.SET)
    except media_stock.StockError:
        return {}
    rows = found.get("slots") if isinstance(found, dict) else None
    return {r["slot"]: {c["pick"] for c in r.get("candidates") or [] if isinstance(c, dict) and isinstance(c.get("pick"), str)}
            for r in rows or [] if isinstance(r, dict) and isinstance(r.get("slot"), str)}


def _assets(data_dir: str, rid: str, review: dict) -> dict:
    """{slot: {"name", "type", "sha256"}} of the pictures the set fetched for the review's picks (the file facts the view shows), {} when there is none."""
    try:
        found = media_stock.read_doc(data_dir, rid, media_stock.SET)
    except media_stock.StockError:
        return {}
    rows = found.get("assets") if isinstance(found, dict) and found.get("phase") == "fetched" else None
    return {a["slot"]: {"name": "asset-%s.png" % a["sha256"][:12], "type": "png", "sha256": a["sha256"]} for a in rows or []
            if isinstance(a, dict) and isinstance(a.get("slot"), str) and isinstance(a.get("sha256"), str) and review["slot_assets"].get(a["slot"]) == "%s:%s" % (a.get("source"), a.get("item"))}


def _audio_kinds(cfg: dict) -> dict:
    """{id: kind} of the project's audio library, for the review's checks; {} when there is none or its index cannot be read (every sound is then refused as unknown)."""
    try:
        return {i["id"]: i["kind"] for i in audio_library.items(cfg["data_dir"])}
    except audio_library.LibError:
        return {}


def _starter_hint(ctx: dict):
    """The one line that says `audio-starter` fetches the starter set (VQ-P5-4a), or None: only when the sound guide has a starter set and the library holds none of its roles. Nothing is kept for it and
    a guide that cannot be read says nothing."""
    cfg = ctx["cfg"]
    try:
        starter = sound_guide.load(cfg["workbench"])["starter"]
    except sound_guide.GuideError:
        return None
    if not starter or {i["role"] for i in _audio_listing(cfg)} & {e["role"] for e in starter}:
        return None
    return phrases.text("VID_AUDIO_STARTER_HINT", cfg, command=core._command("audio-starter", cfg["project"], uv=False))


def _audio_listing(cfg: dict) -> list:
    try:
        return audio_library.items(cfg["data_dir"])
    except audio_library.LibError:
        return []


def _content(edited: dict, review: dict) -> str:
    """The two documents without the revision counters an edit always raises, to tell whether an edit changed anything."""
    one, two = copy.deepcopy(edited), copy.deepcopy(review)
    two.pop("revision", None)
    if isinstance(one.get("facts"), dict):
        one["facts"].pop("revision", None)
    return json.dumps([one, two], sort_keys=True)


STOCK_REPAIR = ("media_not_approved", "asset_changed", "asset_not_approved", "audio_not_approved", "audio_changed", "audio_without_sound", "sfx_lost")      # a Continue that the media set (V9b-3a) or the sounds (VQ-P5-2) stopped: the person may still choose, approve or clear them
AUDIO_RENDER_REPAIR = ("audio_not_approved", "audio_changed", "sfx_lost")      # = the sounds' codes of STOCK_REPAIR but `audio_without_sound`, which no later step raises      # the sounds' codes that a later step raises (the render re-checks the approval, the edit list loses an effect's anchor): repaired by starting over from `remap`; the pictures' codes are not
DRAFT_REPAIR = ("draft_not_approved", "draft_changed", "draft_missing")      # VQ-P11: the codes of the person's word on a draft (runtime/step_media.py `_draft_held`); the stop `draft-review` raises the three, `render` the last two


def stock_repair(task: dict, state: dict) -> bool:
    """Whether the task failed because a pick of the media set or a sound is not approved (or a picture or a sound changed): the review is passed, the video is stopped before it renders, and the
    person may still choose, approve or clear them. The same words as the review's own edit: `review`. A sound's code raised later (at `align` or `render`) counts too (`reopen` starts the
    video over from `remap` when the person takes the review up); a picture's code only at `remap`."""
    failure = state.get("failure")
    if task["state"] != "failed" or not isinstance(failure, dict):
        return False
    if failure.get("step") == "remap":
        return failure.get("code") in STOCK_REPAIR or failure.get("code") in DRAFT_REPAIR      # (a draft's code is kept on `remap` once a repair started the video over)
    if failure.get("step") in ("draft-review", "render") and failure.get("code") in DRAFT_REPAIR:      # VQ-P11: the person's word on the draft did not hold: the captions and the media may be changed again, which makes a new draft
        return True
    return failure.get("step") in ("align", "render") and failure.get("code") in AUDIO_RENDER_REPAIR


def reopen(ctx: dict, task: dict, state: dict) -> None:
    """Take the review up again after a sound's refusal that a later step raised: the steps from `remap` become pending (their files removed, as the gate's redo does) and the failure is
    recorded as the `remap` one it will be again if nothing is mended, so the person can edit, approve and Continue exactly as after a refusal at Continue. Called only by a write that has
    passed its checks, never by a read or a refusal. The task and its state are read again under the write lock, and nothing happens when the task is no longer in that state or the failure is
    already at `remap`. `state` is changed in place to what was stored."""
    failure = state.get("failure")
    if not isinstance(failure, dict) or failure.get("step") == "remap":
        return
    with core._write_lock(ctx["cfg"], wait=None):
        fresh = core._stored(ctx, ctx["store"].task_get, task["id"])
        try:
            now = steps.state_of(steps.kind_of(KIND), fresh.get("step_state"))
        except steps.StepFailure:
            return
        if not stock_repair(fresh, now) or now["failure"].get("step") == "remap":
            return
        kept = dict(now["failure"], step="remap")
        sctx = ops_steps._context(ctx, fresh)
        steps.prepare_again(sctx, steps.kind_of(KIND), now, "remap")
        now["failure"] = kept
        sctx.save(now)
        state.clear()
        state.update(now)


def _where(ctx: dict, task: dict, state: dict):
    """(mode, the open decision or None): `review`, `draft` (the open question of the draft) or `gate` (the open delivery decision), or a refusal when the task waits at none (a task the media set stopped counts as at the review)."""
    if stock_repair(task, state):
        return "review", None
    if task["state"] != "waiting":
        raise core.OpsError(WAITING_ONLY, 1)
    if steps.step_status(state, "review") == "waiting":
        return "review", None
    if steps.step_status(state, DRAFT_STEP) == "waiting":      # VQ-P11: the draft is on the page; a change answers its question and the video goes back to `remap`
        want = {"kind": KIND, "step": DRAFT_STEP}
        cycle = state.get("cycle", 0)
        open_items = [p for p in core._stored(ctx, ctx["store"].pending_list, "open", task["id"])
                      if p.get("kind") == "question" and (p.get("payload") or {}).get("step") == want and (p.get("payload") or {}).get("cycle", 0) == cycle]
        if open_items:
            return "draft", max(open_items, key=lambda p: p["id"])
    if steps.step_status(state, step_media.GATE_STEP) == "waiting":
        want = {"kind": KIND, "step": step_media.GATE_STEP}
        cycle = state.get("cycle", 0)
        open_items = [p for p in core._stored(ctx, ctx["store"].pending_list, "open", task["id"])
                      if (p.get("payload") or {}).get("step") == want and (p.get("payload") or {}).get("cycle", 0) == cycle]
        if open_items:
            return "gate", max(open_items, key=lambda p: p["id"])
    raise core.OpsError(WAITING_ONLY, 1)


ALL_MODES = ("review", "draft", "gate")


def read_state(media_store, rid: str) -> tuple:
    """(edited transcript, review) of the recording as they stand now: the stored files (or the start of each), the review reconciled with the words. `captions.CaptionError` when one cannot be read."""
    transcript = _json(media_store, rid, TRANSCRIPT)
    read_edited = captions.check_edited(_json(media_store, rid, EDITED, default=captions.start_edited(transcript)))
    return read_edited, captions.reconcile(read_edited, captions.check_review(_json(media_store, rid, REVIEW, default=captions.new_review())))


def edit_kwargs(ctx: dict, media_store, rid: str) -> dict:
    """The keyword arguments `captions.apply_edits` takes besides the documents, the edits and the revision, as the project and the checkout give them (the retakes and beats of the proposal, the
    renderer's limits, the checkers of an added animation and of the caption blocks, the candidates of the media set, the fonts and the sound library). ONE function for the person's edit (`edit`)
    and for the director's proposal (runtime/ops_media_direct.py), so that the two can never be checked by different rules. A `captions.CaptionError` is raised as it is; `core.OpsError` for a file
    that cannot be read."""
    cfg = ctx["cfg"]
    proposal_edl, proposal_beats = _json(media_store, rid, PROPOSAL_EDL), _json(media_store, rid, PROPOSAL_BEATS)
    return dict(proposals=captions.retake_ranges(proposal_edl), beats={r["beat"] for r in proposal_beats.get("report") or [] if r.get("preset")},
                slots={s["slot"] for s in proposal_beats.get("slots") or []}, limits=_limits(media_store.root()),
                animate=media_animation.checker(ctx), stock=_candidates(cfg["data_dir"], rid),
                caption_blocks=media_animation.caption_blocks(ctx), zoom_defaults=_zoom_defaults(media_store.root()), font_ids=_font_ids(media_store.root()), audio_items=_audio_kinds(cfg),
                looks=_looks(media_store.root()))


def edit(ctx: dict, task_id: int, revision: int, edits: list, *, actor=None, modes=ALL_MODES) -> dict:
    """Apply `edits` (the closed objects of runtime/captions.py, in the numbering of the revision the person read) to the captions of the video of `task_id`.
    Returns {"task", "mode", "applied": counts, "answered": the decision's id or None}. core.OpsError for every refusal, with nothing written. `modes` are the places the edit may answer: a caller
    that must never answer a draft or a delivery decision (the director's proposal, runtime/ops_media_direct.py) gives `("review",)`, and any other place is refused `not_at_review` before anything is read."""
    store, cfg = ctx["store"], ctx["cfg"]
    task = core._stored(ctx, store.task_get, task_id)
    if not store.is_step_task(task) or task.get("step_kind") != KIND:
        raise core.OpsError("this task is not a new video", 1)
    try:
        state = steps.state_of(steps.kind_of(KIND), task.get("step_state"))
    except steps.StepFailure:
        raise core.OpsError("the state of this task cannot be read", 1) from None
    mode, item = _where(ctx, task, state)
    if mode not in modes:
        raise core.OpsError("not_at_review: this edit is taken only while the video waits at the caption review", 1)
    with contextlib.ExitStack() as held:
        if mode == "gate":
            held.enter_context(ops_step_effects.resolution_guard(ctx, item))
        media_store = ops_step_seams.MediaStore(ctx)
        rid = (task.get("step_args") or {}).get("media")
        if not isinstance(rid, str):
            raise core.OpsError("this task names no recording", 1)
        try:
            read_edited, read_review = read_state(media_store, rid)
            edited, review, counts = captions.apply_edits(read_edited, read_review, edits, revision=revision, **edit_kwargs(ctx, media_store, rid))
        except captions.CaptionError as e:
            raise core.OpsError(f"refused: {e.code} {e.field}".strip(), 1) from None
        if _content(edited, review) == _content(read_edited, read_review):
            raise core.OpsError("nothing changed: the captions are as they were", 1)
        if workcopy.scan(" ".join(w["text"] for w in edited["words"]).encode("utf-8")):
            raise core.OpsError("refused: credential_in_transcript edits", 1)
        reopen(ctx, task, state)      # a refusal above wrote nothing and started nothing over; an edit that passed starts a video stopped later over from `remap`
        answered = None
        if mode == "draft":      # the question about the draft is answered first and the draft's files go second (VQ-P11-2): no order lets a `continue` render the old edit while words are being written
            with core._write_lock(cfg, wait=None):
                ops_waits.settled(ctx, core._stored(ctx, store.pending_resolve, item["id"], resolution="answered", by="code", answer=DRAFT_BACK))
            answered = item["id"]
            try:
                media_store.remove(rid, [step_media.DRAFT_PATTERN, step_media.DRAFT_JSON, step_media.DRAFT_APPROVED])      # a change voids the draft at once (decision 4 of VQ-P11)
            except ops_step_seams.StepServiceError:
                pass
        try:
            media_store.write(rid, EDITED, (json.dumps(edited, indent=1, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
            media_store.write(rid, REVIEW, (json.dumps(review, indent=1, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
        except ops_step_seams.StepServiceError as e:
            raise core.OpsError(f"the review could not be written ({e.code})", 1) from None
        if review["slot_assets"] != read_review["slot_assets"]:      # a pick that changed is not the one that was approved
            try:
                media_stock.void_approval(cfg["data_dir"], rid)
            except media_stock.StockError:
                pass
        if review["audio"] != read_review["audio"]:      # a sound that changed is not the one that was approved
            try:
                media_store.remove(rid, [AUDIO_APPROVED])
            except ops_step_seams.StepServiceError:
                pass
        if mode == "gate":      # the delivery decision is answered by code: the next run starts the video over from `remap`
            with core._write_lock(cfg, wait=None):
                ops_waits.settled(ctx, core._stored(ctx, store.pending_resolve, item["id"], resolution="answered", by="code", answer=BACK_ANSWER))
            answered = item["id"]
    return {"task": task_id, "mode": mode, "applied": counts, "answered": answered}


NOT_READY = "the captions are not ready: the video has not reached the caption review yet"


def _still_name(state: dict):
    """The name of the still the engine made for the face box, or None when none was made."""
    name = ((state["steps"].get("still") or {}).get("result") or {}).get("name")
    return name if isinstance(name, str) and step_media.STILL_NAME.fullmatch(name) else None


def _draft_of(media_store, rid: str, state: dict, mode):
    """The draft of the video as the page reads it, or None: {"name", "sha256", "size", "seconds", "approved"} while the video waits at the draft with a draft made for the edit it holds. A
    record that is not what the step writes, or a file that is gone, is no draft."""
    if mode != "draft" or steps.step_status(state, "draft") != "done":
        return None
    try:
        record = json.loads(media_store.read(rid, step_media.DRAFT_JSON).decode("utf-8"))
        if not draft_set.check_record(record):
            return None
        media_store.path(rid, record["name"])
    except (ops_step_seams.StepServiceError, ValueError, UnicodeDecodeError, RecursionError):
        return None
    try:
        approval = json.loads(media_store.read(rid, step_media.DRAFT_APPROVED).decode("utf-8"))
    except (ops_step_seams.StepServiceError, ValueError, UnicodeDecodeError, RecursionError):
        approval = None
    return {"name": record["name"], "sha256": record["sha256"], "size": record["size"], "seconds": record["seconds"], "approved": draft_set.approval_matches(approval, record)}


def view(ctx: dict, task_id: int) -> dict:
    """The caption review of the video of `task_id` as the page and the terminal read it (`captions-read`). Returns {"task", "media",
    "mode": "review", "draft" or "gate" (where an edit would go) or None (no edit is taken now), "still": the still's name or None, "draft": the draft of the edit as `_draft_of` says (VQ-P11) or None,
    "view": runtime/captions.py view(...)}. core.OpsError for a task that is not a new video, or one whose proposal is not made yet.
    It writes nothing and takes no lock."""
    task = core._stored(ctx, ctx["store"].task_get, task_id)
    if not ctx["store"].is_step_task(task) or task.get("step_kind") != KIND:
        raise core.OpsError("this task is not a new video", 1)
    try:
        state = steps.state_of(steps.kind_of(KIND), task.get("step_state"))
    except steps.StepFailure:
        raise core.OpsError("the state of this task cannot be read", 1) from None
    rid = (task.get("step_args") or {}).get("media")
    if not isinstance(rid, str):
        raise core.OpsError("this task names no recording", 1)
    if steps.step_status(state, "align-proposal") != "done":
        raise core.OpsError(NOT_READY, 1)
    media_store = ops_step_seams.MediaStore(ctx)
    transcript = _json(media_store, rid, TRANSCRIPT)
    try:
        read_edited = captions.check_edited(_json(media_store, rid, EDITED, default=captions.start_edited(transcript)))
        read_review = captions.reconcile(read_edited, captions.check_review(_json(media_store, rid, REVIEW, default=captions.new_review())))
        proposal_edl, proposal_beats = _json(media_store, rid, PROPOSAL_EDL), _json(media_store, rid, PROPOSAL_BEATS)
        shown = captions.view(read_edited, read_review, proposal_edl, proposal_beats, _assets(ctx["cfg"]["data_dir"], rid, read_review), _audio_listing(ctx["cfg"]))
    except captions.CaptionError as e:
        raise core.OpsError(f"refused: {e.code} {e.field}".strip(), 1) from None
    try:
        mode = _where(ctx, task, state)[0]
    except core.OpsError:
        mode = None
    drawn = _draft_of(media_store, rid, state, mode)
    command = core._command("audio-import", ctx["cfg"]["project"], uv=False, file="<path of the sound file>", kind="<music or sfx>", licence="<your own words>", confirm=True)
    shown["looks"]["available"] = [{"id": k, "name": look_name(k, ctx["cfg"])} for k in _look_ids(media_store.root()) or []]
    import ops_media_looks      # inside the function: ops_media_looks imports this module, so a module-level import would be circular
    shown["looks"]["stills"] = ops_media_looks.view_part(ctx, media_store, rid, state, shown, task_id)      # VQ-P10b: the stills drawn for this face still and these presets, or None (a read)
    found = {"task": task_id, "media": rid, "mode": mode, "still": _still_name(state), "view": shown, "audio_import": command, "draft": drawn}
    import ops_media_direct      # inside the function: ops_media_direct imports this module, so a module-level import would be circular
    found["director"] = ops_media_direct.view_part(ctx, media_store, rid, mode, read_review, task)      # VQ-P8e: the button, the last proposal's marks and reasons (a read)
    hint = _starter_hint(ctx)
    if hint:      # VQ-P5-4a: the starter set is there to fetch; no key at all when there is nothing to say
        found["audio_starter"] = hint
    return found      # the terminal's way to put a sound in the library, spelled by the service


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
