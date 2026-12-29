#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The week's summary card (package PB22, REQ-5, REQ-6, AC-8): what `prepare-week` (runtime/step_prepare_week.py) leaves for the messaging bridge, one
record per run, in <data dir>/week-summaries/pending/<task>-<cycle>-<sha8>.json, and the lines it is said with. A record is a closed JSON object
(runtime/week_document.py check_record): the week, the platform, one entry per post with its slot, its first line, whether it has an image and why it has
no card when it has none, the images that were refused, the inputs that were not read, the token's expiry and the rows with no content file. It holds no
more of a post's text than its first line, and it approves nothing: it is a notice (the bridge sends it to the listed senders that may read what waits,
runtime/messaging_publish.py) and each post is approved on its own card.

  write(data_dir, record, cycle)   check the record and write it atomically (0600 in a 0700 folder); the same record is the same file
  pending(data_dir)                [(path, record)] of the valid records waiting, oldest first, at most PER_TICK
  records(data_dir)                the valid records, waiting and sent
  mark_sent(data_dir, path)        move the file to sent/
  lines(record)                    [(phrase key, fields)] in the order they are said; a field named `<x>_key` holds a phrase key the sender renders as `<x>`

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import week_document  # noqa: E402

FOLDER = "week-summaries"        # <data_dir>/week-summaries/{pending,sent}/<task>-<cycle>-<sha8>.json
MAX_FILE = 16384
PER_TICK = 20
RECORD_KEYS = week_document.RECORD_KEYS
WEEKDAY_KEYS = ("WD_MON", "WD_TUE", "WD_WED", "WD_THU", "WD_FRI", "WD_SAT", "WD_SUN")      # runtime/phrases.py WEEKDAY_KEYS (a test holds them equal)
LIMIT_REASONS = {"post_characters": "WEEK_SUMMARY_WHAT_POST", "comment_characters": "WEEK_SUMMARY_WHAT_COMMENT"}
STATUS_KEYS = {"late": "WEEK_SUMMARY_POST_LATE", "after_token": "WEEK_SUMMARY_POST_AFTER_TOKEN", "not_configured": "WEEK_SUMMARY_POST_NOT_CONFIGURED",
               "already_open": "WEEK_SUMMARY_POST_ALREADY_OPEN"}


def folder(data_dir: str) -> str:
    return os.path.join(data_dir, FOLDER)


def write(data_dir: str, record: dict, cycle: int = 0) -> str:
    """Check the record (ValueError when it is not the closed form) and write it to pending/ atomically, 0600 in 0700 folders. Returns the path."""
    week_document.check_record(record)
    canonical = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    digest = hashlib.sha256(canonical.encode("ascii")).hexdigest()[:8]
    where = os.path.join(folder(data_dir), "pending")
    for part in (folder(data_dir), where):
        os.makedirs(part, mode=0o700, exist_ok=True)
        os.chmod(part, 0o700)
    path = os.path.join(where, f"{int(record['task'])}-{int(cycle)}-{digest}.json")
    temporary = path + ".tmp"
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(canonical + "\n")
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)
    return path


def _read(path: str):
    """The checked record of a file, or None for a link, a file too large or one that is not a valid record."""
    try:
        if os.path.islink(path) or os.path.getsize(path) > MAX_FILE:
            return None
        with open(path, encoding="utf-8") as f:
            record = json.load(f)
        week_document.check_record(record)
    except (OSError, ValueError):
        return None
    return record


def _files(data_dir: str, where: str) -> list:
    found = os.path.join(folder(data_dir), where)
    try:
        return [os.path.join(found, n) for n in sorted(os.listdir(found)) if n.endswith(".json") and not n.startswith(".")]
    except OSError:
        return []


def pending(data_dir: str) -> list:
    """The valid records waiting, oldest first, at most PER_TICK. A file that is a link, too large or not a valid record is skipped."""
    out = []
    for path in _files(data_dir, "pending"):
        record = _read(path)
        if record is None:
            continue
        out.append((path, record))
        if len(out) >= PER_TICK:
            break
    return out


def records(data_dir: str) -> list:
    """Every valid record, waiting or already sent."""
    return [record for where in ("pending", "sent") for path in _files(data_dir, where) for record in [_read(path)] if record is not None]


def mark_sent(data_dir: str, path: str) -> None:
    """Move a record from pending/ to sent/ (OSError when it cannot: the record is then sent again at the next tick)."""
    target = os.path.join(folder(data_dir), "sent")
    os.makedirs(target, mode=0o700, exist_ok=True)
    os.replace(path, os.path.join(target, os.path.basename(path)))


def _when(slot) -> dict:
    """The day, time and zone of a slot, in the slot's own offset: `day_key`, `time` (HH:MM) and `zone` (UTC+-HH:MM)."""
    if not slot:
        return {"day_key": "WEEK_SUMMARY_NO_DAY", "time": "-", "zone": ""}
    when = datetime.datetime.fromisoformat(slot.strip().replace("Z", "+00:00"))
    offset = when.utcoffset() or datetime.timedelta(0)
    minutes = int(offset.total_seconds() // 60)
    sign = "+" if minutes >= 0 else "-"
    return {"day_key": WEEKDAY_KEYS[when.weekday()], "time": when.strftime("%H:%M"), "zone": f"UTC{sign}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}"}


def lines(record: dict) -> list:
    """[(phrase key, fields)] in the order they are said: the head, one line per post, one per calendar row with no content file, one per image that was
    refused, one per input that was not read, the token's line, and the approval line when any post has a card."""
    out = [("WEEK_SUMMARY_HEAD", {"week": record["week"], "platform": record["platform"], "count": len(record["posts"]) + len(record["missing"])})]
    by_hand = record["mode"] != "publish"
    if by_hand:      # PB29: a week published by hand says so, and says which of the two ways it came to be
        out.append(("WEEK_SUMMARY_MANUAL_CHOSEN" if record["mode"] == "manual-chosen" else "WEEK_SUMMARY_MANUAL_NONE", {"platform": record["platform"]}))
    slots = []
    for post in record["posts"]:
        fields = {**_when(post["slot"]), "first_line": post["first_line"]}
        if post["slot"]:
            slots.append(week_document._time(post["slot"]))
        status = post["status"]
        if status == "card":
            out.append(("WEEK_SUMMARY_POST_CARD", {**fields, "image_key": "WEEK_SUMMARY_IMAGE_YES" if post["image"] else "WEEK_SUMMARY_IMAGE_NO"}))
        elif status == "refused" and post.get("reason") in LIMIT_REASONS:
            out.append(("WEEK_SUMMARY_POST_LIMIT", {**fields, "what_key": LIMIT_REASONS[post["reason"]], "found": post.get("found", 0), "allowed": post.get("allowed", 0)}))
        elif status == "refused":
            out.append(("WEEK_SUMMARY_POST_REFUSED", {**fields, "reason": post.get("reason", "refused")}))
        elif status == "handover":
            out.append(("WEEK_SUMMARY_POST_HANDOVER", {**fields, "image_key": "WEEK_SUMMARY_IMAGE_YES" if post["image"] else "WEEK_SUMMARY_IMAGE_NO", "lead": record["lead_minutes"]}))
        elif status == "late" and by_hand:
            out.append(("WEEK_SUMMARY_POST_LATE_MANUAL", fields))
        elif status == "already_open" and by_hand:      # #1695: no card need be open, and the post may still go out by itself
            out.append(("WEEK_SUMMARY_POST_MAY_GO_OUT", fields))
        elif status == "missing_content":
            out.append(("WEEK_SUMMARY_POST_NO_FILE", {"name": post["key"]}))
        else:
            out.append((STATUS_KEYS[status], fields))
    for n in record["missing"]:
        out.append(("WEEK_SUMMARY_POST_MISSING", {"n": n}))
    for entry in record["attach_refused"]:
        out.append(("WEEK_SUMMARY_ATTACH_REFUSED", dict(entry)))
    if by_hand and record["handover_chats"] == 0:
        out.append(("WEEK_SUMMARY_HANDOVER_NOBODY", {}))
    for entry in record["earlier"]:
        out.append(("WEEK_SUMMARY_EARLIER_MISSED" if entry["status"] == "missed" else "WEEK_SUMMARY_EARLIER_UNMARKED", {**_when(entry["slot"]), "post": entry["key"]}))
    monday = datetime.date.fromisoformat(record["week"])
    label = "%d-W%02d (Monday %s)" % (*monday.isocalendar()[:2], monday.isoformat())      # the prepared week by name: it is not always the current one
    for name in record["absent"]:
        out.append(("WEEK_SUMMARY_ABSENT_" + name.upper(), {"week_label": label}))
    token = record["token"]
    if token.get("problem"):
        out.append(("WEEK_SUMMARY_NOT_CONFIGURED", {}))
    elif token.get("expires_at") and slots and week_document._time(token["expires_at"]) <= max(slots):
        out.append(("WEEK_SUMMARY_TOKEN", {"date": token["expires_at"][:10]}))
    if any(p["status"] == "card" for p in record["posts"]):
        out.append(("WEEK_SUMMARY_APPROVE", {}))
    return out


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
