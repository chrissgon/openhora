#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The conversation with the planning agent: one turn of it (`say`) and the memory a plain line carries to the router.

A sibling of runtime/ops.py, which exposes `say` and `chat_memory` under their names; no shell imports this file. The
names every module of the layer shares are read as `core.<name>` (runtime/ops_core.py); an operation of the facade (`status`,
`progress`, `answer`, `request`, the call of a row of the table) is reached through `ops_facade.function(name)` (runtime/ops_facade.py),
and the router's run on a request (`_route_request`, runtime/ops_requests.py, 44-C3) through `_requests()` in
`_route_line` and `_drain_route`, at call time, never imported at module level: ops_requests imports this file, so the two files do not import each other.

A line typed while the router is answering another request of the project is not refused: it is stored with its reply
pending (the queue below) and `route_queued` answers it when the route lock is free (a run of a task never holds it);
a plain line that asks about the state is answered at once, on the page and the terminal, by code, from the store's records; a quick answer of the router (a question that needs no work) is the
reply; a reply that names no route opens a
question with a sentence and two actions. The reasons and the shapes are in contracts/runtime.md, "The conversation".

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import contextlib
import datetime
import fcntl
import importlib
import inspect
import json
import os
import re
import time
import unicodedata

import ops_core as core
import ops_facade
import ops_models
import ops_runs
import autonomy
import greeting
import lab
import language as language_rules
import line_stage
import natural
import operations
import ops_actor
import ops_natural
import pending_items
import phone_questions
import phone_refusal
import phrases
import team_limit
import plan
import plan_confirm
import route_pass as line_passes
import turn_gate
import event_lookup
import line_card
import line_received
import messaging_pending
import ops_any_question
import ops_cancel
import ops_file_read
import ops_interpret
import ops_natural_writes
import person_text
import refusal_note


def _turns():
    """runtime/ops_turn.py, found at call time (it reaches this file at call time too): the dispatcher of the table of the order in which the operations layer claims a line (S41-3)."""
    return importlib.import_module("ops_turn")


def _requests():
    """runtime/ops_requests.py, found at call time (it imports this file): the router's run on a request (`_route_line`, `_drain_route`)."""
    return importlib.import_module("ops_requests")


def _asks():
    """runtime/ops_ask.py, found at call time (it imports this file): the hint and the owners of the runs."""
    return importlib.import_module("ops_ask")


# --- stage 6: the conversation with the planning agent ----------------------------------------------------------------

CONVERSATION = "project"  # one conversation per project until the local interface (stage 9)
MEMORY_TURNS = 6
MEMORY_CHARS = 4000
MEMORY_CUT = 600
MEMORY_HEAD = "Earlier in this conversation, oldest first:"
MEMORY_TAIL = "The request now:"
# The conversation's sentences are the phrase table's (runtime/phrases.py, package LR-1): these names keep the English text (a test pins that it is what
# operations.chat_line spells), and each place below says the sentence in the project's language.
PLAN_NEXT = phrases.en("PLAN_NEXT")
ANSWERED_AS = phrases.en("ANSWERED_AS")   # what `conversation` shows in place of an answer to a reader that did not ask
ASK_NEXT = phrases.en("ASK_NEXT")
_question_clock = lambda: datetime.datetime.now(datetime.timezone.utc)      # noqa: E731  (the clock of the age of a bound question, against pending_items.ROUTER_WINDOW; a test replaces it)
NOT_NAMED = phrases.en("BODY_NOT_NAMED")
NOT_NAMED_ACTIONS = ["choose-flow", "cancel"]    # the words of the payload's `actions`: the page draws one button for each
NOT_NAMED_NEXT = phrases.en("NOT_NAMED_NEXT")
RAW_MAX = 32 * 1024                              # bytes of the router's block kept in the payload's `raw`
QUEUING_CHANNELS = ("page",)  # the shells that drain the queue: only the local service runs `route_queued` on a loop
QUEUE_GROUPS = {"talk": "say", "request": "route"}  # the groups an entry stores, and the operation each stands for
DRAIN = "queue"               # the channel the drain acts as: a line it took that meets the router taken is refused and keeps its place (`route_queued`)
QUEUED_REQUEST = phrases.en("QUEUED_REQUEST")
RUN_BUSY = "the planning agent is answering another request of this project"

# The queue: lines of the person and requests that wait for the planning agent while the router holds the project's
# route lock. One cursor of the store holds it (JSON, oldest first), changed under a file lock of the data folder so that
# the service's threads and the terminal never overwrite one another.
CODE_CLOSED = "conversation:code-closed:{id}"      # a mark per request that code answered and cancelled (`_close_by_code`); no value but "1", so that no thread rewrites another's
QUEUE = "conversation:queue"
QUEUE_LOCK_NAME = "queue.lock"
QUEUE_LOCK_WAIT = 5.0       # seconds a change of the queue waits for another to finish
QUEUE_MAX = 20              # entries: the cursor holds at most 4 KiB
QUEUE_STALE_MARGIN = 60.0   # seconds added to the run timeout before an entry that was taken is taken to be dead
QUEUE_STALE_FALLBACK = 1800.0  # the run timeout, only when the gate file cannot be read
STARTED = "started"         # the key of an entry a drain has taken, with the time it took it

# The forms of a question about the state that are answered by code, with no model and no request: lower case, no
# accents, no punctuation (_normal). The list is closed; a line that is none of them goes to the planning agent.
STATE_WORDS = 12            # a longer line is a request
TAIL = r"[a-z0-9]+(?: [a-z0-9]+){0,5}"   # what a question is about: at most six words
# A line with a sentence mark inside it ("how are we on the roadmap, delete the old plan") is more than the form, and a
# tail that holds a verb of work is a request that starts like a question: neither is answered as the state.
INTERIOR_MARK = re.compile(r"[.,;:!?]")
WORK_WORDS = frozenset((
    "add build change create delete draft drop fix make move publish remove rename replace send set start stop update "
    "write adicione apague atualize crie corrija escreva envie faca mude publique remova troque").split())
STATE_QUESTIONS = (
    r"status", r"(project )?status( of the project| do projeto)?", r"qual (e )?o status( do projeto)?",
    r"(what is|what s|whats) (the )?(project )?status( of the project)?",
    r"how (are we|is it|is the project) (doing|going)( (with|on|about|regarding|in) " + TAIL + ")?",
    r"how are we( (with|on|about|regarding) " + TAIL + ")?",
    r"como (estamos|esta|estao|esta o projeto)( (com|sobre|em relacao (a|ao|as|aos)) " + TAIL + ")?",
    r"o que (falta|resta|ja foi feito|esta (rodando|em andamento|pendente|aguardando))",
    r"o que (esta )?(rodando|aguarda|espera)( agora)?",
    r"what (is|s) (running|left|next|pending|waiting|done|happening)( now)?",
    r"what waits( for me)?", r"what (are we|am i) waiting for", r"what do you need from me",
    r"o que (voce|vc) precisa de mim", r"(show (me )?)?(the )?(progress|status report)", r"progresso|andamento",
)
STATE_RE = re.compile("|".join(f"(?:{form})" for form in STATE_QUESTIONS))
LISTED = 5                  # titles named in a sentence of a state answer
TITLE_CUT = 80


def chat_memory(messages: list, settled: set, quiet=frozenset()) -> str:
    """The conversation's memory for the router (the router's measured form; T23 workaround 2, kept on 2026-10-16: the adapter
    takes the request as one argument, and reading it on standard input is not proven, so the memory travels inside it, bounded): the plain lines and the router's replies after the newest
    reply whose request reached `planned`, `done` or `cancelled` (settled: those request ids); commands and their
    replies and the questions about the state (answered by code) are left out. The newest MEMORY_TURNS, oldest first, each `<role>: <text>` on one line cut to MEMORY_CUT
    characters, the whole cut to MEMORY_CHARS by dropping the oldest. Empty when there is none: the first line of an
    exchange reaches the router plain. `quiet`: the requests that code closed (`_close_by_code`) after it answered the line itself: their replies are neither a settled mark nor
    part of the memory, as they were when they were stored with no request (S4)."""
    # the conversation's memory as a bounded text in the request (T23, workaround 2, kept)
    start = 0
    for n, m in enumerate(messages):
        if m["role"] == "assistant" and m.get("task_id") in settled:
            start = n + 1
    private = ops_natural.private_ids(messages)      # a reminder in a language no table ships: the interpreter named it after the line was stored
    kept = [m for m in messages[start:] if (m["role"] == "user" and m.get("id") not in private and not m["text"].startswith("/") and not state_question(m["text"])
                                            and natural.decision(m["text"]) is None and turn_gate.private_kind(m["text"]) is None
                                            and not ops_natural.is_placeholder(m["text"])) or
            (m["role"] == "assistant" and m.get("task_id") is not None and m.get("task_id") not in quiet)][-MEMORY_TURNS:]
    lines = [f"{m['role']}: {' '.join(m['text'].split())[:MEMORY_CUT]}" for m in kept]
    while lines and len("\n".join([MEMORY_HEAD, *lines])) > MEMORY_CHARS:
        lines.pop(0)
    return "\n".join([MEMORY_HEAD, *lines]) if lines else ""


def _sentences(ctx: dict, channel: str):
    """The scope (phrases.scope, TT-2) of the language of the fixed sentences for one line: for a line of the page or the MCP mode, the `sentence_language` of the profile of that channel, if the
    accepted configuration sets one (phrases.sentence_override), else the project's language. Any other shell keeps the scope it is in: the messaging bridge opens its own for the sender of the
    line (Bridge.sentences_for), and the terminal and the conversation's own shell are never narrowed. The scope ends with the block, on every path."""
    if channel in ("page", "mcp"):
        return phrases.scope(phrases.sentence_override(ctx["cfg"], channel))
    return phrases.scope(phrases.current_scope())


class ToAgent(Exception):
    """The decide leg of a line (`say(..., decide=True)`) found nothing that code or the interpreter takes: the line goes back to the bridge unrouted, with a route pass (`id`)."""

    def __init__(self, id):
        super().__init__("to the planning agent")
        self.id = id


def reads_words(project: str, sender=None, channel: str = "messaging") -> bool:
    """S41-11: whether a plain line of this sender is decided first, with no slot of the project (SPEC-S41-11-BRAKE): a messaging sender whom the interpreter reads (`talk`, or `interpret` without `talk`), whether or not an
    entry is in force (with none, the line goes to the planning agent, and only a private line gets the typed command). Read-only; not an operation of the table."""
    if channel != "messaging" or not sender:
        return False
    ctx = core.context(project)
    return operations.holds("interpret", "messaging", ctx["cfg"]["channels"], sender) or ops_interpret.enabled(ctx, channel, sender)


def within_limit(ctx: dict, text, channel=None) -> None:
    """Refuse a person's text over the project's limit (runtime/person_text.py) before anything stores or reads it: a line here, a request and an answer in runtime/ops.py."""
    too_long = person_text.refusal(text, ctx["cfg"], "parts" if channel == "messaging" else "project")
    if too_long:
        raise core.OpsError(too_long, 2)


def say(project: str, text: str, channel: str | None = None, sender: str | None = None, can_send: dict | None = None, plan_ok: dict | None = None, decide: bool = False,
        route_pass: str | None = None, stored_line: str | None = None, moment: dict | None = None) -> dict:
    """One turn of the conversation with the planning agent (decision D12), one more shell of this layer. The person's
    line is stored (for a messaging sender whom the interpreter reads, AFTER the decision and as a neutral word unless it went to the planning agent: runtime/ops_interpret.py, limit L63); a line that starts with "/" is one command of the table of operations (runtime/operations.py), which calls its operation once; a plain
    line that asks about the state (STATE_QUESTIONS), on the page and the terminal, is answered at once by code from the store's records (state_reply):
    no model, no request; any other plain line answers the router's open question on the conversation's last request, when the conversation showed it before the
    line (`_shown_question`; on a messaging app, the question bound to the sender),
    or else is a new request routed with the conversation's memory in front of it (one or more runs of the router: a
    model call), refused when the planning agent may not start. A line that would route while the router answers
    another request of the project (it holds the route lock) is queued, not refused, when the shell that carries it drains the queue (QUEUING_CHANNELS:
    the local service): it is stored, its reply is pending (`queued` true, `reply` None), and `route_queued` answers it
    when the lock is free; it also waits when older entries still wait, so that the queue is first in, first out. A shell that drains nothing (the terminal, the conversation's own shell, the MCP mode) is
    refused (RunBusy, code 1) before anything is stored; a run that takes the router after that look is refused too, and then the line itself may already be in the conversation. A reply of the router that is a direct turn is answered
    by code too, and the request the line recorded is cancelled by code. The reply is stored too. A model's reply is
    shown, never executed.
    `channel` is the shell that carries the line (the terminal, the local page, the MCP mode; the conversation's own
    shell passes none and is `chat`): a command in the line is done only when its row lists that channel, so a shell
    that may not approve, reject, retry or cancel cannot do it by typing the command here either. `sender` (POL-2) is the messaging sender who typed the
    line (`<platform>:<sender id>`, operations.sender_key): a command in it is checked against THAT sender's profile and done as that sender.
    `decide` and `route_pass` (S41-11, messaging only, passed by the bridge alone) are the two legs of a plain line of a sender whom the interpreter reads: with `decide` the line is walked through
    the whole stage `ops` with no route lock check and nothing stored before the decision; a line no row of code and no decision of the interpreter takes comes back as `{"to_agent": <pass id>}`
    (nothing stored, no plan dropped); with `route_pass` the interpreter row takes the pass in place of a second call.
    `stored_line` (LINE-ONCE, messaging only, passed by the bridge alone) is the pass of a line that this function stored and then refused because another shell held the router: the RunBusy it raised
    carried it in `again`, with a new `route_pass` when the interpreter had sent the line to the planning agent. The retry uses the message that is there, so the line stands once in the conversation and in
    the router's memory (the messages before it). A pass that is not this sender's for this very line in this project, or was used, is no pass: the line is stored as any new one, never lost.
    `moment` (LINE-ONCE-2, messaging only, passed by the bridge alone) is what was open when the line ARRIVED (`ops_turn.line_arrived`), which every leg and every try of the line carries: the line acts on that and on
    nothing newer. The plan that waited then is closed while the line is read, and is ended by it unless a row kept it (`extras["plan_keep"]`); a line that is refused, or that nobody could read, ends it too.
    `extras["waiting_card"]` (ANY-QUESTION) is the card the line is about, read from `line_card` (the bridge sets it on the line's thread): a question about it is answered from its own lines and changes nothing.
    `can_send` (S18) is what the messaging bridge says its app can carry as a file (the provider's capabilities: ops_file_read._limits); only the bridge passes it, and only a messaging
    call keeps it. A reply that carries a file hands it back in "attachment" ({"name", "kind", "data"}: bytes in memory, for the bridge to send and drop; never stored).
    A plain line on a messaging app that stands for a typed command (slice S20: "rejeite a pergunta 25" is `/reject 25`) hands the typed line back in "typed": for a command the
    messaging bridge answers itself (`/pending`, `/reject`, `/release`, `/add`, `/discard`) the reply is empty and the bridge does what it does for the typed line; for a command
    the table answers (`/cancel`, `/stop-task`, `/retry`, `/attachments`) the reply is the command's own, and "typed" lets the bridge say it as it says the typed one.
    D5 (package BL2a, limit L65): on a messaging app a read or an act asked in words is not run at once; the reply is the question "I understood: <what>. Shall I go ahead?" that code wrote
    from the typed call, and the return carries "plan_confirm" ({"item", "sha256", "op"}) for the bridge's question and its buttons (runtime/plan_confirm.py). `plan_ok` (a messaging
    argument, {"item", "sha256"}: only the bridge passes it, after it read the person's yes under L64's conditions or the Yes button) runs the plan that item and hash name, once, and nothing
    else: the line is not read by any model; a plan that is gone, expired or changed answers PLAN_GONE and runs nothing.
    Returns {"reply", "request_id", "pending_id", "ran", "queued"}."""
    channel = channel or "chat"
    if plan_ok is not None and channel != "messaging":
        raise core.OpsError("plan_ok is a messaging argument", 2)
    if (decide or route_pass is not None or stored_line is not None or moment is not None) and channel != "messaging":
        raise core.OpsError("decide, route_pass, stored_line and moment are messaging arguments", 2)
    ops_actor.require(channel, sender)
    ctx = core.context(project)
    within_limit(ctx, text, channel)
    said = core._text(text, "the line")
    store = ctx["store"]
    turns = _turns()      # the order of who takes the line is the table of runtime/turn_order.py, stage `ops`; its dispatcher is runtime/ops_turn.py (S41-3)
    if moment is None and channel == "messaging" and plan_ok is None:
        moment = turns.arrived(project, ctx, sender, said, later=route_pass is not None or stored_line is not None)
    extras = {} if moment is None else {"moment": moment}
    with turns.turn(), _sentences(ctx, channel), plan_confirm.settled(moment, extras):      # S41-6: the line's refresh budget (limits L52 and L53), open from the begin-turn hooks to the stored reply; TT-2: and the language of its fixed sentences
        turns.begin(ctx, channel, sender, moment)      # a list on the person's screen is for the line right after it
        if plan_ok is not None:
            confirmed = turns.confirmed(project, ctx, said, sender, can_send, plan_ok)      # the row `confirmed-plan`
            if confirmed is not None:
                return confirmed
        walked = bool(moment and moment.get("walked"))      # LINE-ONCE-2: the rows of code had this line in an earlier leg or try, and took it not
        seen = plan_confirm.seen(project, sender, moment) if channel == "messaging" else None
        closed = channel == "messaging" and not said.startswith("/") and turn_gate.closed_state(ctx, sender) is not None      # 1b: read before the line is stored
        with line_received.line((moment or {}).get("n")):
            handled = closed or (not walked and (turns.code_claims(ctx, said, channel, sender, seen is not None) or (seen is not None and plan_confirm.choice_of(seen, said) is not None)))      # a line code answers by itself waits for no run and no queue: a form, a draft's answer, a greeting, a bare yes or no with a live plan, one of the accounts it asks about
        if not decide and _turn_routes(said) and not asks_state(ctx, said, channel, sender) and not handled:      # the decide leg takes no route lock: only a line handed back is queued, in the route leg
            # First in, first out: for a shell that queues, a line behind older entries waits behind them even when the
            # router is free again; a shell that drains nothing is refused while the router answers another request.
            if channel in QUEUING_CHANNELS and (route_busy(ctx) or _queue_read(ctx, peek=True)):
                if ops_actor.is_lan() or turn_gate.private_kind(said) is not None:      # a line from the page over the local network is not queued (VQ-P11-2): the drain would do it later as `chat`, with no trace of where it came from; it is refused as busy      # H2 (review of 2026-10-29, L51, L61): the queue keeps the line as written, so a reminder or a write in words is refused as busy, never queued
                    raise core.RunBusy(RUN_BUSY, 1)
                stored = _enqueue_line(ctx, said)
                return {"reply": None, "request_id": None, "pending_id": None, "ran": False, "queued": True,
                        "message_id": stored["id"]}
            if channel not in QUEUING_CHANNELS and route_busy(ctx):
                raise core.RunBusy(RUN_BUSY, 1)
        kept = ops_natural.stored_line(ctx, said, _natural_channel(channel), sender)
        # A plain line of a sender whom the interpreter reads (S1, limit L63) is stored AFTER the decision: as a neutral word unless the interpreter sent it to the planning agent
        # (`extras["interpreted"]`), so that a line the model service read is never kept in the store. Every other line is stored first, as it always was.
        deferred = not said.startswith("/") and ops_interpret.enabled(ctx, channel, sender)
        late = deferred or decide or closed      # the decide leg stores nothing before the decision, whether or not an entry is in force: a line handed back is stored by the route leg alone (P3)
        stored = _stored_before(project, ctx, said, sender, stored_line)      # LINE-ONCE: the message a refused try of this very line left; it is this line's, and no second one is stored
        if stored is None and not late:
            stored = core._stored(ctx, store.message_add, conversation=CONVERSATION, role="user", text=kept)
        if deferred:
            extras["deferred"] = True
        if decide:
            extras["decide"] = True
        if route_pass is not None:
            extras["route_pass"] = route_pass
        if channel == "messaging" and line_card.current() is not None:
            extras["waiting_card"] = line_card.current()
        if can_send is not None and channel == "messaging":
            extras["can_send"] = can_send
        handed, busy = False, None
        try:
            reply, request_id, pending_id, ran, run_id, offered = turns.dispatch(project, ctx, said, channel, stored["id"] if stored else None, sender, extras)
        except ToAgent as hand:
            handed = True
            return {"reply": None, "to_agent": hand.id, "request_id": None, "pending_id": None, "ran": False, "queued": False}
        except core.RunBusy as refused:
            busy = refused
            raise
        finally:
            if stored is None and not handed:
                stored = core._stored(ctx, store.message_add, conversation=CONVERSATION, role="user", text=phrases.text("IX_PRIVATE_LINE", ctx["cfg"]) if extras.get("interpreted") or extras.get("closed") else kept)
            if busy is not None and channel == "messaging":
                busy.again = _again(project, said, sender, stored["id"], extras)
        if plan_confirm.settle(moment, keep=bool(extras.get("plan_keep"))) and extras.get("plan_lost") and plan_confirm.tell(moment):      # D5: any line but one that kept the plan ends it, before the reply is said; the person is told when nobody could read what the line said of it
            reply = f"{reply}\n\n{phrases.text('PLAN_ENDED', ctx['cfg'])}" if reply else phrases.text("PLAN_ENDED", ctx["cfg"])
        if not extras.get("notice"):      # 1c: nothing was said
            core._stored(ctx, store.message_add, conversation=CONVERSATION, role="assistant",
                         text=extras.get("stored") or reply or phrases.text("NO_REPLY", ctx["cfg"]), task_id=extras.get("task_id", request_id), run_id=extras.get("run_id", run_id))
        return {"reply": reply, "request_id": request_id, "pending_id": pending_id, "ran": ran, "queued": False, **_carried(extras, channel, offered)}


def _stored_before(project: str, ctx: dict, said: str, sender, stored_line):
    """The message a refused try of this line left in the conversation (`stored_line`, the pass `_again` issued for this project, sender and line, used once here), or None. The message is read
    again: a line of the person in this conversation, with this text or the neutral word that stood for it; anything else is None, and the line is stored as a new one."""
    if stored_line is None:
        return None
    found = line_passes.take_stored(project, sender, said, stored_line)
    if found is None:
        return None
    rows = core._stored(ctx, ctx["store"].messages_list, CONVERSATION, limit=500, after_id=found - 1)
    return next((m for m in rows if m["id"] == found and m["role"] == "user" and (m["text"] == said or ops_natural.is_placeholder(m["text"]))), None)


def _again(project: str, said: str, sender, message_id: int, extras: dict) -> dict:
    """What a RunBusy gives the bridge for the retry of a line that is stored (LINE-ONCE): the pass of its message and, when the interpreter's decision sent the line to the planning agent, a new
    route pass in place of the one this try used, so that the retry carries out the same decision and no model is asked twice. With no decision there is none to carry."""
    again = {"stored_line": line_passes.issue_stored(project, sender, said, message_id)}
    if extras.get("deferred") and extras.get("interpreted") is False and not extras.get("no_decision"):
        again["route_pass"] = line_passes.issue(project, sender, said, extras.get("frame") or "new")
    return again


def _carried(extras: dict, channel: str, offered=None) -> dict:
    """What a turn hands back to the shell beside its reply (the proposal to add the line to the instructions; on a messaging app the card to send again, the lead, the typed line,
    the file and the plan's question)."""
    return {**({"instruction_proposal": offered} if offered else {}), **({"resend": extras["resend"]} if "resend" in extras else {}), **({"lead": extras["lead"]} if channel == "messaging" and "lead" in extras else {}), **({"resend_forced": True} if extras.get("resend_forced") else {}), **({"again": extras["again"]} if "again" in extras else {}),
            **({"typed": extras["typed"]} if channel == "messaging" and "typed" in extras else {}),
            **({"attachment": extras["attachment"]} if channel == "messaging" and "attachment" in extras else {}),
            **({"plan_confirm": extras["plan_confirm"]} if channel == "messaging" and "plan_confirm" in extras else {}),
            **({"ask_yes": True} if channel == "messaging" and extras.get("ask_yes") else {}),
            **({"notice": True} if channel == "messaging" and extras.get("notice") else {})}


def _say_confirmed(project: str, ctx: dict, said: str, sender, can_send, plan_ok: dict) -> dict:
    """The turn of a line the bridge took as the person's OK of their live plan (D5, limit L65): no model reads it; the line is stored as any plain line is, the plan runs once
    (`_confirmed`), and the reply is stored like any other."""
    store, cfg = ctx["store"], ctx["cfg"]
    core._stored(ctx, store.message_add, conversation=CONVERSATION, role="user", text=ops_natural.stored_line(ctx, said, "messaging", sender))
    extras = {"can_send": can_send} if can_send is not None else {}
    reply = _confirmed(project, ctx, said, sender, plan_ok, extras)
    core._stored(ctx, store.message_add, conversation=CONVERSATION, role="assistant", text=extras.get("stored") or reply or phrases.text("NO_REPLY", cfg), task_id=extras.get("task_id"), run_id=extras.get("run_id"))
    return {"reply": reply, "request_id": None, "pending_id": None, "ran": False, "queued": False, **_carried(extras, "messaging")}


def _confirmed(project: str, ctx: dict, said: str, sender, plan_ok: dict, extras: dict) -> str:
    """Run the sender's plan once, when `plan_ok` names its item and its hash (`plan_confirm.take`); else PLAN_GONE. The call runs through the one dispatcher with `confirmed=True`, which
    asks the policy again at this moment (the profile may have changed since the question), so a plan whose sender lost the right runs nothing. `said` here is the person's "yes": it
    decides nothing, the plan holds its own line."""
    cfg = ctx["cfg"]
    item = plan_confirm.take(project, sender, plan_ok)
    if item is None:
        return phrases.text("PLAN_READING" if plan_confirm.reading(project, sender, plan_ok) else "PLAN_GONE", cfg)      # LINE-ONCE-2: a newer line of the sender is being read, and may change the plan
    state = item["state"]
    if state.get("question_done") is not None:      # ANY-QUESTION: the plan of a question about how the person's cards ended; the OK reads the list, nothing else
        if not operations.permitted("pending", "messaging", cfg["channels"], None, sender):
            return phone_refusal.said(operations.not_enabled("pending", "messaging"), "messaging", cfg)
        return ops_any_question.done_reply(ctx, state["question_done"]["op"], sender, extras)
    args = plan_confirm.args_chosen(state, plan_ok["choice"]) if state.get("choices") else state["args"]      # the account question: the plan's call with the option the person chose (`take` checked it)
    return ops_natural.run(project, ctx, state["op"], args, state["said"], "messaging", sender, extras, when=state["when"], routed=state["routed"], confirmed=True)


def plan_live(project: str, sender):
    """The sender's live plan ("Shall I go ahead?"), {"item", "sha256", "op"}, or None (the bridge asks it before it reads a line as new); with "reading" while a newer line of theirs is read, when no OK is
    taken. A plan that asks for an account also carries its
    "choices" (the plain labels of the options) and its "question" (the sentence). Not an operation of the table."""
    core.context(project)
    item = plan_confirm.live(project, sender)
    if item is None:
        return None
    state = item["state"]
    return {"item": item["id"], "sha256": state["sha256"], "op": state["op"], **({"reading": True} if item.get("closed") or item.get("spent") else {}), **({"choices": [c["label"] for c in state["choices"]], "question": state["question"]} if state.get("choices") else {})}


def plan_choice(project: str, sender, said: str):
    """The index (from 0) of the option of the sender's live account question that a whole line names by a closed word (`plan_confirm.choice_of`), else None. Not an operation of the table."""
    core.context(project)
    item = plan_confirm.live(project, sender)
    return None if item is None else plan_confirm.choice_of(item, said)


def plan_drop(project: str, sender, item=None, once: bool = False) -> bool:
    """Drop the sender's live plan (the bridge, for a "No" or the No button), only the one with the id `item` when it is given, with `once` only if it was asked once; True when it was live. Not an operation of the table."""
    core.context(project)
    return plan_confirm.drop(project, sender, item, once)


def person_line(text: str) -> str:
    """The person's own line out of the text of a request: the text itself, or, for a line routed with the conversation's memory in front of it, the line
    after `MEMORY_TAIL`. The memory's lines are one line each, so the first marker is the real one; what a router names is believed against this line alone."""
    if text.startswith(MEMORY_HEAD):
        marker = f"\n\n{MEMORY_TAIL}\n"
        at = text.find(marker)
        if at >= 0:
            return text[at + len(marker):]
    return text


def _natural_channel(channel: str) -> str:
    """The channel a natural request is checked under: the queue's drain acts as the page (the one channel that queues)."""
    return "page" if channel == DRAIN else channel


def may_talk(ctx: dict, channel: str, sender=None) -> bool:
    """Whether the sender of a line may talk to the planning agent: a messaging sender needs the group `talk` (the bridge asks it for a plain line; the
    layer asks it again, so that a line admitted under another group - a read, a notice, the choice of a file - never reaches the router or answers its
    question). Every other channel is as it always was."""
    return channel != "messaging" or operations.permitted("say", channel, ctx["cfg"]["channels"], None, sender)


def asks_natural(ctx: dict, said: str, channel: str, sender=None) -> bool:
    """Whether a plain line is handled by code as a natural request (a tier-1 form, or the answer to the sender's draft): it runs no model, so it takes
    no route lock and is never queued. As with the state, an open question of the router means the line is its answer, unless the sender may not talk
    (a sender who may not talk never answers it) or the line is a request code recognises (LIVE-2: a new line, never the answer, for every sender, the interpreter's
    included). On a phone only the question bound to THIS sender counts (S4)."""
    natural_channel = _natural_channel(channel)
    if not ops_natural.peek(ctx, said, natural_channel, sender):
        return False
    return not may_talk(ctx, channel, sender) or _open_question(ctx, channel, sender) is None or ops_natural.recognises(ctx, said, natural_channel, sender)


def natural_reply(project: str, name: str, channel: str = "messaging") -> str:
    """The sentence for an operation a line only names and the platform does not run from a line (an effect on the person's accounts, a gated act): the place
    and the exact command (ops_natural._gated). The messaging bridge says it for a calendar event. Not an operation of the table."""
    return ops_natural._gated(core.context(project), name, {}, channel)


def natural_write(project: str, line: str, channel: str = "messaging", sender=None, seed=None) -> dict:
    """A line that asks for a write to the person's own accounts, for the messaging bridge (package NR-5): the sender's live question is answered, or the line is read as a
    write, or the seed (a reminder question answered "event", the loose verb's question, the caption of a file) is. It OPENS the card of the exact content and executes
    nothing (limit L61). Returns {"reply", "resend", "asked"}; `reply` is None when the line is no write and answers no question. Not an operation of the table."""
    return ops_natural_writes.natural_write(project, line, channel=channel, sender=sender, seed=seed)


def natural_draft(project: str, sender, channel: str = "messaging") -> bool:
    """Whether this sender has a live question about a write (the bridge asks it before it reads a line as new). Not an operation of the table."""
    return ops_natural_writes.has_live(project, channel, sender)


def list_waits(project: str, sender, channel: str = "messaging") -> bool:
    """Whether the last thing said to this messaging sender is a numbered list that the next line may answer (a list of events or of files: "which one?"). Reads, changes nothing. The bridge asks
    it before it sends a card again for a bare word (ACEITE-37). Not an operation of the table."""
    if channel != "messaging":
        return False
    ctx = core.context(project)
    return event_lookup.list_open(ctx, sender, ops_natural._clock()) or ops_file_read.list_open(ctx, channel, sender)


def natural_forget(project: str, sender, channel: str = "messaging") -> None:
    """Drop the sender's open question about a write (a line that answers nothing drops it). Not an operation of the table."""
    ops_natural_writes.forget(channel, sender)


def natural_file_accounts(project: str) -> list:
    """The accounts ("google", "microsoft") the project lists with folders, in that order: the places a file a sender sent can be saved to (package ATT-3; the card of a
    file draws one button for each). Not an operation of the table."""
    ctx = core.context(project)
    return ops_natural_writes.accounts_with(ctx, "folders")


def natural_needs(project: str, text: str, sender=None, channel: str = "messaging"):
    """The operation whose group a sender must hold for a plain line to be handled by code (ops_natural.needs), or None: the bridge asks it before it asks
    `talk`. Not an operation of the table."""
    return ops_natural.needs(core.context(project), text, channel, sender)


GREETING_FAMILIES = (      # S5: (phrase key, the operations and kinds one of which the sender's policy must permit) in the order the summary names them
    ("GREET_MAIL", (("ask", "mail"),)), ("GREET_REMIND", (("remind", None),)), ("GREET_CALENDAR", (("event-create", None),)), ("GREET_SEND", (("mail-send", None),)),
    ("GREET_ORGANIZE", (("mail-draft", None),)), ("GREET_FILES", (("file-create", None),)))
GREETING_APPROVALS = ("plan", "acceptance", "effect:calendar", "effect:send-own", "effect:send", "effect:mailbox", "effect:files", "effect:write", "effect:publish", "effect:create")


def _greets(ctx: dict, said: str, channel: str, sender=None) -> bool:
    """Whether a plain line is a greeting that the row `greeting` of runtime/ops_turn.py answers by code (S5): the whole line is one (runtime/greeting.py) and the sender may talk. It runs no model, so it takes no route lock and is never queued."""
    return not said.startswith("/") and greeting.is_greeting(said, helps=channel == "messaging") and may_talk(ctx, channel, sender)


def _greeting_reply(ctx: dict, channel: str, sender=None) -> str:
    """The answer to a greeting (S5): a greeting in the project's language, then one plain line for each family of capabilities that THIS sender's policy permits on the channel the line came on
    (`operations.permitted`), the approval of a card by a word on a messaging app, and, for a sender the interpreter reads, the line about asking in one's own words; a sender who may use none of
    them gets the one line that says a request may be sent in a sentence. No slash command and no id; it reads no store and no source."""
    cfg, channel = ctx["cfg"], _natural_channel(channel)
    policy = cfg["channels"]
    lines = [phrases.text(key, cfg) for key, forms in GREETING_FAMILIES if any(operations.permitted(op, channel, policy, kind, sender) for op, kind in forms)]
    if channel == "messaging" and any(operations.permitted("approve", channel, policy, kind, sender) for kind in GREETING_APPROVALS):
        lines.append(phrases.text("GREET_APPROVE", cfg))
    if ops_interpret.enabled(ctx, channel, sender):
        lines.append(phrases.text("GREET_OWN_WORDS", cfg))
    return "\n".join([phrases.text("GREET_HEAD", cfg)] + (lines or [phrases.text("GREET_ASK_WORK", cfg)]))


def _turn_routes(said: str) -> bool:
    """Whether a line makes a turn that runs a conversation model call (the router, or the answer run of /ask) under the route lock: a plain
    line, /new or /ask. Any other command of the table calls its own operation, which takes the locks it needs itself, and a line that
    is no command gets the help."""
    if not said.startswith("/"):
        return True
    parsed = operations.parse_chat(said)
    return parsed is not None and parsed[0] in ("new", "ask")


# --- the questions about the state, answered by code ------------------------------------------------------------------


def _normal(text: str) -> str:
    """Lower case, no accents, every run of other characters one space."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", plain).strip()


def state_question(said: str) -> bool:
    """Whether a plain line is one of the forms of STATE_QUESTIONS, in English or Portuguese, and short: the whole
    line is the form (with, for some, a tail of at most six words that names what the question is about). A line that
    starts like one and goes on to ask for work is not: "how are we going to launch the site", a line with a sentence
    mark inside it (only a final `?`, `.` or `!` is allowed), or a tail that holds a verb of work."""
    if said.startswith("/"):
        return False
    if INTERIOR_MARK.search(said.strip().rstrip("?.! \t")):
        return False
    normal = _normal(said)
    return bool(normal) and len(normal.split()) <= STATE_WORDS and STATE_RE.fullmatch(normal) is not None \
        and not WORK_WORDS & set(normal.split())


def asks_state(ctx: dict, said: str, channel=None, sender=None) -> bool:
    """Whether a plain line is answered as a question about the state: not on a messaging app, it is one of the forms, and the router has no
    open question on the conversation's last request (a one-word answer such as "progress" then reaches the router)."""
    return channel != "messaging" and state_question(said) and _open_question(ctx, channel, sender) is None


def _short(text) -> str:
    one = " ".join(str(text or "").split())
    return one if len(one) <= TITLE_CUT else one[:TITLE_CUT - 1].rstrip() + "..."


PLAIN_TITLES = {"TITLE_ROUTER_ASKS": "PEND_CARD_TITLE", "TITLE_ROUTE_UNRECOGNISED": "PEND_NOT_UNDERSTOOD_TITLE"}      # the titles that name the platform's internals, said as what they mean


def _title(text, cfg=None) -> str:
    """A request's or a decision's title for a person: a title code wrote whole (a card's, "Mail: send from your account") in the project's language, the router's own titles as plain
    words, any other title (the person's or a model's) as it is; then cut (S14)."""
    said = phrases.heading(text, cfg)
    for key, plain in PLAIN_TITLES.items():
        if phrases.is_title(text, key):
            said = phrases.text(plain, cfg)
    return _short(said)


def _names(rows: list, cfg=None) -> str:
    """'a, b, c and 2 more' for the titles of rows."""
    titles = [_title(r["title"], cfg) for r in rows]
    shown = ", ".join(titles[:LISTED])
    return shown + (phrases.text("NAMES_MORE", cfg, n=len(titles) - LISTED) if len(titles) > LISTED else "")


def state_reply(project: str, cfg: dict | None = None, channel: str | None = None, sender=None) -> str:
    """Where the project stands, in prose, written by code from `status` and `progress` (the store's records): for each
    open request what finished, what runs, what waits for the person, what is ready or held, and what is stuck, then
    what waits for the person across the project. No model is called and nothing is estimated: every number and name
    is a value of the two reads. The sentences are the phrase table's, in the project's language (`cfg`, read from the project when not given). A note is cut at TITLE_CUT, except the ones `refusal_note.whole` returns for this `channel`."""
    cfg = cfg if cfg is not None else core._config_of(project)
    t = lambda key, **fields: phrases.text(key, cfg, **fields)  # noqa: E731
    state, progress = ops_facade.function("status")(project), ops_facade.function("progress")(project)["progress"]
    held = {h["task_id"]: phrases.held_reason(h["reason"], cfg) for h in state.get("held") or []}
    lines, open_requests = [], [r for r in state["requests"] if r["state"] not in ("done", "cancelled")]
    whole = refusal_note.whole([task for r in open_requests for task in r["tasks"]], cfg, channel == "messaging", operations.permitted("retry", channel or "chat", cfg.get("channels"), None, sender))
    for r in open_requests:
        tasks, title = r["tasks"], _title(r["title"], cfg)
        by = lambda *states: [t for t in tasks if t["state"] in states]  # noqa: E731
        if r["state"] == "requested":
            lines.append(t("STATE_RECORDED", id=r["id"], title=title))
            continue
        done = by("done")
        lines.append(t("STATE_PROGRESS", id=r["id"], title=title, done=len(done), total=len(tasks), names=f" ({_names(done, cfg)})" if done else ""))
        for key, rows in (("STATE_RUNNING", by("running")), ("STATE_WAITING", by("waiting"))):
            if rows:
                lines.append(t(key, names=_names(rows, cfg)))
        for task in by("ready"):
            lines.append(t("STATE_READY", id=task["id"], title=_title(task["title"], cfg),
                           held=t("STATE_HELD", reason=held[task["id"]]) if task["id"] in held else ""))
        for task in by("blocked", "failed"):
            note = f': {whole.get(task["id"]) or _short(task["note"])}' if task.get("note") else ""
            lines.append(t("STATE_STUCK", id=task["id"], title=_title(task["title"], cfg), state=phrases.status(task["state"], cfg), note=note))
    if not open_requests:
        finished = sum(1 for r in state["requests"] if r["state"] == "done")
        lines.append(t("STATE_NONE_OPEN") + (t("STATE_FINISHED", n=finished) if finished else ""))
    waiting = [t("STATE_WAIT_ITEM", kind=phrases.kind_word(w["kind"], cfg), title=_title(w["title"], cfg), id=w["pending_id"]) for w in progress["waiting_for_you"]]
    lines.append(t("STATE_WAITS", items="; ".join(waiting) if waiting else t("STATE_NOTHING")))
    return "\n".join(lines)


# --- the queue: what waits for the planning agent while a run holds the project ---------------------------------------


@contextlib.contextmanager
def _queue_lock(cfg: dict):
    """The queue's file lock (<data_dir>/queue.lock), held while the queue is read and written: the service's threads
    and the terminal take it one after the other. Waits up to QUEUE_LOCK_WAIT seconds, then refuses."""
    os.makedirs(cfg["data_dir"], mode=0o700, exist_ok=True)
    lock = os.open(os.path.join(cfg["data_dir"], QUEUE_LOCK_NAME), os.O_WRONLY | os.O_CREAT, 0o600)
    try:
        deadline = time.monotonic() + QUEUE_LOCK_WAIT
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise core.OpsError("the queue is being changed by another process: try again in a moment", 1) from None
                time.sleep(0.05)
        yield
    finally:
        os.close(lock)


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _queue_read(ctx: dict, peek: bool = False) -> list:
    """The queue, oldest first: [{"kind": "line", "id": message id} | {"kind": "route", "id": request id}], each with
    "at" and, once a drain took it, STARTED. `peek` reads with no write lock (the conversation read)."""
    read = ctx["store"].cursor_peek if peek else ctx["store"].cursor_get
    try:
        value = json.loads(core._stored(ctx, read, QUEUE) or "[]")
    except ValueError:
        return []
    return [e for e in value if isinstance(e, dict) and e.get("kind") in ("line", "route") and isinstance(e.get("id"), int)]


def _queue_text(entries: list) -> str:
    return json.dumps(entries, separators=(",", ":"))


def _queue_write(ctx: dict, entries: list) -> None:
    core._stored(ctx, ctx["store"].cursor_set, QUEUE, _queue_text(entries))


def waiting(ctx: dict) -> bool:
    """Whether any line or request waits in the queue."""
    return bool(_queue_read(ctx, peek=True))


def queued_ids(ctx: dict) -> set:
    """The ids of the messages of the person that wait in the queue for their reply."""
    return {e["id"] for e in _queue_read(ctx, peek=True) if e["kind"] == "line"}


def route_busy(ctx: dict) -> bool:
    """Whether a run of the router holds the project's route lock now. A run of a task never does: a line typed during a
    task run is routed at once."""
    fd = core._try_lock(ctx["cfg"], "route.lock")
    if fd is None:
        return True
    os.close(fd)
    return False


def _full(entries: list):
    if len(entries) >= QUEUE_MAX:
        raise core.OpsError(f"{QUEUE_MAX} lines or requests already wait for the end of the run: nothing was stored", 1)


def _enqueue_line(ctx: dict, said: str) -> dict:
    """Store the person's line and queue it; refused (nothing stored) when the queue is full."""
    with _queue_lock(ctx["cfg"]):
        entries = _queue_read(ctx)
        _full(entries)
        stored = core._stored(ctx, ctx["store"].message_add, conversation=CONVERSATION, role="user", text=said)
        _queue_write(ctx, entries + [{"kind": "line", "id": stored["id"], "at": _now(), "group": "talk"}])
    return stored


def queue_route(ctx: dict, request_id: int) -> dict:
    """Queue a request for the router (`route` while the router answers another request): recorded once, routed when the lock is free.
    The entry stores the policy group that created it (`request`: the person asked for the route; `_route_line` re-tags it `talk`
    when a line made the request), which the drain checks again under the page's policy. Returns what `route` answers for it: {"routed": False, "queued": True, "request", "pending_id": None}."""
    with _queue_lock(ctx["cfg"]):
        entries = _queue_read(ctx)
        if not any(e["kind"] == "route" and e["id"] == request_id for e in entries):
            _full(entries)
            _queue_write(ctx, entries + [{"kind": "route", "id": request_id, "at": _now(), "group": "request"}])
    return {"routed": False, "queued": True, "request": request_id, "pending_id": None, "source": "queue"}


def _mark(ctx: dict, kind: str, ident: int, name: str, value) -> None:
    """Set one key of a queued entry, its policy group for one (under the queue lock; the other keys stay)."""
    with _queue_lock(ctx["cfg"]):
        entries = _queue_read(ctx)
        for e in entries:
            if e["kind"] == kind and e["id"] == ident:
                e[name] = value
        _queue_write(ctx, entries)


def _drain_refusal(ctx: dict, head: dict):
    """The sentence that refuses a queued entry under the page's policy as it is now (the only channel that queues), or
    None. The entry stores the group that created it (`talk` for a line, `request` for a route); an entry queued before
    the group was stored is a line (`talk`) or a route (`request`). The drain acts as DRAIN to keep the queue first in,
    first out; the policy it answers to is the page's."""
    group = head.get("group") if head.get("group") in QUEUE_GROUPS else ("talk" if head["kind"] == "line" else "request")
    return operations.refusal(QUEUE_GROUPS[group], "page", ctx["cfg"]["channels"])


def _without(ctx: dict, kind: str, ident: int) -> list:
    return [e for e in _queue_read(ctx) if not (e["kind"] == kind and e["id"] == ident)]


def _say_and_unqueue(ctx: dict, kind: str, ident: int, **message) -> None:
    """Store what the person is told about a queued entry and take the entry off the queue, in one write (LINE-ONCE-2): a process that dies leaves both or neither, so an entry found in the queue later was
    not answered. When the queue is held by another process for too long the message is stored all the same, and the caller takes the entry off."""
    with contextlib.ExitStack() as lock:
        try:
            lock.enter_context(_queue_lock(ctx["cfg"]))
        except core.OpsError:
            off = {}
        else:
            off = {"cursor": (QUEUE, _queue_text(_without(ctx, kind, ident)))}
        core._stored(ctx, ctx["store"].message_add, conversation=CONVERSATION, role="assistant", **message, **off)


def _unqueue(ctx: dict, kind: str, ident: int) -> None:
    with _queue_lock(ctx["cfg"]):
        _queue_write(ctx, _without(ctx, kind, ident))


def queue_stale() -> float:
    """Seconds after which an entry a process took is taken to be what a dead process left, and is dropped: the run
    timeout the gate file gives (the value the runtime uses for a run, lab.reference) plus QUEUE_STALE_MARGIN. It is the
    one bound a router run cannot exceed, so a live run is never called dead while it holds the lock; only one entry is
    in flight, so a dead one blocks the others for no longer."""
    try:
        return float(lab.reference()["timeout_seconds"]) + QUEUE_STALE_MARGIN
    except (lab.LabError, KeyError, TypeError, ValueError):
        return QUEUE_STALE_FALLBACK + QUEUE_STALE_MARGIN


def _take(ctx: dict):
    """The oldest entry no process has taken, marked as taken now; None when there is none. A taken entry older than
    queue_stale() seconds is what a process that died left: it is dropped, and the person is told, unless it is a request whose plan or question is there."""
    now, stale = time.time(), queue_stale()
    with _queue_lock(ctx["cfg"]):
        entries = _queue_read(ctx)
        for e in [e for e in entries if now - e.get(STARTED, now) > stale]:
            entries.remove(e)
            _drop_dead(ctx, e, entries)
        # one entry at a time, oldest first: while one is taken (by the service loop or by `route-queued`), none is
        head = None if any(STARTED in e for e in entries) else next(iter(entries), None)
        if head is not None:
            head[STARTED] = now
            _queue_write(ctx, entries)
    return head


def _drop_dead(ctx: dict, entry: dict, left: list) -> None:
    """Take an entry that a process left when it died off the queue (`left` is what stays; the caller holds the queue's lock) and tell the person in the same write, unless its plan or question is there."""
    told, request = None, entry["id"] if entry["kind"] == "route" else entry.get("request")
    if request is not None and _was_routed(ctx, request):
        pass
    elif entry["kind"] == "line":
        told = {"text": phrases.text("QUEUE_DEAD_LINE", ctx["cfg"])}
    else:
        told = {"task_id": entry["id"], "text": phrases.text("REQUEST_NOT_ROUTED", ctx["cfg"], id=entry["id"], why=phrases.text("QUEUE_DEAD_WHY", ctx["cfg"]))}
    try:
        if told is not None:
            core._stored(ctx, ctx["store"].message_add, conversation=CONVERSATION, role="assistant", cursor=(QUEUE, _queue_text(left)), **told)
            return
    except core.OpsError as e:
        if str(e) != f"no task {entry['id']}":      # a store that cannot be written now: the entry stays, and is looked at again
            left.insert(0, entry)
            return
    _queue_write(ctx, left)


def _was_routed(ctx: dict, request_id: int) -> bool:
    """Whether the router's run on a queued request left what it was asked for: its plan or its question is open, or it went on from there. A request that is still as it was, or that code cancelled to
    answer it and did not, was not."""
    try:
        return core._stored(ctx, ctx["store"].task_get, request_id)["state"] not in ("requested", "cancelled") or bool(core._stored(ctx, ctx["store"].pending_list, "open", request_id))
    except core.OpsError:
        return False


def _note_request(ctx: dict, request_id: int, why: str) -> None:
    """Tell the person, in the conversation and on the request, why a queued request was not routed, so that the
    request that stays on "Route it" does not look forgotten. The same write takes it off the queue."""
    try:
        _say_and_unqueue(ctx, "route", request_id, task_id=request_id, text=phrases.text("REQUEST_NOT_ROUTED", ctx["cfg"], id=request_id, why=why))
    except core.OpsError:
        pass


def _untake(ctx: dict, head: dict) -> None:
    with _queue_lock(ctx["cfg"]):
        entries = _queue_read(ctx)
        for e in entries:
            if e["kind"] == head["kind"] and e["id"] == head["id"]:
                e.pop(STARTED, None)
        _queue_write(ctx, entries)


def route_queued(project: str) -> dict:
    """Answer the oldest queued line or route the oldest queued request, when the router is free: one
    per call (the local service calls it every few seconds, the oldest first). A line is answered as `say` answers it
    (the router's memory is the messages before it), its reply stored; a request is routed as `route` routes it, its
    plan or question left for the person. Returns {"routed": "line" | "route" | None, "queued": what still waits, ...}."""
    ctx = core.context(project)
    if not _queue_read(ctx, peek=True):
        return {"routed": None, "queued": 0}
    if route_busy(ctx):
        return {"routed": None, "queued": len(_queue_read(ctx, peek=True)), "reason": "the planning agent is answering another request"}
    head = _take(ctx)
    if head is None:
        left = len(_queue_read(ctx))
        return {"routed": None, "queued": left, **({"reason": "another process is routing the first"} if left else {})}
    answered, out = False, None
    try:
        refused = _drain_refusal(ctx, head)  # the policy as it is now, after any accept-config
        if refused:
            raise core.OpsError(refused, 1)
        out = _drain_line(project, ctx, head["id"]) if head["kind"] == "line" else _drain_route(project, ctx, head["id"])
        answered = True
    except core.RunBusy:  # the lock was taken between the check and the run: the entry waits again
        _untake(ctx, head)
        return {"routed": None, "queued": len(_queue_read(ctx)), "reason": "the planning agent is answering another request"}
    except core.OpsError as e:  # the line or the request can no longer be routed (cancelled, answered elsewhere)
        try:
            if head["kind"] == "line":
                _say_and_unqueue(ctx, "line", head["id"], text=phrases.text("QUEUE_DROPPED_LINE", ctx["cfg"], why=str(e)))
            else:
                _note_request(ctx, head["id"], str(e))
        finally:
            _unqueue(ctx, head["kind"], head["id"])
        return {"routed": None, "queued": len(_queue_read(ctx)), "dropped": {"kind": head["kind"], "id": head["id"]},
                "reason": str(e)}
    finally:
        if answered:  # an entry that was answered is never left behind to be reported as "not answered" later
            _unqueue(ctx, head["kind"], head["id"])
    return {**out, "queued": len(_queue_read(ctx))}


def _drain_line(project: str, ctx: dict, message_id: int) -> dict:
    found = [m for m in core._stored(ctx, ctx["store"].messages_list, CONVERSATION, limit=500, after_id=message_id - 1)
             if m["id"] == message_id]
    if not found:
        raise core.OpsError(f"message {message_id} is not in the conversation", 1)
    within_limit(ctx, found[0]["text"], DRAIN)      # a line stored before the limit went down: the queue tells its sender why it was not answered
    extras = {}
    reply, request_id, pending_id, ran, run_id, offered = _turns().dispatch(project, ctx, found[0]["text"], DRAIN, message_id, None, extras)
    _say_and_unqueue(ctx, "line", message_id, text=extras.get("stored") or reply or phrases.text("NO_REPLY", ctx["cfg"]), task_id=extras.get("task_id", request_id), run_id=extras.get("run_id", run_id))
    return {"routed": "line", "message_id": message_id, "request_id": request_id, "pending_id": pending_id, "ran": ran,
            **({"instruction_proposal": offered} if offered else {})}


def _drain_route(project: str, ctx: dict, request_id: int) -> dict:
    done = _requests()._route_request(ctx, request_id)
    if done.get("kind") == "direct":      # a quick answer: the request is closed by code and the answer is told in the conversation, under it
        _close_by_code(ctx, request_id, "code:direct")
        _say_and_unqueue(ctx, "route", request_id, text=done["next"], task_id=request_id, run_id=done.get("run_id"))
    elif done.get("pending_id"):
        item = core._stored(ctx, ctx["store"].pending_get, done["pending_id"])
        if (item.get("payload") or {}).get("answers"):      # #1474: a list whose quick answer has no plan to show it; a form's request with no answer is no chat turn and tells nothing
            _say_and_unqueue(ctx, "route", request_id, text=_question_reply(project, ctx, item, request_id, "page"), task_id=request_id, run_id=done.get("run_id"))
    return {"routed": "route", "request_id": request_id, "pending_id": team_limit.drained(ctx, done), "ran": True}


def _told_first(ctx: dict, item: dict, channel) -> str:
    """What stands before the reply to a list's question (#1474): the quick answers of the other deliveries, then one line for each delivery that was not found."""
    payload = item.get("payload") or {}
    answers = payload.get("answers") or []
    if channel == "messaging":
        answers = [phone_questions.clean(a, ctx["cfg"]) for a in answers]
    why = not messaging_pending.refused(item)      # a list refused whole says in its body that it cannot be done yet; any other keeps the reason on the delivery's line, as a plan does
    left = "\n".join(phrases.text("PHONE_NOT_PLANNED", ctx["cfg"], n=e["n"], item=e["item"]) + (" " + phrases.text("TITLE_CANNOT_YET", ctx["cfg"]) + "." if why and e.get("not_runnable") else "")
                     for e in payload.get("not_found") or [])
    return "".join(part + "\n\n" for part in [*answers, left] if part)


def _question_reply(project: str, ctx: dict, item: dict, request_id: int, channel) -> str:
    """The reply that says the question a router's run left open: of an unrecognised route, or the router's own."""
    if (item.get("payload") or {}).get("ending") == "unclassified":
        tail = phrases.text("NOT_NAMED_NEXT", ctx["cfg"], request=request_id, route=core._command("route", project, request_id=request_id, flow="<name>"))
        reply = phrases.body(item["body"], ctx["cfg"]).rstrip("\n") + "\n\n" + tail
    else:
        shown = phrases.asked_view(item["body"], ctx["cfg"]) if channel == "messaging" and phrases.is_router_question(item) else item["body"]      # a phone shows the question and its framing, never the template around it
        reply = shown.rstrip("\n") + "\n\n" + phrases.text("ASK_NEXT_PHONE" if channel == "messaging" else "ASK_NEXT", ctx["cfg"])
    return _told_first(ctx, item, channel) + reply


def _plan_line(task: dict, cfg, channel) -> str:
    """One task of a plan's reply: `- key: title (skill)`; on a phone the skill's name is its plain label, or left out when it has none (S14: no identifier of this machine)."""
    line = f"- {task['key']}: {task['title']} ({task.get('skill') or phrases.text('PLAN_STEP', cfg, step=task['step'])})"
    return phone_questions.scrub(line, cfg) if channel == "messaging" else line


def _close_by_code(ctx: dict, request_id: int, by: str) -> None:
    """Cancel a request that code answered itself (`by` starts with `code:`) and mark it, so that the router's memory does not read it as a settled exchange (S4)."""
    _close_request(ctx, request_id, by)


def _close_request(ctx: dict, request_id: int, by: str) -> dict:
    """The cancel of `_close_by_code` for any label (the person who dismissed a question is `by`, S14): the store's answer, {"request", "cancelled", "pending", ...}."""
    done = core._stored(ctx, ops_cancel.request_cancel, request_id, by=by, context=ctx)
    core._stored(ctx, ctx["store"].cursor_set, CODE_CLOSED.format(id=request_id), "1")
    return done


def _last_request(ctx: dict):
    """The request of the conversation's newest message that names one, or None."""
    for m in reversed(core._stored(ctx, ctx["store"].messages_list, CONVERSATION, limit=500)):
        if m.get("task_id") is not None:
            return m["task_id"]
    return None


def _open_question(ctx: dict, channel, sender=None):
    """The router's open question that a plain line on this channel may answer. On a messaging app it is the question BOUND to this sender (S4, decision 229 (1) of 2026-10-20):
    asked of them, on this channel, within pending_items.ROUTER_WINDOW (one hour), nothing cancelled when it runs out; another sender, another channel or a restart finds none. The
    other channels keep the conversation's question - the router's open question on its last request, when the conversation showed it (`_shown_question`, #1470) - until it is
    answered or cancelled. `ctx["line_id"]`, when the caller has the line's message: the question was shown before it, whether the line was queued or not."""
    if channel == "messaging":
        return _bound_question(ctx, sender)
    found = _router_question(ctx, _last_request(ctx))
    return found if found is not None and _shown_question(ctx, found, before=ctx.get("line_id")) else None


def _shown_question(ctx: dict, pending_id: int, before=None) -> bool:
    """Whether the decision is a question the router asked (not "did not say how to do request N", which offers no plain answer) and the conversation shows it: a message of
    the assistant has the id of its run, and, with `before`, an id below it (the line's own message: shown before the line was written)."""
    item = core._stored(ctx, ctx["store"].pending_get, pending_id)
    if not phrases.is_router_question(item) or item.get("run_id") is None:
        return False
    return any(m["role"] == "assistant" and m.get("run_id") == item["run_id"] and (before is None or m["id"] < before)
               for m in core._stored(ctx, ctx["store"].messages_list, CONVERSATION, limit=500))


def _binding_key(ctx: dict, sender) -> tuple:
    return (ops_natural.project_key(ctx["cfg"]["project"]), "messaging", sender or "")


def _age_s(asked_at):
    """Seconds since a decision was made, by the clock of the store (`_question_clock`), or None when its time cannot be read."""
    try:
        return (_question_clock() - datetime.datetime.fromisoformat(str(asked_at).replace("Z", "+00:00"))).total_seconds()
    except (ValueError, TypeError):
        return None


def _bound_question(ctx: dict, sender):
    """The id of the router question bound to this sender, or None: the key's binding exists, its decision is still open and still the newest question of its request, and it is
    less than ROUTER_WINDOW old. A time that cannot be read keeps the question, as it always did. A read: nothing is changed or cancelled here."""
    item = pending_items.find(_binding_key(ctx, sender), "router")
    if item is None:
        return None
    asked = item["subject"][1]
    if _router_question(ctx, item["state"]["request_id"]) != asked:
        return None
    age = _age_s(item["state"]["asked_at"])
    return asked if age is None or age < pending_items.ROUTER_WINDOW else None


def _question_age(ctx: dict, sender) -> int:
    """The age in seconds of the sender's bound question for the typed frame: 0 to 86400 (0 when the time cannot be read)."""
    found = pending_items.find(_binding_key(ctx, sender), "router")
    age = _age_s(found["state"]["asked_at"]) if found else None
    return 0 if age is None else int(min(max(age, 0), 86400))


def _router_question(ctx: dict, request_id):
    """The newest open pending decision of the request, when it is a question on the request itself (the router
    asked); else None."""
    if request_id is None:
        return None
    request = core._stored(ctx, ctx["store"].task_get, request_id)
    if request["parent_id"] is not None or request["state"] != "requested":
        return None
    open_items = core._stored(ctx, ctx["store"].pending_list, "open", request_id)
    return open_items[-1]["id"] if open_items and open_items[-1]["kind"] == "question" else None


def _say_command(project: str, ctx: dict, said: str, channel: str, line_id: int, sender=None) -> tuple:
    """(reply, request_id, pending_id, ran, run_id) of a command line: the table of operations reads it
    (operations.parse_chat); an operation it names is called once with the arguments it read, when its row lists the
    channel that carries the line (`channel`) and the project's policy permits the command under that channel
    (operations.refusal with the carrying channel: page, mcp or messaging, never `chat`): a command that row does not
    list is refused with the place where it is done, a line it does not read gets the help (on a messaging app the phone's own, in the sender's language). An effect is never approved
    from a line, by any channel and whatever the policy: the decision's kind is read first and an effect is refused, and
    the operation is called as `chat` (or `messaging`), which refuses an effect too."""
    parsed = operations.parse_chat(said)
    if parsed is None or parsed[0] == "help":
        return ("\n\n".join(phrases.text(key, ctx["cfg"]) for key in ("CMD_NOT_UNDERSTOOD", "HELP")[parsed is not None:]) if channel == "messaging" else operations.chat_help()), None, None, False, None     # a phone: its own list, never the terminal's, after the sentence for a line not understood (#1435)
    name, found = parsed
    if name == "new":
        after, found = operations.split_new(found)
        return _say_route(project, ctx, found, line_id, channel, after=after, sender=sender)
    drained = channel == DRAIN
    if name == "ask" and drained:       # a queued /ask is answered on the page that queued it (the only channel that queues)
        channel = "page"
    row = operations.by_name(name)
    if channel not in row["channels"]:
        if channel == "messaging":      # a phone has no terminal (limit L62)
            return ops_natural.phone_sentence(ctx, name), None, None, False, None
        return f"error: /{name} is done in the terminal or on the page", None, None, False, None
    policy = ctx["cfg"]["channels"]
    refused = operations.refusal(name, channel, policy, sender=sender)  # the project's policy, under the channel that carries the line (and the sender's profile)
    if refused:
        return phone_refusal.said(refused, channel, ctx["cfg"]), None, None, False, None
    if channel == "messaging" and name == "approve":  # an acceptance approved from a line has no card to be bound to
        return "error: use the card's button, or /approve <id> as the whole line", None, None, False, None
    if name == "approve":  # the decision's kind is read first: the policy covers a kind, and an effect is never approved from a line
        try:
            kind = core._stored(ctx, ctx["store"].pending_get, found["pending_id"])["kind"]
        except core.OpsError as e:
            return f"error: {e}", None, None, False, None
        if kind == "effect" and channel == "messaging":  # a phone is told where, never the command or the hash (limit L62)
            return phrases.phone("PHONE_APPROVE_EFFECT", ctx["cfg"]), None, None, False, None
        if kind == "effect":  # from a line, on any channel and whatever the policy
            return ("error: an effect is approved in the terminal, with its hash: "
                    + core._command("approve", ctx["cfg"]["project"], pending_id=found["pending_id"], sha256="<hash>")), None, None, False, None
        refused = operations.refusal(name, channel, policy, kind, sender=sender)
        if refused:
            return phone_refusal.said(refused, channel, ctx["cfg"]), None, None, False, None
    function = ops_facade.function(row["call"])
    if row.get("channel_arg"):
        found = dict(found, channel=channel if channel == "messaging" else "chat")  # a messaging app's own rule (ops_waits) narrows approve
        if channel == "messaging":
            if "sender" not in inspect.signature(function).parameters:       # an operation that cannot be told who acts would be asked for the channel alone
                return f"error: /{name} is not done from a messaging app", None, None, False, None
            found["sender"] = sender       # the operation asks the policy, and records the actor, for THIS sender
    try:
        with ops_actor.carried_by(channel):
            out = function(project, **found)
    except core.OpsError as e:
        if drained and isinstance(e, core.RunBusy):      # a queued /ask that meets the router taken keeps its place, as a queued line does (`route_queued`); nothing of it was stored
            raise
        return f"error: {e}", None, None, False, None
    if name == "ask":
        ops_natural.keep_which(ctx, _natural_channel(channel), sender, found["text"], out)      # the files to choose from: the next line may be the number of one
    if name == "ask" and out.get("run_id") is not None:
        # The answer is stored with the id of its answer run and no request (so it is not the router's memory): `conversation` shows it only
        # to the channel that asked (ops_ask.asked_by), and every other reader gets ANSWERED_AS (limit L50).
        return out["reply"], None, None, False, out["run_id"]
    if row.get("chat_reply"):
        return out[row["chat_reply"]], None, None, False, None
    return json.dumps(_phone_view(out) if channel == "messaging" else out, ensure_ascii=False, indent=1, default=str), None, None, False, None


PHONE_HIDDEN_KEYS = ("command", "commands", "path", "dir", "folder")      # the fields of an operation's result that are the platform's own terminal commands or paths of this machine


def _phone_view(value):
    """An operation's result as a messaging app is shown it (LIVE-2, limit L62): the fields that hold a terminal command or a path of this machine are left out, by name (a
    held task's `next` is its command), and nothing else is touched. The terminal, the page and the conversation get the result whole."""
    if isinstance(value, dict):
        held = "reason" in value and "task_id" in value
        return {k: _phone_view(v) for k, v in value.items() if k not in PHONE_HIDDEN_KEYS and not (held and k == "next")}
    if isinstance(value, list):
        return [_phone_view(v) for v in value]
    return value


def _planning_may_start(ctx: dict) -> tuple:
    """Whether the planning agent may run the router now (autonomy.may_start, by the billing of the credential the
    router's route uses, with the day's runs of the router counted against it)."""
    cfg, store = ctx["cfg"], ctx["store"]
    agents = cfg["area_agents"]
    billing = ops_models.router_route(ctx, core._keys())["billing"]
    now = datetime.datetime.now(datetime.timezone.utc)
    standing_rows = core._stored(ctx, store.approvals_list, status="active", scope="standing")
    runs = autonomy.with_billing(core.attributed(core._stored(ctx, store.runs_since, ops_runs._midnight_utc()),
                                                 _asks().run_owners(ctx)), core._metered_models())
    facts = autonomy.facts(plan.PLANNING, agents, standing_rows, now)
    spent = autonomy.spend(runs, plan.PLANNING, cfg["raw"].get("max_cost_usd_per_run", ops_runs.PER_RUN_USD))
    ok, why = autonomy.may_start(plan.PLANNING, agents, facts, spent, billing)
    if not ok and plan.PLANNING not in agents:
        why = "no planning agent is configured (area_agents has no entry named planning)"
    return ok, why


def _with_memory(ctx: dict, said: str, line_id) -> str:
    """The text of the request of a plain line: the memory (the messages before the line) in front of it. It reads the whole conversation (about 0.15 s for 500 messages)."""
    messages = [m for m in core._stored(ctx, ctx["store"].messages_list, CONVERSATION, limit=500) if line_id is None or m["id"] < line_id]      # None: the line is not stored yet (S1), so every message so far is before it
    closed = {t["id"] for t in core._stored(ctx, ctx["store"].tasks_list) if t["parent_id"] is None and t["state"] == "cancelled"
              and core._stored(ctx, ctx["store"].cursor_peek, CODE_CLOSED.format(id=t["id"])) is not None}      # cancelled by code after code answered: not a settled exchange
    settled = {t["id"] for t in core._stored(ctx, ctx["store"].tasks_list)
               if t["parent_id"] is None and t["state"] in ("planned", "done", "cancelled") and t["id"] not in closed}
    remembered = chat_memory(messages, settled, closed)
    return f"{remembered}\n\n{MEMORY_TAIL}\n{said}" if remembered else said


def _route_line(project: str, ctx: dict, said: str, line_id, channel: str, lock: contextlib.ExitStack, answer_to=None, after=None, sender=None) -> tuple:
    """(request id, what `route` answers) of a plain line. The router's lock is taken BEFORE anything of the line is recorded and held until the router's run ends, so a
    line that is refused (RunBusy) leaves no request, no answer and the sender's bound question as it was: whoever says it again, the bridge or the person, makes one request
    (ONE-LINE-ONE-REQUEST). A shell that queues is not refused: its request is recorded once and waits, unless the queue is full, which is asked before the record. A line the
    drain took is refused like any other, and `route_queued` keeps it in its place. The lock is entered in `lock`, the caller's, and the caller lets it go. A line that is queued enters none."""
    queues = channel in QUEUING_CHANNELS
    asked = core._stored(ctx, ctx["store"].pending_get, answer_to)["task_id"] if answer_to is not None else None
    text = _with_memory(ctx, said, line_id) if answer_to is None else None      # read before the lock, which is then held for the record and the run alone

    def record() -> int:
        if answer_to is None:
            made = ops_facade.function("request")(project, text, title=plan.title_of(said), after=after)["request"]
        else:
            ops_facade.function("answer")(project, answer_to, said, actor=ops_actor.label(ctx["cfg"], channel, sender))
            made = asked
        if channel == DRAIN:      # the queued line knows the request it made, should this process die before the reply is stored (`_drop_dead`)
            with contextlib.suppress(Exception):      # a mere note: a store that is locked never stops the line's own run
                _mark(ctx, "line", line_id, "request", made)
        if channel == "messaging":      # the sender's bound question was answered or replaced (S4): dropped once that is recorded, so a record that fails leaves it bound; a new one is bound when the router asks again
            pending_items.drop_key(_binding_key(ctx, sender), "router")
        return made

    if not (queues and waiting(ctx)):      # first in, first out: behind older entries the line waits, whether or not the router is free
        try:
            lock.enter_context(core._route_lock(ctx["cfg"]))
        except core.RunBusy:
            if not queues:
                raise
        else:
            request_id = record()
            return request_id, _requests()._route_request(ctx, request_id, held=True)
    entries = _queue_read(ctx, peek=True)
    already = any(e["kind"] == "route" and e["id"] == asked for e in entries)      # an entry that was queued before keeps the group that created it (never widened by a line)
    if not already:
        _full(entries)
    request_id = record()
    routed = queue_route(ctx, request_id)
    if not already:
        _mark(ctx, "route", request_id, "group", "talk")  # a line made this request: the drain checks `talk`, not `request`
    return request_id, routed


def _say_route(project: str, ctx: dict, said: str, line_id: int, channel: str, answer_to=None, after=None, sender=None, extras=None) -> tuple:
    """A plain line: the answer to the router's question (then the router runs again), or a new request with the
    memory in front of it (the messages before the line). Either way the router runs only when the planning agent may
    start, and nothing is recorded before the router is this line's (`_route_line`). A reply of the router that is a direct turn cancels the request by code and is answered with its
    quick answer alone; one that names no route opens the question of an unrecognised route."""
    ok, why = _planning_may_start(ctx)
    if not ok:
        return phrases.text("PLANNING_NOT_STARTED", ctx["cfg"], why=phrases.held_reason(why, ctx["cfg"])), None, None, False, None
    extras = extras if extras is not None else {}; line_stage.publish("plan")      # S19: the planning agent is about to work
    with contextlib.ExitStack() as lock:      # the router's, entered by `_route_line`; let go when the block ends, whatever ends it
        request_id, routed = _route_line(project, ctx, said, line_id, channel, lock, answer_to, after, sender)
    if routed.get("queued"):  # a run began after the check, or older entries wait: the request waits for its turn
        return phrases.text("QUEUED_REQUEST", ctx["cfg"], request=request_id), request_id, None, False, None
    if routed.get("kind") == "direct":
        _close_by_code(ctx, request_id, "code:direct")
        extras["task_id"] = request_id      # the reply is stored under the request it closed, so that the next line is not taken for the answer to an older question (S4)
        told = routed["next"]      # the answer alone, on every channel: the person asked a question, not for the state
        if channel == "messaging":
            told = phone_questions.clean(told, ctx["cfg"])
        return told + _asks().hint(ctx, channel, sender), None, None, True, routed.get("run_id")
    item = core._stored(ctx, ctx["store"].pending_get, routed["pending_id"]) if routed.get("pending_id") else None
    if item is None:
        failure = (routed.get("failure") or {}).get("reason") or "the router's run failed"
        if channel == "messaging":      # a phone is not told the layer's English reason, nor the router by name (S14)
            return phrases.text("PHONE_ROUTER_FAILED", ctx["cfg"]), request_id, None, True, routed.get("run_id")
        return phrases.text("ROUTER_FAILED", ctx["cfg"], failure=failure), request_id, None, True, routed.get("run_id")
    if item["kind"] == "plan":
        payload = item["payload"]
        lines = [item["title"]]
        lines += [_plan_line(t, ctx["cfg"], channel) for t in payload.get("tasks") or []]
        lines += plan.level_lines(payload, lambda key: phrases.text(key, ctx["cfg"]))     # the size of the change and why
        lines += [x for x in [plan.no_limit_line(payload.get("tasks") or [], lambda key: phrases.text(key, ctx["cfg"])), plan.joined_line(payload, lambda key: phrases.text(key, ctx["cfg"]))] if x]
        lines.append(language_rules.payload_line(payload))     # the language the plan writes in, before the person approves
        if payload.get("repair_rounds"):      # #1449: the review's one round, before the person approves
            lines.append(phrases.text("PLAN_REPAIR_ROUND", ctx["cfg"]))
        estimate = payload.get("estimate") or {}
        lines += [phrases.text("PLAN_ESTIMATE", ctx["cfg"], runs=estimate.get("runs", estimate.get("runs_at_least"))), *plan.most_lines(payload, ctx["cfg"]), ""]      # the formula stays in the payload
        lines += messaging_pending.not_planned(ctx["cfg"], channel, payload.get("unrouted") or [])
        lines += team_limit.closing(ctx, item, channel, sender)      # how to approve it, or that the limit started it
        reply = "\n".join(lines)
    elif (item.get("payload") or {}).get("ending") == "unclassified":
        if channel == "messaging":      # a phone gets one plain sentence and nothing is left open: no command, no request number, the request cancelled by code (S1, limits L62 and L63)
            cannot = messaging_pending.refused(item)      # the work is understood and cannot be done yet (#1439): the approved sentence, not "say it another way?"
            _close_by_code(ctx, request_id, "code:not-runnable-phone" if cannot else "code:unclassified-phone")
            extras["task_id"] = request_id
            return _told_first(ctx, item, channel) + (phrases.body(item["body"], ctx["cfg"]) if cannot or item["payload"].get("two_answers") else phrases.text("PHONE_NOT_UNDERSTOOD", ctx["cfg"])), None, None, True, routed.get("run_id")
        reply = _question_reply(project, ctx, item, request_id, channel)
    else:
        reply = _question_reply(project, ctx, item, request_id, channel)
        if channel == "messaging" and phrases.is_router_question(item):      # the question is bound to the person it was asked of, for one hour (S4, decision 229 (1))
            pending_items.put(pending_items.new_item("router", *_binding_key(ctx, sender), subject=["pending", item["id"]], state={"request_id": request_id, "asked_at": item.get("created_at")}))
    return reply, request_id, team_limit.open_id(ctx, item), True, routed.get("run_id")
