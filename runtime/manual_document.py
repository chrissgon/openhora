#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The rules of a week published by hand (package PB29): the routine's arguments, the hand-over's timing, the address of a published post checked against the platform's
data file, and the calendar cell it sets. Nothing here opens a file or writes one: the callers read and write.

A platform with no publisher, or one the person chose to publish by hand, has no scheduled job. Each post is handed over in the chat `lead_minutes` before its slot and the person
sends back the post's address (runtime/ops_handover.py, runtime/messaging_handover.py). This module is the pure part:

  manual_arg(v) / lead_minutes(v) / account_kind(v)   the routine's three optional arguments, checked (ValueError with a closed message)
  mode_of(manual, resolved)       `manual-chosen`, `publish` or `manual-none`
  image_of(text)                  the content file's one `- Image:` line (payload.py's own rule), or None
  too_late / due_at / remind_at   the hand-over's times: `slot - lead`, the hour of grace after the slot, the evening reminder
  phase(record, now)              what the next tick does with a record: wait, send, send-late, missed, remind or done
  earlier_status(record, now)     whether the next week's summary names the record (missed, or handed over and never marked)
  check_address(text, form)       (reason, address): the post's address checked against the platform's data file, the query and the fragment cut
  mark_manual(calendar, content)  the calendar with the one slot of that content file set to `manual`, and what was done
  check_handover(record)          the closed form of a hand-over record, or ValueError

No platform name, host or path is written in this module: the form of an address is read from the platform's data file (`post.url`) by the caller.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import os
import re
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import publish_document  # noqa: E402
import topics_document  # noqa: E402

MODES = ("manual-none", "manual-chosen")      # added to week_document.MODES
YES, NO = "yes", "no"
LEAD_DEFAULT, LEAD_MIN, LEAD_MAX = 15, 5, 120  # minutes
GRACE_SECONDS = 3600                           # a hand-over may still go out until slot + 60 min, marked late; after that it is missed
REMIND_LOCAL = (21, 0)                         # the reminder: 21:00 in the slot's own offset, or slot + GRACE when later
ACCOUNT_KIND = re.compile(r"[^\W_][\w .,&()'-]{0,59}")
ADDRESS_TOKEN = re.compile(r"[\x21-\x7e]{1,2048}")
REASONS = ("not_an_address", "scheme", "host", "path", "no_form")
IMAGE_LINE = re.compile(r"^\s*-\s*Image:\s*(\S+)\s*$")      # skills/mkt-publish/scripts/payload.py's own (a test compares)
STATES = ("waiting", "sent", "missed", "marked")
PHASES = ("wait", "send", "send-late", "missed", "remind", "done")
IMAGE_PROBLEMS = ("not_attached", "other_image")
CALENDAR_FROM = ("topic-approved", "drafted")
CALENDAR_TO = "manual"
EARLIER = ("missed", "unmarked")
EARLIER_MAX = 30
SENT_TO_MAX = 20
CHAT_KEY = re.compile(r"[a-z0-9-]{1,20}:[\x21-\x7e]{1,64}")
SHA256 = re.compile(r"[0-9a-f]{64}")
IMAGE_SOURCE = publish_document.IMAGE_SOURCE
VERSION = 1
RECORD_KEYS = ("version", "id", "platform", "key", "content", "task", "mode", "account_kind", "slot", "lead_minutes", "due_at", "image", "image_problem",
               "state", "sent_at", "late", "sent_to", "reminded_at", "address", "marked_at", "listed")
ADDRESS_MAX = 2048
# The phrase keys of what a hand-over says, for the bridge and for `posts-by-hand` and `posted`: why there is no image, what an address did to the calendar, why an address is refused.
WHY_KEYS = {"changed": "HANDOVER_WHY_CHANGED", "missing": "HANDOVER_WHY_MISSING", "not_attached": "HANDOVER_WHY_NOT_ATTACHED", "other_image": "HANDOVER_WHY_OTHER_IMAGE",
            "app": "HANDOVER_WHY_APP"}
RECORDED_KEYS = {"set": "HANDOVER_RECORDED", "already": "HANDOVER_RECORDED", "kept": "HANDOVER_RECORDED_KEPT", "no_row": "HANDOVER_RECORDED_NO_ROW",
                 "unreadable": "HANDOVER_RECORDED_CALENDAR_UNREADABLE"}
REFUSAL_KEYS = {"not_an_address": "HANDOVER_REFUSED_NOT_AN_ADDRESS", "scheme": "HANDOVER_REFUSED_SCHEME", "host": "HANDOVER_REFUSED_HOST", "path": "HANDOVER_REFUSED_PATH",
                "no_form": "HANDOVER_REFUSED_NO_FORM"}


def _int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _time(text):
    """An aware datetime from an ISO text (`Z` is read), or None."""
    if not isinstance(text, str):
        return None
    try:
        when = datetime.datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo is not None else None


def manual_arg(value) -> str:
    """`yes` or `no`, after strip and lower-case of a str; ValueError("manual") for anything else."""
    text = value.strip().lower() if isinstance(value, str) else None
    if text not in (YES, NO):
        raise ValueError("manual")
    return text


def lead_minutes(value) -> int:
    """Minutes ahead of the slot, as an int: an int (never a bool) or a str of ASCII digits, from LEAD_MIN to LEAD_MAX; ValueError("lead_minutes") otherwise."""
    if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 4:
        number = int(value)
    elif _int(value):
        number = value
    else:
        raise ValueError("lead_minutes")
    if not LEAD_MIN <= number <= LEAD_MAX:
        raise ValueError("lead_minutes")
    return number


def account_kind(value) -> str:
    """A short name of the account the post goes to (`a company page`): one line of letters, digits and a few signs, at most 60 characters; ValueError("account_kind")."""
    text = value.strip() if isinstance(value, str) else ""
    if not ACCOUNT_KIND.fullmatch(text):
        raise ValueError("account_kind")
    return text


def mode_of(manual: str, resolved: bool) -> str:
    """The week's mode: `manual-chosen` when the routine says so; else `publish` when a publisher resolves, else `manual-none`."""
    if manual == YES:
        return "manual-chosen"
    return "publish" if resolved else "manual-none"


def image_of(text: str):
    """The value of the one `- Image:` line of a content file's header (the lines before its first fence line), or None when there is none. ValueError("image_lines")
    for more than one (the publishing skill refuses that too)."""
    found = []
    for line in text.splitlines():
        if publish_document.FENCE.match(line):
            break
        match = IMAGE_LINE.match(line)
        if match:
            found.append(match.group(1))
    if len(found) > 1:
        raise ValueError("image_lines")
    return found[0] if found else None


def too_late(slot: str, now_iso: str) -> bool:
    """Whether the slot is more than GRACE_SECONDS past `now`; a slot or a clock that cannot be read is too late."""
    when, now = _time(slot), _time(now_iso)
    return when is None or now is None or now > when + datetime.timedelta(seconds=GRACE_SECONDS)


def due_at(slot: str, lead: int) -> str:
    """The time `lead` minutes before the slot, in the slot's own offset (ISO)."""
    when = _time(slot)
    if when is None:
        raise ValueError("slot")
    return (when - datetime.timedelta(minutes=lead)).isoformat()


def remind_at(slot: str) -> str:
    """The evening reminder's time: 21:00 of the slot's day in its own offset, or the end of the hour of grace after the slot when that is later."""
    when = _time(slot)
    if when is None:
        raise ValueError("slot")
    evening = when.replace(hour=REMIND_LOCAL[0], minute=REMIND_LOCAL[1], second=0, microsecond=0)
    return max(evening, when + datetime.timedelta(seconds=GRACE_SECONDS)).isoformat()


def phase(record: dict, now_iso: str) -> str:
    """What the bridge's tick does with a record now, one of PHASES. `waiting`: before `due_at` it waits, up to the slot it sends, up to the slot plus an hour it sends
    late, after that the record is missed. `sent` with no address and no reminder yet is reminded once, at or after `remind_at`. Everything else is done."""
    now, slot = _time(now_iso), _time(record.get("slot"))
    if now is None or slot is None:
        return "done"
    if record.get("state") == "waiting":
        due = _time(record.get("due_at"))
        if due is None or now < due:
            return "wait"
        if now <= slot:
            return "send"
        if now <= slot + datetime.timedelta(seconds=GRACE_SECONDS):
            return "send-late"
        return "missed"
    if record.get("state") == "sent" and record.get("address") is None and record.get("reminded_at") is None and now >= _time(remind_at(record["slot"])):
        return "remind"
    return "done"


def earlier_status(record: dict, now_iso: str):
    """Why the next week's summary names a record, or None: `missed` (its hand-over was never sent) or `unmarked` (it was sent, its evening is past and no address
    came back). A record already listed is not named again."""
    if record.get("listed"):
        return None
    if record.get("state") == "missed" or phase(record, now_iso) == "missed":
        return "missed"
    now = _time(now_iso)
    if record.get("state") == "sent" and record.get("address") is None and now is not None and now >= _time(remind_at(record["slot"])):
        return "unmarked"
    return None


def slot_parts(slot: str) -> dict:
    """{"weekday": 0 (Monday) to 6, "time": "HH:MM", "zone": "UTC+HH:MM"} of a slot, in the slot's own offset (as the week's summary shows it)."""
    when = _time(slot)
    if when is None:
        raise ValueError("slot")
    minutes = int((when.utcoffset() or datetime.timedelta(0)).total_seconds() // 60)
    sign = "+" if minutes >= 0 else "-"
    return {"weekday": when.weekday(), "time": when.strftime("%H:%M"), "zone": f"UTC{sign}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}"}


def url_form(platform_data):
    """The form of a post's address in a platform's data file (`post.url`: a scheme, a list of hosts and a path pattern that compiles), or None."""
    post = platform_data.get("post") if isinstance(platform_data, dict) else None
    form = post.get("url") if isinstance(post, dict) else None
    if not isinstance(form, dict) or not isinstance(form.get("scheme"), str) or not isinstance(form.get("path_pattern"), str):
        return None
    hosts = form.get("hosts")
    if not isinstance(hosts, list) or not hosts or not all(isinstance(h, str) for h in hosts):
        return None
    try:
        re.compile(form["path_pattern"])
    except re.error:
        return None
    return form


def check_address(text, form):
    """(reason, address): the address a person sent back, checked against the platform's data file form. `reason` is one of REASONS, or None when it is accepted, and
    then `address` is the address cut at its first `?` or `#` (a link copied from an app carries a share parameter) in the form `scheme://host/path`. In order: one
    printable token, the cut, a readable URL, a form to check against, the scheme, no user, password or port, a listed host, a path that matches the pattern whole."""
    line = text.strip() if isinstance(text, str) else ""
    if not ADDRESS_TOKEN.fullmatch(line):
        return "not_an_address", None
    line = re.split(r"[?#]", line, 1)[0]
    try:
        found = urllib.parse.urlsplit(line)
        hostname, user, password, port = found.hostname, found.username, found.password, found.port
    except ValueError:
        return "not_an_address", None
    if form is None:
        return "no_form", None
    if found.scheme != form["scheme"]:
        return "scheme", None
    if user is not None or password is not None or port is not None or not hostname or found.netloc.lower() != hostname:
        return "not_an_address", None
    if hostname not in form["hosts"]:
        return "host", None
    try:
        matched = re.fullmatch(form["path_pattern"], found.path)
    except re.error:
        return "no_form", None
    if matched is None:
        return "path", None
    return None, f"{found.scheme}://{hostname}{found.path}"


def mark_manual(calendar_text: str, content: str):
    """(text, outcome, status): the calendar with the status cell of the one slot row whose Content cell is `content` set from `topic-approved` or `drafted` to `manual`.
    Only that line changes. Outcome: `set`, `already` (it is `manual`), `kept` (another status stays as it is), `no_row` (none, or more than one, has that content file).
    ValueError when a slot row cannot be read (topics_document.parse_calendar)."""
    parsed = topics_document.parse_calendar(calendar_text)
    rows = [s for s in parsed["slots"] if s["content"] == content]
    if len(rows) != 1:
        return calendar_text, "no_row", None
    row = rows[0]
    status = row["status"]
    if status == CALENDAR_TO:
        return calendar_text, "already", status
    if status not in CALENDAR_FROM:
        return calendar_text, "kept", status
    lines = calendar_text.splitlines(keepends=True)
    changed = re.sub(rf"\|\s*{re.escape(status)}\s*\|(\s*)$", rf"| {CALENDAR_TO} |\1", lines[row["line"]], count=1)
    if changed == lines[row["line"]]:
        return calendar_text, "no_row", None
    lines[row["line"]] = changed
    return "".join(lines), "set", status


def handover_id(platform: str, key: str) -> str:
    return f"{platform}/{key}"


def parse_id(value) -> tuple:
    """(platform, key) of a hand-over id `<platform>/<key>`; ValueError for anything else."""
    parts = value.split("/") if isinstance(value, str) else []
    if len(parts) != 2 or not publish_document.PLATFORM.fullmatch(parts[0]) or not publish_document.KEY.fullmatch(parts[1]):
        raise ValueError("handover id")
    return parts[0], parts[1]


def _optional_time(value) -> bool:
    return value is None or _time(value) is not None


def check_handover(record) -> dict:
    """The closed form of a hand-over record (runtime/handover_record.py), or ValueError. It holds no text of a post: a path, a key, closed words, numbers, times and
    the hash of an image."""
    if not isinstance(record, dict) or set(record) != set(RECORD_KEYS) or record["version"] != VERSION:
        raise ValueError("not a hand-over record")
    platform, key = parse_id(record["id"])
    if record["platform"] != platform or record["key"] != key or record["content"] != f"{publish_document.CONTENT_DIR}{key}.md":
        raise ValueError("id, platform, key or content")
    if not _int(record["task"]) or record["mode"] not in MODES:
        raise ValueError("task or mode")
    if record["account_kind"] is not None:
        account_kind(record["account_kind"])
    if _time(record["slot"]) is None or _time(record["due_at"]) is None or not _int(record["lead_minutes"]) or not LEAD_MIN <= record["lead_minutes"] <= LEAD_MAX:
        raise ValueError("slot, due_at or lead_minutes")
    image = record["image"]
    if image is not None and not (isinstance(image, dict) and set(image) == {"source", "sha256"} and isinstance(image["source"], str)
                                  and IMAGE_SOURCE.fullmatch(image["source"]) and not any(p in (".", "..") for p in image["source"].split("/")) and isinstance(image["sha256"], str) and SHA256.fullmatch(image["sha256"])):
        raise ValueError("image")
    if record["image_problem"] is not None and record["image_problem"] not in IMAGE_PROBLEMS:
        raise ValueError("image_problem")
    if record["state"] not in STATES or not isinstance(record["late"], bool) or not isinstance(record["listed"], bool):
        raise ValueError("state, late or listed")
    for name in ("sent_at", "reminded_at", "marked_at"):
        if not _optional_time(record[name]):
            raise ValueError(name)
    sent_to = record["sent_to"]
    if not isinstance(sent_to, list) or len(sent_to) > SENT_TO_MAX or not all(isinstance(c, str) and CHAT_KEY.fullmatch(c) for c in sent_to):
        raise ValueError("sent_to")
    address = record["address"]
    if address is not None and (not isinstance(address, str) or len(address) > ADDRESS_MAX or not ADDRESS_TOKEN.fullmatch(address)):
        raise ValueError("address")
    return record


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
