#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""A week published by hand on a messaging app (package PB29): which hand-overs are due, what one holds for a sender, and the address a sender sends back, checked against the
platform's data file.

Five public helpers of the operations layer, not rows of the table of operations: only the messaging bridge calls them (runtime/messaging_handover.py), as the channel
`messaging` and, where a sender acts, as that sender. None of them publishes, schedules or sends anything.

  handovers_due(project, channel)                  the hand-overs the bridge's tick sends now: [{"id", "phase": "send"|"send-late"}], and the reminders [{"id", "phase": "remind",
                                                   "sent_to", "platform", "account_kind", "slot_parts"}]; a record more than an hour past its slot is written `missed` and is not returned
  handover_parts(project, id, channel, sender)     what one hand-over holds for one sender: the caption and the first comment as the content file holds them, and the image as a
                                                   document, only when its bytes hash to the sha256 `attach-image` recorded (runtime/ops_post_image.py read_image). It refuses
                                                   (core.OpsError, code 1) unless the channel is messaging, the sender's profile covers `approve` for a publish effect, the record
                                                   exists, and it is due now
  handover_sent(project, id, sent_to, late)        the record is `sent` to those chats
  handover_reminded(project, id)                   the record's reminder was sent
  handover_mark(project, id, text, channel, sender)   the post's address, from a reply: checked as handover_parts' guard, the record must be `sent` to this very sender, and `text`
                                                   must be an address of the platform's own form (runtime/manual_document.py check_address, against the platform's data file
                                                   read now). Only then is it written: the ledger of the posts published by hand, the record, and the one status cell of the
                                                   calendar's slot for that post (`topic-approved` or `drafted` to `manual`). Anything refused writes nothing.

The hand-over's timing is the bridge's tick; no scheduler job is made, no publisher is called and no effect is approved. The grant `approve-effect-publish` is the right to receive a
post and to send back its address (decision of 2026-12-19, PB29; limit L88). The person in the terminal or on the page records one too, with `posted` (runtime/ops_posts_by_hand.py),
through the same checks and writes (`_record_address`).

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import handover_record  # noqa: E402
import manual_document  # noqa: E402
import ops_actor  # noqa: E402
import ops_core as core  # noqa: E402
import ops_post_image  # noqa: E402
import publish_document  # noqa: E402
import sources  # noqa: E402
import steps  # noqa: E402
import topics_document  # noqa: E402
import week_document  # noqa: E402

CHANNEL = "messaging"
KIND = "effect:" + publish_document.WORD          # the guard of a post's approval: the grant approve-effect-publish
PLATFORMS_DIR = os.path.join(core.ROOT, "shared", "references", "platforms")      # a test points it at a fixture folder
DATA_MAX = 256 * 1024
CALENDAR_MAX = 2 * 1024 * 1024
NOT_HERE = "this hand-over was not sent to this chat"
UNKNOWN = "there is no hand-over of that post"
NOT_DUE = "this hand-over is not due now"
REFUSED = "address_refused: "


def _now() -> str:
    """The time now, UTC ISO (the test seam)."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _channel(channel) -> None:
    if channel != CHANNEL:
        raise core.OpsError("a hand-over is for a messaging app only", 1)


def _listed(ctx: dict, sender) -> None:
    """The sender is one the project lists for its messaging app (`messaging.senders`, `<platform>:<id>`): the bridge drops the others before it asks, and this is the same rule in code."""
    senders = (ctx["cfg"].get("messaging") or {}).get("senders") or {}
    keys = {f"{platform}:{who}" for platform, ids in senders.items() if isinstance(ids, list) for who in ids}
    if not isinstance(sender, str) or sender not in keys:
        raise core.OpsError(NOT_HERE, 1)


def _record(ctx: dict, handover_id: str) -> dict:
    try:
        platform, key = manual_document.parse_id(handover_id)
    except ValueError:
        raise core.OpsError(UNKNOWN, 1) from None
    found = handover_record.read(ctx["cfg"]["data_dir"], platform, key)
    if found is None:
        raise core.OpsError(UNKNOWN, 1)
    return found


def _platform_data(platform: str):
    """The platform's data file as a dict, read without following a link, at most DATA_MAX bytes; None when it cannot be read."""
    try:
        fd = os.open(os.path.join(PLATFORMS_DIR, f"{platform}.json"), os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as f:
            raw = f.read(DATA_MAX + 1)
        if len(raw) > DATA_MAX:
            return None
        found = json.loads(raw.decode("utf-8"))
        return found if isinstance(found, dict) else None
    except (OSError, ValueError):
        return None


def _steps_context(cfg: dict, footprint: tuple) -> steps.Context:
    """The engine's reader and writer want a Context; this one holds only the project, the paths it may write and the guard of the sources folder (limits L23 and L26),
    as runtime/effect_topics.py's does."""
    return steps.Context(task_id=0, request_id=0, project=cfg["project"], args={}, move=None, save=None, alive=lambda: None, decisions=None, now=lambda: "",
                         footprint=footprint, protected=lambda path: sources.inside(cfg, path))


def handovers_due(project: str, channel=None) -> list:
    """The hand-overs and reminders the bridge's tick does now, at most handover_record.PER_TICK (see the module's text). Writes `missed` on a record that is past its hour."""
    _channel(channel)
    ctx = core.context(project)
    now, out = _now(), []
    for record in handover_record.records(ctx["cfg"]["data_dir"]):
        if len(out) >= handover_record.PER_TICK:
            break
        phase = manual_document.phase(record, now)
        if phase == "missed":
            with core._write_lock(ctx["cfg"]):
                fresh = handover_record.read(ctx["cfg"]["data_dir"], record["platform"], record["key"])
                if fresh is not None and fresh["state"] == "waiting":
                    handover_record.write(ctx["cfg"]["data_dir"], {**fresh, "state": "missed"})
        elif phase in ("send", "send-late"):
            out.append({"id": record["id"], "phase": phase})
        elif phase == "remind":
            out.append({"id": record["id"], "phase": "remind", "sent_to": list(record["sent_to"]), "platform": record["platform"], "account_kind": record["account_kind"],
                        "slot_parts": manual_document.slot_parts(record["slot"])})
    return out


def handover_parts(project: str, handover_id: str, channel=None, sender=None) -> dict:
    """What the hand-over `handover_id` holds for `sender`: {"id", "platform", "content", "account_kind", "slot_parts", "late", "caption", "comment", "content_problem", "image",
    "image_problem", "image_sha256"}. `image` is read_image's answer or None; `image_problem` is why there is none (`not_attached`, `other_image`, `changed`, `missing`)."""
    _channel(channel)
    ctx = core.context(project)
    ops_actor.guard(ctx, "approve", channel, sender, kind=KIND)
    _listed(ctx, sender)
    record = _record(ctx, handover_id)
    phase = manual_document.phase(record, _now())
    if phase not in ("send", "send-late"):
        raise core.OpsError(NOT_DUE, 1)
    caption, comment, problem, image, image_problem = _post_of(ctx["cfg"], record)
    return {"id": record["id"], "platform": record["platform"], "content": record["content"], "account_kind": record["account_kind"], "slot_parts": manual_document.slot_parts(record["slot"]),
            "late": phase == "send-late", "caption": caption, "comment": comment, "content_problem": problem, "image": image, "image_problem": image_problem,
            "image_sha256": record["image"]["sha256"] if record["image"] else None}


def _post_of(cfg: dict, record: dict, with_image: bool = True) -> tuple:
    """(caption, comment, problem, image, image_problem) of a hand-over record, read from the project now: the content file's text and comment (never stored), and the
    image's bytes only when they hash to the sha256 the attach step recorded. Shared with runtime/ops_posts_by_hand.py; the callers check who may read it."""
    caption = comment = problem = None
    try:
        text = steps.read_file(_steps_context(cfg, ()), record["content"], publish_document.CONTENT_MAX).decode("utf-8")
        parsed = week_document.blocks(text)
        caption = parsed["post"]
        supported = week_document.limits(_platform_data(record["platform"]))["comment_supported"] is True
        comment = parsed["comment"] if supported and parsed["comment"] else None
    except (steps.StepFailure, UnicodeDecodeError, ValueError):
        caption = comment = None
        problem = "unreadable"
    image, image_problem = None, record["image_problem"]
    if with_image and image_problem is None and record["image"] is not None:
        source = record["image"]["source"]
        try:
            image = ops_post_image.read_image(cfg["project"], source, record["image"]["sha256"], "image" + os.path.splitext(source)[1].lower())
        except core.OpsError as e:
            image_problem = "changed" if str(e) == ops_post_image.CHANGED else "missing"
    return caption, comment, problem, image, image_problem


def handover_sent(project: str, handover_id: str, sent_to: list, late: bool, channel=None, wait=None) -> None:
    """The record is `sent` (only from `waiting`) to these chats (`<platform>:<id>` keys, at most manual_document.SENT_TO_MAX), late or not. `wait`: the seconds another writer of the project's files is waited for, else the usual ones."""
    _channel(channel)
    ctx = core.context(project)
    chats = [c for c in (sent_to if isinstance(sent_to, list) else []) if isinstance(c, str) and manual_document.CHAT_KEY.fullmatch(c)]
    with core._write_lock(ctx["cfg"], **({} if wait is None else {"wait": wait})):
        record = _record(ctx, handover_id)
        if record["state"] != "waiting":
            return
        merged = list(dict.fromkeys(record["sent_to"] + chats))[:manual_document.SENT_TO_MAX]
        handover_record.write(ctx["cfg"]["data_dir"], {**record, "state": "sent", "sent_at": _now(), "late": bool(late), "sent_to": merged})


def handover_reminded(project: str, handover_id: str, channel=None, wait=None) -> None:
    """The reminder of the record was sent: once only."""
    _channel(channel)
    ctx = core.context(project)
    with core._write_lock(ctx["cfg"], **({} if wait is None else {"wait": wait})):
        record = _record(ctx, handover_id)
        if record["reminded_at"] is None:
            handover_record.write(ctx["cfg"]["data_dir"], {**record, "reminded_at": _now()})


def _mark_calendar(cfg: dict, content: str):
    """The calendar's slot for `content` set to `manual`: (outcome, status). A calendar that cannot be read, understood or written is `unreadable`."""
    try:
        text = steps.read_file(_steps_context(cfg, ()), topics_document.CALENDAR, CALENDAR_MAX).decode("utf-8")
        changed, outcome, status = manual_document.mark_manual(text, content)
        if outcome == "set":
            steps.write_file(_steps_context(cfg, (topics_document.CALENDAR,)), topics_document.CALENDAR, changed.encode("utf-8"))
        return outcome, status
    except (steps.StepFailure, UnicodeDecodeError, ValueError, OSError):
        return "unreadable", None


def handover_mark(project: str, handover_id: str, text, channel=None, sender=None) -> dict:
    """Record the address `text` of the post of a hand-over, sent back by `sender`: {"address", "calendar": "set"|"already"|"kept"|"no_row"|"unreadable", "status",
    "replaced"}. Every check comes before any write (core.OpsError, code 1): the channel, the sender's grant, the record (sent to this sender), and the address against the
    platform's data file."""
    _channel(channel)
    ctx = core.context(project)
    ops_actor.guard(ctx, "approve", channel, sender, kind=KIND)
    _listed(ctx, sender)
    record = _record(ctx, handover_id)
    if record["state"] not in ("sent", "marked") or sender not in record["sent_to"]:
        raise core.OpsError(NOT_HERE, 1)
    def still_allowed(fresh: dict) -> None:
        if fresh["state"] not in ("sent", "marked") or sender not in fresh["sent_to"]:
            raise core.OpsError(NOT_HERE, 1)

    return _record_address(ctx, handover_id, record, text, still_allowed, lambda reason: core.OpsError(REFUSED + reason, 1))


def _record_address(ctx: dict, handover_id: str, record: dict, text, may, refusal) -> dict:
    """The address `text` checked and recorded, the one way for every caller (a chat's reply, and `posted`): the platform data file's `post.url` form, then, under the
    write lock and on the record read again (`may` refuses it there), the ledger, the record and the one calendar cell. Nothing is written when anything refuses:
    `refusal(reason)` is the error of an address that does not pass."""
    reason, address = manual_document.check_address(text, manual_document.url_form(_platform_data(record["platform"])))
    if reason is not None:
        raise refusal(reason)
    cfg = ctx["cfg"]
    with core._write_lock(cfg):
        fresh = _record(ctx, handover_id)      # the lock is held from here: the record is read again, as the checks above were made on the one read before it
        may(fresh)
        at = _now()
        replaced = handover_record.publish(cfg["data_dir"], fresh["platform"], fresh["key"], address, at)
        handover_record.write(cfg["data_dir"], {**fresh, "state": "marked", "address": address, "marked_at": at})
        outcome, status = _mark_calendar(cfg, fresh["content"])
    return {"address": address, "calendar": outcome, "status": status, "replaced": replaced if replaced != address else None}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
