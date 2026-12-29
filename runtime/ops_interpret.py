#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The natural-language interpreter on a messaging line (slice S1): what the conversation does with a plain line that no list of code took.

A sibling of runtime/ops_say.py, which calls `enabled` and `turn` at its one seam (runtime/ops_turn.py, the row `interpreter` of the table of runtime/turn_order.py: after every row of code returned None and the sender may talk) and
imports this file. It reaches nothing of ops.py. Page, terminal and chat never get here; neither does a line that code claims (a typed command, a
question about the state on the page and the terminal, a tier-1 form, a reminder or a write in the words of the pt/en tables, the answer to a draft): the order is the hybrid the maintainer
confirmed on 2026-10-21, so the interpreter reads only the rest.

  enabled(ctx, channel, sender)   messaging, the sender is covered (`talk`, or `interpret` without `talk`), and the newest entry of runtime/interpreter_enable.json is in force for the project's language
  turn(project, ctx, said, sender, extras)
                                  the reply tuple of ops_say (reply, request_id, pending_id, ran, run_id), or None when the line is to be routed to the planning agent as today
                                  or answers the sender's bound router question (`extras["frame"]`, below)
  decide(line, text, now, zone, allowed, frame=None)   the decision for a model's text: `parse` then `check`, exactly as the measured pipeline does (pure; a test compares them)

The typed frame (slice S4). When the sender has a router question bound to them (runtime/ops_say.py `_bound_question`, decision 229 (1)), ops_say puts its age in `extras["frame_age"]` and the
frame is the one item `{"id": "i1", "kind": "router-question", "need": "text", "age_s": <seconds>}` built by `interpreter.typed_frame`: the id, the kind, the need and the age
and nothing else, so that neither the question's words nor its number ever reach the model. A decision `answer` of `i1` sets `extras["frame"] = "answer"` and returns None (the
line is the answer to the question); a decision `route` sets `extras["frame"] = "new"` and returns None (a new request). `check` refuses any other item id (E_ITEM_UNKNOWN), and
the sentence is IX_ASK_AGAIN with the question still open. Without a bound question the frame is none, as in S1. A sender with a live "Shall I go ahead?" (BL2a, limit L65: runtime/plan_confirm.py) has a second kind of item, `plan-confirm` (`frame_for`):
its id (`i2` beside the router's `i1`, else `i1`), its need (`confirm`), the operation and the age and nothing else, and `last` holds the plan's own words (the spans code checked in the person's
line), so that a correction ("no, for tomorrow") is a new turn that states a new plan or inherits a span of the old words. A decision `answer` of the plan item with `confirm` `no` that carries a new detail (BL5B) is the corrected request and asks a NEW plan (`interpreter._plan_correction`; the prompt's rule 9
asks the model for an op object); a bare no, a no with a courtesy ("no, thanks") or a no that changes nothing drops the plan; with `yes`
it runs nothing and says to reply to the question (`PLAN_NOT_LAST`): only code's reading of the person's yes, passed by the bridge as `plan_ok`, runs a plan.

The steps of `turn`: `interpreter.precheck`; the limits below; `interpreter.build_messages` (the user turn is five lines made
of the date, the time, the zone, the frame and the person's own collapsed line: nothing of any third party); one call to the daily route; `parse`; `check` against the line;
then the decision is carried out by the call that already exists for it (`ops_natural.run`, `ops_natural_writes.open_line`) or answered by a fixed sentence. Nothing
the model wrote in this call is ever shown, and nothing here approves, sends or writes: a card is opened by `open_line` and approved on its button by its hash. One exception,
by the maintainer's decision of 2026-10-20 (slice S7): a new e-mail (`mail-send`, `mail-draft` with no message) opens its card through the seed of `mail_compose.seed`, and the
text on that card may be worded by a second call (runtime/mail_compose.py), validated by code, with the person's own words as the fallback.

A decision the model names (slice S20). The catalog lists `approve`, `reject`, `release`, `answer` and `go-ahead` as refused; the model names one and never gives its number, and code reads the number
from the line (`turn_gate.the_number`: the one whole number written in it, none in a line that says a date or a time). `reject` and `release` are then the typed commands (`ops_natural.run` hands
the bridge the typed line), `approve` sends the decision's card again and approves nothing, and `answer` and `go-ahead` have words of their own. No operation was added to the catalog.

A message number the model gave (BL7-5, gap G1; limits L54 and L61). When the closed forms read nothing in the line of a mail operation that names messages (`MAIL_TARGET_OPS`) and the model
gave `message` or `messages`, `ops_natural_mail.mail_number_seed` opens the family with the numbers, only when they are exactly the numbers the line writes as message numbers (`#n`, right after a mail noun, or chained to such a number by a joiner and an optional article; never a room, a year, a count, a time or a range)
(`natural_writes_mail.free_numbers`) and the decision holds no `target`, `day`, `to` or `subject`: the numbers name `<source>#<n>` of the newest snapshot, never a refresh, origin
`line-number`. A line the closed forms read opens the card it opened before; a project language other than pt-BR and en is still `IX_WRITE_LANGUAGE`.

The call. It is the gate's (`turn_gate.call`, runtime/turn_gate.py): the route is taken from `interpreter_route.daily_routes()` (kind http only) and its kind is checked again
there, so a route of any other kind cannot be called from here; the entry that enables the interpreter names the route and the hashes it was decided on (runtime/interpreter_enable.py).

The limits live in `turn_gate` (counts in memory, this slice's choice, not measured): `turn_gate.admit` allows RATE_MAX calls per sender in RATE_WINDOW seconds, DAY_MAX per project
per local day, and an open breaker for BREAKER_OPEN seconds after BREAKER_FAILS failed calls in a row (`turn_gate.record`); no state lives in this file. When the project is not readable (entry off, a zone that cannot be named) a line that is
not private and a project in pt-BR or en go to the planning agent as before; any other gets the sentence IX_OUTAGE. A limit reached, a missing key and a failed call get their own sentence, and
the line reaches no model (`_no_decision`).

A question (ANY-QUESTION). A decision `question` is answered by code and changes nothing; no word the model wrote reaches the person. About the card that is the last message (`extras["waiting_card"]`, set by
`ops_say.say` from runtime/line_card.py): its own lines as the sender may read them (runtime/ops_any_question.py), and the card is sent again, unchanged. About whether something was done: the plan of a read ("Posso?") that
shows the reminders, the state of the work, or the person's cards of the last 7 days and how each ended. About whether the assistant can do something: a fixed sentence or the policy's refusal. Anything else: QUESTION_OTHER. A card word
in question form ("sim?") with a card waiting, read as a `none` or a question, gets how to decide it and the card again (limit L64); it decides nothing. A question never opens, ends, approves or runs anything (limit L55).

Privacy (limit L63): no line, span, model text or exception message is logged, printed or kept here. The conversation stores the person's line only after the decision,
and as a neutral word unless the line was sent to the planning agent (`extras["interpreted"]`, read by ops_say.say); this file stores nothing.

Standard library only. Runs on Python 3.9: python3 runtime/ops_interpret.py --help
"""
from __future__ import annotations

import datetime
import importlib
import os
import re
import sys
from zoneinfo import ZoneInfo

import card_words
import event_lookup
import interpreter
import interpreter_enable
import language as language_rules
import line_stage
import mail_compose
import natural
import operations
import ops_any_question
import ops_file_trash
import ops_items
import ops_natural
import ops_natural_files
import ops_natural_mail
import ops_natural_writes
import ops_todo
import phone_refusal
import natural_writes
import natural_writes_calendar
import phrases
import plan_confirm
import recurrence
import route_pass
import act_look
import turn_gate

CHANNEL = "messaging"
ROUTE_LANGUAGES = ("pt-BR", "en")      # the project languages whose tables detect a private line: only there a model failure may route a line to the agent
ZONE_NAME = re.compile(r"[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)*")
WHY_SENTENCE = {"time-ask": "IX_ASK_TIME", "time-gap": "IX_ASK_TIME", "time-fold": "IX_ASK_TIME", "weekday": "IX_ASK_TIME", "time-past": "IX_ASK_PAST",
                "time-far": "IX_ASK_FAR", "long-line": "IX_LONG_LINE"}      # every other why (model, invalid, private-route) is IX_ASK_AGAIN


def forget_all() -> None:
    """Kept for the tests that reset a process; no state lives here: the counts and the breaker are the gate's (runtime/turn_gate.py)."""
    turn_gate.forget_all()


def _tag(cfg: dict) -> str:
    return language_rules.effective(None, cfg.get("language"))[0]


def enabled(ctx: dict, channel, sender) -> bool:
    """Whether a plain line of this sender is read by the interpreter: messaging, the enabling entry in force for the project's language, and the group `interpret` or (package 1c) a sender who may
    talk, in a project that is readable on this machine."""
    if channel != CHANNEL:
        return False
    cfg = ctx["cfg"]
    if operations.holds("interpret", CHANNEL, cfg["channels"], sender):
        return interpreter_enable.active(_tag(cfg)) is not None
    return bool(sender) and operations.permitted("say", CHANNEL, cfg["channels"], None, sender) and turn_gate.readable(cfg) is not None


def turn_table():
    """runtime/ops_turn.py, loaded when asked, for this module and for ops_conversation.notice_state: ops_turn imports this one."""
    return importlib.import_module("ops_turn")


# --- the call and the decision -------------------------------------------------------------------------------------------------------------------------


def _zone(now) -> str:
    """The IANA name of the machine's zone (TZ, else where the local-time file points), the zone the reminders and the calendar read their wall times in. ValueError when
    none can be named: the interpreter then makes no call."""
    for found in (os.environ.get("TZ", "").lstrip(":"), os.path.realpath("/etc/localtime").partition("zoneinfo/")[2]):
        if found and ZONE_NAME.fullmatch(found) and ".." not in found:
            try:
                ZoneInfo(found)
            except Exception:      # noqa: BLE001 - a name no zone database knows
                continue
            return found
    raise ValueError("no zone")


def decide(line: str, text, now, zone: str, allowed, frame=None) -> dict:
    """The decision for a model's text about a line: the measured pipeline's own two calls, `parse` and `check` (with the typed frame of the bound router question, or none)."""
    obj, _, error = interpreter.parse(text)
    if obj is None:
        return {"kind": "clarify", "error": error, "why": "invalid", "slot": None, "ops": None}
    return interpreter.check(obj, line, frame, interpreter.SERVED, now, zone, allowed)


ASK_AGAIN_WHY = {"E_INT": "slot not a number written in the line", "E_SPAN": "span not in the line", "E_SLOT_UNKNOWN": "slot the op does not have", "E_OP_UNKNOWN": "unknown op",
                 "E_JSON": "parse invalid", "E_SIZE": "parse invalid", "E_SHAPE": "parse invalid", "E_VERSION": "parse invalid", "E_TIME_FORMAT": "parse invalid",
                 "E_WEEKDAY": "time and weekday disagree", "E_INHERIT": "inherit refused", "E_ITEM_UNKNOWN": "unknown frame item"}      # closed words: the reason an ask-again is said in the log, never a value of the line


def ask_again_reason(decision: dict) -> str:
    """The closed reason a decision ends in the sentence IX_ASK_AGAIN, for the service log: a word of ASK_AGAIN_WHY or of the few below, never the line, a span, a slot value or the
    model's text (limit L63)."""
    kind, why = decision.get("kind"), decision.get("why")
    if kind == "refuse_policy":
        return "policy refuses the op with no sentence"
    if kind != "clarify":
        return "decision not understood"
    if why == "invalid":
        return ASK_AGAIN_WHY.get(decision.get("error"), "decision invalid")
    if why == "private-route":
        return "private line sent to the model's route"
    if why == "model":
        return "model asked for a slot" if decision.get("slot") else "model asked between ops"
    return "clarify"


def _log_ask_again(decision: dict) -> None:
    """One line on stderr (the service log) for each line answered with IX_ASK_AGAIN: the closed reason only."""
    try:
        print(f"interpreter: ask-again ({ask_again_reason(decision)})", file=sys.stderr, flush=True)
    except Exception:      # noqa: BLE001 - a closed stream is no reason to fail the turn
        pass


def _event_slots_fixed(obj: dict, line: str):
    """The object of an event to change or cancel with the slots the check cannot believe left out, or None when nothing is left out (slice S16). The event of such a line is found
    from the words of the line (runtime/event_lookup.py), so a number slot that is not a number written in the line (the model wrote the event's name there), and, for a removal, any
    slot the operation does not have (a title, a time) are dropped, while the event's name (`target`) and day (`day`) a removal does have are kept (BL5C); a time or a title of a change
    that does not pass stays refused as before."""
    slots = dict(obj["slots"])
    fixed = {k: v for k, v in slots.items() if not (k == "event" and not natural.check_operation(obj["op"], {"event": v}, None, line)["ok"])}
    if obj["op"] == "event-cancel":
        fixed = {k: v for k, v in fixed.items() if k in ("event", "target", "day")}
    if fixed == slots:
        return None
    out = {k: v for k, v in obj.items() if k != "slots"}
    out["slots"] = fixed
    if obj["op"] == "event-cancel":
        out.pop("time_iso", None)
        out.pop("weekday", None)
        out.pop("inherit", None)
    return out


def lenient(line: str, text, strict: dict, now, zone: str, allowed, frame=None) -> dict:
    """`strict`, the decision `decide` gave, or, for a model that named the same event operation as the line's leading verb (slices S16, S16b), the decision for its object without
    the slots the check cannot believe: an `event` slot that is not a number of the line and, for a removal, a slot the operation lacks. Only a refused decision is read again, and only
    for a line that names no other object, is no question, carries no condition and has one such verb. A model that named another operation keeps the refusal, and an answer that
    cannot be used (garbage, or a clarify of the slot `event`) is asked again: no verb of the line chooses an operation (issue 1381)."""
    if strict.get("kind") != "clarify" or strict.get("why") not in ("invalid", "model"):
        return strict
    obj, _, _ = interpreter.parse(text)
    if obj is None or obj.get("kind") != "op" or obj.get("op") not in event_lookup.OPS:
        return strict
    if event_lookup.verb_op(line) != obj["op"] or event_lookup.names_other_object(line) or event_lookup.asks_again(line):
        return strict
    fixed = _event_slots_fixed(obj, line)
    if fixed is None:
        return strict
    again = interpreter.check(fixed, line, frame, interpreter.SERVED, now, zone, allowed)
    return again if again.get("kind") in ("op", "refuse_policy") else strict


def frame_for(age_s, plan=None):
    """The typed frame for what the sender has open (BL2a): the router question bound to them (one item: `i1`, kind, need and age, none of its words), and their live plan, the
    "Shall I go ahead?" code asked (a `plan-confirm` item: its operation and age, id `i2` when the router's item is there, else `i1`; `last` holds the plan's own words, the spans code
    checked in their line, so that a correction may inherit one). None when nothing is open. A plan the frame cannot hold (an operation the catalog lacks) is left out."""
    items = []
    if age_s is not None:
        items.append({"id": "i1", "kind": "router-question", "need": "text", "age_s": age_s})
    last = None
    if plan is not None:
        item, last = plan_confirm.frame_parts(plan)
        items.append(dict(item, id=plan_item_id(age_s)))
        choice = plan_confirm.choice_item(plan)      # L65, the question of a list of mail: the options of a plan that asks for one are a `choice` item beside the plan's, so that a free answer ("nos dois") is read by the model and checked by code
        if choice is not None:
            items.append(dict(choice, id=f"i{len(items) + 1}"))
    if not items:
        return None
    for attempt in ((items, last), (items, dict(last, own_words={})) if last else None, (items[:1], None) if age_s is not None else None):      # the plan with its words, the plan with none, the router's item alone
        if attempt is None:
            continue
        try:
            return interpreter.typed_frame(attempt[0], attempt[1], plan_confirm.option_names(plan))
        except ValueError:
            continue
    return None


def plan_item_id(age_s) -> str:
    """The id the plan's item has in the frame: `i2` after the router's `i1`, else `i1`."""
    return "i1" if age_s is None else "i2"


def router_frame(age_s):
    """The typed frame for a router question bound to the sender: one item, the question's id (`i1`), kind, need and age, and none of its words (None: no question is bound)."""
    return frame_for(age_s, None)


def _allowed(ctx: dict, sender) -> set:
    """The operations of the served catalog this sender may ask from a phone under the project's policy (the check also re-runs when the operation is carried out)."""
    policy = ctx["cfg"]["channels"]
    return {row["op"] for row in interpreter.SERVED["ops"] if operations.permitted(row["op"], CHANNEL, policy, None, sender)}


def _ask_model(ctx: dict, entry: dict, said: str, sender, admission, frame=None, fallback=None):
    """The decision for the line, or None when no call could be made or it failed. The call is the gate's (`turn_gate.call`) and needs the `admission` `turn_gate.admit` gave this line. `fallback` is
    the entry's outage routes (S41-10): the gate decides whether this sender's line may go to one (the group `interpret-fallback`, the primary's failure or open breaker)."""
    line_stage.publish("think")      # S19: the stage a phone is told if the line is still unanswered after a while
    got, called = {"ok": False}, False
    try:
        now = ops_natural._clock()
        zone = _zone(now)
        system, user = interpreter.build_messages(interpreter.SERVED, now, zone, frame, said)
        protocol = interpreter.PROTOCOL
        called = True
        got = turn_gate.call(admission, entry, system, user, deadline_ms=protocol["deadline_ms"], params=protocol["params"], fallback=fallback)
    except Exception:      # noqa: BLE001 - nothing of the fault is kept: it can hold the line
        got = {"ok": False}
    if called and got.get("code") != "E_GATE":      # recorded only after a call was made; no usable admission is a fault of the caller, not of the provider, and counts nothing against the breaker
        turn_gate.record_attempts(got)
    if not got.get("ok"):
        return None
    try:
        allowed = _allowed(ctx, sender)
        decision = lenient(said, got.get("text"), decide(said, got.get("text"), now, zone, allowed, frame), now, zone, allowed, frame)
        if decision.get("op") in ("event-create", "event-change"):          # the model's own start, compared with code's reading of its words
            decision = dict(decision, time_iso=(interpreter.parse(got.get("text"))[0] or {}).get("time_iso"))
        return decision
    except Exception:      # noqa: BLE001
        return {"kind": "clarify", "error": "E_SHAPE", "why": "invalid", "slot": None, "ops": None}


def read_question(ctx: dict, line: str, sender, age_s: int):
    """The decision for a line said after a question the bridge asked about a card (the week's topics: runtime/ops_card_revise.py), by the admission, the call, the outage routes,
    the limits and the checks of any line, with the question as its one open item that wants text (no word of the card). None when the sender is not read or the call could not
    be made or failed. It is here because this module alone names the outage routes a line may go to (S41-10)."""
    entry = interpreter_enable.active(_tag(ctx["cfg"]))
    if entry is None or not enabled(ctx, CHANNEL, sender):
        return None
    ready = interpreter.precheck(line)
    if ready is not None:
        return ready
    outage = entry.get("fallback") or None      # S41-10, as in `turn`: the gate asks the sender's group before the line goes to one
    admission = turn_gate.admit(ctx, sender, fallback=outage) if outage else turn_gate.admit(ctx, sender)
    if isinstance(admission, turn_gate.Refusal):
        return None
    return _ask_model(ctx, entry["entry"], line, sender, admission, router_frame(age_s), fallback=outage)


# --- the turn ------------------------------------------------------------------------------------------------------------------------------------------


def _said(text: str, extras: dict) -> tuple:
    return text, None, None, False, extras.get("run_id")


def take_pass(project: str, sender, said: str, extras: dict) -> bool:
    """S41-11 (SPEC-S41-11-BRAKE): the route leg of a line takes the route pass the decide leg issued instead of asking the model again. A valid pass (this project, this sender, this line, not
    taken, not expired) leaves what the decision left (`interpreted` False: the line goes to the planning agent and is stored as it was said; `frame` "new" or "answer") and answers True; any other
    answers False and the interpreter reads the line as it always did (at worst one more call, never a route with no decision)."""
    found = route_pass.take(project, sender, said, extras.get("route_pass"))
    if found is None:
        return False
    extras["interpreted"] = False
    extras["frame"] = found["frame"]
    return True


def _no_decision(ctx: dict, said: str, sender, extras: dict, state: str):
    """No decision, for the reason `state` (a state of `turn_gate.conversation_state`). NOT_READABLE (no entry in force, no time zone): a line that is not private, in a project whose tables
    detect private lines, goes to the planning agent as before, and any other gets the sentence. Every other state: the line reaches no model, the planning agent included, and the person
    reads the sentence of the state."""
    extras["no_decision"] = True      # no model decided: a refused try of this line carries no route pass (`ops_say._again`)
    if state == turn_gate.NOT_READABLE:
        if _tag(ctx["cfg"]) in ROUTE_LANGUAGES and not turn_gate.private_line(said):
            extras["interpreted"] = False
            return None
        extras["plan_lost"] = True
        return _said(phrases.text("IX_OUTAGE", ctx["cfg"]), extras)
    if state in turn_gate.CLOSED or state == turn_gate.NOT_TOLD:
        extras["plan_keep"] = True      # 1b: a line of a conversation that is closed is no line, and one that waits for the notice comes again when the person continues: neither drops a live plan
    else:
        extras["plan_lost"] = True      # LINE-ONCE-2: the line may have changed the plan and nobody read it (a limit, no key, a model that is down): the plan ends, and the reply says so
    if state == turn_gate.NOT_TOLD:      # 1c: the bridge holds the line and sends the notice; nothing is said and nothing of the line is stored
        extras["closed"] = extras["notice"] = True
        return _said("", extras)
    if state in turn_gate.CLOSED:
        extras["closed"] = True
        return _said(phrases.text(turn_gate.SENTENCES[state], ctx["cfg"]), extras)
    return _said(phrases.text(turn_gate.SENTENCES[state], ctx["cfg"]), extras)


def _refusal(ctx: dict, op: str, sender) -> str:
    """The sentence the typed command gets when the policy refuses the operation to this sender (a phone is told where, never a command)."""
    try:
        listed = CHANNEL in operations.by_name(op)["channels"]
    except KeyError:
        listed = False
    if not listed:
        return ops_natural.phone_sentence(ctx, op)
    refused = operations.refusal(op, CHANNEL, ctx["cfg"]["channels"], sender=sender)
    if refused:
        if op == ops_file_trash.OP:      # #1380: a sender who may not delete gets one plain sentence about files, never the general refusal
            return phrases.text("PHONE_NO_FILE_DELETE", ctx["cfg"])
        return phone_refusal.said(refused, CHANNEL, ctx["cfg"])
    _log_ask_again({"kind": "refuse_policy"})
    return phrases.text("IX_ASK_AGAIN", ctx["cfg"])      # S10: a phone is told in one plain sentence, never "error:" or a command


MAIL_TARGET_OPS = ("mail-reply", "mail-draft", "mail-archive", "mail-trash", "mail-move", "mail-mark")      # B''-lite: the mail operations whose message the person names by its words (target, day)
CANNOT = {"event-create": "IX_CANNOT_EVENT_CREATE"}      # every other write: IX_CANNOT_WRITE (an event to change or cancel is answered by runtime/event_lookup.py)


def _cannot(ctx: dict, op: str) -> str:
    """The sentence for a write that could not be prepared. IX_WRITE_LANGUAGE is true only for a project language with no write forms (the tables detect them in pt-BR and en
    alone); in those two the sentence says what was understood and what is missing, never a language."""
    if _tag(ctx["cfg"]) not in ROUTE_LANGUAGES:
        return phrases.text("IX_WRITE_LANGUAGE", ctx["cfg"])
    return phrases.text(CANNOT.get(op, "IX_CANNOT_WRITE"), ctx["cfg"])


def _service_of(decision: dict, said):
    """P5 (catalog version 4, the slot `service` of the six mail act ops): which service the decision's word names (`google` or `microsoft`), read as `mail-read` reads it (`ops_mail_read._service_of`: the
    brand word must stand in the line, name exactly one service and agree with the one the line names), or None when the decision carries no word or the word names none (nothing is passed on: the
    family asks which box, as before). The word is the argument of the slot `service` (the parameter the table gives it) or its span. The module is loaded when this runs, not at import:
    `ops_mail_read` imports this one."""
    slot = (natural.NATURAL.get(decision["op"]) or {}).get("slots", {}).get("service")
    word = ((decision.get("args") or {}).get(slot[1]) if slot else None) or (decision.get("spans") or {}).get("service")
    if not isinstance(word, str) or not word.strip():
        return None
    return importlib.import_module("ops_mail_read")._service_of(said, word)


def _day_read(span: str, now) -> dict:
    """The day a verified `day` span names, read by code for the mail family, which reads no calendar and no clock (runtime/ops_natural_mail.py `_on_day`): {"kind": "day" | "weekday" |
    "none" | "unread", "value" (an ISO date, a weekday number 0-6 or None), "today" (an ISO date), "zone" (the machine's IANA zone name, or None when none can be named)}."""
    kind, value = event_lookup.list_day(span, now, True)
    try:
        zone = _zone(now)
    except ValueError:
        zone = None
    return {"kind": kind, "value": value.isoformat() if kind == "day" else value, "today": now.date().isoformat(), "zone": zone}


def _repeat(decision: dict, said: str, time_):
    """("daily" | "weekly" | None, whether the line is understood) for a new event (CB-7, limits L54 and L61). A line that holds a repetition phrase of the closed lists (or that the time engine
    says repeats) and has none read by code opens NO card: never one event with "toda segunda" in its title. A repetition is read when ALL hold: the model named the span of the line that
    holds it (the slot `repeat`, from catalog version 2), the time is one the time engine read, `recurrence.read` reads that span AND the whole line as the same daily or weekly
    repetition (a weekly one on the weekday of the start; no end, no interval, no second weekday), and the title span holds no repetition phrase. The weekday of the start is the engine's."""
    spans = decision.get("spans") or {}
    span = spans.get("repeat")
    mentioned = recurrence.mentions(said)
    if not span and not mentioned:
        return None, True
    start = None
    if isinstance(time_, dict) and time_.get("source") == "code" and isinstance(time_.get("local"), str):
        try:
            start = datetime.date.fromisoformat(time_["local"][:10]).weekday()
        except ValueError:
            start = None
    read = recurrence.read(span, start) if span and start is not None else None
    if read is None or recurrence.read(said, start) != read or recurrence.mentions(spans.get("title") or ""):
        return None, False
    return read["freq"], True


def _words_seed(decision: dict, time_parts) -> "turn_gate.Seed":
    """The seed of a new event from the model's checked words: the title and the calendar (`event_lookup.seed_service` adds which service). `time_parts` is code's reading of the
    model's time words (`natural_writes_calendar.from_words`), or None when the model gave no time: the line's reading then says the day."""
    spans = decision.get("spans") or {}
    calendar = natural.normal(spans.get("calendar") or "")
    origins = {"title": "line-span", **({"calendar": "line-span"} if calendar else {}), **({"start": "time-engine", "end": "time-engine"} if time_parts else {})}
    return turn_gate.Seed({"op": "event-create", "time": time_parts, "text": spans.get("title") or "", **({"calendar": calendar} if calendar else {})}, origins)


def _open_new(project: str, ctx: dict, decision: dict, said: str, sender, extras: dict, seed) -> str:
    sentence = event_lookup.seed_service(ctx, decision, said, extras, seed)          # S11: "no outlook" chooses the service; one that is not set up is one sentence
    return sentence or ops_natural_writes.open_line(project, ctx, said, CHANNEL, sender, extras, seed=seed)


def _time_asked(project: str, ctx: dict, decision: dict, said: str, sender, extras: dict) -> str:
    """A new event whose time the check asked about: the model's title is kept, and code reads the model's TIME words. A card opens only with a start and an end read without
    doubt, the start equal to the model's; else a question, never a guessed time."""
    now = ops_natural._clock()
    if recurrence.mentions(said) or decision["spans"].get("repeat"):          # CB-7: a repetition code cannot read opens no event
        extras["stored"] = phrases.text("NW_PRIVATE_REPLY", ctx["cfg"])
        return phrases.text("RECUR_NOT_READ", ctx["cfg"])
    words, stated = decision["spans"]["time"], decision.get("time_iso")
    read = natural_writes_calendar.times(words, natural._tables(None), now)["slots"].get("start")
    found = natural_writes_calendar.from_words(words, said, stated, natural._tables(None), now)
    if read and "T" in read and read == stated:          # a start code and the model agree on, which has passed or is too far: the sentence of that, never a card
        problem = interpreter._instant_problem(datetime.datetime.fromisoformat(read), ZoneInfo(_zone(now)), now)
        if problem in ("time-past", "time-far"):
            extras["stored"] = phrases.text("NW_PRIVATE_REPLY", ctx["cfg"])
            return phrases.text(WHY_SENTENCE[problem], ctx["cfg"])
        if problem:          # a clock the day skips or has twice: asked
            found = natural_writes_calendar.from_words("", said, None, natural._tables(None), now)
    return _open_new(project, ctx, decision, said, sender, extras, _words_seed(decision, found))


def _range_or_other_hour(decision: dict, said: str, time_) -> bool:
    """Whether a time of an event the check believed is not to be taken as it is (a new event is read again by `_time_asked`, a change is asked): the model's time words hold a range (the check would keep its start alone, and with one mark,
    "9-10am", it takes the END as the start), or code's hour is not the model's on the model's own day ("from 9 to 10am"). A repetition keeps its own path unless the hour
    code took is not the range's start."""
    span = (decision.get("spans") or {}).get("time")
    if not span:
        return False
    local, stated = time_["local"], decision.get("time_iso") or ""
    if decision.get("time_disagree") and stated[:10] == local[:10] and stated[11:] != local[11:]:
        return True
    got = natural_writes_calendar.times(span, natural._tables(None), ops_natural._clock())
    if not got["end_clock"]:
        return False
    repeats = recurrence.mentions(said) or decision["spans"].get("repeat")
    return not repeats or (got["slots"].get("start") or "")[11:] != local[11:]


def _wrong_new_start(decision: dict, said: str, time_) -> bool:
    """Whether the new start of a change is not the one said: a range whose start code's hour is not ("9-10am" read as 10:00), or another hour than the model's on its day. A
    numbered form the family reads by itself is not asked here: its own reading of the range is on its card."""
    reading = natural_writes.read(said, ops_natural._clock(), op="event-change")
    if reading is not None and "event" in reading["slots"]:
        return False
    if not _range_or_other_hour(decision, said, time_):
        return False
    span = decision["spans"]["time"]
    start = natural_writes_calendar.times(span, natural._tables(None), ops_natural._clock())["slots"].get("start") or ""
    stated, local = decision.get("time_iso") or "", time_["local"]
    return (bool(start) and start[11:] != local[11:]) or (bool(decision.get("time_disagree")) and stated[:10] == local[:10] and stated[11:] != local[11:])


def _carry_out(project: str, ctx: dict, decision: dict, said: str, sender, extras: dict) -> tuple:
    """An operation the check believed: a write opens its card through its family (a seed of the time when the model gave one; an event to change or cancel found by the
    words of the line, runtime/event_lookup.py), every other class goes through the dispatcher of the natural requests, which asks the policy again. Nothing is executed here."""
    op, time_ = decision["op"], decision.get("time")
    if op == ops_natural_writes.NOT_FROM_A_LINE:          # 1506: whatever the words, so nothing is read, searched or asked
        return _said(phrases.text("IX_NO_FILE_REPLACE", ctx["cfg"]), extras)
    if natural.class_of(op) == "E":
        repeat = None
        if op == "event-create" and time_ and _range_or_other_hour(decision, said, time_):
            return _said(_time_asked(project, ctx, decision, said, sender, extras), extras)
        if op == "event-change" and time_ and _wrong_new_start(decision, said, time_):
            extras["stored"] = phrases.text("NW_PRIVATE_REPLY", ctx["cfg"])
            return _said(phrases.text("IX_ASK_TIME", ctx["cfg"]), extras)
        if op == "event-create":
            repeat, understood = _repeat(decision, said, time_)
            if not understood:      # a repetition the line says and code cannot read opens no event, one or many (scenario 20)
                extras["stored"] = phrases.text("NW_PRIVATE_REPLY", ctx["cfg"])
                return _said(phrases.text("RECUR_NOT_READ", ctx["cfg"]), extras)
        if op == "event-create" and time_:
            local = time_["local"]
            calendar = natural.normal(decision["spans"].get("calendar") or "")
            seed = turn_gate.Seed({"op": op, "reading": {"date": local[:10], "time": local[11:16]}, "text": decision["spans"].get("title") or "", **({"calendar": calendar} if calendar else {}), **({"repeat": repeat} if repeat else {})},
                                  {"start": turn_gate.time_origin(time_), "title": "line-span", **({"calendar": "line-span"} if calendar else {}), **({"repeat": "time-engine"} if repeat else {})})      # S41-7: the time is the engine's (source "code") or the model's (source "model"); the title and the calendar are spans of the line; `seed_service` declares what it adds; a repetition is the code's (CB-7)
            opened = _open_new(project, ctx, decision, said, sender, extras, seed)
        elif op == "event-create" and _tag(ctx["cfg"]) in ROUTE_LANGUAGES:          # no time from the model: the title and the calendar are still the model's words
            opened = _open_new(project, ctx, decision, said, sender, extras, _words_seed(decision, None))
        elif (mail := mail_compose.seed(op, decision, said)) is not None:          # a new e-mail: the card is opened from the verified spans, never from the closed forms (slice S7)
            opened = ops_natural_writes.open_line(project, ctx, said, CHANNEL, sender, extras, seed=mail)
        elif op in event_lookup.OPS and _tag(ctx["cfg"]) in ROUTE_LANGUAGES:
            opened = event_lookup.open_event(project, ctx, decision, said, sender, extras, ops_natural_writes, ops_natural._clock())
        elif op in ("todo-add", "todo-done"):          # CB-5: the person's own to-do list: the task is a span of the line, or a number of the list shown, or found by its words (runtime/ops_todo.py)
            opened = ops_todo.reply(project, ctx, op, decision["args"], said, CHANNEL, sender, extras)
        elif op == ops_file_trash.OP:          # R2-A: the file is found by the words of the line, by the search of `file-read`, and its card opens (runtime/ops_file_trash.py)
            held = _second_look(ctx, decision["args"], said, sender, extras)          # conversation-4: only a clear "delete it now" goes on to the search (runtime/act_look.py)
            opened = held if held is not None else ops_file_trash.reply(project, ctx, decision["args"], said, CHANNEL, sender, extras)
        elif (op in MAIL_TARGET_OPS and _tag(ctx["cfg"]) in ROUTE_LANGUAGES and (decision["spans"].get("target") or decision["spans"].get("day"))
              and "message" not in decision["args"] and "messages" not in decision["args"]):          # B''-lite: a message named by its words (target, day), found by code in the index (runtime/ops_natural_mail.py)
            spans = decision["spans"]
            seed = ops_natural_mail.mail_target_seed(op, decision, _day_read(spans["day"], ops_natural._clock()) if spans.get("day") else None, said, service=_service_of(decision, said))
            opened = ops_natural_writes.open_line(project, ctx, said, CHANNEL, sender, extras, seed=seed) if seed is not None else None
        else:
            opened = ops_natural_writes.open_line(project, ctx, said, CHANNEL, sender, extras, hint=op)
            if (opened is None and op in MAIL_TARGET_OPS and _tag(ctx["cfg"]) in ROUTE_LANGUAGES and ("message" in decision["args"] or "messages" in decision["args"])
                    and (numbers := ops_natural_mail.mail_number_seed(op, decision, said, ctx=ctx, channel=CHANNEL, sender=sender, service=_service_of(decision, said))) is not None):          # BL7-5 (G1): the closed forms read nothing and the model gave the message number(s): they are used only as the line's free numbers (code checks), as `<source>#<n>` of the newest snapshot, never a refresh
                opened = ops_natural_writes.open_line(project, ctx, said, CHANNEL, sender, extras, seed=numbers)
            if opened is None and (new_file := ops_natural_files.seed(op, decision, said)) is not None:          # a new file the closed forms ("chamado <name>") read nothing of: the card is opened from the verified spans (name, content, folder) the model gave
                opened = ops_natural_writes.open_line(project, ctx, said, CHANNEL, sender, extras, seed=new_file)
        return _said(opened if opened is not None else _cannot(ctx, op), extras)
    when = time_["local"].replace("T", " ") if time_ else None
    reply = ops_natural.run(project, ctx, op, decision["args"], said, CHANNEL, sender, extras, when=when, routed=True)
    return _said(reply, extras)


def _second_look(ctx: dict, args: dict, said: str, sender, extras: dict):
    """None when the line's `file-trash` may go on, else the sentence the person gets and nothing is searched. Asked only when the search would be made: a sender with the rights and a name
    that is in the line. Without the pin in the enabling entry no line opens a card."""
    wanted = ops_file_trash.would_search(ctx, args, said, CHANNEL, sender)
    if wanted is None:
        return None          # `ops_file_trash.reply` says why, and searches nothing
    found = interpreter_enable.act_look_active(_tag(ctx["cfg"]))
    return act_look.held(ctx, sender, found["entry"] if found else None, act_look.DELETE_FILE, said, wanted, extras)


DECIDED = ("approve", "reject", "release")      # the decisions a line names by a number written in it (slice S20); `answer` and `go-ahead` have words of their own


def _decided(project: str, ctx: dict, op: str, said: str, sender, extras: dict) -> tuple:
    """The reply for a decision the model named (slice S20). The number is the one number WRITTEN in the line, read by code (never the model's); a line with none, or with two,
    asks which. `reject` and `release` are run as their typed lines are, `approve` sends the decision's card again and approves nothing (all of it is `ops_natural.run`, which
    asks the policy as the typed command is asked); an `answer` is a reply to the question, and `go-ahead` is not done from a message."""
    if op not in DECIDED:
        if op == "answer":
            return _said(phrases.text("IX_ANSWER_ON_QUESTION", ctx["cfg"]), extras)
        return _said(ops_natural.phone_sentence(ctx, op), extras)
    number = turn_gate.the_number(said)
    if number is None:
        return _said(phrases.text("NAT_WHICH_DECISION", ctx["cfg"]), extras)
    return _said(ops_natural.run(project, ctx, op, {"pending_id": number}, said, CHANNEL, sender, extras, routed=True), extras)


def _unchanged(decision: dict, state: dict, said: str) -> bool:
    """Whether the corrected call (`decision["corrects"]`) is the live plan's own call, so that the "no" changed nothing. A list is compared as the dispatcher would ask it (its arguments read
    from the line with the old plan's), every other call by its arguments."""
    if decision["op"] in ("items", "agenda"):      # P5: an `agenda` decision is the calendar list
        spans = ops_items.span_args_of(decision.get("args"))
        service = _service_of(decision, said)      # P5b: the brand word of `items`, read as the dispatcher reads it
        spans = ops_items.service_spans(spans, service)
        return ops_items.items_args(said, ops_natural._clock(), state["args"], spans, default_kind="calendar" if decision["op"] == "agenda" else None, service=service) == dict(state["args"])      # CB-1: the new spans of a corrected list are part of the comparison
    return dict(decision.get("args") or {}) == dict(state["args"])


def _refused(project: str, cfg: dict, sender, plan: dict, extras: dict) -> str:
    """The no to the plan the line was read with, dropped by its id; a no said before its question went out is not its answer (LINE-ONCE-2), and the plan stays."""
    if plan_confirm.unseen(extras.get("moment")):
        extras["plan_keep"] = True
        return phrases.text("PLAN_NOT_LAST", cfg)
    plan_confirm.drop(project, sender, plan["id"])
    return phrases.text("PLAN_DROPPED", cfg)


def _question(project: str, ctx: dict, decision: dict, said: str, sender, extras: dict) -> str:
    """The sentence for a decision `question` (ANY-QUESTION). Nothing is opened, ended, approved or run: a card is read and sent again, a read is a plan the person's own OK runs, the rest is a fixed sentence."""
    cfg = ctx["cfg"]
    about = decision["about"]
    if about == "card":
        waiting = extras.get("waiting_card")
        got = ops_any_question.card_answer(ctx, waiting, decision["field"], sender) if waiting is not None else None
        if got is None:
            return phrases.text("QUESTION_NO_CARD", cfg)
        extras["resend"] = waiting
        extras["lead"] = got
        extras["stored"] = phrases.text("NAT_READ_REPLY", cfg)      # the reply may hold the card's private lines: the conversation keeps a word
        return got
    if about == "can":
        op = decision["op"]
        if op in {row["op"] for row in interpreter.SERVED["refused"]}:
            return phrases.text("CAN_CARD", cfg) if op in ("approve", "reject") else ops_natural.phone_sentence(ctx, op)
        if op in _allowed(ctx, sender):
            return phrases.text("IX_NO_FILE_REPLACE" if op == ops_natural_writes.NOT_FROM_A_LINE else "CAN_YES", cfg)
        return _refusal(ctx, op, sender)
    if about == "done":
        op = decision.get("op")
        if op in ("remind", "reminder-forget", "reminder-restore", "reminders"):
            return ops_natural.run(project, ctx, "reminders", {}, said, CHANNEL, sender, extras, routed=True)
        if op is not None and natural.class_of(op) != "E":
            return ops_natural.run(project, ctx, "status", {}, said, CHANNEL, sender, extras, routed=True)
        if not operations.permitted("pending", CHANNEL, cfg["channels"], None, sender):
            return phone_refusal.said(operations.not_enabled("pending", CHANNEL), CHANNEL, cfg)
        if plan_confirm.needed(ctx, "pending", CHANNEL, sender, False):
            return plan_confirm.ask(project, ctx, "pending", {}, said, sender, extras, question_done={"op": op})
        return ops_any_question.done_reply(ctx, op, sender, extras)
    return phrases.text("QUESTION_OTHER", cfg)


def turn(project: str, ctx: dict, said: str, sender, extras: dict):
    """The reply tuple of a plain line read by the interpreter, or None when the line goes to the planning agent as today. `extras["interpreted"]` says what the
    conversation stores for the line: True (the default from here on) a neutral word, False the line itself (it was sent to the agent). With `extras["frame_age"]` (the sender
    has a bound router question) a None can also mean, by `extras["frame"]`, that the line answers it ("answer") or is a new request ("new"); with no `frame` the model said nothing."""
    extras["interpreted"] = True
    age_s = extras.get("frame_age")
    cfg = ctx["cfg"]
    entry = interpreter_enable.active(_tag(cfg))
    decision = interpreter.precheck(said)
    if decision is None:
        decision = importlib.import_module("ops_card_revise").decided(project, CHANNEL, sender, said)      # S13: the decision made while the line was checked as a change of a waiting card, once
    plan = extras.get("plan_frame")      # D5: the sender's live "Shall I go ahead?" (runtime/ops_say.py), a typed item of the frame beside the router's question
    frame = frame_for(age_s, plan)
    plan_id = next((item["id"] for item in (frame or {"items": []})["items"] if item["kind"] == "plan-confirm"), None)
    choice_id = next((item["id"] for item in (frame or {"items": []})["items"] if item["kind"] == "choice"), None)      # L65, the question of a list of mail: the options of the plan
    if decision is None:
        outage = (entry or {}).get("fallback") or None      # S41-10: the entry's outage routes in force; the gate asks the sender's group (`interpret-fallback`) before any line goes to one
        if entry is None:
            return _no_decision(ctx, said, sender, extras, turn_gate.NOT_READABLE)
        admission = turn_gate.admit(ctx, sender, fallback=outage) if outage else turn_gate.admit(ctx, sender)
        if isinstance(admission, turn_gate.Refusal):
            return _no_decision(ctx, said, sender, extras, admission.state)
        decision = _ask_model(ctx, entry["entry"], said, sender, admission, frame, fallback=outage)
    if decision is None:
        return _no_decision(ctx, said, sender, extras, turn_gate.DOWN)
    kind = decision.get("kind")
    if kind == "route":
        extras["interpreted"] = False
        extras["frame"] = "new"
        return None
    if kind == "answer" and choice_id is not None and decision.get("item") == choice_id:      # L65, the question of a list of mail: the model read the free answer as an option; code checks it against the options and states a NEW plan that names it, whose OK is the person's own yes: a model's answer never runs a plan
        return _said(plan_confirm.restate(project, ctx, plan, decision["option"], sender, extras), extras)
    if choice_id is not None and (kind == "clarify" or (kind == "answer" and decision.get("item") == plan_id and decision.get("confirm") != "no")):      # the model could not place the answer, or answered "yes" on the plan's item: the question again, nothing read
        return _said(plan_confirm.again(plan, ctx, extras), extras)
    if kind == "answer" and plan_id is not None and decision.get("item") == plan_id:
        if decision.get("confirm") == "no":      # D5: a model's no drops the plan it was read with, by its id; a model's yes never runs it (only code's reading of the person's yes does: runtime/ops_say.py `_confirmed`)
            return _said(_refused(project, cfg, sender, plan, extras), extras)
        extras["plan_keep"] = True
        return _said(phrases.text("PLAN_NOT_LAST", cfg), extras)
    if kind == "answer":
        extras["interpreted"] = False      # the line is sent to the planning agent as the answer to its question: the conversation keeps it
        extras["frame"] = "answer"
        return None
    if kind == "op":
        state = (plan or {}).get("state") if plan_id is not None else None      # BL5B: the sender's own live plan, nobody else's
        if state is not None and state["op"] == decision["op"]:
            if decision.get("corrects") and _unchanged(decision, state, said):
                return _said(_refused(project, cfg, sender, plan, extras), extras)      # a correction that changes nothing is a no
            if decision.get("corrects") or interpreter.starts_with_no(said):
                extras["plan_previous"] = dict(state["args"])      # a CORRECTION's inheritance (it opens with a no): the old plan's arguments, so that a corrected list keeps what the old line said and the new one does not; a new request inherits nothing (never logged, never sent anywhere)
        extras["plan_words"] = dict(decision.get("spans") or {})      # D5: the spans code checked in the line become the new plan's own words (a correction may inherit one)
        return _carry_out(project, ctx, decision, said, sender, extras)
    if kind in ("none", "question") and extras.get("waiting_card") is not None and card_words.card_shape(said) is not None and card_words.question_form(said):
        sentence = phrases.text("QUESTION_CARD_WORD", cfg)      # ANY-QUESTION (OPEN-4): "sim?" with a card waiting decides nothing (L64); the person is told how to decide it and the card goes again
        extras["resend"] = extras["waiting_card"]
        extras["lead"] = sentence
        return _said(sentence, extras)
    if kind == "question":
        return _said(_question(project, ctx, decision, said, sender, extras), extras)
    if kind == "none":
        return _said(phrases.text("IX_NONE", cfg), extras)
    if kind == "refuse" and decision.get("class") != "D":
        return _said(ops_natural.phone_sentence(ctx, decision["op"]), extras)
    if kind == "refuse":
        return _decided(project, ctx, decision["op"], said, sender, extras)
    if kind == "refuse_policy":
        return _said(_refusal(ctx, decision["op"], sender), extras)
    if kind == "clarify" and decision.get("why") == "time-ask" and decision.get("op") == "remind" and decision.get("spans", {}).get("when"):
        # the decision of 2026-10-28: where the code's time reader has two readings (or one to confirm) the engine's own question is asked ("Which time do you mean: A or B?"); the generic sentence
        # only when the engine has nothing to offer. It never makes a reminder before the person's yes.
        spans = decision["spans"]
        reply = ops_natural.run(project, ctx, "remind", {"text": spans.get("text", "")}, said, CHANNEL, sender, extras, when=spans["when"], routed=True)
        if reply != phrases.text("NAT_NOT_BELIEVED", cfg):
            return _said(reply, extras)
    if kind == "clarify" and decision.get("why") == "time-ask" and decision.get("op") == "event-create" and decision.get("spans", {}).get("time") and _tag(cfg) in ROUTE_LANGUAGES:
        return _said(_time_asked(project, ctx, decision, said, sender, extras), extras)
    key = WHY_SENTENCE.get(decision.get("why")) if kind == "clarify" else None
    if key is None:
        _log_ask_again(decision)
    extras["plan_lost"] = True      # LINE-ONCE-2: nobody knows what the line said of the plan: it ends, and the reply says so
    return _said(phrases.text(key or "IX_ASK_AGAIN", cfg), extras)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
