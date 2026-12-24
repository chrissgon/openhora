#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The operations the messaging bridge reaches for the setting of the conversation (package 1b, issue #1071). None is an operation of the table: no other shell calls them.

  conversation_state(project, sender, line=None)  the state of `turn_gate.conversation_state`, now; it takes no slot and records nothing
  conversation_closed(project, sender)            the phrase key of the sentence of a closed state (off, or not accepted), else None; it reads no key
  exact_answer(project, sender, line)             whether code alone would take the line as the answer to what is open: a bare word for a live plan, the answer to a live draft (never a
                                                  decision said in words), a number or a pick the live event list or file list would take. Reads, changes nothing
  conversation_holds(project, sender, line)       whether the line will be refused or held, so that an open question it does not answer stays
  conversation_command(project, sender, arg)      /conversation [on|off]: writes the sender's choice and returns the sentence

Privacy (limit L63): the line is read and kept nowhere. Standard library only. Runs on Python 3.9: python3 runtime/ops_conversation.py --help
"""
from __future__ import annotations

import importlib
import sys

import card_words
import conversation
import event_lookup
import line_received
import natural
import operations
import ops_config
import ops_core as core
import ops_file_read
import ops_interpret
import ops_natural
import ops_say
import phone_refusal
import phrases
import plan_confirm
import turn_gate

CHANNEL = "messaging"
HELD = (turn_gate.LONG_PRIVATE, turn_gate.NO_KEY, turn_gate.DAY, turn_gate.LIMIT, turn_gate.DOWN, turn_gate.NOT_TOLD)      # beside the closed states: a line in one of these reaches no model


def conversation_state(project: str, sender, line=None) -> str:
    return turn_gate.conversation_state(core.context(project), sender, line, line_received.current())


def conversation_company(project: str):
    """The company the notice names, from the route in use, or None when the project is not readable or the route has no sentence."""
    cfg = core.context(project)["cfg"]
    entry = turn_gate.readable(cfg)
    found = conversation.sentences(entry["route"], cfg) if entry else None
    return found[0] if found else None


def conversation_told(project: str, sender, at: float) -> None:
    """Record that the notice of the route in use was delivered to this sender at `at`."""
    ctx = core.context(project)
    entry = turn_gate.readable(ctx["cfg"])
    if entry is None:
        return
    with core._config_lock(ctx["cfg"]):
        secret = ops_config._digest_key(ctx, create=True)
    core._stored(ctx, ctx["store"].cursor_set, conversation.told_key(sender, secret), conversation.told_text(ctx, sender, entry["route"], secret, at))


def notice_state(project: str, sender, line: str, card: bool = False):
    """"due" when this free line would go to a model and its sender has not had the notice; "told" when the sender had it before the line was received; None when the line needs neither: no model
    would read it for this sender, or code answers it by itself (not asked for a change of a card, `card`)."""
    ctx = core.context(project)
    if not ops_interpret.enabled(ctx, CHANNEL, sender):
        return None
    if not card:
        if exact_answer(project, sender, line) or ops_say.state_question(line):
            return None
        if ops_interpret.turn_table().code_claims(ctx, line, CHANNEL, sender, plan_confirm.live(project, sender) is not None):
            return None
    received = line_received.current()
    state = turn_gate.conversation_state(ctx, sender, line, received)
    if state == turn_gate.NOT_TOLD:
        return "due"
    entry = turn_gate.readable(ctx["cfg"])
    return "told" if entry is not None and turn_gate.told(ctx, sender, entry, received) else None


def conversation_closed(project: str, sender):
    state = turn_gate.closed_state(core.context(project), sender)
    return None if state is None else turn_gate.SENTENCES[state]


def holds(ctx: dict, sender, line: str) -> bool:
    """See `conversation_holds`. A sender the interpreter does not read is refused by a closed state alone; the other states ask the route's key, so this is asked only of a line that would drop something."""
    if turn_gate.closed_state(ctx, sender) is not None:
        return True
    if not ops_interpret.enabled(ctx, CHANNEL, sender) and not operations.holds("interpret", CHANNEL, ctx["cfg"]["channels"], sender):
        return False
    state = turn_gate.conversation_state(ctx, sender, line, line_received.current())
    return state in HELD or (state == turn_gate.NOT_READABLE and turn_gate.private_line(line))


def conversation_holds(project: str, sender, line: str) -> bool:
    return holds(core.context(project), sender, line)


def exact_answer(project: str, sender, line: str) -> bool:
    ctx = core.context(project)
    if natural.decision(line) is not None:
        return False
    live = plan_confirm.live(project, sender)
    if live is not None and not card_words.question_form(line) and (natural.confirm_kind(line) is not None or plan_confirm.choice_of(live, line) is not None):
        return True
    draft = ops_natural._live(ops_natural._slot(CHANNEL, sender))
    if draft is not None:
        owner = ops_natural._owner(draft)
        if ops_natural._writes().answers(ctx, draft, line) if owner == "write" else ops_natural._answers(ctx, draft, line, owner) is not None:
            return True
    now = ops_natural._clock()
    return event_lookup.takes(ctx, line, sender, now) or ops_file_read.takes(ctx, line, CHANNEL, sender)


def conversation_command(project: str, sender, arg: str) -> str:
    """The reply to /conversation, in the order of the specification: off by the project, off by the sender, not available, not accepted, no key, on. A sender with neither `talk` nor `interpret` gets
    the refusal of the typed `talk`."""
    ctx = core.context(project)
    cfg = ctx["cfg"]
    reads = operations.holds("interpret", CHANNEL, cfg["channels"], sender)
    if not reads and not operations.permitted("say", CHANNEL, cfg["channels"], None, sender):
        return phone_refusal.said(operations.refusal("say", CHANNEL, cfg["channels"], sender=sender), CHANNEL, cfg)
    if arg:
        with core._config_lock(cfg):      # the key of the digests is made under it, when this is the first write of the project
            secret = ops_config._digest_key(ctx, create=True)
        core._stored(ctx, ctx["store"].cursor_set, conversation.choice_key(sender, secret), arg)
    if arg == "off":
        return phrases.text("CONV_OFF_REPLY", cfg)
    state = turn_gate.conversation_state(ctx, sender, None, None)      # no line and no moment: "not told" here is "on" (the notice comes with the first line)
    if state in (turn_gate.OFF_PROJECT, turn_gate.OFF_PERSON):
        return phrases.text(turn_gate.SENTENCES[state], cfg)
    if state == turn_gate.NOT_READABLE:
        return phrases.text("CONV_NA", cfg)
    if state in (turn_gate.WAIT, turn_gate.NO_KEY):
        return phrases.text(turn_gate.SENTENCES[state], cfg)
    company = conversation.sentences(turn_gate.readable(cfg)["route"], cfg)
    return phrases.text("CONV_ON", cfg, company=company[0]) if company else phrases.text("CONV_NA", cfg)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
