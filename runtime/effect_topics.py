#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The effect kind of a week's topics (package PB20): approving the document of runtime/topics_document.py writes what `mkt-content-plan` step 9 writes
when the person approves the topics, and nothing else: the approved slots `topic-approved` and the header `topics approved (<date>)` in
docs/marketing/calendar.md, and, in docs/workbench/state.md, the calendar's row `approved` and the decision. No provider is called and nothing is
published or sent. It is the one writer of those approval fields (contracts/project-layout.md, "approval fields"), and it writes them only on the
approval of the document's hash, which the person gives in the terminal or on the page, or on a messaging app the project granted `approve-effect-topics`.

It is registered under the side-effect word `topics` (runtime/effects.py KINDS) and is the STEP path of an effect, like `deliver` (runtime/effect_deliver.py):
a step task of the kind `topics-card` writes the document and opens an `effect` decision whose hash is the document's. The write is made in one place,
`execute`, which runtime/ops_step_effects.py calls from the operation `approve` and nowhere else. What this kind exposes, besides the names of
runtime/topics_document.py (`check`, `title`, `body`, `describe`, `summary`, `on_cards`):

    GATE, POLICY, STEP   False, False, True (no skill's gate names `topics`, and no standing approval covers it)
    PROVIDER_CLASS       "" (no provider: a str, as runtime/tests/test_effects.py asks of every kind)
    NOTHING_DONE         "nothing was approved": how a refusal of the approval starts
    preflight(cfg, doc, root)   both files are there ((exit code, sentence) or None); `execute` reads them
    caller(cfg, root)    the guard of the sources folder, `lambda path: sources.inside(cfg, path)`, for the cfg the operation accepted; it is what `execute` is
                         given as `call` (no provider is called); `execute` refuses with `deviation` when it is given none
    idempotency_key(doc, default)   the default: the writes are idempotent by what they find (a replay writes only what is missing)
    APPROVAL_GROUP       the policy group that lets a messaging app approve this kind (`approve-effect-topics`)

Execution (`execute`). The document was read by the approved hash before this runs, so a changed document never reaches it. The calendar is read again: when
its bytes are not the ones the topics were read from, and it is not EXACTLY what this approval makes of them (an earlier attempt that did not finish), the answer is `stale`
(the decision is answered by code, nothing is written, and the task reads the calendar again). The date is the day of the approval, from the clock of this
machine. Both files are written with the engine's own writer (steps.write_file: no link on the way, never the sources folder, a temporary file renamed over its
place), the calendar first. A write that fails leaves the decision open. When the state file cannot be written, the calendar is put back as it was (only if
it still holds what was written); a half write that remains (a crash, or a calendar that could not be put back) is finished by approving again, and only
when the calendar equals, byte for byte, `approve_calendar(<the calendar the topics were read from>, rows, <the date its header says>)`: the step keeps a copy of
that calendar beside the document (`<sha256>.orig`, 0600), whose hash must be the document's. Any other change (a cell edited, a row added), or no copy, is `stale`.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import effects  # noqa: E402
import sources  # noqa: E402
import steps  # noqa: E402
import topics_document  # noqa: E402
from topics_document import WORD, title, body, describe, summary, on_cards, CALENDAR, STATE  # noqa: E402,F401  (the pure half, re-exported)

STEP = True       # opened by a step task (runtime/steps.py, Gate) and approved through runtime/ops_step_effects.py
GATE = False      # no skill's confirmation gate names this word
POLICY = False    # no standing approval covers an approval of topics: every one is the hash of its exact document
PROVIDER_CLASS = ""      # no provider: the effect is two files of the project; a str, as test_effects asks
APPROVAL_GROUP = "approve-effect-topics"      # the group a project's policy grants to let a messaging app approve a week's topics
NOTHING_DONE = "nothing was approved"      # the words ops_step_effects.py starts a refusal with
LIMIT = 2 * 1024 * 1024      # bytes of either file this kind reads
STALE_ANSWER = ("The calendar changed after the topics were shown; nothing was approved. The topics will be read again and shown for a new approval.")


def check(doc) -> dict:
    """The document, or an EffectError of kind deviation: a topics document that is not well formed is never approved."""
    try:
        return topics_document.check(doc)
    except ValueError:
        raise effects.EffectError("deviation", "the topics document is not well formed") from None


def today() -> str:
    """The day of the approval (`date +%F` of this machine); a test replaces it."""
    return datetime.date.today().isoformat()


def _context(project: str, protected) -> steps.Context:
    """The engine's writer and reader want a Context; this one holds only the project, the two files this kind may write and, as every step has it
    (runtime/ops_steps.py), the guard of the sources folder (limits L23 and L26): no path in or into it is read or written."""
    return steps.Context(task_id=0, request_id=0, project=project, args={}, move=None, save=None, alive=lambda: None, decisions=None, now=lambda: "",
                         footprint=(CALENDAR, STATE), protected=protected)


def _read(ctx: steps.Context, rel: str):
    try:
        return steps.read_file(ctx, rel, LIMIT)
    except steps.StepFailure as e:
        raise effects.EffectError("deviation", f"{rel} cannot be read ({e.code})") from None


def preflight(cfg: dict, doc: dict, root: str):
    """(exit code, sentence) when one of the two files is not a file of the project now, else None."""
    ctx = _context(cfg["project"], caller(cfg, root))
    for rel in (CALENDAR, STATE):
        try:
            steps.read_file(ctx, rel, LIMIT)
        except steps.StepFailure:
            return 1, f"{NOTHING_DONE}: {rel} is not there; start the task again"
    return None


def caller(cfg: dict, root: str):
    """No provider is called: what the operation hands `execute` is the guard of the sources folder for the configuration it accepted."""
    return lambda path: sources.inside(cfg, path)


def _original(work_dir: str, doc: dict):
    """The bytes of the calendar the topics were read from, kept by the step beside the document (any cycle of its task), or None when there is no such
    file or its hash is not the document's. Read without following a link, at most LIMIT bytes."""
    digest = doc["calendar"]["sha256"]
    base = os.path.join(work_dir, "step-effects", str(doc["task"]))
    try:
        cycles = sorted(os.listdir(base))
    except OSError:
        return None
    for cycle in cycles:
        path = os.path.join(base, cycle, digest + ".orig")
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as f:
                data = f.read(LIMIT + 1)
        except OSError:
            continue
        if len(data) <= LIMIT and hashlib.sha256(data).hexdigest() == digest:
            return data
    return None


def idempotency_key(doc: dict, default: str) -> str:
    return default


def _write(ctx: steps.Context, rel: str, text: str) -> None:
    try:
        steps.write_file(ctx, rel, text.encode("utf-8"))
    except steps.StepFailure as e:
        raise effects.EffectError("provider", f"{rel} could not be written ({e.code}); the effect stays open") from None


def execute(doc: dict, approval: dict, call, key: str, work_dir: str, project=None) -> dict:
    """Write the approval of the topics. `stale` when the calendar is not the one the topics were read from (unless it is, byte for byte, what this approval
    makes of that calendar: an earlier attempt that did not finish); `deviation` when a file cannot be read or the state file has no row for the calendar. When the
    state file cannot be written after the calendar was, the calendar's earlier bytes are put back, but only if the file is still the one this call wrote."""
    if not callable(call):
        raise effects.EffectError("deviation", "the guard of the sources folder was not given")
    rows, date, ctx = topics_document.rows_of(doc), today(), _context(project, call)
    calendar_bytes, state_bytes = _read(ctx, CALENDAR), _read(ctx, STATE)
    try:
        calendar, state = calendar_bytes.decode("utf-8"), state_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise effects.EffectError("deviation", "a file is not text") from None
    try:
        if hashlib.sha256(calendar_bytes).hexdigest() == doc["calendar"]["sha256"]:
            new_calendar = topics_document.approve_calendar(calendar, rows, date)
        elif _half_written(work_dir, doc, calendar, rows):
            new_calendar = None      # an earlier attempt wrote the calendar and not the state file: only the rest is written
        else:
            err = effects.EffectError("stale", "the calendar changed after the topics were shown")
            err.answer = STALE_ANSWER
            raise err
        new_state = None if topics_document.state_applied(state, rows) else topics_document.approve_state(state, rows, date)
    except ValueError as e:
        raise effects.EffectError("deviation", str(e)) from None
    if new_calendar is not None:
        _write(ctx, CALENDAR, new_calendar)
    if new_state is not None:
        try:
            _write(ctx, STATE, new_state)
        except effects.EffectError:
            if new_calendar is not None:
                _put_back(ctx, new_calendar, calendar_bytes)
            raise
    return {"approved": len(rows), "rows": rows, "date": date, "calendar_written": new_calendar is not None, "state_written": new_state is not None}


def _half_written(work_dir: str, doc: dict, calendar: str, rows) -> bool:
    original = _original(work_dir, doc)
    try:
        return original is not None and topics_document.half_written(original.decode("utf-8"), calendar, rows)
    except UnicodeDecodeError:
        return False


def _put_back(ctx: steps.Context, written: str, before: bytes) -> None:
    """The calendar as it was before this call wrote it, only when it still holds what this call wrote (a person's edit since is never overwritten).
    A failure to put it back leaves the half write, which approving again finishes."""
    try:
        if _read(ctx, CALENDAR) == written.encode("utf-8"):
            steps.write_file(ctx, CALENDAR, before)
    except (effects.EffectError, steps.StepFailure):
        pass
