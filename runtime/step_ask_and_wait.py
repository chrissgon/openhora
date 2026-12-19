#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The step kind `ask-and-wait` (PB24): it asks the listed chats for the week's numbers, waits for the person's reply, reminds them once after 24 hours and tells the chats, 24 hours after that, that there are no numbers this week.
A reply ends the wait and is the input of the task that depends on this one (runtime/ops_reply.py); the kind produces no file and writes nothing. Three steps:

  list    asks the `published_posts` service for the posts the publisher's ledger records as published on the platform in the past seven days (a read of the ledger file)
          and records how many, never which: the window (`since`, `until`) and two counts.
  reply   a reply stop (runtime/steps.py): the question is one decision on the task, a card on every listed chat, with the posts, the account's numbers and how to send them
          (typed, a CSV file or a spreadsheet; never a screenshot). Any non-empty answer ends the stop. A question nobody answers lapses by code after 24 hours
          (`ops_steps.lapse_waits`), and the next run asks once more with a reminder line before the question; a second lapse ends the stop unanswered. The answer is the decision's,
          kept in the store alone: this step's result holds `answered`, the decision's id, the number of questions asked and the time of the first.
  close   when the reply ended answered, the step is done. When it ended unanswered, the `notice` service tells the listed chats "no numbers this week" and the task ends
          `failed` with the code `no_reply`, so that the task after it never starts (the zero-slot precedent of `topics-card`); the failure is a closed word, and R25 will
          change that one end into "nothing to do".

Arguments (checked when the task is planned): `{"platform": "<name>"}`, the platform's name in lowercase letters, digits and hyphens.

The kind is `unattended`: it sends the question and the notice, which are messages to the person's own chats and not an effect in the world. The times are UTC, 24 hours from
the first question, so across a change of daylight saving the local hour moves by one.

Limit L30, in the structure of this file: it imports no module that calls a provider or runs a script. The ledger is read through `ctx.services["published_posts"]`, the chats are told through `notice`, and the sentences are of the phrase table.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import ask_document  # noqa: E402
import phrases  # noqa: E402
import steps  # noqa: E402

PLATFORM = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
LAPSE_AFTER = 24 * 3600
ASKS = 2
SERVICE_CODES = {"not_configured": "not_configured"}


def check(args) -> dict:
    """The arguments of an ask-and-wait: `platform`, and nothing else."""
    if not isinstance(args, dict) or set(args) != {"platform"}:
        raise steps.StepFailure("bad_args", "args", "", "give the platform's name: lowercase letters, digits and hyphens")
    platform = args["platform"]
    if not isinstance(platform, str) or not PLATFORM.fullmatch(platform.strip().lower()):
        raise steps.StepFailure("bad_args", "args", "", "give the platform's name: lowercase letters, digits and hyphens")
    return {"platform": platform.strip().lower()}


def _service(ctx: steps.Context, name: str):
    found = ctx.services.get(name)
    if found is None:
        raise steps.StepFailure("not_configured", name)
    return found


def _say(ctx: steps.Context):
    """The phrase table's voice in the project's language."""
    cfg = ctx.services.get("config")
    return lambda key, **fields: phrases.text(key, cfg, **fields)


def _posts(ctx: steps.Context, since: str, until: str) -> dict:
    try:
        answer = _service(ctx, "published_posts").posts(ctx.args["platform"], since)
    except steps.StepFailure:
        raise
    except Exception as e:      # the services raise errors that carry a `code`; the step's word is a closed one
        raise steps.StepFailure(SERVICE_CODES.get(getattr(e, "code", ""), "provider_failed"), "publisher", "publisher", "") from None
    return ask_document.select(answer, since, until)


def _list(ctx: steps.Context, state: dict) -> dict:
    since, until = ask_document.window(ctx.now())
    found = _posts(ctx, since, until)
    return {"since": since, "until": until, "posts": len(found["posts"]), "undated": found["undated"]}


def _question(ctx: steps.Context, state: dict) -> dict:
    """The question of the reply stop: the same window as the `list` step found, so the reminder lists the same posts."""
    window = state["steps"]["list"]["result"]
    found = _posts(ctx, window["since"], window["until"])
    say = _say(ctx)
    return {"title": say("ASK_TITLE"), "body": ask_document.body(say, ctx.args["platform"], found["posts"], found["undated"]),
            "payload": {"platform": ctx.args["platform"]}}


def _close(ctx: steps.Context, state: dict) -> dict:
    result = state["steps"]["reply"]["result"]
    if result.get("answered") is True:
        return {"answered": True, "decision": result.get("decision")}
    if not state.get("notice_sent"):
        state["notice_sent"] = True      # recorded before the send: a restart between the send and the end of the step never tells the chats twice
        ctx.save(state)
        try:
            sent = _service(ctx, "notice").send(_say(ctx)("ASK_NOTICE"))
        except steps.StepFailure:
            raise
        except Exception:      # a failure to tell the chats is a closed code of the step, never the service's words
            state["notice_sent"] = False
            ctx.save(state)
            raise steps.StepFailure("notice_failed", "notice", "", "") from None
        if not sent:
            state["notice_sent"] = False
            ctx.save(state)
            raise steps.StepFailure("notice_not_sent", "notice", "", "no listed chat could be told: list a sender in messaging.senders and grant it `reminders`")
    raise steps.StepFailure("no_reply", "reply", "", f"nobody answered the numbers asked on {str(result.get('first'))[:10]}; the chat was told, and the analysis does not run")


KIND = steps.register(steps.Kind(
    name="ask-and-wait",
    order=("list", "reply", "close"),
    executors={"list": _list, "close": _close},
    stops=("reply",),
    decisions={"reply": _question},
    stop_rules={"reply": steps.StopRule(lapse_after=LAPSE_AFTER, asks=ASKS, again_line=lambda ctx: _say(ctx)("ASK_AGAIN"),
                                        verdict_line=lambda ctx: _say(ctx)("ASK_REPLY_LINE"))},
    check=check,
    footprint=lambda args: (),
    unattended=True,
))


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
