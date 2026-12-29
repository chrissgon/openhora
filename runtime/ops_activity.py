#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""What happened, and when (PAGE-TODAY, #1522): the reads a room's board and the city's day are drawn from.

  clock(project)                  the time now, its zone, today's date and the moments today began and ends, by the clock of the computer that runs openhora
  task_history(project, task_id)  the changes of one task that have a record: it was created, ran, waited, ended

Every change comes from a row of the store that holds its time. A change no row records is left out and never guessed; `left_out` says which kinds are:

  states       a planned task that became ready, and an earlier end that a later change replaced
  ends         no record says when the task arrived at the state it has: the task board's own writes move the only time its row has
  resolutions  a decision ended with a word this version does not know

A day is the machine's local day, by the rules of its zone on that day (ops_reminders.local_at): 23 or 25 hours when the clock changes. The zone is read again at
each read (time.tzset), so that a service that runs for days follows a machine that changed its zone. A stored time is told as it was stored, also when the clock
was wrong that day, and the changes of a task keep the order their rows were written in.

Sibling of runtime/ops.py, which exposes the two under their names and passes its `status` through _with_done. It reads and writes nothing else. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calendar_document  # noqa: E402  (the same folder: the name of the machine's zone)
import ops_core as core  # noqa: E402
import ops_reminders as local  # noqa: E402  (now, local_of, local_at: the machine's clock, which a test replaces)

UTC = datetime.timezone.utc
DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
# The state a task takes when a decision of these kinds ends so. A review sent back (#1449) makes the review wait for its repair.
DECIDED = {"answered": "ready", "lapsed": "ready", "released": "done", "approved": "done", "rejected": "cancelled", "sent_back": "planned"}
DECIDING = ("question", "review", "effect", "your_document")      # a plan and an acceptance are decisions on a request
ARRIVED = ("waiting", "blocked", "failed", "done", "cancelled")      # a task in one of these states has a change that says it got there, or `ends`


def _iso(moment: datetime.datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _machine() -> datetime.datetime:
    """The time now by the zone the machine has now: without tzset a running process keeps the rules it started with, and the zone's name would not agree with the
    offset. It is safe beside other threads: the C library locks its zone around tzset and around every read of local time, and Python holds its own lock."""
    if hasattr(time, "tzset"):      # not on Windows, where the C library has no such call
        time.tzset()
    return local.now()


def _zone(now: datetime.datetime) -> tuple:
    """(the name, whether it only says roughly) of the zone the C library reads: TZ when it is set, else the machine's local-time file. A name is a place only
    when a zone file has it: TZ may hold rules (EST5EDT, <-03>3) or a name the machine does not know, and then it is told as it is, or not at all."""
    rules = os.environ.get("TZ")
    found = (os.path.realpath("/etc/localtime") if rules is None else rules).lstrip(":")
    name = found.partition("zoneinfo/")[2] or found
    plain = bool(calendar_document.ZONE.fullmatch(name)) and not name.startswith("/")
    if plain and "/" in name and os.path.isfile(os.path.join(os.environ.get("TZDIR") or "/usr/share/zoneinfo", name)):
        return name, False
    if rules is not None:
        return (name if plain else None), True
    minutes = int(now.utcoffset().total_seconds() // 60)
    return f"UTC{'+' if minutes >= 0 else '-'}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}", True


def _edges(day) -> tuple:
    """(the day, its first moment, the next day's first moment) of `day` (YYYY-MM-DD; None is today), the moments as the store writes them."""
    if day is None:
        date = _machine().date()
    else:
        try:
            date = datetime.date.fromisoformat(day) if DAY.fullmatch(day) else None
            date and date + datetime.timedelta(days=1)
        except (ValueError, OverflowError):
            date = None
        if date is None:
            raise core.OpsError("day is a date, YYYY-MM-DD", 2)
    midnight = lambda d: _iso(local.local_at(datetime.datetime.combine(d, datetime.time(0, 0))))
    return date.isoformat(), midnight(date), midnight(date + datetime.timedelta(days=1))


def _known_end(row: dict):
    """When a request or a step task that is done or cancelled ended, or None. Nothing changes such a row any more but the task board's mirror (task_remote_set),
    so its last change is its end when it is on no board."""
    return row["updated_at"] if row["state"] in ("done", "cancelled") and not row["mirrored"] else None


def _with_done(ctx: dict, channel: str | None, tasks: list, requests: list) -> list:
    """The requests of `status`, for the page alone with `done_at` on each done task whose last change is inside the machine's local day, so that the answer of an old
    project does not grow (`tasks` are the store's whole rows). It is when the task was done, None when no record says: a task is done by its last change, and one
    that is on the task board by the decision that ended it, which may be of an earlier day. A done task without the key was not done today. No other reader's answer changes."""
    if channel != "page":
        return requests
    _, start, end = _edges(None)
    done = [t for t in tasks if t["state"] == "done" and start <= t["updated_at"] < end]
    said = core._stored(ctx, ctx["store"].ends_by_decision) if any(t.get("remote_id") for t in done) else {}
    at = {t["id"]: said.get(t["id"]) if t.get("remote_id") else t["updated_at"] for t in done}
    return [{**r, "tasks": [{**t, "done_at": at[t["id"]]} if t["id"] in at else t for t in r["tasks"]]} for r in requests]


def clock(project: str | None = None) -> dict:
    """{"zone", "approximate", "offset_minutes", "now", "day", "day_start", "day_end"}: the clock of the computer that runs openhora. `zone` is a name such as
    Europe/Lisbon; when the machine gives no such name `approximate` is true and `zone` is what it gives: the rules in TZ, the offset, or null. `now`,
    `day_start` and `day_end` (the next day's start) are moments in UTC, `day` is today's local date. The project changes nothing: the clock is the machine's."""
    now = _machine()
    zone, approximate = _zone(now)
    day, start, end = _edges(now.date().isoformat())
    return {"zone": zone, "approximate": approximate, "offset_minutes": int(now.utcoffset().total_seconds() // 60), "now": _iso(now), "day": day,
            "day_start": start, "day_end": end}


def task_history(project: str, task_id: int) -> dict:
    """{"changes": [{"task", "from", "to", "at"}], "left_out"} of one task or request, in the order the rows were written (not by their times, which a clock set
    back puts out of order). `from` is the state the change requires, None when the record does not say it. Every change has a record that holds its time: the
    row was made, a run began or ended, a decision was opened or made."""
    ctx = core.context(project)
    task = core._stored(ctx, ctx["store"].task_get, task_id)
    rows = core._stored(ctx, ctx["store"].moments, "", "~", task_id)
    row, request = rows["tasks"][0], task["parent_id"] is None
    out, unknown = [], False      # (from, to, at)
    if not request:
        out.append((None, "planned", task["created_at"]))      # every task of a plan is stored `planned`; a request's first state has no record
        cancelled_at = core._stored(ctx, ctx["store"].task_get, task["parent_id"]).get("stop_requested_at")
        decisions = [d for d in rows["decisions"] if d["kind"] in DECIDING]
        opened = {d["run_id"] for d in decisions}
        last = max(decisions, key=lambda d: d["id"], default=None)
        runs = sorted(rows["runs"], key=lambda r: r["id"])

        def decided(found: list) -> None:
            nonlocal unknown
            before = None      # the decision of the same run before this one
            for d in found:
                if before is not None:      # the run's wait began again: a review given back after its repair failed (#1449)
                    out.append((DECIDED.get(before["resolution"]), "waiting", d["created_at"]))
                before = d
                if task["state"] == "cancelled" and d is last and d["status"] == "cancelled" and (
                        d["resolved_at"] == row["updated_at"] or row["mirrored"] and d["resolved_by"] != "code"):      # cancelled while it waited
                    out.append(("waiting", "cancelled", d["resolved_at"]))
                if d["resolution"] in DECIDED:
                    out.append(("waiting", DECIDED[d["resolution"]], d["resolved_at"]))
                unknown = unknown or d["resolution"] not in (None, *DECIDED)

        # A review born resolved (topics_send_back): no run opened it and nothing waited; it sent a done task back, to `ready`
        # when born `answered`, to `planned` when born `sent_back` (a task between the plan and the topics).
        born = [] if task["step_kind"] else sorted((d for d in decisions if d["run_id"] is None and d["resolution"] in ("answered", "sent_back")
                                                    and d["created_at"] == d["resolved_at"]), key=lambda d: d["id"])
        decisions = [d for d in decisions if d not in born]

        def sent_back(until: str) -> None:
            while born and born[0]["created_at"] <= until:
                one = born.pop(0)
                out.append(("done", "ready" if one["resolution"] == "answered" else "planned", one["resolved_at"]))

        for r in runs:
            sent_back(r["started_at"])
            out.append(("ready", "running", r["started_at"]))
            to = "waiting" if r["id"] in opened else "failed" if r["status"] == "failed" else "blocked" if r["ending"] == "blocked" else None
            if r["status"] == "cancelled":      # stopped by the person: this task alone (blocked), or, the last run only, with the whole request
                to = "cancelled" if r is runs[-1] and cancelled_at and r["ended_at"] >= cancelled_at else "blocked"
            if r["ended_at"] and to:
                out.append(("running", to, r["ended_at"]))
            decided(sorted((d for d in decisions if d["run_id"] == r["id"]), key=lambda d: d["id"]))
        sent_back("~")
        for d in sorted((d for d in decisions if d["run_id"] is None), key=lambda d: d["id"]):
            if task["step_kind"]:      # a step task has no run: its decision holds when it began to wait and when it stopped
                out.append(("running", "waiting", d["created_at"]))
            decided([d])
        if task["step_kind"] and task["state"] == "blocked" and task.get("stop_requested_at") and not row["mirrored"]:
            out.append(("running", "blocked", row["updated_at"]))
    if row.get("failed_at"):
        out.append(("running", "failed", row["failed_at"]))
    end = _known_end(row)
    if end and not (out and out[-1][1:] == (task["state"], end)):
        out.append((None, task["state"], end))
    changes = [{"task": task_id, "from": a, "to": b, "at": at} for a, b, at in out]
    ended = task["state"] not in ARRIVED or bool(out) and out[-1][1] == task["state"]
    return {"changes": changes, "left_out": ["states", *([] if ended else ["ends"]), *(["resolutions"] if unknown else [])]}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
