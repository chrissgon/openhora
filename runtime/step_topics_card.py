#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The step kind `topics-card`: the week's topics approved in the chat (package PB20). `mkt-content-plan` writes the week's slots `proposed` and waits for
the person to approve the topics in words that approve them (its Stop rule 5); in a routine nobody types those words, so this kind carries the approval,
and no skill file is edited. It sends the listed chats one decision with every topic of the week (slot, pillar, topic, material) and the approve button of
an effect; on the approval, code writes the four things the skill's step 9 writes (runtime/topics_document.py says which, runtime/effect_topics.py does it).
Two steps, as in a write-back:

  prepare   reads docs/marketing/calendar.md (a regular file of the project, no link on the way, never the sources folder) and the state file's row of it, takes
            the slots whose status is `proposed` and whose date is the day the step runs or later (the day it is in the slot's own time zone), and of those only the week of the earliest date (a slot of
            an older week nobody answered stays as it is; the label of the card is that week's Monday, never the run day's), and writes the topics document through the effect-files service to <data_dir>/step-effects/<task id>/<cycle>/
            effect.json, 0600 in a 0700 folder, with a copy of the calendar's bytes beside it (`<sha256>.orig`, 0600): the effect needs the calendar the topics were read from to tell a half write of this approval from any other change. A slot with no topic yet is left out of the approval and stays `proposed`.
            A week whose plan holds no such slot (no calendar, or none in it) is the zero-slot end: the step sends ONE notice, "no posts planned for week
            <the Monday>" (the Monday of the argument `week`, else the Monday after the run day), through the `notice` service, writes nothing and ends "nothing to do" with the code `no_posts_planned` (#1155), so that no task after it runs and
            nothing is prepared (the content files, the images and the approvals of the next tasks are never made). When the named week has a slot approved and not over (`topic-approved`, `drafted`, `scheduled`, `manual`), "no posts planned" would be false: no notice, and the step fails with `topics_already_approved`; a status of that week that is not the calendar's fails with `calendar_unreadable`.
  approval  the gate (runtime/steps.py, Gate): it has no executor. It opens an `effect` decision whose hash is the hash of the topics document and whose body
            lists every topic. The task waits, and a decision nobody answers stays open: nothing is drafted or prepared, and the slots pass unpublished. The
            approval is the person's, by the hash, in the terminal or on the page, or in the chat when the project granted `approve-effect-topics` (the card
            then carries the whole text and an approve button); runtime/ops_step_effects.py then calls the effect module (runtime/effect_topics.py).
            It is a yes or a no, and no `answer`: a no with a note sends the task that wrote the topics to run again with the note, and this step
            asks again after it; a no without one changes nothing (runtime/ops_waits.py `topics_no`).

Arguments (checked when the task is planned): none, `{}`, or `{"week": "YYYY-MM-DD"}`, optional, a date of the week the routine prepares (its Monday is
what the zero-slot notice names; without it the notice names the Monday after the run day). The week of the topics is what the calendar holds as `proposed`
from the run day on; with the argument `week`, only that week's rows are offered (PB23); the kind needs no name of it, so a routine can start it with nobody present. It writes the two files the effect writes and says so as its footprint (the admission rule weighs it against other tasks).

The kind is `unattended`: it only prepares a decision and, at the zero-slot end, sends a notice; what it writes, it writes only on the person's approval.

Limit L30, in the structure of this file: it imports no module that calls a provider or runs a script. What it needs of the data folder and of the chats it
asks of `ctx.services` (runtime/ops_step_seams.py): `effect_files` writes and reads the effect document and does not execute it, `notice` sends a line to the
listed chats and does nothing else.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import steps  # noqa: E402
import topics_document  # noqa: E402

CALENDAR, STATE = topics_document.CALENDAR, topics_document.STATE
FILE_MAX = 2 * 1024 * 1024
GATE_STEP = "approval"
NOTICE = "no posts planned for week {week}"
PLATFORM = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")      # publish_document.PLATFORM: a step with a gate imports only the engine and its own document


def check(args) -> dict:
    """The arguments of a topics-card, both optional: `week`, a date (`YYYY-MM-DD`) of the week the routine prepares, and `platform`, the platform the week's posts go to."""
    if args in ({}, None):
        return {}
    if not isinstance(args, dict) or not set(args) <= {"week", "platform"}:
        raise steps.StepFailure("bad_args", "args", "", "this step takes only an optional `week`, a date, and `platform`")
    out = {}
    if "platform" in args:
        platform = args["platform"]
        if not isinstance(platform, str) or not PLATFORM.fullmatch(platform.strip().lower()):
            raise steps.StepFailure("bad_args", "platform", "", "give the platform's name: lowercase letters, digits and hyphens")
        out["platform"] = platform.strip().lower()
    if "week" not in args:
        return out
    value = args["week"]
    try:
        if not isinstance(value, str) or not topics_document.WEEK.fullmatch(value):
            raise ValueError(value)
        datetime.date.fromisoformat(value)
    except ValueError:
        raise steps.StepFailure("bad_args", "week", "", "`week` is a date, YYYY-MM-DD") from None
    return {**out, "week": value}


def footprint(args) -> tuple:
    """The two files the approval writes."""
    return (CALENDAR, STATE)


def _service(ctx: steps.Context, name: str):
    found = ctx.services.get(name)
    if found is None:
        raise steps.StepFailure("not_configured", name)
    return found


def _text(ctx: steps.Context, rel: str, what: str):
    """A file of the project as text, or None when it is not there. StepFailure for a file that is there and cannot be used."""
    try:
        data = steps.read_file(ctx, rel, FILE_MAX)
    except steps.StepFailure as e:
        if e.code == "missing":
            return None, b""
        raise steps.StepFailure(f"{what}_{e.code}" if e.code in ("too_large",) else e.code, "path") from None
    try:
        return data.decode("utf-8"), data
    except UnicodeDecodeError:
        raise steps.StepFailure(f"{what}_not_text", "path") from None


def monday_of(now: str) -> str:
    """The Monday of the week of a date or of the engine's clock (`ctx.now()`, ISO 8601)."""
    return topics_document.monday_of_day(datetime.date.fromisoformat(now[:10]))


def notice_week(ctx: steps.Context) -> str:
    """The week the zero-slot notice names: the Monday of the step's `week` argument, else the Monday after the run day (the week a routine prepares)."""
    given = (ctx.args or {}).get("week")
    if given:
        return monday_of(given)
    return (datetime.date.fromisoformat(monday_of(ctx.now())) + datetime.timedelta(days=7)).isoformat()


def _zero(ctx: steps.Context, calendar: "str | None") -> None:
    """The zero-slot end: one notice to the listed chats, then the task ends "nothing to do". Nothing is written. A week with a slot that is approved and
    not over (topics_document.IN_WORK) has posts planned, so it is no such end: no notice, and the step fails; so does a week with a status nobody knows."""
    week = notice_week(ctx)
    try:
        working = calendar is not None and topics_document.in_work(calendar, week)
    except ValueError:
        raise steps.StepFailure("calendar_unreadable", "calendar", "", "a slot of the week has a status that is not one of the calendar's: fix it, then "
                                "start this task again") from None
    if working:
        raise steps.StepFailure("topics_already_approved", "week", "", "This week's topics were approved before. Nothing was sent again. You can cancel this request.")
    try:
        sent = _service(ctx, "notice").send(NOTICE.format(week=week))
    except steps.StepFailure:
        raise
    except Exception:      # a failure to tell the chats is a closed code of the step, never the service's words
        raise steps.StepFailure("notice_failed", "notice", "", "") from None
    if not sent:
        raise steps.StepFailure("notice_not_sent", "notice", "", "no listed chat could be told: list a sender in messaging.senders and grant it `reminders`, "
                                "then start the task again")
    raise steps.NothingToDo("no_posts_planned")


def _prepare(ctx: steps.Context, state: dict) -> dict:
    files = _service(ctx, "effect_files")
    calendar, raw = _text(ctx, CALENDAR, "calendar")
    if calendar is None:
        _zero(ctx, None)
    try:
        slots, left_out, week = topics_document.proposed(calendar, ctx.now(), monday_of(ctx.args["week"]) if (ctx.args or {}).get("week") else None)
        has_proposed = bool(slots or left_out)
    except ValueError:
        raise steps.StepFailure("calendar_unreadable", "calendar", "", "a row of the calendar has not the ten cells of the plan's template, or a proposed "
                                "slot has no date: fix it, then start this task again") from None
    if not has_proposed:
        _zero(ctx, calendar)
    if not slots:
        raise steps.StepFailure("topics_missing", "calendar", "", "every proposed slot is waiting for its topic: give the topics to the plan, then start this "
                                "task again")
    platform = (ctx.args or {}).get("platform")
    if platform:      # before anything is paid for: the calendar's line, and, when a slot needs an image, what the platform's data file says of one
        images = any("text only" not in (s.get("material") or "").lower() for s in slots)
        _service(ctx, "week_platform").check(ctx, calendar, platform, images)
    if topics_document.parse_calendar(calendar)["header"] is None:
        raise steps.StepFailure("calendar_unreadable", "calendar", "", "the calendar has no status line in its header")
    text, _ = _text(ctx, STATE, "state")
    if text is None or not topics_document.has_state_row(text):
        raise steps.StepFailure("state_row_missing", "state", "", f"{STATE} has no row for {CALENDAR}: the plan registers it; run it first")
    try:
        doc = topics_document.build(task=ctx.task_id, week=week, calendar_sha256=hashlib.sha256(raw).hexdigest(), slots=slots,
                                    left_out=left_out)
    except ValueError:
        raise steps.StepFailure("content_refused", "calendar", "", "a topic or a material line is empty, too long or holds a control character") from None
    try:
        written = files.write(ctx.task_id, int(state.get("cycle", 0)), doc, original=raw)
    except steps.StepFailure:
        raise
    except Exception:
        raise steps.StepFailure("io_error", "effect_files") from None
    return {"effect_sha256": written, "slots": len(slots), "left_out": len(left_out)}


def _open(ctx: steps.Context, state: dict) -> dict:
    """The effect decision of the gate: the document read back by the hash `prepare` recorded, its preview, its hash."""
    recorded = state["steps"]["prepare"]["result"]["effect_sha256"]
    doc = _service(ctx, "effect_files").read(ctx.task_id, int(state.get("cycle", 0)), recorded)
    topics_document.check(doc)
    return {"title": topics_document.title(doc), "body": topics_document.body(doc, recorded), "payload_sha256": recorded,
            "payload": {"effect": topics_document.summary(doc)}}


KIND = steps.register(steps.Kind(
    name="topics-card",
    order=("prepare", GATE_STEP),
    executors={"prepare": _prepare},
    gates={GATE_STEP: steps.Gate(word=topics_document.WORD, open=_open, redo="prepare")},
    footprint=footprint,
    check=check,
    unattended=True,
    nothing=("no_posts_planned",),
))


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
