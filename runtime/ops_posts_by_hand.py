#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The posts to publish by hand, for the person in the terminal and on the page: the operations `posts-by-hand` and `posted`, over the records of PB29
(runtime/handover_record.py). No new record, no decision that waits, no reminder, and nothing is published, approved or scheduled.

  posts_by_hand(project, handover_id=None)   without an id: every post handed over, in the order of its slot (day and time in the slot's own offset, platform, kind
                                             of account, first line, `to post`, `late` or `posted` with its address), and the posts of the newest week that are not
                                             ready, with why. With an id `<platform>/<content key>`: that one whole, the text and the first comment read from the
                                             content file now (never stored), and the image only when its bytes still have the hash `attach-image` recorded
  posted(project, handover_id, address)      the address of the post, checked and recorded as a chat's reply is (runtime/ops_handover.py `_record_address`): the
                                             ledger, the record and the one calendar cell. A second address replaces the first and says so (limit L88)

Both refuse every channel but the terminal and the page, here and not only in the table (runtime/operations.py). `late` is computed from the slot: the record's own
`missed` is written by the bridge's tick alone.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import handover_record  # noqa: E402
import hidden_text  # noqa: E402
import manual_document  # noqa: E402
import ops_actor  # noqa: E402
import ops_changes  # noqa: E402
import ops_core as core  # noqa: E402
import ops_grants  # noqa: E402
import ops_handover  # noqa: E402
import phrases  # noqa: E402
import publish_document  # noqa: E402
import week_document  # noqa: E402
import week_summary  # noqa: E402

CHANNELS = ("terminal", "page")
ELSEWHERE = "the posts to publish by hand are read and marked in the terminal or on the page only"
RULE = "-" * 40      # the line before and after a text in the terminal: the text itself has nothing added
NOT_READY = ("refused", "late", "after_token", "missing_content", "not_configured")      # `card` and `already_open` are handled elsewhere
SIDES = {"height": "PBH_SIDE_HIGH", "width": "PBH_SIDE_WIDE"}
NO_IMAGE = "missing"      # the limit of runtime/step_attach_image.py for an image that was not made


def _enter(project: str, operation: str, channel, sender) -> tuple:
    """(context, say): the context of the project, and `say(key, **fields)` in the reader's language; refuses any channel but the terminal and the page."""
    if channel not in CHANNELS:
        raise core.OpsError(ELSEWHERE, 1)
    ctx = core.context(project)
    ops_actor.guard(ctx, operation, channel, sender)
    return ctx, _sayer(ctx, channel, sender)


def _sayer(ctx: dict, channel, sender):
    cfg = {"language": ops_grants.tag_of(ctx, channel, sender)}
    return lambda key, **fields: phrases.text(key, cfg, **fields)


def _slot_order(record: dict) -> tuple:
    return manual_document._time(record["slot"]), record["id"]


def _place(say, platform: str, account_kind) -> str:
    return platform if not account_kind else say("HANDOVER_WHERE_ACCOUNT", platform=platform, account_kind=account_kind)


def _when(say, slot: str) -> dict:
    parts = manual_document.slot_parts(slot)
    date = datetime.datetime.fromisoformat(slot.strip().replace("Z", "+00:00")).strftime("%d/%m/%Y")      # the slot's own day, in its own offset
    return {"day": f"{say(phrases.WEEKDAY_KEYS[parts['weekday']])} {date}", "time": parts["time"], "zone": parts["zone"]}


def _state(record: dict, now: str) -> str:
    if record["state"] == "marked":
        return "posted"
    return "late" if manual_document._time(record["slot"]) < manual_document._time(now) else "to post"


def _printable(text: str) -> tuple:
    """(the text as the terminal prints it, how many of its lines were coded). A clean text is itself, to the byte; one with a character nobody can see and that has no
    use where it is (a control, an override of the direction) has each such character written as its code, as `changes` does, so that nothing reaches the terminal."""
    if not hidden_text.refused(text):
        return text, 0
    coded = [ops_changes._coded(line) for line in text.split("\n")]
    return "\n".join(line for line, _ in coded), sum(1 for _, count in coded if count)


STATE_KEYS = {"to post": "PBH_STATE_TO_POST", "late": "PBH_STATE_LATE", "posted": "PBH_STATE_POSTED"}


def _entry(say, ctx: dict, record: dict, now: str) -> dict:
    caption = ops_handover._post_of(ctx["cfg"], record, with_image=False)[0]
    state = _state(record, now)
    line, coded = _printable(next((text for text in (caption or "").split("\n") if text.strip()), ""))      # coded first: the cut of the first line drops controls without a word
    return {"id": record["id"], "platform": record["platform"], "account_kind": record["account_kind"], "slot": record["slot"], **_when(say, record["slot"]),
            "first_line": week_document.first_line(line), "coded": coded, "state": state, "state_text": say(STATE_KEYS[state]), "address": record["address"]}


def _why_image(say, refusal: dict) -> str:
    if refusal["limit"] in SIDES:
        return say("PBH_WHY_SIZE", found=refusal["found"], side=say(SIDES[refusal["limit"]]), allowed=refusal["allowed"])
    if refusal["limit"] == NO_IMAGE:
        return say("PBH_WHY_NO_IMAGE")
    return say("WEEK_SUMMARY_ATTACH_REFUSED", post=refusal["post"], limit=refusal["limit"], found=refusal["found"], allowed=refusal["allowed"]).rstrip(".")


def _newest_weeks(data_dir: str) -> list:
    """The newest summary record of each platform, when that week was published by hand: by week, then by when it was written."""
    newest = {}
    for record in week_summary.records(data_dir):
        rank = (record["week"], week_document._time(record["at"]), record["task"])
        if record["platform"] not in newest or rank > newest[record["platform"]][0]:
            newest[record["platform"]] = (rank, record)
    return [record for _, (rank, record) in sorted(newest.items()) if record["mode"] in manual_document.MODES]


def _not_ready(say, data_dir: str, marked: set) -> list:
    """[{"platform", "post", "slot", "why"}] of the newest week's posts that are not ready: a post refused, late or without a file, a post whose image was refused
    (it may be handed over without it), and a calendar row with no content file. A post already marked as posted is left out."""
    out = []
    for week in _newest_weeks(data_dir):
        platform = week["platform"]
        refusals = {publish_document.CONTENT_PATH.fullmatch(r["post"]).group("key"): r for r in week["attach_refused"]}
        posts = {p["key"]: p for p in week["posts"]}
        for key in list(posts) + [k for k in refusals if k not in posts]:
            post, refusal = posts.get(key), refusals.get(key)
            if f"{platform}/{key}" in marked or (refusal is None and post["status"] not in NOT_READY):
                continue
            if refusal is not None:
                why = say("PBH_NOT_READY", reason=_why_image(say, refusal))
            elif post["status"] == "missing_content":
                why = say("WEEK_SUMMARY_POST_NO_FILE", name=key)
            elif post["status"] == "late":
                why = say("PBH_NOT_READY", reason=say("PBH_STATE_LATE"))
            else:
                why = say("PBH_NOT_READY", reason=post.get("reason") or post["status"])
            out.append({"platform": platform, "post": key, "slot": post["slot"] if post else None, "why": why})
        out.extend({"platform": platform, "post": None, "slot": None, "why": say("WEEK_SUMMARY_POST_MISSING", n=n)} for n in week["missing"])
    return out


def posts_by_hand(project: str, handover_id: str | None = None, channel: str | None = None, sender: str | None = None) -> dict:
    """Without `handover_id`: {"posts": [...], "not_ready": [...], "text"}. With it: {"post": {..., "caption", "comment", "content_problem", "image", "image_why"},
    "text"}. It reads and writes nothing. `text` is what the terminal prints; the image's full path is for the terminal (the page reads it by its project path)."""
    ctx, say = _enter(project, "posts-by-hand", channel, sender)
    now = ops_handover._now()
    if handover_id is not None:
        return _one(ctx, say, ops_handover._record(ctx, handover_id), now, channel)
    data_dir = ctx["cfg"]["data_dir"]
    records = sorted(handover_record.records(data_dir), key=_slot_order)
    posts = [_entry(say, ctx, record, now) for record in records]
    not_ready = _not_ready(say, data_dir, {r["id"] for r in records if r["state"] == "marked"})
    lines, coded = [], 0
    for post in posts:
        head = say("PBH_POST", day=post["day"], time=post["time"], zone=post["zone"], place=_place(say, post["platform"], post["account_kind"]))
        coded += post["coded"]
        lines.append(f"{head}: {post['first_line'] or say('HANDOVER_NO_TEXT', content=_content_of(post['id']))} ({post['state_text']})")
        lines.append(f"  {post['id']}" + (f"  {post['address']}" if post["address"] else ""))
    lines.extend(f"{entry['platform']}" + (f"/{entry['post']}" if entry["post"] else "") + f": {entry['why']}" for entry in not_ready)
    if coded:
        lines.append(say("CHG_CODED", n=coded))
    if not lines:
        lines.append(say("PBH_NONE"))
    elif channel == "terminal" and posts:
        lines.append(core._command("posts-by-hand", ctx["cfg"]["project"], handover_id="<id>"))
    return {"posts": posts, "not_ready": not_ready, "text": "\n".join(lines)}


def _content_of(handover_id: str) -> str:
    """The content file's path of a hand-over id."""
    return f"{publish_document.CONTENT_DIR}{manual_document.parse_id(handover_id)[1]}.md"


def _one(ctx: dict, say, record: dict, now: str, channel: str) -> dict:
    caption, comment, problem, image, image_problem = ops_handover._post_of(ctx["cfg"], record)
    state = _state(record, now)
    found = None
    if image is not None:
        source = record["image"]["source"]
        found = {"source": source}
        if channel == "terminal":
            found["path"] = os.path.join(ctx["cfg"]["project"], *source.split("/"))
    image_why = say(manual_document.WHY_KEYS[image_problem]) if image_problem else None
    post = {"id": record["id"], "platform": record["platform"], "account_kind": record["account_kind"], "slot": record["slot"], **_when(say, record["slot"]),
            "state": state, "state_text": say(STATE_KEYS[state]), "address": record["address"], "caption": caption, "comment": comment, "content_problem": problem,
            "image": found, "image_why": image_why}
    lines = [say("PBH_POST", day=post["day"], time=post["time"], zone=post["zone"], place=_place(say, post["platform"], post["account_kind"])),
             post["state_text"] + (f": {post['address']}" if post["address"] else "")]
    coded = 0
    if problem:
        lines.append(say("HANDOVER_NO_TEXT", content=record["content"]))
    else:
        for head, text in (("PBH_HEAD_TEXT", caption), ("PBH_HEAD_COMMENT", comment)):
            if text:
                shown, lines_coded = _printable(text)
                coded += lines_coded
                lines += [say(head), RULE, shown, RULE]
    if coded:
        lines.append(say("CHG_CODED", n=coded))
    if found or image_why:
        lines += [say("PBH_HEAD_IMAGE"), found["path"] if found and "path" in found else (found["source"] if found else image_why)]
    if state != "posted":
        lines.append(say("PBH_AFTER"))
        if channel == "terminal":
            lines.append(core._command("posted", ctx["cfg"]["project"], handover_id=record["id"], address="<address>"))
    return {"post": post, "text": "\n".join(lines)}


def posted(project: str, handover_id: str, address: str, channel: str | None = None, sender: str | None = None) -> dict:
    """Record the address of the post `handover_id`: {"id", "address", "calendar", "status", "replaced", "text"}. Any hand-over of the project, whatever its state;
    `sent_to` stays as it was. Every check comes before any write (core.OpsError, code 1)."""
    ctx, say = _enter(project, "posted", channel, sender)
    record = ops_handover._record(ctx, handover_id)
    found = ops_handover._record_address(ctx, handover_id, record, address, lambda fresh: None,
                                         lambda reason: core.OpsError(say(manual_document.REFUSAL_KEYS[reason]), 1))
    line = say(manual_document.RECORDED_KEYS[found["calendar"]], address=found["address"], status=found["status"] or "")
    if found["replaced"]:
        line += " " + say("HANDOVER_REPLACED", old=found["replaced"])
    return {"id": record["id"], **found, "text": line}


def _progress_line(ctx: dict, say) -> str:
    """How many posts are still to publish by hand and the next one, the first whose slot has not passed; only how many when every one is late; "" when there is
    none. It reads the records alone, never a post's text."""
    now = manual_document._time(ops_handover._now())
    left = sorted((r for r in handover_record.records(ctx["cfg"]["data_dir"]) if r["state"] != "marked"), key=_slot_order)
    if not left:
        return ""
    ahead = [r for r in left if manual_document._time(r["slot"]) >= now]
    if not ahead:
        return say("PBH_PROGRESS_COUNT", count=len(left))
    return say("PBH_PROGRESS", count=len(left), **_when(say, ahead[0]["slot"]))


def _progress_text(ctx: dict, channel, sender, text: str) -> str:
    """`text` of `progress`, with one line more while a post is still to publish by hand (`_progress_line`)."""
    line = _progress_line(ctx, _sayer(ctx, channel, sender))
    return text + "\n" + line if line else text


def _ready_next(ctx: dict, count: int) -> str:
    """What a week prepared by hand ends with, in the terminal: the sentence, and the command that lists the posts. With one post the line of `progress` is said, so
    that no sentence reads "1 posts"."""
    say = _sayer(ctx, "terminal", None)
    line = _progress_line(ctx, say) if count == 1 else say("PBH_READY", count=count)
    return line + " " + core._command("posts-by-hand", ctx["cfg"]["project"])


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
