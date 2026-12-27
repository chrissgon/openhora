#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The operations layer's dispatcher: it walks the `ops` stage of the table of the order in which a line is claimed (package S41-3; runtime/turn_order.py) and runs the code of each row.

WHAT IT HOLDS. The order of who takes a plain line in the operations layer is data, the rows of the stage `ops` of `turn_order.ORDER`, on every shell: the messaging bridge, the page, the terminal, the
MCP mode, the conversation's own shell and the queue's drain all pass through `ops_say.say` (or the drain, `ops_say.route_queued`) and so through this module; there is no second path. This module holds
the code of every row, in `ROWS`, and `dispatch`, which runs the rows in the table's order, skips a row whose `channels` excludes the shell that carries the line, and stops at the first row that says it
took the line. A row is a function `row(project, ctx, said, channel, sender, extras, state) -> tuple | None`: the tuple is what `ops_say._turn` returned (`reply, request_id, pending_id, ran, run_id,
proposal`) and ends the dispatch; None goes on. The conditions and the calls are those of `_turn` and of `ops_natural.take` before the table existed, copied and not changed (the order of the reads
and the side effects in between included: the draft of the sender dropped by any other line, the plan dropped, the frame of the router's question); the claimers' own bodies (`ops_natural.run`,
`event_lookup.take`, `ops_file_read.take`, `ops_natural_writes.answer` and `open_line`, `ops_interpret.turn`, `ops_say._say_command`, `_say_route`, `state_reply`, ...) stay where they were, and a row only
calls them, at call time, through their module, so that a test that patches one patches what the row calls. Package S41-11 removes rows; this package changes no outcome (the entry replay,
runtime/tests/test_entry_replay.py, proves it on the corpus, page and terminal lines included).

THE ROWS THAT DO NOT TAKE A LINE WHERE THEY STAND. `confirmed-plan` runs first and out of `dispatch`, in `confirmed`: the OK of a plan is read before the line is stored or queued (`say`'s order of work is
the hooks, the confirmed plan, the queue decision, the deferred store, the turn, the plan drop, the stored reply). `router-question` takes no line: it binds the router's open question to the sender and sets
the frame in the state (a line that code recognises is a new request, never the answer: LIVE-2, S4); the line it binds is taken by `planning-agent` at the end of the order, which the trace names
`router-question` for that line, as the kit's trace does. `interpreter` is a row of the messaging shell only: it is the documentation of `ops_interpret.enabled`, which stays the home of L63(1) (the
interpreter reads a messaging line only); a page or a terminal line never reaches it, by the table and by `enabled`.

THE STATE is what the rows share, the locals of `_turn`: `talks` (whether the sender may talk, read once), `asked` (the router's open question this line may answer), `framed` (the line is the answer
of a question the interpreter tells from a new line), `took` (the name the trace gives the taking row when it is not the row's own) and the line's id. The flag of a dropped draft is
`extras["discarded"]`, as it was.

THE MOMENT A LINE ARRIVED (LINE-ONCE-2). `extras["moment"]`, on a messaging app, says what was open when the line came: the sender's plan (`plan_confirm.arrive`) and the router's question bound to
them (`question`), by id, their draft, and the line's place in the order of what came (`n`, runtime/line_received.py; the lists read it). `arrived` makes it. `walked` says that the line passed all the rows of code once, on its first leg or on a try that another shell's run refused, and `answers` which question it then answered. A
line acts on those alone: a plan, a draft, a list or a question that came after it is not its own, and a line that answers a question that is gone gets one sentence and starts no run.

THE CYCLE. `ops_say.py` and `ops_natural.py` reach `ops.py` and each other at call time. This module imports at module level `ops_say`, `ops_natural`, the interpreter's `ops_interpret`, the lookups
(`event_lookup`, `ops_file_read`), `ops_instructions`, `route_pass` and `turn_gate`, with `turn_order` (pure data), `drafts`, `greeting`, `phone_refusal`,
`phrases`, `plan_confirm`, `natural` and `operations`; `ops_say` reaches this module at call time, the one edge that stays lazy (runtime/tests/test_import_breakers.py, `ALLOWED_LAZY`).

THE LINE'S REFRESH BUDGET (S41-6). `turn()` opens the budget of one line, `turn_gate.turn` (section 3 of runtime/turn_gate.py: one read of a source for the person's line, never more than once for a source,
none outside a turn; limits L52 and L53), and `ops_say.say` holds it open from the begin-turn hooks to the stored reply, so that the dispatch, whichever row takes the line, runs inside it. It is reached through the module-level import of `turn_gate`.

`dispatch_rows(names, ...)` runs only the named rows, in the table's order, and answers None when none takes the line: a helper for tests (the five rows that were `ops_natural.take`), never called by
production. TRACE is None; a test may set it to a function that receives `(name, state)` for the row that took a line. Production never sets it.

Standard library only. Runs on Python 3.9: python3 runtime/ops_turn.py --help
"""
from __future__ import annotations

import sys

import card_words
import drafts
import event_lookup
import greeting
import item_refs
import line_received
import natural
import operations
import ops_conversation
import ops_file_read
import ops_instructions
import ops_interpret
import ops_natural
import ops_say
import ops_todo
import phone_refusal
import phrases
import plan_confirm
import route_pass
import turn_gate
import turn_order

TRACE = None      # None, or a function that a test sets to receive `(name, state)` of the row that took a line
EARLY = "confirmed-plan"      # the row `confirmed` runs; `dispatch` does not
WALKED_SKIPS = ("greeting", "plan-bare-word", "draft-answer", "event-list-number", "file-list-number", "tier-1-form")      # LINE-ONCE-2: the rows of code a line does not meet twice (`dispatch`)
TAKE_ROWS = ("draft-answer", "event-list-number", "file-list-number", "tier-1-form")      # what `ops_natural.take` was: for `dispatch_rows`, in tests


def turn():
    """The refresh budget of one line (a context manager; see the module's text): the outermost `with` on a thread opens it, an inner one reuses it, the outermost exit clears it."""
    return turn_gate.turn()


class State:
    """What the rows of one dispatch share (see the module text). `can_send` and `plan_ok` are the messaging arguments of `say`, read by `confirmed-plan` only."""

    def __init__(self, project: str, ctx: dict, said: str, channel: str, line_id, sender, extras: dict, can_send=None, plan_ok=None):
        self.project, self.ctx, self.said, self.channel, self.line_id, self.sender, self.extras = project, ctx, said, channel, line_id, sender, extras
        self.natural_channel = ops_say._natural_channel(channel)      # the channel a natural request is checked under: the queue's drain acts as the page
        self.can_send, self.plan_ok = can_send, plan_ok
        self.talks = None
        self.asked, self.framed, self.took = None, False, None
        self.moment = extras.get("moment")      # LINE-ONCE-2: what was open when the line arrived; None off a messaging app


def _talks(state: State) -> bool:
    """Whether the sender may talk to the planning agent, read once, by the first row that needs it (`_turn` read it after the command row)."""
    if state.talks is None:
        state.talks = ops_say.may_talk(state.ctx, state.channel, state.sender)
    return state.talks


def _out(extras: dict, reply) -> tuple:
    """The turn's tuple for a reply that code wrote (the answer run an `ask` made, if any, is `extras["run_id"]`)."""
    return reply, None, None, False, extras.get("run_id"), None


def _plain(reply) -> tuple:
    return reply, None, None, False, None, None


# --- the rows -------------------------------------------------------------------------------------------------------------------------------------------


def confirmed_plan(project, ctx, said, channel, sender, extras, state):
    if state.plan_ok is None:
        return None
    return ops_say._say_confirmed(project, ctx, said, sender, state.can_send, state.plan_ok)      # a dict, `say`'s own return: the one row that ends the turn before the line is stored


def command(project, ctx, said, channel, sender, extras, state):
    if not said.startswith("/"):
        return None
    out = ops_say._say_command(project, ctx, said, channel, state.line_id, sender)
    parsed = operations.parse_chat(said)
    if parsed is None and channel == "messaging":
        extras["plan_lost"] = True      # a line that is not understood ends a waiting plan, as any line does: the reply says so (#1435)
    if parsed is not None and ops_natural.keeps_private(ctx, parsed[0], channel, sender):      # the card's private lines were drawn for this sender: the conversation keeps a word
        extras["stored"] = phrases.text("NAT_READ_REPLY", ctx["cfg"])
    return (*out, None)


def greeting_row(project, ctx, said, channel, sender, extras, state):
    if _talks(state) and greeting.is_greeting(said, helps=channel == "messaging"):      # S5: a greeting, or a plain request for help, is answered by code before any open question and any model: never the answer to the router's question
        return _plain(ops_say._greeting_reply(ctx, channel, sender))
    return None


def _bare_plan_kind(said):
    """"yes" or "no" for a bare word that answers the question "Posso?", else None. A word in question form ("nao?", "sim?", "poderia") asks something and answers nothing, so it is neither a yes nor a no
    here (ACEITE-37 and PLAN-QUESTION-FORM, limits L64 and L65): it goes on to the model, and any other line ends a waiting plan. The messaging bridge reads the same rule before this row (`plan_confirm_applies`)
    and cannot tell this row whether the question was the last message, so a "sim?" is not told PLAN_NOT_LAST either."""
    return None if card_words.question_form(said) else natural.confirm_kind(said)


def plan_bare_word(project, ctx, said, channel, sender, extras, state):
    moment = extras.get("moment")
    live = plan_confirm.seen(project, sender, moment) if channel == "messaging" else None
    if live is None and moment is not None and moment["plan"] is not None and moment.get("question") is None and _bare_plan_kind(said) is not None:
        return _plain(phrases.text("PLAN_GONE", ctx["cfg"]))      # LINE-ONCE-2: the word was said to a plan that ended before the word's turn came: no model reads it
    if live is not None:      # D5: a bare yes or no that the bridge did not take as the answer to the question it was shown for (it was not the last message, or no reply to it): never an OK, and no model reads it
        kind = _bare_plan_kind(said)
        if live["state"].get("choices") and (kind == "yes" or plan_confirm.choice_of(live, said) is not None):      # mail-list-account: the question asks for an account; a yes names none and a closed word names one, but it is not the last message: the question waits, nothing is read, no model
            extras["plan_keep"] = True
            return _plain(phrases.text("PLAN_NOT_LAST_ACCOUNT", ctx["cfg"]))
        if kind == "yes":
            extras["plan_keep"] = True
            return _plain(phrases.text("PLAN_NOT_LAST", ctx["cfg"]))
        if kind == "no" and plan_confirm.unseen(moment):      # LINE-ONCE-2: said before the question went out, as the yes: it is not its answer
            extras["plan_keep"] = True
            return _plain(phrases.text("PLAN_NOT_LAST", ctx["cfg"]))
        if kind == "no":
            plan_confirm.drop(project, sender, live["id"])
            return _plain(phrases.text("PLAN_DROPPED", ctx["cfg"]))
    return None


def router_question(project, ctx, said, channel, sender, extras, state):
    moment = state.moment
    bare = moment is not None and moment.get("draft") is None and natural.confirm_kind(said) is not None      # a yes or a no alone, from a person of whom no code had asked anything: a draft made since is not what it answers
    waits = state.asked = ops_say._open_question({**ctx, "line_id": state.line_id}, channel, sender) if _talks(state) else None      # a sender who may not talk never answers the router's question; on a phone it is the question bound to this sender (S4)
    if moment is not None and moment.get("walked"):      # LINE-ONCE-2: what the line answers was decided when it was walked: that question, or none
        if moment["answers"] is not None and waits != moment["answers"]:
            return _plain(phrases.text("QUESTION_GONE", ctx["cfg"]))
        state.asked = moment["answers"]
    elif moment is not None and moment.get("question") != waits:      # the question that waits now is not the one that waited when the line came: the line is not its answer
        if moment.get("question") is not None and bare:
            return _plain(phrases.text("QUESTION_UNREAD" if moment["question"] == UNREAD else "QUESTION_GONE", ctx["cfg"]))      # a yes or a no alone is no request
        state.asked = None
    elif state.asked is not None and not bare and ops_natural.recognises(ctx, said, state.natural_channel, sender):      # a request code recognises is a new line, never the answer (LIVE-2), for the interpreter's senders too
        state.asked = None
    state.framed = state.asked is not None and bool(extras.get("deferred"))      # S4: of the lines no list of code claims, the interpreter tells the answer from a new line, by a typed frame (decision 229 (1))
    return None      # it sets the frame: `planning-agent` takes the line it binds


def state_question(project, ctx, said, channel, sender, extras, state):
    if state.asked is None and ops_say.state_question(said):
        return _plain(ops_say.state_reply(project, cfg=ctx["cfg"], channel=channel))
    return None


def draft_answer(project, ctx, said, channel, sender, extras, state):
    if state.asked is not None:
        return None
    channel = state.natural_channel
    slot = ops_natural._slot(channel, sender)
    draft = ops_natural._live(slot)
    moment = extras.get("moment") or {}
    if draft is None or ("draft" in moment and moment["draft"] is not draft):      # LINE-ONCE-2: a question asked after the line came is not answered or dropped by it
        return None
    if draft.get("failed") and natural.confirm_kind(said) != "no":
        return None      # DRAFT-ONCE: a question that never went out takes no answer; the moment holds it for a stop word
    owner = ops_natural._owner(draft)
    answers = ops_natural._writes().answers(ctx, draft, said) if owner == "write" and channel != "mcp" else owner != "write" and ops_natural._answers(ctx, draft, said, owner) is not None
    if not answers and channel == "messaging" and ops_conversation.holds(ctx, sender, said):
        return None      # 1b: a line that is refused drops nothing: the question waits for its answer
    if owner == "write":      # a question about a write to the person's accounts (package NR-5): the answer, or the draft is dropped and the line is new
        reply = ops_natural._writes().answer(project, ctx, draft, said, channel, sender, extras) if channel != "mcp" else None
        if reply is not None:
            return _out(extras, reply)
        extras["discarded"] = True
    else:
        answer = ops_natural._answers(ctx, draft, said, owner)
        drafts.drop(*slot)
        if answer is not None:
            return _out(extras, ops_natural._complete(project, ctx, draft, answer, said, channel, sender, extras))
        extras["discarded"] = True          # a question this line asks (a write's, NR-5) says the previous one was discarded
    return None


def event_list_number(project, ctx, said, channel, sender, extras, state):
    if state.asked is not None or state.natural_channel != "messaging":
        return None
    listed = event_lookup.take(project, ctx, said, sender, extras, ops_natural._writes(), ops_natural._clock())      # S11: a number after a list of events ("cancela o 2", "o 2") means that entry, as "cancela o evento 2" does
    return None if listed is None else _out(extras, listed)


def file_list_number(project, ctx, said, channel, sender, extras, state):
    if state.asked is not None or state.natural_channel != "messaging":
        return None
    picked = ops_file_read.take(project, ctx, said, state.natural_channel, sender, extras)      # S17: a number after a list of files ("o 2") picks that file
    return None if picked is None else _out(extras, picked)


def tier_1_form(project, ctx, said, channel, sender, extras, state):
    if state.asked is not None:
        return None
    found = natural.decision(said)      # S41-11: the one closed reading code keeps, a decision said in words (the D operations); every other form is read by the interpreter
    if found is None:
        return None
    return _out(extras, ops_natural.run(project, ctx, found["op"], found["args"], said, state.natural_channel, sender, extras))      # a tier-1 form is checked exactly as the typed command is (limit L54)


def conversation_closed_ops(project, ctx, said, channel, sender, extras, state):
    closed = turn_gate.closed_state(ctx, sender)
    if closed is None:
        return None
    extras["closed"] = extras["plan_keep"] = True      # the line is stored as a neutral word, and a live plan stays
    return _plain(phrases.text(turn_gate.SENTENCES[closed], ctx["cfg"]))


def talk_refusal(project, ctx, said, channel, sender, extras, state):
    if extras.get("deferred"):      # S41-11: a sender the interpreter reads is refused after it (`talk-refusal-after-interpreter`), so that the reads and acts it chooses keep working with "Posso?" (decision 2026-10-25, #6)
        return None
    if not _talks(state):      # admitted under another group, and no form of it took the line: it is not a model's, so it is refused as the typed `talk` is
        return _plain(phone_refusal.said(operations.refusal('say', channel, ctx['cfg']['channels'], sender=sender), channel, ctx["cfg"]))
    return None


def talk_refusal_after_interpreter(project, ctx, said, channel, sender, extras, state):
    if extras.get("deferred") and not _talks(state):      # the interpreter sent the line to the router (`route`) or took none: a sender who may not talk never reaches the router (L54)
        return _plain(phone_refusal.said(operations.refusal('say', channel, ctx['cfg']['channels'], sender=sender), channel, ctx["cfg"]))
    return None


def interpreter(project, ctx, said, channel, sender, extras, state):
    own = plan_confirm.own(project, sender, state.moment) if channel == "messaging" else None
    if own is not None:      # LINE-ONCE-2: the line the live plan was asked for, delivered twice, read by a model or not, in any leg: read again it could undo the plan it made, or pay a second run
        extras["interpreted"] = True
        return _plain(plan_confirm.repeat(project, ctx, own, sender, extras))
    if not extras.get("deferred"):      # S1 (limit L63): a plain line of a sender the interpreter reads, which no list of code took (the hybrid order of 2026-10-21)
        return None
    if extras.get("route_pass") is not None and ops_interpret_take_pass(project, sender, said, extras):      # S41-11: the route leg of a line the decide leg handed back: its decision stands, the model is not asked again
        if state.framed and extras.get("frame") == "new":
            state.asked = None
        return None
    if channel == "messaging":
        live_plan = plan_confirm.seen(project, sender, state.moment)      # D5: the sender's plan is a typed item of the frame (its operation and age; `last` holds the plan's own words)
        if live_plan is not None:
            extras["plan_frame"] = live_plan
    if state.framed:
        extras["frame_age"] = ops_say._question_age(ctx, sender)      # the typed frame's one item is built from this age alone (runtime/ops_interpret.py `router_frame`)
    read = ops_interpret.turn(project, ctx, said, sender, extras)
    if read is not None:
        return (*read, None)
    if state.framed and extras.get("frame") == "new":
        state.asked = None      # S4: the model said `route`: a new request
    return None


def ops_interpret_take_pass(project, sender, said, extras) -> bool:
    return ops_interpret.take_pass(project, sender, said, extras)


def route_pass_row(project, ctx, said, channel, sender, extras, state):
    """The decide leg's last word (S41-11): the line reached the end of the table, so no row of code and no decision of the interpreter took it. A private line that the interpreter did not take gets the
    typed command; every other line goes back to the bridge unrouted, with a route pass, to be queued for the planning agent's turn."""
    if not extras.get("decide"):
        return None
    if not extras.get("deferred"):      # H1 (review of 2026-10-29): a holder of `interpret` whose entry is off says a reminder or a write in words: the typed command, slot-free, and nothing of the line is handed on
        typed = typed_sentence(ctx, said, sender)
        if typed is not None:
            extras["stored"] = typed
            return _plain(typed)
    frame = extras.get("frame") or ("answer" if state.asked is not None else "new")      # no model told the answer from a new line: the line is the answer, as `planning-agent` takes it
    if state.moment is not None:
        state.moment.update(walked=True, answers=state.asked if frame == "answer" else None)
    raise ops_say.ToAgent(route_pass.issue(project, sender, said, frame))


def typed_sentence(ctx: dict, said: str, sender):
    """The sentence of a project that is not readable for a line that says a reminder or a write in words (the decision of 2026-10-28, C1-c): the typed command, and nothing leaves the host: the line goes to no model. None for any other line."""
    kind = turn_gate.private_kind(said)
    if kind is None:
        return None
    if kind == "reminder":
        return phrases.text("IX_TYPE_REMIND", ctx["cfg"], command="/remind <time> <text>")
    return phrases.text("IX_TYPE_WRITE", ctx["cfg"])


def typed_private_line(project, ctx, said, channel, sender, extras, state):
    """C1-c (the maintainer, 2026-10-28): a reminder or a write said in words in a project that is not readable is answered with the typed command, and the line goes to no model:
    it reaches the end of the order only here, so nothing of it is routed."""
    if extras.get("deferred"):
        return None
    typed = typed_sentence(ctx, said, sender)
    if typed is None:
        return None
    extras["stored"] = typed
    return _plain(typed)


def planning_agent(project, ctx, said, channel, sender, extras, state):
    if state.moment is not None:
        state.moment.update(walked=True, answers=state.asked)      # a try that the router's lock refuses from here on is not walked again
    asked = state.asked
    out = ops_say._say_route(project, ctx, said, state.line_id, channel, answer_to=asked, sender=sender, extras=extras)
    if asked is not None and channel == "messaging":      # the person is told what their line was taken for
        out = (phrases.text("ANSWER_TAKEN", ctx["cfg"], id=asked) + "\n\n" + out[0], *out[1:])
    offered = ops_instructions.proposal(ctx, out[1], said, channel) if asked is not None else None
    state.took = "router-question" if asked is not None else "planning-agent"
    return (out[0] + "\n\n" + offered["text"], *out[1:], offered) if offered else (*out, None)


ROWS = {
    "confirmed-plan": confirmed_plan, "command": command, "greeting": greeting_row, "plan-bare-word": plan_bare_word, "router-question": router_question,
    "state-question": state_question, "draft-answer": draft_answer, "event-list-number": event_list_number, "file-list-number": file_list_number,
    "tier-1-form": tier_1_form, "conversation-closed-ops": conversation_closed_ops, "talk-refusal": talk_refusal, "interpreter": interpreter, "talk-refusal-after-interpreter": talk_refusal_after_interpreter, "route-pass": route_pass_row, "typed-private-line": typed_private_line, "planning-agent": planning_agent,
}


# --- the dispatchers ---------------------------------------------------------------------------------------------------------------------------------


def _walk(order: tuple, state: State):
    """The result of the first row of `order` that takes the line (a tuple, or `say`'s dict for `confirmed-plan`), or None. A row whose `channels` excludes the shell is skipped."""
    for name in order:
        shells = turn_order.channels(name)
        if shells == turn_order.MESSAGING and state.channel != "messaging":      # a row of the messaging shell is out of reach of every other name, a name the table does not know included: fail closed (L63(1))
            continue
        if state.channel in turn_order.SHELLS and state.channel not in shells:      # any other row: a name that is no shell of the table is left to the rows' own conditions, as it always was
            continue
        done = ROWS[name](state.project, state.ctx, state.said, state.channel, state.sender, state.extras, state)
        if done is not None:
            if TRACE is not None:
                TRACE(state.took or name, state)
            return done
    return None


def confirmed(project: str, ctx: dict, said: str, sender, can_send, plan_ok) -> "dict | None":
    """The row `confirmed-plan`: `say`'s own return when `plan_ok` names the sender's plan (the plan runs once, no model reads the line), else None (the row is gone, or `plan_ok` is None)."""
    state = State(project, ctx, said, "messaging", None, sender, {}, can_send, plan_ok)
    return _walk(tuple(name for name in turn_order.names("ops") if name == EARLY), state)


def line_arrived(project: str, sender, line: str, of_card=None, only=None) -> dict:
    """The moment of a line of a messaging sender (`arrived`), for `say`: the bridge takes it when the line arrives, before it waits or is read. `unseen`: the question of the plan had not
    gone out when the line was received (the clock of the poll, held by the thread). Not an operation of the table."""
    moment = arrived(project, None, sender, line, of_card=of_card, only=only)
    received = line_received.current()
    moment["unseen"] = moment["plan"] is not None and (moment["shown"] is None or (received is not None and received <= moment["shown"]))
    return moment


def card_cancel(project: str, sender, task_id: int, line: str) -> dict:
    """The cancel of the request that `task_id` belongs to, asked by a no or a cancel sent as a reply to its card (CARD-CANCEL): the call of a cancel in words with that request's number, so the sender's
    policy is read first and the question "Shall I go ahead?" is asked (L65). {"reply", "plan_confirm" or "typed"}; the reply says so when another plan of the sender ended for this one. No model reads the line."""
    ctx = ops_say.core.context(project)
    task = ops_say.core._stored(ctx, ctx["store"].task_get, task_id)
    before = plan_confirm.live(project, sender)
    extras = {}
    reply = ops_natural.run(project, ctx, "cancel", {"request_id": task["parent_id"] or task["id"]}, line, "messaging", sender, extras)
    asked = extras.get("plan_confirm")
    if asked and before is not None and before["id"] != asked["item"] and not asked.get("again"):
        reply = f"{reply}\n\n{phrases.text('PLAN_ENDED', ctx['cfg'])}"
    return {"reply": reply, "plan_confirm": asked, "typed": extras.get("typed")}


def asked_open(project: str, sender) -> dict:
    """What waits for a yes or a no of this messaging sender, and when each was asked (the one count, `drafts.stamp`): any of "draft" (a question about a reminder or a write), "plan" and "router".
    Reads, changes nothing. Not an operation of the table."""
    found = {}
    draft = ops_natural._live(ops_natural._slot("messaging", sender))
    if draft is not None and ops_natural._owner(draft) != "ops":      # the choice of a file takes a number, never a yes or a no
        found["draft"] = drafts.asked("messaging", sender) or 0
    plan = plan_confirm.live(project, sender)
    if plan is not None:
        found["plan"] = plan.get("order", 0)
    if not found:      # the router's question alone needs no choice: the store is not read
        return found
    try:
        ctx = ops_say.core.context(project)
        if ops_say.may_talk(ctx, "messaging", sender) and ops_say._open_question(ctx, "messaging", sender) is not None:
            item = ops_say.pending_items.find(ops_say._binding_key(ctx, sender), "router")
            found["router"] = item.get("order", 0) if item else 0
    except Exception:      # noqa: BLE001  (a store that cannot be read: the line's moment says UNREAD, and no router question is answered)
        pass
    return found


UNREAD = "?"      # the router's question of a moment whose store could not be read: whatever waits when the line is read is not what it answers


def arrived(project: str, ctx, sender, line: str, later: bool = False, of_card=None, only=None) -> dict:
    """The moment of a line of a messaging sender (LINE-ONCE-2), made when it arrives, before it waits or is read: what was open then (the module's text). Memory only, never logged.
    `later`: a later leg or try of a line whose moment did not come with it: what is open now is newer than the line, so it touches no plan. The plan is closed first,
    in memory: a store that cannot be read now (`UNREAD`) never leaves an old question open beside the line."""
    moment = plan_confirm.arrive(project, sender, line)
    draft = ops_natural._live(ops_natural._slot("messaging", sender))
    if draft is not None and not draft.get("failed") and line_received.newer(draft, line):
        draft = None      # DRAFT-ONCE: a write's question the line does not answer (`line_received.newer`) is not one it drops either
    try:
        ctx = ctx or ops_say.core.context(project)
        question = ops_say._open_question(ctx, "messaging", sender) if ops_say.may_talk(ctx, "messaging", sender) else None
    except Exception:      # noqa: BLE001  (a locked store raises its own error: whatever it is, the line goes on, with a question it does not answer)
        question = UNREAD
    if later or (of_card and moment["plan"] != of_card) or only not in (None, "plan"):
        plan_confirm.settle(moment, keep=True)
        moment.update(plan=None, asked=None)
    if of_card:      # CARD-CANCEL: the line is a reply to a card (the item of the plan it asks about, or True): it answers and ends nothing else that is open
        draft = question = None
    if only is not None:      # a yes or a no with no reply reaches what was asked last (`asked_open`); what is older waits
        draft = draft if only == "draft" else None
        question = question if only == "router" else None
    return {**moment, "n": line_received.tick(), "draft": draft, "question": question}


def begin(ctx: dict, channel, sender, moment=None) -> None:
    """The start of a line: every list on the sender's screen that was made before it counts it (a list is for the line right after it). A line that was walked before was counted then."""
    if moment is not None and moment.get("walked"):
        return
    with line_received.line((moment or {}).get("n")):
        event_lookup.begin_turn(ctx, channel, sender)      # S11
        ops_file_read.begin_turn(ctx, channel, sender)      # S17
        ops_todo.begin_turn(ctx, channel, sender)      # CB-5
        item_refs.begin_turn(ctx, channel, sender)      # N1 of mail-list-account: the one mail source a reply listed (a number in the next line means it)


def dispatch(project: str, ctx: dict, said: str, channel: str, line_id, sender=None, extras=None) -> tuple:
    """(reply, request_id, pending_id, ran, run_id, proposal) of one stored line of the person: the first row of the stage `ops`, in the table's order, that takes it (`planning-agent`, the last, always
    does). A line that was walked before (`moment`) does not meet the rows of `WALKED_SKIPS` again. `line_id` is the line's message id: the memory the router is given is the messages before it. An exception of a row propagates, as it did when the rows were a chain."""
    extras = extras if extras is not None else {}
    state = State(project, ctx, said, channel, line_id, sender, extras)
    moment = state.moment or {}
    past = WALKED_SKIPS if moment.get("walked") else ()
    with line_received.line(moment.get("n")):
        done = _walk(tuple(name for name in turn_order.names("ops") if name != EARLY and name not in past), state)
    if done is None:
        raise RuntimeError("no row of the stage ops took the line")
    return done


def dispatch_rows(names, project: str, ctx: dict, said: str, channel: str, line_id=None, sender=None, extras=None):
    """For tests only: the rows named, in the table's order, and None when none takes the line (`TAKE_ROWS`: the five rows that were `ops_natural.take`). `channel` is the shell that carries the line."""
    wanted = set(names)
    unknown = wanted - set(ROWS)
    if unknown:
        raise ValueError(f"no row {sorted(unknown)}")
    extras = extras if extras is not None else {}
    return _walk(tuple(name for name in turn_order.names("ops") if name in wanted), State(project, ctx, said, channel, line_id, sender, extras))


# --- the claims of the queue decision ---------------------------------------------------------------------------------------------------------------


def _form_or_draft(ctx, said, channel, sender, plan_before) -> bool:
    return ops_say.asks_natural(ctx, said, channel, sender) and not ops_natural.peek_model(ctx, said, ops_say._natural_channel(channel), sender)      # a tier-1 form, a write form or the answer to the sender's draft, unless it completes a draft that calls a model


def _greets(ctx, said, channel, sender, plan_before) -> bool:
    return ops_say._greets(ctx, said, channel, sender)      # S5: a greeting is answered by code too, never queued


def _bare_plan_word(ctx, said, channel, sender, plan_before) -> bool:
    return bool(plan_before and _bare_plan_kind(said) is not None)      # D5: a yes or a no with a live plan is answered by code (`plan-bare-word`), never queued


# `_form_or_draft` stands for TWO rows at once (`draft-answer`, `tier-1-form`) since S41-11 took `write-form-ops` out: it asks `ops_natural.peek`, which answers for both together (a decision said in
# words, the answer to the sender's live draft). A package that removes one of those rows must first split `peek`, or the claim keeps answering for a row that is gone: `code_claims` drops the claim
# only when ALL of its rows have left the table.
CLAIMS = (      # (the rows whose lines the claim stands for, the claim), in the order the queue decision always read them
    (("draft-answer", "tier-1-form"), _form_or_draft), (("greeting",), _greets), (("plan-bare-word",), _bare_plan_word),
)


def code_claims(ctx: dict, said: str, channel: str, sender, plan_before: bool) -> bool:
    """Whether code answers this plain line by itself, with no model: such a line takes no route lock and is never queued (`say`'s queue decision, `handled`). It is computed from the claims of the rows
    that answer by code, and a claim goes with its rows: when every row it stands for has left the table, it is not asked. `plan_before` is whether a plan of the sender was live when the line came."""
    names = set(turn_order.names("ops"))
    return any(claim(ctx, said, channel, sender, plan_before) for rows, claim in CLAIMS if names & set(rows))


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
