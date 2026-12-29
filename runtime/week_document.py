#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The pure rules of a week of posts (package PB22, REQ-34, REQ-10, REQ-11, REQ-13, REQ-17): which rows of the plan's calendar are the posts of a week,
what a content file holds as the publishing skill's own script reads it, whether it breaks a limit of the platform, whether its slot is late or past the
token's expiry, and the closed form of the week's summary record. Nothing here opens a file or writes one: the callers read and write.

  monday(week)                  the Monday (ISO date) of `YYYY-Www` or of a `YYYY-MM-DD`
  week_rows(text, monday)       (the calendar rows of that week that are posts to prepare, the numbers of those that have no content file yet)
  network_of(text)              the calendar header's `- Network:` value, lower-cased, or None
  has_recommendations(text)     whether an analysis holds recommendations, under the English heading or a translated one
  blocks(text)                  the post, the first comment and the slot of a content file, parsed as skills/mkt-publish/scripts/payload.py parses them
  limits(data) / over_limit(found, rules)   the platform's limits from its data file; the first limit a post breaks, or None
  is_late(slot, now) / after_token(slot, expires_at)   the slot's rules (publish_schedule's lead; the token's expiry)
  first_line(post)              the first line of a post, cut, for the summary
  child_key(content_key)        the task key of one post of a week
  check_record(record)          the closed form of the summary record (runtime/week_summary.py), or ValueError

A week published by hand (PB29, runtime/manual_document.py) has the modes `manual-none` and `manual-chosen`, the status `handover` and, in the record, the earlier posts it names.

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
import manual_document  # noqa: E402
import publish_document  # noqa: E402
import topics_document  # noqa: E402

VERSION = 1
CALENDAR = topics_document.CALENDAR
TRENDS = "docs/marketing/trends.md"
ANALYTICS = "docs/marketing/analytics.md"
RECOMMENDATIONS = "## Recommendations for next week"
CITED_ITEM = re.compile(r"^\d+\. .*\blog:\d+")    # a recommendation as mkt-analytics writes it in every language: a numbered line that cites the log
TAKEN = ("topic-approved", "drafted")          # the calendar statuses a week's post is read from
POSTS_MAX = 14
LEAD_SECONDS = 120                              # equal to publish_schedule.LEAD_SECONDS (a test holds them equal; publish_schedule imports effects)
FIRST_LINE_MAX = 100
MODES = ("publish",) + manual_document.MODES      # PB29: a week published by hand (`manual-none`: no publisher; `manual-chosen`: the routine says so)
STATUSES = ("card", "refused", "after_token", "late", "missing_content", "not_configured", "already_open", "handover")
REASONS = ("post_characters", "comment_characters", "no_comment_here", "slot_unreadable", "blocked", "payload_refused",
           "already_published", "outcome_unknown", "ledger_differs", "provider_failed", "post_not_text", "post_too_large")
ABSENT = ("trends", "analytics")
WEEK_ISO = re.compile(r"(\d{4})-W(\d{2})")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
NETWORK = re.compile(r"^-\s*Network:\s*(.+?)\s*$", re.I)
FENCE = re.compile(r"^```([\w-]*)\s*$")      # payload.py's
ISO = re.compile(r"\b" + publish_document.SLOT.pattern)      # payload.py's
CONTROL = re.compile(r"[\x00-\x1f\x7f]")
LIMIT_NAME = re.compile(r"[A-Za-z0-9_.\[\]-]{1,40}")
RECORD_KEYS = ("version", "task", "week", "platform", "mode", "posts", "attach_refused", "absent", "token", "missing", "at", "earlier", "lead_minutes", "handover_chats")
POST_KEYS = ("key", "slot", "status", "first_line", "image")
POST_OPTIONAL = ("reason", "found", "allowed", "image_state")
IMAGE_STATES = ("ok",) + manual_document.IMAGE_PROBLEMS + (None,)


def _int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def monday(week) -> str:
    """The ISO date of the Monday of `YYYY-Www` or of the week that holds a `YYYY-MM-DD`. ValueError for anything else (a week that the year does not have
    included: 2027 has no week 53)."""
    text = week.strip() if isinstance(week, str) else ""
    found = WEEK_ISO.fullmatch(text)
    if found:
        try:
            return datetime.date.fromisocalendar(int(found.group(1)), int(found.group(2)), 1).isoformat()
        except ValueError:
            raise ValueError("not a week of that year") from None
    if DAY.fullmatch(text):
        try:
            return topics_document.monday_of_day(datetime.date.fromisoformat(text))
        except ValueError:
            raise ValueError("not a date") from None
    raise ValueError("give the week as YYYY-Www or a date YYYY-MM-DD")


def content_of(row: dict):
    """`{"n", "content", "key", "when"}` for a calendar row whose Content cell is a content path, else None."""
    cell = (row.get("content") or "").strip()
    found = publish_document.CONTENT_PATH.fullmatch(cell)
    if not found:
        return None
    return {"n": row["n"], "content": cell, "key": found.group("key"), "when": row["when"]}


def week_rows(calendar_text: str, monday_day: str) -> tuple:
    """(posts, missing): the rows of the calendar whose status is in TAKEN and whose slot falls on the Monday to Sunday of `monday_day` (the date read in
    the slot's own offset), in calendar order. `posts` holds those with a content path (content_of); `missing` the `n` of those without one. ValueError
    `too_many_posts` for more than POSTS_MAX such rows; ValueError of topics_document.parse_calendar for a row it cannot read."""
    start = datetime.date.fromisoformat(monday_day)
    end = start + datetime.timedelta(days=6)
    posts, missing, taken = [], [], 0
    for row in topics_document.parse_calendar(calendar_text)["slots"]:
        if row["status"] not in TAKEN:
            continue
        stamp = topics_document.stamp_of(row["when"])
        if stamp is None or not start <= stamp.date() <= end:
            continue
        taken += 1
        if taken > POSTS_MAX:
            raise ValueError("too_many_posts")
        found = content_of(row)
        if found is None:
            missing.append(row["n"])
        else:
            posts.append(found)
    return posts, missing


HANDED = ("scheduled", "published")      # the calendar statuses the publishing skill writes for a post it gave to the publisher


def handed_over(calendar_text: str, monday_day: str) -> bool:
    """Whether the calendar says a post of that Monday-to-Sunday was given to the publisher (HANDED). ValueError of parse_calendar."""
    start = datetime.date.fromisoformat(monday_day)
    end = start + datetime.timedelta(days=6)
    for row in topics_document.parse_calendar(calendar_text)["slots"]:
        stamp = topics_document.stamp_of(row["when"])
        if row["status"] in HANDED and stamp is not None and start <= stamp.date() <= end:
            return True
    return False


FIX_ROWS = "fix the calendar's rows (the plan's template has ten cells), or plan fewer posts for the week"


def network_of(calendar_text: str):
    """The value of the calendar header's `- Network: <name>` line (lower-cased), or None. Only the lines before the first `## ` heading are read."""
    for line in calendar_text.splitlines():
        if line.startswith("## "):
            break
        found = NETWORK.match(line)
        if found:
            return found.group(1).strip().lower()
    return None


def platform_names(folder: str) -> set:
    """The platforms openhora knows: the names of the data files of `folder` (`<name>.json`, `<name>.fetch.json`). OSError when it cannot be listed."""
    return {f.split(".")[0] for f in os.listdir(folder) if f.endswith(".json")}


def network_problem(calendar_text: str, platform: str, names: set):
    """None when the calendar has no `- Network:` line, or when its line names `platform` and no other known platform (a whole word, capitals ignored); else `two`
    (it names the platform and another), `other` (another one only) or `none` (no known one)."""
    line = network_of(calendar_text)
    if line is None:
        return None
    found = {n for n in set(names) | {platform} if re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])", line)}
    if found == {platform}:
        return None
    return "two" if platform in found else "other" if found else "none"


def has_recommendations(analysis_text: str) -> bool:
    """Whether an analysis holds recommendations: the English heading is there, or some `## ` section has a numbered line that cites `log:<n>` (the skill
    translates its headings; its proposals use `- ` and its table rows have no number in front)."""
    lines = analysis_text.splitlines()
    if RECOMMENDATIONS in lines:
        return True
    in_section = False
    for line in lines:
        if line.startswith("## "):
            in_section = True
        elif in_section and CITED_ITEM.match(line):
            return True
    return False


def blocks(text: str) -> dict:
    """`{"post", "comment", "slot"}` of a content file as payload.py's `parse` reads it: the header is the lines before the first fence line, the slot
    the one time with an offset in it (None when there is none or more than one), the ```post and ```first-comment blocks joined with newlines and
    stripped of newlines at both ends (the comment None when empty). ValueError for a block that is repeated or not closed."""
    header, found, name, buf, in_header = [], {}, None, [], True
    for line in text.splitlines():
        m = FENCE.match(line)
        if name is None:
            if m:
                in_header = False
                if m.group(1) in ("post", "first-comment"):
                    if m.group(1) in found:
                        raise ValueError("a block is repeated")
                    name, buf = m.group(1), []
            elif in_header:
                header.append(line)
        elif m and m.group(1) == "":
            found[name] = "\n".join(buf).strip("\n")
            name = None
        else:
            buf.append(line)
    if name is not None:
        raise ValueError("a block is not closed")
    times = set(ISO.findall("\n".join(header)))
    return {"post": found.get("post") or "", "comment": found.get("first-comment") or None, "slot": times.pop() if len(times) == 1 else None}


def limits(platform_data) -> dict:
    """`{"post", "comment", "comment_supported"}` from a platform's data file (post.max_characters, post.first_comment). A key that is missing is None."""
    post = platform_data.get("post") if isinstance(platform_data, dict) else None
    post = post if isinstance(post, dict) else {}
    comment = post.get("first_comment") if isinstance(post.get("first_comment"), dict) else {}
    top = post.get("max_characters")
    most = comment.get("max_characters")
    return {"post": top if _int(top) else None, "comment": most if _int(most) else None, "comment_supported": comment.get("supported") is True}


def over_limit(found: dict, rules: dict):
    """The first limit a post breaks, in the order of payload.py's check_post (the post, then the comment), or None:
    `{"reason": "post_characters"|"comment_characters", "found", "allowed"}` or `{"reason": "no_comment_here"}`."""
    if rules["post"] is not None and found["post"] > rules["post"]:
        return {"reason": "post_characters", "found": found["post"], "allowed": rules["post"]}
    if found.get("comment"):
        if not rules["comment_supported"]:
            return {"reason": "no_comment_here"}
        if rules["comment"] is not None and found["comment"] > rules["comment"]:
            return {"reason": "comment_characters", "found": found["comment"], "allowed": rules["comment"]}
    return None


def _time(text):
    try:
        when = datetime.datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    return when if when.tzinfo is not None else None


def is_late(slot: str, now_iso: str) -> bool:
    """publish_schedule.is_late's rule: the slot is past or nearer than LEAD_SECONDS to now; a slot or a clock that cannot be read is late."""
    when, now = _time(slot), _time(now_iso)
    return when is None or now is None or when - now < datetime.timedelta(seconds=LEAD_SECONDS)


def after_token(slot: str, expires_at) -> bool:
    """Whether the token's expiry (a readable ISO time) is at or before the slot."""
    when, expiry = _time(slot), _time(expires_at) if isinstance(expires_at, str) else None
    return when is not None and expiry is not None and when >= expiry


def first_line(post: str) -> str:
    """The first line of the post that has a character, without control characters, cut to FIRST_LINE_MAX."""
    for line in (post or "").splitlines():
        clean = CONTROL.sub("", line).strip()
        if clean:
            return clean[:FIRST_LINE_MAX]
    return ""


def child_key(content_key: str) -> str:
    """The task key of the post: `post-<the key in lowercase words>-<6 of its hash>`, a name the store takes."""
    words = re.sub(r"[^a-z0-9]+", "-", content_key).strip("-")[:60].strip("-")
    return "post-" + words + "-" + hashlib.sha256(content_key.encode("utf-8")).hexdigest()[:6]


def refusal_of(entry):
    """An image refusal of an `attach-image` result cut to `{"post", "limit", "found", "allowed"}` and checked (a content path, a limit's name, a number or a
    short word with no control character), or None when it is anything else."""
    if not isinstance(entry, dict) or not {"post", "limit", "found", "allowed"} <= set(entry):
        return None
    cut = {name: entry[name] for name in ("post", "limit", "found", "allowed")}
    if not isinstance(cut["post"], str) or not publish_document.CONTENT_PATH.fullmatch(cut["post"]):
        return None
    if not isinstance(cut["limit"], str) or not LIMIT_NAME.fullmatch(cut["limit"]):
        return None
    for name in ("found", "allowed"):
        value = cut[name]
        if not (_int(value) or isinstance(value, str)) or len(str(value)) > 40 or CONTROL.search(str(value)):
            return None
    return cut


def check_record(record) -> dict:
    """The closed form of the summary record, or ValueError: its keys, closed words, numbers and short lines; no text of a post but its first line."""
    if not isinstance(record, dict) or set(record) != set(RECORD_KEYS) or record["version"] != VERSION or not _int(record["task"]):
        raise ValueError("not a summary record")
    if not isinstance(record["week"], str) or not DAY.fullmatch(record["week"]):
        raise ValueError("week is not a date")
    try:
        datetime.date.fromisoformat(record["week"])
    except ValueError:
        raise ValueError("week is not a date") from None
    if not isinstance(record["platform"], str) or not publish_document.PLATFORM.fullmatch(record["platform"]) or record["mode"] not in MODES:
        raise ValueError("platform or mode")
    posts = record["posts"]
    if not isinstance(posts, list) or len(posts) > POSTS_MAX:
        raise ValueError("posts")
    for post in posts:
        if not isinstance(post, dict) or not set(POST_KEYS) <= set(post) or not set(post) <= set(POST_KEYS + POST_OPTIONAL):
            raise ValueError("a post's keys")
        if not isinstance(post["key"], str) or not publish_document.KEY.fullmatch(post["key"]) or post["status"] not in STATUSES:
            raise ValueError("a post's key or status")
        if post["slot"] is not None and (not isinstance(post["slot"], str) or _time(post["slot"]) is None):
            raise ValueError("a post's slot")
        line = post["first_line"]
        if not isinstance(line, str) or len(line) > FIRST_LINE_MAX or CONTROL.search(line) or not isinstance(post["image"], bool):
            raise ValueError("a post's first line or image")
        if "reason" in post and post["reason"] not in REASONS:
            raise ValueError("a post's reason")
        if "image_state" in post and post["image_state"] not in IMAGE_STATES:
            raise ValueError("a post's image state")
        for name in ("found", "allowed"):
            if name in post and not _int(post[name]):
                raise ValueError(f"a post's {name}")
    refused = record["attach_refused"]
    if not isinstance(refused, list) or len(refused) > POSTS_MAX:
        raise ValueError("attach_refused")
    for entry in refused:
        if refusal_of(entry) != entry:
            raise ValueError("an image refusal")
    absent = record["absent"]
    if not isinstance(absent, list) or not set(absent) <= set(ABSENT) or len(set(absent)) != len(absent):
        raise ValueError("absent")
    token = record["token"]
    if token != {"problem": "not_configured"} and not (isinstance(token, dict) and set(token) == {"expires_at"}
                                                       and (token["expires_at"] is None or _time(token["expires_at"]) is not None)):
        raise ValueError("token")
    if not isinstance(record["missing"], list) or len(record["missing"]) > POSTS_MAX or not all(_int(n) for n in record["missing"]):
        raise ValueError("missing")
    if not isinstance(record["at"], str) or _time(record["at"]) is None:
        raise ValueError("at is not a time")
    earlier = record["earlier"]
    if not isinstance(earlier, list) or len(earlier) > manual_document.EARLIER_MAX:
        raise ValueError("earlier")
    for entry in earlier:
        if not isinstance(entry, dict) or set(entry) != {"key", "slot", "status"} or not isinstance(entry["key"], str) or not publish_document.KEY.fullmatch(entry["key"]) \
                or not isinstance(entry["slot"], str) or _time(entry["slot"]) is None or entry["status"] not in manual_document.EARLIER:
            raise ValueError("an earlier post")
    lead = record["lead_minutes"]
    if lead is not None and not (_int(lead) and manual_document.LEAD_MIN <= lead <= manual_document.LEAD_MAX):
        raise ValueError("lead_minutes")
    if record["handover_chats"] is not None and not (_int(record["handover_chats"]) and record["handover_chats"] >= 0):
        raise ValueError("handover_chats")
    return record


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
