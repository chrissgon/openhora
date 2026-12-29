#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The step kind `prepare-week` (package PB22, REQ-34, REQ-10, REQ-11, REQ-13, REQ-17, REQ-28): the posts of one week of the plan's calendar, each prepared
for its own approval, and the week's summary. It has no gate and opens no decision: it is unattended, it reads and asks the publisher's check and dry run,
and it adds one `week-post` task (runtime/step_week_post.py) per accepted post to its own request. Each of those tasks is `publish-post`'s own
preparation and opens one `effect` decision bound to the hash of that post's effect document, so a week is approved one post at a time and there is no
approval of the week.

  read    lists the week's rows of docs/marketing/calendar.md (status topic-approved or drafted, a slot of that Monday-to-Sunday, a content file in the
          row's Content cell), notes the inputs that were not read (docs/marketing/trends.md, the recommendations of
          docs/marketing/analytics.md: the heading `## Recommendations for next week` or, translated, a numbered line of a section that cites `log:<n>`)
          and the rows that have no content file yet. It fails when the calendar names another network than the platform.
  check   reads the platform's limits from its data file and the publisher's check once; for each post, in order: the content file is there and is
          text, it is not blocked, it has one slot, its post and first comment are within the platform's limits (the publisher is not asked for one that
          is not), its slot is not late and not past the token's expiry, and the publisher's dry run builds it and does not hold its key. Each gets one
          closed status: card, refused, late, after_token, missing_content or not_configured.
  open    adds one `week-post` task for each `card` (through the `week` service, which adds only that kind and only to this task's own request; adding
          twice is the same task), then writes the summary record (runtime/week_summary.py) that the messaging bridge sends. It then fails when the token
          is expired or the publisher is not set up (`not_configured`), after the summary said so: the person renews it and starts the task again.

Arguments: {"week": "YYYY-Www" or a date of that week, "platform": "<platform>"}, and (PB29, a week published by hand) the optional {"manual": "yes"|"no", "lead_minutes": 5 to 120,
"account_kind": "<short name of the account>"}. A week runs in manual mode when `manual` is `yes` (`manual-chosen`: the publisher is not even asked) or when no publisher resolves for the
platform (`manual-none`). In manual mode it opens no decision, adds no `week-post` task, schedules no job and never calls the publisher's `check` or `preview`; each post that is
neither refused nor more than an hour past gets the status `handover` and a hand-over record (through the `handover` service) that the messaging bridge sends `lead_minutes` before
the slot. A step's result holds closed words, numbers, project paths, content keys
and ISO times, never a word of a post: its first line goes only into the summary record.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import publish_document  # noqa: E402
import steps  # noqa: E402
import manual_document  # noqa: E402
import week_document  # noqa: E402
import week_network  # noqa: E402

NAME = "prepare-week"
KEYS = ("week", "platform")
OPTIONAL = ("manual", "lead_minutes", "account_kind")      # PB29: the routine's parameters of a week published by hand
CHILD = {"publish": "week-post"}    # mode -> the kind of a post's task; the manual modes (manual_document.MODES) add none
DEFAULT_PLATFORMS = os.path.normpath(os.path.join(HERE, "..", "shared", "references", "platforms"))
DATA_MAX = 256 * 1024
TOKEN_KEY = "BY_HAND_NOT_CONNECTED"      # the sentence of an account that is not connected; runtime/refusal_note.py says it in the person's language
TOKEN_NEXT = ("The account that publishes is not connected, so nothing was prepared to go out. Connect it, or publish this week by hand."
              " (providers/publisher/auth.py; retry --task {task} --by-hand)")      # the sentence is the table's (a test ties them); commands stay outside it
NOT_ASKED_KEY = "BY_HAND_NOT_ASKED"      # the sentence of a publisher that could not be asked at all (#1695), said as TOKEN_KEY's is
NOT_ASKED_NEXT = ("The program that publishes did not start or did not answer, so nothing was prepared to go out. Start this step again, or publish"
                  " this week by hand. (retry --task {task} --by-hand)")


def check(args) -> dict:
    """The arguments of a prepare-week, checked and normalised: the Monday of the week as a date, the platform in lowercase."""
    if not isinstance(args, dict) or not set(KEYS) <= set(args) or not set(args) <= set(KEYS + OPTIONAL):
        raise steps.StepFailure("bad_args", "args", "", "give the week and the platform")
    try:
        week = week_document.monday(args["week"])
    except ValueError:
        raise steps.StepFailure("bad_args", "week", "", "give the week as YYYY-Www, or a date of it") from None
    platform = args["platform"]
    if not isinstance(platform, str) or not publish_document.PLATFORM.fullmatch(platform.strip().lower()):
        raise steps.StepFailure("bad_args", "platform", "", "give the platform's name: lowercase letters, digits and hyphens")
    out = {"week": week, "platform": platform.strip().lower()}
    for name, rule, next_ in (("manual", manual_document.manual_arg, "give manual as yes or no"),
                              ("lead_minutes", manual_document.lead_minutes, "give lead_minutes as a whole number of minutes from 5 to 120"),
                              ("account_kind", manual_document.account_kind, "give account_kind as a short name of the account, for example a company page")):
        if name in args:      # a key that is absent stays absent: a PB22 task's checked arguments do not change
            try:
                out[name] = rule(args[name])
            except ValueError:
                raise steps.StepFailure("bad_args", name, "", next_) from None
    return out


def _service(ctx: steps.Context, name: str):
    found = ctx.services.get(name)
    if found is None:
        raise steps.StepFailure("not_configured", name)
    return found


def _optional(ctx: steps.Context, rel: str):
    """The bytes of a project file, or None when it is not there."""
    try:
        return steps.read_file(ctx, rel, publish_document.CONTENT_MAX)
    except steps.StepFailure as e:
        if e.code == "missing":
            return None
        raise


def _mode(ctx: steps.Context) -> str:
    """`manual-chosen` when the routine says `manual` (the publisher is not asked), else `publish` when a publisher resolves, else `manual-none`."""
    if ctx.args.get("manual", manual_document.NO) == manual_document.YES:
        return manual_document.mode_of(manual_document.YES, False)
    try:
        _service(ctx, "publisher").provider(ctx.args["platform"])
    except steps.StepFailure:
        raise
    except Exception as e:      # a service error carries a closed `code`
        code = getattr(e, "code", "")
        if code == "not_configured":
            return manual_document.mode_of(manual_document.NO, False)
        raise steps.StepFailure(code if code in ("provider_failed", "refused") else "provider_failed", "publisher", "publisher", "") from None
    return manual_document.mode_of(manual_document.NO, True)


def _read(ctx: steps.Context, state: dict) -> dict:
    args = ctx.args
    try:
        raw = steps.read_file(ctx, week_document.CALENDAR, publish_document.CONTENT_MAX)
    except steps.StepFailure as e:
        if e.code == "missing":
            raise steps.StepFailure("calendar_missing", "calendar", "", "the plan's calendar is written by mkt-content-plan: run it first") from None
        raise
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise steps.StepFailure("calendar_not_text", "calendar") from None
    week_network.check_network(ctx, text, args["platform"])
    try:
        posts, missing = week_document.week_rows(text, args["week"])
    except ValueError as e:
        code = "too_many_posts" if str(e) == "too_many_posts" else "calendar_unreadable"
        raise steps.StepFailure(code, "calendar", "", week_document.FIX_ROWS) from None
    absent = []
    if _optional(ctx, week_document.TRENDS) is None:
        absent.append("trends")
    notes = _optional(ctx, week_document.ANALYTICS)
    if notes is None or not week_document.has_recommendations(notes.decode("utf-8", "replace")):
        absent.append("analytics")
    return {"week": args["week"], "mode": _mode(ctx), "posts": posts, "missing": missing, "absent": absent}


def _rules(ctx: steps.Context, platform: str) -> dict:
    folder = ctx.services.get("platforms_dir") or DEFAULT_PLATFORMS
    try:
        with open(os.path.join(folder, f"{platform}.json"), "rb") as f:
            raw = f.read(DATA_MAX + 1)
        if len(raw) > DATA_MAX:
            raise ValueError("too large")
        return week_document.limits(json.loads(raw.decode("utf-8")))
    except (OSError, ValueError):
        raise steps.StepFailure("platform_unknown", "platform", "", "the platform has no readable data file in shared/references/platforms/") from None


def _text_of(ctx: steps.Context, content: str):
    """(the text of a content file, None) or (None, the status entry's refusal)."""
    try:
        raw = steps.read_file(ctx, content, publish_document.CONTENT_MAX)
    except steps.StepFailure as e:
        if e.code == "missing":
            return None, {"status": "missing_content"}
        if e.code == "too_large":
            return None, {"status": "refused", "reason": "post_too_large"}
        raise
    try:
        return raw.decode("utf-8"), None
    except UnicodeDecodeError:
        return None, {"status": "refused", "reason": "post_not_text"}


def _begun(ctx: steps.Context, week, found: dict) -> bool:
    """Whether the publisher may already have been given a post of this week, by openhora's own records (the publisher's ledger cannot be read when
    it cannot be asked): a task of one of the week's posts that reached it, or a calendar row of the week that says so. Such a week is not offered
    by hand. A calendar that cannot be read now counts as begun."""
    if any(week.live(post["content"], begun=True) for post in found["posts"]):
        return True
    try:
        calendar = steps.read_file(ctx, week_document.CALENDAR, publish_document.CONTENT_MAX).decode("utf-8")
        return week_document.handed_over(calendar, ctx.args["week"])
    except (steps.StepFailure, ValueError):
        return True


def _check(ctx: steps.Context, state: dict) -> dict:
    platform, found = ctx.args["platform"], state["steps"]["read"]["result"]
    rules = _rules(ctx, platform)
    if found["mode"] != "publish":
        return _check_by_hand(ctx, found, rules)
    reader, week, token = _service(ctx, "publisher"), _service(ctx, "week"), None
    try:
        reader.provider(platform)
        ready = reader.check(platform)
        token = {"expires_at": ready.get("token_expires_at") or None if isinstance(ready, dict) else None}
    except steps.StepFailure:
        raise
    except Exception as e:      # a service error carries a closed `code`
        code = getattr(e, "code", "")
        if code != "not_configured":
            if getattr(e, "unasked", False) and not _begun(ctx, week, found):
                raise steps.StepFailure("not_asked", "publisher", "publisher", NOT_ASKED_NEXT.format(task=ctx.task_id), said=(NOT_ASKED_KEY, {})) from None
            raise steps.StepFailure(code if code in ("provider_failed", "refused") else "provider_failed", "publisher", "publisher", "") from None
        token = {"problem": "not_configured"}
    out = []
    for post in found["posts"]:
        entry = {"content": post["content"], "key": post["key"], "slot": None, "status": "refused", "image": False}
        text, refusal = _text_of(ctx, post["content"])
        if refusal is not None:
            out.append({**entry, **refusal})
            continue
        if publish_document.header_facts(text)["blocked"]:
            out.append({**entry, "reason": "blocked"})
            continue
        try:
            parsed = week_document.blocks(text)
        except ValueError:
            out.append({**entry, "reason": "payload_refused"})
            continue
        if parsed["slot"] is None:
            out.append({**entry, "reason": "slot_unreadable"})
            continue
        entry["slot"] = parsed["slot"]
        over = week_document.over_limit({"post": len(parsed["post"]), "comment": len(parsed["comment"]) if parsed["comment"] else None}, rules)
        if over is not None:
            out.append({**entry, **over})
            continue
        if week_document.is_late(parsed["slot"], ctx.now()):
            out.append({**entry, "status": "late"})
            continue
        if "problem" in token:
            out.append({**entry, "status": "not_configured"})
            continue
        if week.live(post["content"]):
            out.append({**entry, "status": "already_open"})
            continue
        if token["expires_at"] and week_document.after_token(parsed["slot"], token["expires_at"]):
            out.append({**entry, "status": "after_token"})
            continue
        try:
            shown = reader.preview(post["content"], platform)
        except steps.StepFailure:
            raise
        except Exception as e:
            code = getattr(e, "code", "")
            out.append({**entry, "reason": code if code in week_document.REASONS else "provider_failed"})
            continue
        recorded = shown.get("recorded")
        if recorded in ("published", "pending"):
            out.append({**entry, "reason": "already_published" if recorded == "published" else "outcome_unknown"})
            continue
        built = shown["post"]
        out.append({**entry, "slot": built["at"], "status": "card", "image": built["image"] is not None})
    return {"token": token, "posts": out}


def _check_by_hand(ctx: steps.Context, found: dict, rules: dict) -> dict:
    """The check of a week published by hand: the posts of PB22's own checks (the content file, blocked, a slot, the platform's limits), then one rule of its own, a slot
    more than an hour past is `late`, a post another request still has open or has approved (its task is done: the runtime publishes it) is `already_open`, and every
    other post is `handover`. The publisher is not asked anything and no token is read."""
    week, out = _service(ctx, "week"), []
    for post in found["posts"]:
        entry = {"content": post["content"], "key": post["key"], "slot": None, "status": "refused", "image": False}
        text, refusal = _text_of(ctx, post["content"])
        if refusal is not None:
            out.append({**entry, **refusal})
            continue
        if publish_document.header_facts(text)["blocked"]:
            out.append({**entry, "reason": "blocked"})
            continue
        try:
            parsed = week_document.blocks(text)
        except ValueError:
            out.append({**entry, "reason": "payload_refused"})
            continue
        if parsed["slot"] is None:
            out.append({**entry, "reason": "slot_unreadable"})
            continue
        entry["slot"] = parsed["slot"]
        over = week_document.over_limit({"post": len(parsed["post"]), "comment": len(parsed["comment"]) if parsed["comment"] else None}, rules)
        if over is not None:
            out.append({**entry, **over})
            continue
        if manual_document.too_late(parsed["slot"], ctx.now()):
            out.append({**entry, "status": "late"})
            continue
        if week.live(post["content"], True):
            out.append({**entry, "status": "already_open"})
            continue
        try:
            image = manual_document.image_of(text) is not None
        except ValueError:
            out.append({**entry, "reason": "payload_refused"})
            continue
        out.append({**entry, "status": "handover", "image": image})
    return {"token": {"expires_at": None}, "posts": out}


def _first_line(ctx: steps.Context, content: str) -> str:
    text, refusal = _text_of(ctx, content)
    if refusal is not None:
        return ""
    try:
        return week_document.first_line(week_document.blocks(text)["post"])
    except ValueError:
        return ""


def _open(ctx: steps.Context, state: dict) -> dict:
    platform, found = ctx.args["platform"], state["steps"]["read"]["result"]
    checked = state["steps"]["check"]["result"]
    week, mode = _service(ctx, "week"), found["mode"]
    by_hand = mode != "publish"
    handover = _service(ctx, "handover") if by_hand else ctx.services.get("handover")      # a week with a publisher needs it only for the earlier weeks' summary lines
    if mode not in CHILD and mode not in manual_document.MODES:
        raise steps.StepFailure("bad_args", "mode")
    lead = ctx.args.get("lead_minutes", manual_document.LEAD_DEFAULT)
    try:
        for post in checked["posts"]:
            if post["status"] == "card" and not by_hand:
                week.add(post["content"], platform)
        planned = None
        if by_hand:      # the hand-over records: no decision, no task, no job; the messaging bridge sends each at its time
            due = []
            for post in checked["posts"]:
                if post["status"] == "handover":
                    text, _ = _text_of(ctx, post["content"])
                    due.append({"content": post["content"], "slot": post["slot"], "image": manual_document.image_of(text or "")})
            planned = handover.plan(ctx.task_id, platform, mode, lead, ctx.args.get("account_kind"), due)
        earlier = handover.earlier(ctx.task_id, platform, ctx.now()) if handover is not None else []
        refusals = week.refusals()
        posts = []
        for post in checked["posts"]:
            entry = {"key": post["key"], "slot": post["slot"], "status": post["status"], "first_line": _first_line(ctx, post["content"]), "image": post["image"]}
            for name in ("reason", "found", "allowed"):
                if name in post:
                    entry[name] = post[name]
            if by_hand and post["status"] == "handover":
                entry["image_state"] = planned["images"].get(post["content"])
            posts.append(entry)
        record = {"version": week_document.VERSION, "task": ctx.task_id, "week": found["week"], "platform": platform, "mode": mode, "posts": posts,
                  "attach_refused": refusals, "absent": found["absent"], "token": checked["token"], "missing": found["missing"], "at": ctx.now(),
                  "earlier": [{"key": e["key"], "slot": e["slot"], "status": e["status"]} for e in earlier],
                  "lead_minutes": lead if by_hand else None, "handover_chats": planned["chats"] if by_hand else None}
        week.summary(int(state.get("cycle", 0)), record)
        if earlier:
            handover.listed(ctx.task_id, [e["id"] for e in earlier])      # named in a summary once: only after that summary was written
    except steps.StepFailure:
        steps.prepare_again(ctx, KIND, state, "check")      # a retry reads the week as it is then (a slot that has passed, a token that has expired), never the check of before
        raise
    except Exception as e:      # the service's errors carry a closed code
        steps.prepare_again(ctx, KIND, state, "check")
        raise steps.StepFailure(getattr(e, "code", "") or "provider_failed", "week", "", "") from None
    if "problem" in checked["token"]:
        steps.prepare_again(ctx, KIND, state, "check")      # the person renews the token and starts the task again: it is checked again, not read as before
        raise steps.StepFailure("not_configured", "publisher", "publisher", TOKEN_NEXT.format(task=ctx.task_id), said=(TOKEN_KEY, {}))
    counts = {status: sum(1 for p in checked["posts"] if p["status"] == status) for status in ("card", "refused", "late", "after_token", "handover")}
    return {"cards": counts["card"], "refused": counts["refused"], "late": counts["late"], "after_token": counts["after_token"],
            "missing": len(found["missing"]), "summary": "written", "handovers": counts["handover"], "earlier": len(earlier),
            **({"next": "posts-by-hand"} if by_hand and counts["handover"] else {})}


KIND = steps.register(steps.Kind(
    name=NAME,
    order=("read", "check", "open"),
    executors={"read": _read, "check": _check, "open": _open},
    footprint=lambda args: (),
    check=check,
    unattended=True,
))


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
