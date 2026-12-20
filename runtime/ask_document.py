#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The pure text of the week's numbers question (package PB24); nothing here reads a file, opens a store or calls a provider, so the step kind `ask-and-wait`
(runtime/step_ask_and_wait.py) imports it and the engine, and no module that reaches a provider.

The question asks the listed chats for the numbers of the posts the publisher's ledger records as published in the past seven days and of the account. Its
sentences are phrase keys (runtime/phrases_parts/pb24.*.json): the caller gives `say(key, **fields)`, the function that says a key in the project's language,
so this module holds no sentence the person reads. What it does hold is the request text a model reads (`frame`), which is English.

  window(now_iso)                       (since, until): the seven days before `now`, both UTC ISO times
  select(answer, since, until)          {"posts": [...], "undated": n}: the posts of the ledger's answer inside the window, oldest first
  body(say, platform, posts, undated)   the text of the question
  frame(question_body, answer, answered_at)   the request text of the task that analyses the answer

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import sys

WINDOW_DAYS = 7
MAX_LISTED = 30


def _utc(moment: datetime.datetime) -> str:
    return moment.astimezone(datetime.timezone.utc).isoformat(timespec="seconds")


def _parse(value):
    """A datetime with its zone from an ISO text (a `Z` is read), or None."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith(("Z", "z")) else value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def window(now_iso: str) -> tuple:
    """(since, until): `until` is `now`, `since` is seven days before it, both as UTC ISO times to the second."""
    until = datetime.datetime.fromisoformat(now_iso)
    return _utc(until - datetime.timedelta(days=WINDOW_DAYS)), _utc(until)


def select(answer: dict, since: str, until: str) -> dict:
    """The posts of the provider's answer whose time is from `since` to `until`, sorted by time and key; a post whose time does not parse is counted as undated
    (with the keys the provider itself listed as undated)."""
    low, high = _parse(since), _parse(until)
    kept, undated = [], len([k for k in (answer.get("undated") or []) if isinstance(k, str)])
    for post in answer.get("posts") or []:
        at = _parse(post.get("published_at")) if isinstance(post, dict) else None
        if at is None:
            undated += 1
        elif low <= at <= high:
            kept.append((at, post["idempotency_key"], post))
    kept.sort(key=lambda item: (item[0], item[1]))
    return {"posts": [item[2] for item in kept], "undated": undated}


def body(say, platform: str, posts: list, undated: int) -> str:
    """The question: what to send for the past seven days. `say` is the phrase table's voice (key, fields). It names no screenshot, picture or photo: a file
    the person sends is a CSV or a spreadsheet, or the typed numbers."""
    lines = [say("ASK_INTRO", platform=platform)]
    if posts:
        lines.append(say("ASK_POSTS_HEAD"))
        for post in posts[:MAX_LISTED]:
            lines.append(say("ASK_POST_LINE", post_key=post["idempotency_key"], date=post["published_at"][:10], url=post["post_url"])
                         + (say("ASK_POST_BY_HAND") if post.get("by_hand") is True else ""))      # PB29: a post published by hand is said so
        if len(posts) > MAX_LISTED:
            lines.append(say("ASK_POSTS_MORE", count=len(posts) - MAX_LISTED))
        lines.append(say("ASK_POSTS_NUMBERS"))
    else:
        lines.append(say("ASK_NO_POST"))
    lines.append(say("ASK_ACCOUNT"))
    lines.append(say("ASK_TYPE"))
    if undated:
        lines.append(say("ASK_UNDATED", count=undated))
    return "\n".join(lines)


def frame(question_body: str, answer: str, answered_at: str) -> str:
    """The request text of the task that analyses the numbers: the question the person saw and what they answered, in their own words."""
    return ("The person was asked, on the chat, for this week's numbers:\n\n" + question_body
            + f"\n\nTheir answer ({str(answered_at)[:10]}), in their own words:\n\n" + answer)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
