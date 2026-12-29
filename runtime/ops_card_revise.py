#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Change a waiting card by words (slice S13): the calls the messaging bridge makes, and nothing that sends or writes.

The maintainer's rule (2026-10-22): "Caso eu queira ajustar alguma informacao antes de enviar, deve ser possível" and "Deveria sempre poder editar alguma informacao de algum card".
A plain line sent right after a card (or as a reply to it) that changes a word of what the card shows replaces the card with a new one; the old card is ended and can never be
approved. The bridge decides which card a line may be about (runtime/messaging_bridge.py `revise_waiting`, called by the kind `decision-card-revise` of runtime/messaging_turn.py); this file decides what the line is for that card.

  card_revise_check(project, pending_id, sha256, text, channel, sender)   None (the line is not about this card: it goes on as it always did), "mail" (a new e-mail card the model
                                                                          rewrites), "event" (an event card changed by the interpreter's verified decision, the model seeing the card) or "sentence" (a card
                                                                          of a write that cannot be changed by words yet, and a line that asks for a change: one sentence, RV_NOT_REVISABLE)
                                                                          or "replaced" (a card this feature ended and a line that asks for a change of it)
                                                                          or "topics" (a waiting card of the week's topics and `asked`: the line may be the note of a no
                                                                          to it; `card_revise` has the model read it first: `_topics`).
                                                                          Calls no model and changes nothing.
  card_revise(project, pending_id, sha256, text, channel, sender)         {"say": a sentence, "resend": the id of the new card or None} or {"pass": True} (the line is not a change
                                                                          of this card: the bridge goes on with it). Mail: runtime/mail_revise.py (one call to the model, validated
                                                                          by code); event: runtime/ops_event_revise.py (one interpreter call with the card in view, runtime/event_card.py; the verified spans and parts). Then the family
                                                                          opens the new card as it opens any card, and the old card is ended as rejected with a note that says it
                                                                          was replaced, so its hash is never approvable again. Nothing is sent, written or approved here.
  card_replaced(item)                                                     True when the single-decision view `item` is a card this feature replaced (rejected with the note NOTE): the bridge says
                                                                          TAP_REPLACED instead of TAP_CLOSED to a tap on it. Pure.
  decided(project, channel, sender, line)                                 the interpreter's decision made for this line while it was checked as a change of a card and found to be
                                                                          something else, once, for 60 seconds, for this project and sender (so the line is not read by the model
                                                                          twice), or None

A line is a change of a card only when ALL of these hold: the channel is a messaging app and the sender is one the interpreter reads (`talk`, or `interpret` without `talk`) with the newest entry of
runtime/interpreter_enable.json in force (a mail card also needs the entry to pin this checkout's revise prompt, an event card the entry to pin this checkout's event card text); the sender may prepare the same kind of card and may reject one; the
line is one line of at most INSTRUCTION_MAX characters, not a command, not an approve or reject word, not a greeting, and, for a mail card, not a
request code recognises (a tier-1 form, a write in words, the answer to the sender's draft; for an event card the write form of a change of an event is the change itself, and a reminder, a bare time or a write said in words reaches the model that sees the card, which decides; only a typed command stays code's); the card
is an OPEN effect decision whose content hash is the `sha256` the bridge gives (the hash of the card the person saw).

For a mail card every line that code does not own reaches the model with the card (limit L63, issue 1381): no list of words decides it. A line with no letter (a number, a sign) is code's; a line that is mostly a time
("the meeting is at 4pm, not 2pm": `turn_gate.new_request` says "bare") reaches the model, while a reminder and a write said in words stay code's. When the
answer leaves the e-mail as it was and the line quotes no text, `card_revise` answers {"pass": True} and the line goes on as a normal line; a call that failed and an answer code refuses are
a sentence. A card whose pending decision keeps the mark of an
exact text (`mail_revise.EXACT`), and a conversation that is closed, keep the narrow gate: a word that asks for a change, a quoted text, a word about the recipients or a whole address. For a line that names another event than the
card's ("muda o dentista para as 10h" on the card of "evento social") the event card is left alone and the line goes on.

The second look (runtime/mail_look.py): when the model answers a changed text of an e-mail, one more closed question asks whether the line is about that e-mail. Only a clear "other" keeps the card
as it was and lets the line go on; with no enabling entry that pins the look's prompt there is none.

The change (limit L55, principle 11: an effect only after the approval of its exact content). The account of a mail card, its recipients (but for the case below), and everything of an event card the line does not
name, are copied by code from the old card's document, and the new card is checked equal to it in everything but the change. Everything that can fail fails BEFORE the old card is touched
(a sentence, and the old card is sent once more so that it is the last message and a word still decides it); then the old card is ended and the new one opened and checked, so the worst
case is no open card, never two: a card decided meanwhile is told so, a new card that cannot be opened is told as "ask again". A line that asks to change who receives an e-mail is read by the model like any other
(the answer {"recipient": "<address>"}, `mail_revise.recipient_answer`); code opens a new card (`_recipient`) only when the card has one recipient and the address is the one new address the person typed
whole in the line outside its quoted texts (`mail_revise.typed_recipient`); the sender, the subject and the body are the old card's, checked equal. A name, several addresses, an add, a remove or a copy,
an address that is not in the line, get one sentence (RV_RECIPIENTS) and the old card stays open; only an empty recipient answer to a line that types an address the card does not hold, and quotes no text, goes on: the prompt gives it also to an address
written for another purpose ("write to ana@... that I am late"). A line that types a whole new address outside its quoted texts beside a change of the text, when the model answers only the text (`mail_revise.typed_new_address`), is told the same sentence:
the request for the recipient would be dropped, so nothing is changed and the person says it in two lines. A change asked of a card this feature replaced is told that the card was replaced (`card_revise_check` gives "replaced").

Privacy (limit L63): nothing is logged, printed or stored here but the one decision in memory for the length of RETAIN seconds; the calls are counted in the interpreter's limits.

  card_takes_words(project, pending_id, sender)                           whether a plain line of this sender would change this e-mail card: what the card may offer

A sibling of runtime/ops.py, which exposes the four names; it reaches `reject`, `natural_write` and `natural_forget` of ops.py through ops_facade.py, at call time. Standard library only. Runs on Python 3.9: python3 runtime/ops_card_revise.py --help
"""
from __future__ import annotations

import importlib
import os
import re
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card_words  # noqa: E402
import greeting  # noqa: E402
import interpreter_enable  # noqa: E402
import line_received  # noqa: E402
import mail_look  # noqa: E402
import mail_revise  # noqa: E402
import natural  # noqa: E402
import natural_writes  # noqa: E402
import operations  # noqa: E402
import ops_actor  # noqa: E402
import ops_core as core  # noqa: E402
import ops_facade  # noqa: E402
import ops_grants  # noqa: E402
import ops_interpret  # noqa: E402
import ops_natural  # noqa: E402
import ops_waits  # noqa: E402
import phrases  # noqa: E402
import topics_document  # noqa: E402
import turn_gate  # noqa: E402

CHANNEL = "messaging"
OPERATION = {"send": "mail-send", "draft": "mail-draft"}
NOTE = "replaced by a revised card"
RETAIN = 60.0                 # seconds the interpreter's decision for a line that was not a change of a card is kept for the turn that follows
clock = time.monotonic        # a test replaces it
_lock = threading.Lock()
_decided = {}                 # (project, channel, sender) -> (line, decision, time): memory only, once


def _key(project, channel, sender) -> tuple:
    return os.path.realpath(str(project)), channel, sender


def _purge() -> None:
    """Drop every entry older than RETAIN, of every chat: an entry nobody reads would otherwise keep a private line in memory for as long as the process lives. Called with `_lock` held."""
    now = clock()
    for key in [k for k, (_, _, at) in _decided.items() if now - at >= RETAIN]:
        del _decided[key]


def remember(project, channel, sender, line: str, decision: dict) -> None:
    with _lock:
        _purge()
        _decided[_key(project, channel, sender)] = (" ".join(line.split()), decision, clock())


def decided(project, channel, sender, line: str):
    """The decision `remember` kept for this very line of this sender in this project, once (the entry is dropped when it is read, whatever it held), or None. An entry older
    than RETAIN seconds is never returned."""
    with _lock:
        _purge()
        got = _decided.pop(_key(project, channel, sender), None)
    return got[1] if got and got[0] == " ".join(line.split()) and clock() - got[2] < RETAIN else None


def forget_all() -> None:
    with _lock:
        _decided.clear()


CODE_OWNED = ("bare", "reminder", "write")      # what `turn_gate.new_request` says of a line code reads by itself that is NOT a typed command: a reminder (said with a bare time, or with its words) and a write said in words ("cria consulta sexta 15h")


def _recognised(ctx: dict, line: str, sender, event: bool = False, mail: bool = False) -> bool:
    """Whether code takes the line as something of its own (see the module's text): then it is not a change of a card. On the card of an event that waits the model sees the card and decides what the
    person asked (the maintainer's rule of 2026-10-30), so a line that `turn_gate.new_request` reads as a reminder, a bare time or a write said in words ("tomar remedio as 22h", "vai ate as 17h",
    "cria tambem consulta sexta 15h") reaches it too; only a typed command stays code's: a card word, a decision said in words, a closed form, a greeting. A line that is not
    a change of the card passes on to the path it would have taken (`ops_event_revise.revise`); a reminder in words is read by the interpreter on the daily route for a sender whom the interpreter reads
    (L51 as amended on 2026-10-28), so the prompt of the card call goes to the same route."""
    # S41-11: the write families' claim (`natural_writes.candidate`) is gone from this test: a line the gate reads as a write by one of its steps ("Mude o titulo do evento para X") must stay the change of
    # the card that waits, and `ops_natural.recognises` now holds those private words. CANDIDATE-OUT: what is left to ask here is the code guard `turn_gate.new_request` (bare reading included, as the
    # old claim named it), which holds the reminders' and the closed forms' words; the interpreter's own word for a new request is not read here.
    new = turn_gate.new_request(line)
    return (card_words.card_shape(line) is not None or (natural.decision(line) is not None if line_received.to_card() else ops_natural.peek(ctx, line, CHANNEL, sender, claim=False)) or (new is not None and not (event and new in CODE_OWNED) and not (mail and new == "bare"))
            or greeting.is_greeting(line, helps=True))


def reaches_event_card(ctx: dict, text: str, sender) -> bool:
    """Whether a plain line sent after the card of an event can reach the model that sees the card: the checks of `_taken` that read only the line (a card word, a greeting, and
    something code takes as its own that is not the change itself). The measurement uses it to keep out a line the product never sends to a prompt; the test of the dev set holds it equal to `card_revise_check`."""
    if not isinstance(text, str) or text.lstrip().startswith("/"):
        return False
    line = mail_revise.clean(text)
    if line is None or card_words.card_shape(line) is not None or greeting.is_greeting(line, helps=True):
        return False
    return not _recognised(ctx, line, sender, event=True) or _is_event_change(line)


def owned_by_code(ctx: dict, text: str, sender) -> bool:
    """Whether code would have taken the line as its own before the model saw the card (a reminder, a bare time, a write said in words, a typed form) and it is not the change of an event: then a card
    call that does not read it as a change leaves it to that path, unread and unremembered, so that no line is lost (`ops_event_revise.revise`)."""
    line = mail_revise.clean(text)
    return line is not None and _recognised(ctx, line, sender) and not _is_event_change(line)


def _is_event_change(line: str) -> bool:
    """Whether code reads the line as the write form of a change of an event ("muda para as 10h"): for an event card that form is the change itself."""
    return bool(natural_writes.read(line, None, op="event-change"))      # S41-11: the family reads it with the operation fixed (the claimer that said so is gone)


def entry_of(ctx: dict, channel, sender, revise: bool):
    """The entry of interpreter_enable.json in force (that pins the revise prompt when `revise`, else the event card text), or None; None too unless the sender is read by the interpreter."""
    if not ops_interpret.enabled(ctx, channel, sender):
        return None
    got = (interpreter_enable.revise_active if revise else interpreter_enable.card_active)(ops_interpret._tag(ctx["cfg"]))
    return got["entry"] if got else None


def _shape(ctx: dict, item: dict) -> tuple:
    """(kind, document, mail shape): "mail" with the shape of a new e-mail this path can reproduce, "event" for the card of a new event or of a change of one found in a snapshot, else
    "sentence" for any other effect card of a write to the person's accounts."""
    doc = ops_grants.effect_document(ctx, item)
    mail = mail_revise.shape(doc)
    if mail is not None:
        return "mail", doc, mail
    if isinstance(doc, dict) and doc.get("effect") == "calendar" and isinstance(doc.get("event"), dict):
        if doc.get("operation") == "create" or (doc.get("operation") == "change" and isinstance(doc.get("reference"), dict)):
            return "event", doc, None
    return "sentence", doc, None


def card_replaced(item) -> bool:
    """Whether the decision `item` (the single-decision view of `ops.pending`) is a card this feature replaced: rejected with the note NOTE. Pure; the bridge uses it to tell a tap on an old
    card (TAP_REPLACED) from a tap on a card that was decided or closed some other way (TAP_CLOSED)."""
    return isinstance(item, dict) and item.get("resolution") == "rejected" and item.get("answer") == NOTE


def _exact(item: dict) -> bool:
    """Whether the pending decision `item` holds the person's mark of an exact text."""
    return (item.get("payload") or {}).get(mail_revise.EXACT) is True


def _old_gate(line: str, raw: str) -> bool:
    """The narrow gate: whether the line asks for a change, quotes a text, speaks of the recipients or types an address. Closed lists; only a card of exact text and a closed conversation ask it."""
    return mail_revise.asks_change(line) or bool(mail_revise.literals(raw)) or mail_revise.recipient_words(raw) or mail_revise.types_address(raw)


def _topics_note(ctx: dict, item: dict, line: str, asked: bool, channel, sender) -> bool:
    """Whether a line said about a waiting card of the week's topics may be the note of a no to it: only when `asked` (the bridge
    has just asked what to change, after a no without words), a line code does not take as its own, from a sender who may
    reject, with a plan to go back to. No list of words decides it; `_topics` has the model read it before it is taken."""
    if not ops_waits.step_of(item) or item["payload"].get("gate") != topics_document.WORD:
        return False
    if asked is None or _recognised(ctx, line, sender):
        return False
    try:
        ops_actor.guard(ctx, "reject", channel, sender)
    except core.OpsError:
        return False
    return ops_waits.planner_of(ctx, core._stored(ctx, ctx["store"].task_get, item["task_id"]))[1] is not None


def _topics(project: str, ctx: dict, pending_id, line: str, channel, sender, age_s: int) -> dict:
    """The line said after "say what to change": the model reads it first (issue 1071), and it is the note of a no only when
    the model says it ANSWERS that question. An operation it names goes its own path: a cancel of this request as a cancel
    replied to a card does ({"cancel": True}: the bridge asks "Shall I go ahead?"), any other as any line. Everything else,
    a reading that failed included, changes nothing and asks again, so that no run is paid for on a doubt."""
    decision = ops_interpret.read_question(ctx, line, sender, age_s)
    kind = None if decision is None or decision.get("error") else decision.get("kind")
    if kind == "answer":
        out = ops_facade.function("reject")(project, pending_id, note=line, channel=channel, sender=sender)
        return say(ctx, "TOPICS_SENT_BACK") if out.get("topics_back") else {"pass": True}
    if kind not in ("op", "refuse", "refuse_policy"):
        return {**say(ctx, "TOPICS_NO_WORDS", pending_id), "ask_note": True}
    if decision.get("op") == "cancel":
        item = core._stored(ctx, ctx["store"].pending_get, pending_id)
        request = core._stored(ctx, ctx["store"].task_get, item["task_id"])["parent_id"]
        if (decision.get("args") or {}).get("request_id") in (None, request):
            return {"cancel": True}
    remember(project, channel, sender, line, decision)      # its own path: not read twice
    return {"pass": True}


def _taken(ctx: dict, pending_id, sha256, text, channel, sender, asked: "int | None" = None):
    """(kind, entry, instruction, document, mail shape) when the line is about the card, else None (see the module's text)."""
    if channel != CHANNEL or not isinstance(text, str) or text.lstrip().startswith("/") or not isinstance(sha256, str):
        return None
    line = mail_revise.clean(text)
    if line is None or card_words.card_shape(line) is not None or greeting.is_greeting(line, helps=True):
        return None
    try:
        item = core._stored(ctx, ctx["store"].pending_get, pending_id)
    except core.OpsError:
        return None
    if item.get("kind") != "effect" or item.get("payload_sha256") != sha256:
        return None
    if item.get("status", "open") != "open":
        # a card this feature replaced, and a line that asks for a change of it: the person is told it was replaced (the bridge asks this only for a reply to the card)
        asked = mail_revise.asks_change(line) or bool(mail_revise.literals(mail_revise.instruction(text)))
        return ("replaced", None, line, None, None) if asked and card_replaced(item) else None
    kind, doc, mail = _shape(ctx, item)
    if not isinstance(doc, dict):
        return None
    if kind == "sentence":
        if _topics_note(ctx, item, line, asked, channel, sender):
            return "topics", None, text.strip(), doc, None
        return ("sentence", None, line, doc, None) if mail_revise.asks_change(line) and not _recognised(ctx, line, sender) else None
    narrow = kind == "mail" and (_exact(item) or turn_gate.closed_state(ctx, sender) is not None)      # a text marked as exact, and a closed conversation
    if _recognised(ctx, line, sender, event=kind == "event", mail=kind == "mail" and not narrow) and not (kind == "event" and _is_event_change(line)):
        return None
    raw = mail_revise.instruction(text)
    if kind == "mail":
        if not any(c.isalpha() for c in line):
            return None      # a number or a sign alone: code's, as before
        if narrow and not _old_gate(line, raw):
            return None      # the narrow gate (limit L63)
    entry = entry_of(ctx, channel, sender, revise=kind == "mail")
    if entry is None:
        return None
    try:
        ops_actor.guard(ctx, "reject", channel, sender)
    except core.OpsError:
        return None
    wanted = OPERATION[mail["kind"]] if kind == "mail" else "event-" + ("create" if doc["operation"] == "create" else "change")
    if operations.refusal(wanted, CHANNEL, ctx["cfg"]["channels"], sender=sender):
        return None
    return kind, entry, raw if kind == "mail" else line, doc, mail


def card_takes_words(project: str, pending_id: int, sender=None) -> bool:
    """Whether a plain line of this sender on a messaging app changes this waiting e-mail card: it has a shape the change can reproduce (a reply has none), the reading of revisions is
    on for the sender, and they may prepare and reject one. Calls no model and changes nothing."""
    ctx = core.context(project)
    item = core._stored(ctx, ctx["store"].pending_get, pending_id)
    if item.get("kind") != "effect" or item.get("status", "open") != "open":
        return False
    kind, _doc, mail = _shape(ctx, item)
    if kind != "mail" or entry_of(ctx, CHANNEL, sender, revise=True) is None:
        return False
    try:
        ops_actor.guard(ctx, "reject", CHANNEL, sender)
    except core.OpsError:
        return False
    return not operations.refusal(OPERATION[mail["kind"]], CHANNEL, ctx["cfg"]["channels"], sender=sender)


def card_revise_check(project: str, pending_id: int, sha256: str, text: str, channel: str = CHANNEL, sender=None, asked: "int | None" = None):
    """See the module's text. Calls no model."""
    with turn_gate.turn():      # S41-6: the line's refresh budget (limits L52 and L53); an inner reuse inside a line, an entry of its own when the entry is called directly
        ops_actor.require(channel, sender)
        ctx = core.context(project)
        taken = _taken(ctx, pending_id, sha256, text, channel, sender, asked)
        return taken[0] if taken else None


def say(ctx: dict, key: str, again=None) -> dict:
    """One sentence; `again` is the id of the card that is still open and is sent once more after it (so that a word still decides it: the sentence is now the last message)."""
    return {"say": phrases.text(key, ctx["cfg"]), "resend": again}


def unread(ctx: dict, state: str, again=None, key=None) -> dict:
    """The sentence (`key`, or the state's own) for a line no model read. "unread" says that nobody knows what it said, so a plan that waited ends (LINE-ONCE-2); a conversation that is closed keeps it."""
    out = say(ctx, key or turn_gate.SENTENCES.get(state, "RV_FAILED"), again)
    return out if state in turn_gate.CLOSED else {**out, "unread": True}


def drop(project: str, pending_id, channel, sender) -> None:
    """End a card the revision opened and cannot use (a card is never left to be approved by mistake); tried twice. Never raises."""
    for _ in range(2):
        try:
            ops_facade.function("reject")(project, pending_id, note=NOTE, channel=channel, sender=sender)
            return
        except Exception:      # noqa: BLE001 - nothing of the fault is kept
            continue


def _closed(ctx: dict, pending_id) -> bool:
    """Whether the decision is no longer open (it was decided meanwhile)."""
    try:
        return core._stored(ctx, ctx["store"].pending_get, pending_id).get("status", "open") != "open"
    except core.OpsError:
        return False


def swap(project: str, ctx: dict, old_id, open_new, matches, done_key: str, channel, sender) -> dict:
    """Everything that can fail has failed before this is called (the answer is accepted, the new card is allowed). The OLD card is ended first, then the new one is opened and checked
    (`matches(new_id)`), so that the worst case is no open card at all and never two: a card that cannot be ended (it was decided meanwhile) stops the change before anything is
    opened and says what happened; a new card that cannot be opened or is not what was asked is ended and the person is told to ask again. `open_new()` returns the id of the new card."""
    try:
        ops_facade.function("reject")(project, old_id, note=NOTE, channel=channel, sender=sender)
    except core.OpsError:
        return say(ctx, "RV_DECIDED") if _closed(ctx, old_id) else say(ctx, "RV_FAILED", old_id)
    try:
        new_id = open_new()
    except core.OpsError:
        new_id = None
    if not isinstance(new_id, int) or new_id == old_id:
        return say(ctx, "RV_LOST")
    if not matches(new_id):
        drop(project, new_id, channel, sender)
        return say(ctx, "RV_LOST")
    return {"say": phrases.text(done_key, ctx["cfg"]), "resend": new_id}


def _mail(project: str, ctx: dict, pending_id, entry, line, mail, channel, sender) -> dict:
    """One call to the model, and a second look at a changed text (runtime/mail_look.py). {"pass": True} (the line goes on as a normal line and nothing is said of the card) only when the look says
    the line is about something else, or when the line quotes no text and no call was made, or the model's answer says that the line is
    not about this e-mail: the e-mail as it was, or an empty recipient to a line that types an address the card does not hold (the prompt gives that answer also to an address written for another purpose). An
    empty recipient to any other line is the model's reading of a request about who receives it: the recipients sentence. A call that failed, and an answer code refuses, are a sentence and the card again: the line may
    have been a change, and the next reader does not see that a card can be changed."""
    quoted = bool(mail_revise.literals(line))
    exact = _exact(core._stored(ctx, ctx["store"].pending_get, pending_id))
    admission = turn_gate.admit(ctx, sender)
    if isinstance(admission, turn_gate.Refusal):
        if admission.state == turn_gate.NOT_TOLD:
            return {"notice": True}      # 1c: the bridge holds the line and tells the sender first
        if not quoted:
            return {"pass": True}
        key = "RV_NOT_REVISABLE" if admission.state == turn_gate.NOT_READABLE else None      # with no time zone no other wording can work: reject and ask again
        return unread(ctx, admission.state, pending_id, key)      # the sentence of the state, then the card again
    revised, ok, asked = None, False, None
    called, answered = False, False
    try:
        system, user = mail_revise.prompt_template(), mail_revise.message(ops_interpret._tag(ctx["cfg"]), mail["subject"], mail["body"], line)
        called = True
        got = turn_gate.call(admission, entry, system, user,
                        deadline_ms=mail_revise.DEADLINE_MS, params=mail_revise.PARAMS)
        ok = answered = bool(got.get("ok"))
        if ok:
            asked = mail_revise.recipient_answer(got.get("text"))
            if asked is None:
                revised = mail_revise.accept(got.get("text"), mail["to"], mail["subject"], mail["body"], line)
    except Exception:      # noqa: BLE001 - nothing of the fault is kept: it can hold the person's words
        ok, revised, asked = False, None, None
    if called:
        turn_gate.record(ok)      # only after a call was made
    if not quoted and ((asked == "" and mail_revise.typed_new_address(line, mail["to"], mail["subject"], mail["body"]) is not None) or (revised is not None and revised.get("same"))):
        return {"pass": True}      # the model read the line as not about this e-mail
    if called and not answered:
        return unread(ctx, turn_gate.DOWN, pending_id)      # a call that was made and failed: the sentence, then the card again
    if asked is not None:
        return _recipient(project, ctx, pending_id, asked, line, mail, channel, sender, exact)
    if revised is not None and mail_revise.typed_new_address(line, mail["to"], mail["subject"], mail["body"]) is not None:
        return say(ctx, "RV_RECIPIENTS", pending_id)      # a text answer beside a new address the person typed: the recipient cannot be applied by it, and the rest is not applied alone
    if revised is not None and revised.get("same") and revised.get("holds"):
        return say(ctx, "RV_ALREADY", pending_id)      # the card already holds every text the line asks for: told so, and the card is sent again
    if revised is None or revised.get("same"):
        return say(ctx, "RV_FAILED", pending_id)
    seed = turn_gate.Seed({"op": OPERATION[mail["kind"]], "slots": {"account": mail["account"], "to": list(mail["to"]), "subject": revised["subject"], "body": revised["body"]}},
                          {"account": "card-copy", "to": "card-copy", "subject": "composed", "body": "composed"})      # S41-7: the account and the recipients are the card's own; the text is the reviser's wording (S13)
    arguments = {"account": mail["account"], "to": ",".join(mail["to"]), "subject": revised["subject"], ("text" if seed["op"] == "mail-send" else "body"): revised["body"]}
    problems = turn_gate.provenance(seed["op"], arguments, {**seed.origins, ("text" if seed["op"] == "mail-send" else "body"): seed.origins["body"]})      # S41-7: the revised card's arguments, checked before the old card is ended
    if problems:
        print(turn_gate.refusal_line(seed["op"], problems), file=sys.stderr)
        return say(ctx, "RV_FAILED", pending_id)      # nothing was ended and nothing opened: the card stays as it was
    found = interpreter_enable.mail_look_active(ops_interpret._tag(ctx["cfg"]))
    if mail_look.look(ctx, sender, found["entry"] if found else None, line, mail["subject"], mail["body"]) == mail_look.OTHER:      # asked only here, where the e-mail is about to change
        return {"pass": True}      # the line is about something else: the card stays as it was and the line goes on

    def open_new():
        opened = ops_facade.function("natural_write")(project, "", channel=channel, sender=sender, seed=seed)
        if not isinstance(opened.get("resend"), int):
            ops_facade.function("natural_forget")(project, sender, channel)
        return opened.get("resend")

    def matches(new_id) -> bool:
        try:
            made = core._stored(ctx, ctx["store"].pending_get, new_id)
            found = mail_revise.shape(ops_grants.effect_document(ctx, made))
        except core.OpsError:
            return False
        return (found is not None and made.get("kind") == "effect" and made.get("status", "open") == "open"
                and (found["kind"], found["account"], found["address"], found["to"]) == (mail["kind"], mail["account"], mail["address"], mail["to"])
                and (found["subject"], found["body"].strip()) == (revised["subject"], revised["body"].strip())
                and (not exact or ops_natural.keep_mark(project, ctx, new_id, mail_revise.EXACT, channel, sender)))
    return swap(project, ctx, pending_id, open_new, matches, "RV_DONE_MAIL", channel, sender)


def _recipient(project: str, ctx: dict, pending_id, asked: str, line: str, mail: dict, channel, sender, exact: bool = False) -> dict:
    """The model read a request to change who receives the card (see the module's text). Code takes only an address the person typed; everything else of the new card is the old card's, checked equal."""
    address = mail_revise.typed_recipient(asked, line, mail["to"])
    if address is None:
        return say(ctx, "RV_RECIPIENTS", pending_id)
    if address.lower() == mail["to"][0].lower():
        return say(ctx, "RV_ALREADY", pending_id)
    if not mail_revise.keeps_body(mail["body"]):
        return say(ctx, "RV_FAILED", pending_id)
    seed = turn_gate.Seed({"op": OPERATION[mail["kind"]], "slots": {"account": mail["account"], "to": [address], "subject": mail["subject"], "body": mail["body"]}},
                          {"account": "card-copy", "to": "line-span", "subject": "card-copy", "body": "card-copy"})
    key = "text" if seed["op"] == "mail-send" else "body"
    arguments = {"account": mail["account"], "to": address, "subject": mail["subject"], key: mail["body"]}
    problems = turn_gate.provenance(seed["op"], arguments, {**seed.origins, key: seed.origins["body"]})
    if problems:
        print(turn_gate.refusal_line(seed["op"], problems), file=sys.stderr)
        return say(ctx, "RV_FAILED", pending_id)

    def open_new():
        opened = ops_facade.function("natural_write")(project, "", channel=channel, sender=sender, seed=seed)
        if not isinstance(opened.get("resend"), int):
            ops_facade.function("natural_forget")(project, sender, channel)
        return opened.get("resend")

    def matches(new_id) -> bool:
        try:
            made = core._stored(ctx, ctx["store"].pending_get, new_id)
            found = mail_revise.shape(ops_grants.effect_document(ctx, made))
        except core.OpsError:
            return False
        return (found == dict(mail, to=[address]) and made.get("kind") == "effect" and made.get("status", "open") == "open"
                and (not exact or ops_natural.keep_mark(project, ctx, new_id, mail_revise.EXACT, channel, sender)))
    return swap(project, ctx, pending_id, open_new, matches, "RV_DONE_RECIPIENT", channel, sender)


def card_revise(project: str, pending_id: int, sha256: str, text: str, channel: str = CHANNEL, sender=None, asked: "int | None" = None) -> dict:
    """The change (see the module's text)."""
    with turn_gate.turn():      # S41-6: the line's refresh budget (limits L52 and L53); the new card this opens (`natural_write`) is the same line
        ops_actor.require(channel, sender)
        ctx = core.context(project)
        taken = _taken(ctx, pending_id, sha256, text, channel, sender, asked)
        if taken is None:
            return {"pass": True}
        kind, entry, line, doc, mail = taken
        if kind == "replaced":
            return say(ctx, "RV_REPLACED")
        if kind == "topics":      # a model reads it first; as a note, the same operation as a no, with the same checks
            return _topics(project, ctx, pending_id, line, channel, sender, asked)
        if kind == "sentence":
            return say(ctx, "RV_NOT_REVISABLE")
        if kind == "mail":
            return _mail(project, ctx, pending_id, entry, line, mail, channel, sender)
        return importlib.import_module("ops_event_revise").revise(project, ctx, pending_id, entry, line, doc, channel, sender)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
