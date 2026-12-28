#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The "Shall I go ahead?" question of a plan code stated (package BL2a, D5, limit L65, "Posso?" in Portuguese): it is asked before a read or an act asked in words runs on a messaging app.

A line in the person's words that reaches a read or an act (a tier-1 form, the interpreter's decision) is not run at once. Code writes ONE sentence from the
typed call, in the project's language (`understood`: the phrase keys `UNDERSTOOD_*`, no word the model wrote but a span code checked in the line), and asks "Posso?". Only the
person's yes runs the call, and only code reads that yes (`natural.confirm_kind`, under L64's conditions, which the messaging bridge checks: the last message the platform sent to
the private chat is the question, or the line replies to it, and it is not forwarded) or the question's own Yes button. A model's "yes" never runs a plan.

  needed(ctx, name, channel, sender, confirmed)   whether this call asks first (never for a call already confirmed, a page, a terminal, a greeting or a help)
  incomplete(name, args)                          whether the call lacks what it needs (the number of an act, the question of a search): it asks for that, not "Posso?"
  ask(project, ctx, name, args, said, sender, extras, ...)   keeps the plan in memory and returns the sentence and the question; `extras["plan_confirm"]` carries {item, sha256, op}
  understood(ctx, name, args, said)               the sentence's `{what}` piece, by code
  ask(..., question_done={"op": op})              (ANY-QUESTION) the plan of a question about how the person's cards ended: the sentence says so, the question is part of the plan's hash, and only the OK reads the list
  arrive / seen / settle (project, sender, ...)   (LINE-ONCE-2) a line acts only on the plan that was live when it ARRIVED: `arrive` closes that plan to every OK and returns the line's moment, `seen` is
                                                  that plan while the line reads it (never a newer one), `settle` opens it again (the line kept it) or ends it by its id
  accept / give_back (plan_ok), shown / unseen    an OK is marked before its job starts, so that a line that comes later takes nothing from it; when the plan's question went out, and whether a line came before
  live / take / drop (project, sender)            the sender's live plan; `take` pops it only for its id AND its sha256 (the bridge's `plan_ok`), within PLAN_TTL
  frame_parts(item)                               the typed frame's `plan-confirm` item and its `last` (the plan's own words, for a correction: "no, for tomorrow")
  choice_of / args_chosen / choice_item / option_names / restate / again   the account question of a list of mail (`ask(choices=...)`): the option a closed line names, the call for an option, the frame's `choice` item and its names, the new plan for a model's reading, the question again
  stop_form(line), STOP_WORDS                     whether a whole line is a stop word of the closed lists (the research brake: ops_research.stop)

What is asked (the maintainer's decisions of 2026-10-24):
  ALWAYS   the reads that leave the host or spend, whatever the policy says: derived from the registry (cost `model` or privacy `off-host`; today research and `ask`);
  ACTS     the acts that run from words (cancel, stop-task, retry, routine-pause, attachment-add, attachment-discard, reject, release): whatever the policy says;
  reads    every other read of the table but the help (NOT_ASKED), unless the sender holds the group `confirm-reads-off` (a widening: `accept-config --widen`).
Never asked: a greeting or the help, the answer to the platform's own question (a draft, the router's question, a number after a list), a button, a slash command, a card (it is the OK of
an effect), a notice (a reminder keeps its own confirmation) and a routine or a fired reminder.

THE SWITCH. `ACTIVE` was False in the package that added this module (BL2a) because the messaging bridge could not yet take a "sim" to a question; the bridge's package (BL2b) sets it True with the
dispatcher that can (the kind `plan-confirm` of runtime/messaging_turn.py), and dropped the S20 verb lists of the vet of decision numbers (now `turn_gate.number_believed`) in the same change. With it False `needed` is False (nothing is asked), which a test may use.

Privacy: the plan lives in memory for at most PLAN_TTL seconds, in the store of runtime/pending_items.py; `said` and the person's spans are in it and nowhere else. Nothing here logs,
prints or writes them; `repr` of an item shows its kind and id only. Standard library only. Runs on Python 3.9: python3 runtime/plan_confirm.py --help
"""
from __future__ import annotations

import contextlib
import datetime
import hashlib
import hmac
import importlib
import os
import secrets
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import card_words  # noqa: E402
import command_words  # noqa: E402
import interpreter  # noqa: E402
import natural  # noqa: E402
import natural_writes  # noqa: E402
import operations  # noqa: E402
import ops_items  # noqa: E402
import pending_items  # noqa: E402
import phrases  # noqa: E402
import registry  # noqa: E402
import snapshot_text  # noqa: E402

ACTIVE = True       # the switch between BL2a and BL2b (see the module's text): on since BL2b; a test may set it False with monkeypatch
PLAN_TTL = 600      # seconds a plan waits for its OK: the lifetime of a write draft and of a card list (ops_natural.DRAFT_TTL, messaging_bridge.LIST_SECONDS)
VALUE_MAX = 80      # characters of one value of the person's words in the sentence
ALWAYS = registry.always()      # derived (CB-0): the served reads whose cost is a model call or whose privacy is off-host: `research` and `ask` while the catalog is at version 1
ACTS = ("cancel", "stop-task", "retry", "routine-pause", "attachment-add", "attachment-discard", "reject", "release")
NOT_ASKED = ("commands",)
NUMBER = {"cancel": "request_id", "stop-task": "task_id", "retry": "task_id", "routine-pause": "routine_id", "attachment-add": "attachment_id",
          "attachment-discard": "attachment_id", "reject": "pending_id", "release": "pending_id"}      # the parameter that names the act's object
SENTENCES = {      # the phrase key of each operation's sentence; the ones that take a number or a value are handled in `understood`
    "status": "UNDERSTOOD_STATUS", "progress": "UNDERSTOOD_PROGRESS", "pending": "UNDERSTOOD_PENDING", "task": "UNDERSTOOD_TASK", "agents": "UNDERSTOOD_AGENTS",
    "skills": "UNDERSTOOD_SKILLS", "costs": "UNDERSTOOD_COSTS", "artifacts": "UNDERSTOOD_ARTIFACTS", "artifact": "UNDERSTOOD_ARTIFACT", "instructions": "UNDERSTOOD_INSTRUCTIONS",
    "routines": "UNDERSTOOD_ROUTINES", "sources": "UNDERSTOOD_SOURCES", "attachments": "UNDERSTOOD_ATTACHMENTS", "reminders": "UNDERSTOOD_REMINDERS", "flows": "UNDERSTOOD_FLOWS",
    "flow-check": "UNDERSTOOD_FLOW_CHECK", "connections": "UNDERSTOOD_CONNECTIONS", "items": "UNDERSTOOD_ITEMS", "file-read": "UNDERSTOOD_FILE_READ", "file-ask": "UNDERSTOOD_FILE_ASK", "research": "UNDERSTOOD_RESEARCH",
    "mail-read": "UNDERSTOOD_MAIL_READ_N", "mail-ask": "UNDERSTOOD_MAIL_ASK", "todo-list": "UNDERSTOOD_TODO_LIST", "ask": "UNDERSTOOD_ASK", "cancel": "UNDERSTOOD_CANCEL", "stop-task": "UNDERSTOOD_STOP_TASK", "retry": "UNDERSTOOD_RETRY", "routine-pause": "UNDERSTOOD_ROUTINE_PAUSE",
    "attachment-add": "UNDERSTOOD_ATTACHMENT_ADD", "attachment-discard": "UNDERSTOOD_ATTACHMENT_DISCARD", "reject": "UNDERSTOOD_REJECT", "release": "UNDERSTOOD_RELEASE"}
ALL_VALUE = "*"      # the value of the last option of the account question (every account: no `source` in the call)
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")      # the English abbreviation the operations layer writes (phrases.localize_dates turns it into the language's)

# The stop words of a research that is running: the closed lists, and `stop_form`, live in runtime/command_words.py (a pure reading of one line, which the messaging bridge may import: the layer map
# allows it that module and not this one) and are named here, where BL2a's interface has them. The research acknowledgement tells the person to send 'Pare' (pt-BR) or 'Stop' (the other languages): a
# test of the package that owns that text holds its word to be in the list of its language, so a word of the lists is struck only with that text.
STOP_WORDS = command_words.STOP_WORDS
stop_form = command_words.stop_form


def _ops_natural():
    return importlib.import_module("ops_natural")


def needed(ctx: dict, name: str, channel, sender, confirmed: bool) -> bool:
    """Whether the call `name` asks "Posso?" first (see the module's text). False while ACTIVE is False, off a messaging app, for a call already confirmed and for an operation with no
    sentence; True for ALWAYS and ACTS; for a read of the table (class R, not NOT_ASKED) unless the sender holds `confirm-reads-off`."""
    if not ACTIVE or channel != "messaging" or confirmed or name not in SENTENCES:
        return False
    if name in ALWAYS + ACTS:
        return True
    if natural.class_of(name) != "R" or name in NOT_ASKED:
        return False
    return not operations.holds("confirm-reads-off", "messaging", ctx["cfg"]["channels"], sender)


def incomplete(name: str, args: dict) -> bool:
    """Whether the call lacks what its sentence is about: the number of an act or of a task (the line's own answer is the sentence that asks for it), or the question of a search."""
    if name in NUMBER or name == "task":
        return args.get(NUMBER.get(name, "task_id")) is None
    if name in ("mail-read", "mail-ask"):      # CB-3: no number, no words and no day: the reply asks which message (a sentence of its own), not "Shall I go ahead?"
        return not (args.get("number") is not None or any(isinstance(args.get(key), str) and args[key].strip() for key in ("match", "day")))
    if name == "file-ask":      # FA-1: no name of a file: the line is asked again, not "Shall I go ahead?" about nothing
        return not (isinstance(args.get("file"), str) and args["file"].strip())
    return name == "research" and not (isinstance(args.get("question"), str) and args["question"].strip())


def _key(project: str, sender) -> tuple:
    return (_ops_natural().project_key(project), "messaging", sender or "")


def plan_sha256(project_key: str, sender, name: str, args: dict, when, routed, said: str, choices=None, done=None) -> str:
    """The hash a plan is bound to: the operation, its arguments, the sender, the project and the line (hashed, so the line is never in the document). A plan that asks for an account also
    binds the values of its options, in order; a plan that reads how the person's cards ended (`done`, ANY-QUESTION) binds its question; a plain plan's hash carries neither key at all."""
    return hashlib.sha256(interpreter.canonical({"v": 1, "project": project_key, "sender": sender or "", "op": name, "args": args, "when": when, "routed": bool(routed),
                                                 "said": hashlib.sha256(said.encode("utf-8")).hexdigest(), **({"choices": [c["value"] for c in choices]} if choices else {}),
                                                 **({"question_done": done} if done is not None else {})})).hexdigest()


def _clip(value) -> str:
    """One value of the person's own words for the sentence: on one line, at most VALUE_MAX characters. A value is never a model's text: it is a span `natural` checked in the line."""
    return snapshot_text.one_line(value if isinstance(value, str) else str(value), VALUE_MAX)


def _number(value) -> str:
    return str(int(value)) if isinstance(value, int) and not isinstance(value, bool) else "?"


def _day(ctx: dict, said: str, args=None) -> str:
    """The day (or week) a list of items is asked for, written as the operations layer writes a date (`Wed 28/10/2026`), or "" for no range. The range is the call's own (`args`, BL5B:
    a corrected list may keep the range of the plan it corrects) when it has one, else the line's (`said` is "" for a list of e-mails, issue 1382: `items_args` has already read its days, without the words of its target, so they are the call's own or none)."""
    found = args if isinstance(args, dict) and args.get("first") and args.get("last") else ops_items._line_args(said, _ops_natural()._clock())
    if "first" not in found:
        return ""
    days = [datetime.date.fromisoformat(found[key]) for key in ("first", "last")]
    written = [f"{WEEKDAYS[d.weekday()]} {d.strftime('%d/%m/%Y')}" for d in days]
    return written[0] if written[0] == written[1] else f"{written[0]}–{written[1]}"


def understood(ctx: dict, name: str, args: dict, said: str) -> str:
    """The `{what}` piece of the sentence for the typed call, rendered by code in the project's language (limit L65). Values are the person's own words or numbers: a span is cut to one
    line of at most VALUE_MAX characters; a number is `#<n>` by the phrase. A project in es, fr, de or it gets the English sentence with the values quoted (the phrase table's fallback)."""
    cfg = ctx["cfg"]
    t = lambda key, **fields: phrases.text(key, cfg, **fields)  # noqa: E731
    key = SENTENCES[name]
    if name in NUMBER_OF and args.get(NUMBER_OF[name][0]) is not None:
        return t(NUMBER_OF[name][1], id=_number(args[NUMBER_OF[name][0]]))
    if name == "task":
        return t(key, id=_number(args.get("task_id")))
    if name in NUMBER:
        return t(key, id=_number(args.get(NUMBER[name])))
    if name in ("progress", "costs"):
        return t(key) + (t("UNDERSTOOD_SINCE", since=_clip(args["since"])) if args.get("since") else "")
    if name == "artifact":
        return t(key, path=_clip(args.get("path") or "")) if args.get("path") else t("UNDERSTOOD_ARTIFACTS")
    if name == "flow-check":
        return t(key, flow=_clip(args.get("flow") or "")) if args.get("flow") else t("UNDERSTOOD_FLOWS")
    if name == "file-read":
        return t(key, file=_clip(args.get("file") or ""))
    if name == "file-ask":      # FA-1: the name of the file (a span of the person's line) and the cap of the run, as for a research
        cap = ((ctx.get("cfg") or {}).get("file_ask") or {}).get("max_cost_usd")
        return t(key, file=_clip(args.get("file") or ""), cap=phrases.decimal(f"{float(cap):.2f}", cfg) if isinstance(cap, (int, float)) else "?")
    if name == "mail-ask":      # MAIL-SUMMARY: the number, or the words and the day of the person's own line, and the cap of the run; `summary`: the line asked to see the text and the sender may only have it read
        words, day = _clip(args.get("match") or ""), _clip(args.get("day") or "")
        which = t("MA_WHICH_N", n=_number(args["number"])) if args.get("number") is not None else t("MA_WHICH_WORDS_DAY", words=words, day=day) if words and day else t("MA_WHICH_WORDS", words=words) if words else t("MA_WHICH_DAY", day=day)
        cap = ((ctx.get("cfg") or {}).get("file_ask") or {}).get("max_cost_usd")
        return t("UNDERSTOOD_MAIL_SUMMARY" if args.get("summary") else key, which=which, cap=phrases.decimal(f"{float(cap):.2f}", cfg) if isinstance(cap, (int, float)) else "?")
    if name == "mail-read":      # CB-3: the number, or the words and the day of the person's own line (a span `natural` checked), never a word of the message
        words, day = _clip(args.get("match") or ""), _clip(args.get("day") or "")
        if args.get("number") is not None:
            return t("UNDERSTOOD_MAIL_READ_N", n=_number(args["number"]))
        return t("UNDERSTOOD_MAIL_READ_WORDS_DAY", words=words, day=day) if words and day else t("UNDERSTOOD_MAIL_READ_WORDS", words=words) if words else t("UNDERSTOOD_MAIL_READ_DAY", day=day)
    if name == "research":
        cap = ((ctx.get("cfg") or {}).get("research") or {}).get("max_cost_usd")
        return t(key, question=_clip(args.get("question") or ""), cap=phrases.decimal(f"{float(cap):.2f}", cfg) if isinstance(cap, (int, float)) else "?")
    if name == "items":
        kind = args.get("kind") or natural_writes.items_kind(said)      # BL5B: the call's own kind (a corrected list keeps the old plan's), else the line's
        words = " ".join(w for w in (args.get("match") or []) if isinstance(w, str))      # CB-1: the words code read from the person's target (a list of none says nothing: the reply says so)
        key = {"mail": "UNDERSTOOD_ITEMS_MAIL_MATCH" if words else "UNDERSTOOD_ITEMS_MAIL", "calendar": "UNDERSTOOD_ITEMS_CALENDAR_MATCH" if words else "UNDERSTOOD_ITEMS_CALENDAR"}.get(kind, "UNDERSTOOD_ITEMS")
        sentence = t(key, words=_clip(words))
        day = _day(ctx, "" if kind == "mail" else said, args)
        return sentence + (" " + t("UNDERSTOOD_ITEMS_UNREAD") if args.get("unread") is True and kind == "mail" else "") + (phrases.localize_dates(t("UNDERSTOOD_ON_DAY", day=day), cfg) if day else "")
    return t(key)


NUMBER_OF = {"pending": ("pending_id", "UNDERSTOOD_PENDING_ONE"), "routines": ("routine_id", "UNDERSTOOD_ROUTINE_ONE")}      # the reads that take an optional number


def ask(project: str, ctx: dict, name: str, args: dict, said: str, sender, extras: dict, *, when=None, routed: bool = False, words=None, choices=None, named=None, question_done=None) -> str:
    """Keep the plan of this call for this sender (replacing their live plan) and return the question: "I understood: <what>. Shall I go ahead?". `extras["plan_confirm"]` is
    {item, sha256, op} for the bridge's question; `extras["stored"]` is what the conversation keeps instead of the question (a neutral word). With `choices` (the account question of a list
    of mail, from `ops_items.account_choices`: [{value, label, words}], the last one `ALL_VALUE`) the question is "I understood: <what>. Which account? <names> or all." in place of "Shall
    I go ahead?", the options are part of the plan's hash, `extras["plan_confirm"]` also carries their labels, and the person's choice is the OK of the plan (`take`). `named` is the piece
    ("from Outlook") that says which account a call that names one is about. `question_done` ({"op": op or None}, ANY-QUESTION) marks the plan of a question about how the person's cards ended: the sentence says so
    and the question is part of the plan's hash, so only the person's own OK reads the list."""
    cfg = ctx["cfg"]
    key = _key(project, sender)
    kept = dict(args)
    spans = {slot: value for slot, value in (words or {}).items() if isinstance(slot, str) and isinstance(value, str)}
    # A correction may inherit a span of the person's earlier words ("no, for tomorrow" keeps the question of the search): the call checks its span against the line it runs with, so
    # the plan's line is the person's line followed by those earlier words of theirs that the line does not hold. Nothing else is added to it, and the hash binds it.
    carried = [value for value in spans.values() if natural.normal(value) not in natural.normal(said)]
    bound = said + "".join(" " + value for value in carried)
    state = {"op": name, "args": kept, "when": when, "routed": bool(routed), "said": bound, "words": spans, "sha256": None}
    if question_done is not None:
        state["question_done"] = question_done
    head = phrases.text("PLAN_HEAD", cfg, what=phrases.text("UNDERSTOOD_DONE", cfg) if question_done is not None else understood(ctx, name, args, said) + (" " + named if named else ""))
    if choices:
        state["choices"] = list(choices)
        state["language"] = cfg.get("language")      # the leads a line may carry before a name depend on it (`choice_of`)
        state["question"] = head + " " + phrases.text("PLAN_ASK_ACCOUNT", cfg, names=", ".join(c["label"] for c in choices[:-1]), all=choices[-1]["label"].lower())
    state["sha256"] = plan_sha256(key[0], sender, name, kept, when, routed, bound, choices, question_done)
    question = state["question"] if choices else head + " " + phrases.text("PLAN_ASK", cfg)
    item = _keep(key, state, question, {(extras.get("moment") or {}).get("line") or _line_digest(said)})
    extras["plan_confirm"] = {"item": item["id"], "sha256": state["sha256"], "op": name, **({"again": True} if item["again"] else {}), **({"choices": [c["label"] for c in choices]} if choices else {})}
    extras["stored"] = phrases.text("PLAN_STORED", cfg)
    return question


def _keep(key: tuple, state: dict, question: str, lines: set) -> dict:
    """Keep the plan of `state`, asked with `question`, and return its item. The very same call asked again (a line the platform delivered twice) is one plan, which both questions name and which runs
    once; it is another asking of it (`asked`), which a line that came before it neither answers nor ends. `lines`: the digests of the lines it was asked for, never a word of them."""
    item = pending_items.new_item("plan-confirm", *key, state=state)
    item.update(asked=secrets.token_hex(8), question=question, lines=set(lines), again=False, shown=None)      # `again`: the plan was asked before, so a question that cannot be sent now drops nothing

    def same(old):
        if _age(old) >= PLAN_TTL or old["state"]["sha256"] != state["sha256"]:
            return False
        item["lines"] |= old.get("lines", set())
        item["again"] = True
        item["shown"] = old.get("shown")
        return True
    pending_items.put_over(item, same)
    return item


def _age(item: dict) -> float:
    return pending_items.clock() - item["asked_at"]


def live(project: str, sender):
    """The sender's live plan (an item of kind `plan-confirm` younger than PLAN_TTL), or None."""
    item = pending_items.find(_key(project, sender), "plan-confirm")
    return item if item is not None and _age(item) < PLAN_TTL else None


def _line_digest(line) -> str:
    return hashlib.sha256(" ".join(str(line).split()).encode("utf-8")).hexdigest()


def arrive(project: str, sender, line: str) -> dict:
    """What a line of this sender finds when it arrives (LINE-ONCE-2): {"token", "plan": the id of their live plan or None, "asked": which asking of it, "shown": when its question went out, or None,
    "line": the line's digest, "same": whether that plan was asked for this very line}. The plan is closed from now on: no OK takes it, whether the line is read at once or waits, until `settle` says what the line did to it. Holds no word of
    the line. A crash loses the plan and the moment together."""
    moment = {"token": secrets.token_hex(8), "plan": None, "asked": None, "shown": None, "line": _line_digest(line), "same": False}
    item = pending_items.close(_key(project, sender), "plan-confirm", moment["token"])
    if item is not None and _age(item) < PLAN_TTL:
        moment.update(plan=item["id"], asked=item["asked"], shown=item["shown"], same=moment["line"] in item["lines"])
    return moment


def seen(project: str, sender, moment=None):
    """The plan a line may act on: the one that was live when it arrived, if it still is, never a newer one, nor a newer asking of the same. Without a moment, the live plan."""
    item = live(project, sender)
    return item if moment is None or (item is not None and item["id"] == moment["plan"] and item["asked"] == moment["asked"]) else None


def own(project: str, sender, moment):
    """The live plan when it was asked for the very line of `moment`, before that line came or since (two deliveries that arrived together), else None."""
    item = live(project, sender)
    return item if moment is not None and item is not None and moment["line"] in item["lines"] else None


def settle(moment, keep: bool = False) -> bool:
    """What the line of `moment` did to the plan it found, said once: with `keep` the line lets it go, and it is open again when no other line of the sender holds it; else the plan ends, by its id. A
    line that is the plan's own, delivered twice, ends nothing, and neither does a line that came before the question was asked again. True when this call ended a plan. A second call does nothing."""
    if not moment or moment["plan"] is None:
        return False
    ended = pending_items.release(moment["plan"], moment["token"], lambda item: item["asked"] == moment["asked"] and not keep and not moment["same"])
    if ended:
        moment["ended"] = True      # the person is told by the first reply that has to say it (`tell`)
    return ended


def tell(moment) -> bool:
    """Whether the person has yet to be told that this line ended their plan; True once."""
    return bool(moment and moment.pop("ended", False))


@contextlib.contextmanager
def settled(moment, extras: dict):
    """The plan that waited when the line arrived is settled when the block that reads the line ends, whatever ends it: a line that raises ends it, one that returns ends it unless a row kept it
    (`extras["plan_keep"]`)."""
    try:
        yield
    except BaseException:
        settle(moment)
        raise
    settle(moment, keep=bool(extras.get("plan_keep")))


def line_settled(moment, keep: bool = False) -> None:
    """The bridge is done with a line that `say` did not read: with `keep` the plan that waited when it came is open again, else it ends. Nothing for a line settled before. Not an operation of the table."""
    settle(moment, keep)


def line_ended(moment) -> bool:
    """`line_settled` for a line that waits, is refused or is lost; whether the person has to be told now that their older question no longer waits (once for each line). Not an operation of the table."""
    settle(moment)
    return tell(moment)


def shown(project: str, sender, item: str, at: float) -> None:
    """The bridge sent the question of the plan `item` at the moment `at` (its wall clock); the first question counts. Not an operation of the table."""
    found = live(project, sender)
    if found is not None and found["id"] == item and found["shown"] is None:
        found["shown"] = at


def unseen(moment) -> bool:
    """Whether the line came before the question of the plan it found had gone out: a no in it was said to something else."""
    return bool(moment and moment.get("unseen"))


def accept(project: str, sender, plan_ok: dict):
    """Mark the live plan `plan_ok` names for this OK, before its job starts, and return the OK's token (`take` reads it as `plan_ok["accepted"]`): a line that comes from now on takes nothing from it.
    None when the plan is gone, or closed by a line that came first. Not an operation of the table."""
    item, token = live(project, sender), secrets.token_hex(8)
    return token if item is not None and item["id"] == plan_ok.get("item") and pending_items.accept(item["id"], token) else None


def give_back(plan_ok) -> None:
    """The OK is over: when it took nothing, its mark goes (`pending_items.give_back`). Not an operation of the table."""
    if isinstance(plan_ok, dict) and plan_ok.get("accepted"):
        pending_items.give_back(plan_ok["item"], plan_ok["accepted"])


def reading(project: str, sender, plan_ok) -> bool:
    """Whether the plan `plan_ok` names is live and closed: a newer line of the sender is being read, so its OK is not taken now."""
    item = live(project, sender)
    return item is not None and isinstance(plan_ok, dict) and plan_ok.get("item") == item["id"] and bool(item.get("closed"))


def take(project: str, sender, plan_ok):
    """Pop the sender's live plan when `plan_ok` ({"item", "sha256"}, and "choice" for a question that asks for an account) names its id AND the hash the plan's own state gives now; else None
    and nothing is popped. A plan whose state changed since the question was drawn no longer has the hash the question carries. The "choice" is the index of one of the plan's options: a question
    with options takes none other, and a plan without options takes no choice at all."""
    if not isinstance(plan_ok, dict):
        return None
    item = pending_items.accepted(_key(project, sender), plan_ok.get("item"), plan_ok.get("accepted")) or live(project, sender)
    if item is None or plan_ok.get("item") != item["id"] or _age(item) >= PLAN_TTL:
        return None
    s = item["state"]
    choices, picked = s.get("choices"), plan_ok.get("choice")
    if (choices and (type(picked) is not int or not 0 <= picked < len(choices))) or (not choices and picked is not None):
        return None      # a question that asks for an account is answered by one of its options, and any other plan by none: nothing is popped
    want = plan_sha256(_key(project, sender)[0], sender, s["op"], s["args"], s["when"], s["routed"], s["said"], choices, s.get("question_done"))
    given = plan_ok.get("sha256")
    if not isinstance(given, str) or not hmac.compare_digest(given, want) or not hmac.compare_digest(s["sha256"], want):
        return None
    return pending_items.pop_open(item["id"], plan_ok.get("accepted"))      # LINE-ONCE-2: a plan that a newer line of the sender closed is taken by no OK given after it


def drop(project: str, sender, item=None, once: bool = False) -> bool:
    """Forget the sender's plan (a no); True when one was there. With `item` (an id), that plan and no other: the one the no was said to. `once`: only while it was asked once (a question that could not
    be sent does not take the plan that a second question shows)."""
    return bool(pending_items.drop_key(_key(project, sender), "plan-confirm", item, (lambda kept: not kept.get("again")) if once else None))


def choice_of(item: dict, said: str):
    """The index (from 0) of the option of an account question that a whole line names by a closed word, else None (also for a plan with no options). Pure over the plan: a number, the name or a
    service word of one option, with at most one small lead word before it ("o outlook"), the forms of runtime/list_pick.py ("o segundo", "a ultima", "o do outlook"), or a word that names every
    account (`command_words.ALL_ACCOUNTS`), which is the last option. A line in question form ("gmail?", "todas?") is no answer: it asks, and goes to the model as any free line. A yes word names no option."""
    choices = (item.get("state") or {}).get("choices")
    if not choices or not isinstance(said, str) or card_words.question_form(said):
        return None
    word = natural.normal(said)
    if word in command_words.ALL_ACCOUNTS:      # first: "os dois" would lose its "os" below and name nothing
        return len(choices) - 1
    parts = word.split()
    only = command_words.ACCOUNT_LEADS_BY_LANGUAGE.get(item["state"].get("language"), frozenset())      # a lead of this project's language alone ("no" in Portuguese)
    if len(parts) == 2 and parts[0] in command_words.ACCOUNT_LEADS | only:
        if parts[1] in command_words.ALL_ACCOUNTS:      # "de todas"; but "no todas" names nothing
            return None if parts[0] in only else len(choices) - 1
        word = parts[1]
    options = [{"value": n, "label": c["label"], "words": c.get("words") or []} for n, c in enumerate(choices, 1)]      # numbered from 1: the value 0 would be a key the line "0" names
    found = _ops_natural()._writes()._option({"options": options, "multi": False, "need": "account"}, word)
    return None if found is None else found - 1


def args_chosen(state: dict, index: int) -> dict:
    """The arguments of a plan's call for the option at `index`: the plan's own with that source, or the plan's own unchanged for the last option (every account)."""
    value = state["choices"][index]["value"]
    return dict(state["args"]) if value == ALL_VALUE else {**state["args"], "source": value}


def choice_item(item: dict):
    """The typed frame's `choice` item of a plan that asks for an account, without its id (the options are numbered 1 to their count; their names come with the frame's configuration, `option_names`);
    None for any other plan."""
    choices = item["state"].get("choices")
    if not choices:
        return None
    return {"kind": "choice", "need": "option", "op": item["state"]["op"], "options": len(choices), "age_s": int(max(0, _age(item))), "values": [{"n": n} for n in range(1, len(choices) + 1)]}


def option_names(item) -> dict:
    """{"1": name, ...}: the plain names of the options of a plan that asks for an account, as the typed frame is built with them; {} for any other plan or none."""
    return {str(n): c["label"] for n, c in enumerate(((item or {}).get("state") or {}).get("choices") or [], 1)}


def restate(project: str, ctx: dict, item: dict, option: int, sender, extras: dict) -> str:
    """The question of a NEW plan for a free answer a model read as option number `option` (from 1; the interpreter checked it against the frame): the sender's plan with that account named
    ("I understood: list your e-mails from Outlook. Shall I go ahead?"), kept in place of the one that asked. A model's reading runs nothing: the person's own yes does (`take`)."""
    state, cfg = item["state"], ctx["cfg"]
    chosen = state["choices"][option - 1]
    named = phrases.text("UNDERSTOOD_ALL_ACCOUNTS", cfg) if chosen["value"] == ALL_VALUE else phrases.text("UNDERSTOOD_FROM_ACCOUNT", cfg, name=chosen["label"])
    return ask(project, ctx, state["op"], args_chosen(state, option - 1), state["said"], sender, extras, when=state["when"], routed=state["routed"], words=state["words"], named=named)


def again(item: dict, ctx: dict, extras: dict) -> str:
    """The question of the plan that asks for an account, again, for the bridge to send with its buttons: the plan stays as it is (same item, same hash) and nothing is read."""
    state = item["state"]
    extras["plan_keep"] = True
    extras["plan_confirm"] = {"item": item["id"], "sha256": state["sha256"], "op": state["op"], "again": True, "choices": [c["label"] for c in state["choices"]]}
    extras["stored"] = phrases.text("PLAN_STORED", ctx["cfg"])
    return state["question"]


def repeat(project: str, ctx: dict, item: dict, sender, extras: dict) -> str:
    """The question of a live plan, again, for the line it was asked for (the platform delivered the line twice): the same plan, asked once more, and no model reads the line."""
    state = item["state"]
    kept = _keep(_key(project, sender), state, item["question"], item["lines"])
    extras["plan_confirm"] = {"item": kept["id"], "sha256": state["sha256"], "op": state["op"], "again": True, **({"choices": [c["label"] for c in state["choices"]]} if state.get("choices") else {})}
    extras["stored"] = phrases.text("PLAN_STORED", ctx["cfg"])
    return item["question"]


def frame_parts(item: dict) -> tuple:
    """(the typed frame's item without its id, `last`) for a live plan: the operation and the age, and, for `last`, the person's own words of the plan (runtime/interpreter.py
    `typed_frame` reads `own_words`)."""
    age = int(max(0, _age(item)))
    return ({"kind": "plan-confirm", "need": "confirm", "op": item["state"]["op"], "age_s": age},
            {"op": item["state"]["op"], "own_words": item["state"]["words"], "age_s": age})


def main(argv=None) -> int:
    print(__doc__.strip(), file=sys.stdout if (argv or sys.argv[1:]) in (["--help"], ["-h"]) else sys.stderr)
    return 0 if (argv or sys.argv[1:]) in (["--help"], ["-h"]) else 2


if __name__ == "__main__":
    sys.exit(main())
