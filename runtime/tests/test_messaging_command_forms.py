"""#1435: the forms a typed command is read in. Capital letters in the command word, any blank before the arguments (a line break and a no-break space included) and, on a
messaging app only, `@name` on the command word, alone or together, are the plain command (runtime/typed_command.py), with its rights and no more.

Over the real messaging bridge, the real operations layer and the stand-in model of test_commands_in_words.py, in both languages; the typed approvals over the stand-in
operations object of test_messaging.py. No network, no model. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_messaging_command_forms.py
"""
from __future__ import annotations

import pytest

import phrase_kit as pk
import standin_tree as st
from closed_heads import closed_heads  # noqa: F401
from test_ask import accept
from test_commands_in_words import OTHER, OWNER, BARE, PROFILES2, SENDERS2, docs, rig, world  # noqa: F401
from test_file_read import drives  # noqa: F401
from test_messaging import PLAN_HASH, SENDER, decision, world as bridge_world  # noqa: F401
from test_messaging_brake_leg import deliver, hold_agent, until
from test_messaging_brake_typed import COMMANDS, UNLISTED, operations_recorded, said, texts

ops = st.load("ops")
phrases = st.load("phrases")

LINE_TAKES = 15.0
KEYS = {"cancel": "CMD_CANCELLED", "stop-task": "CMD_TASK_STOPPED", "retry": "CMD_TASK_RETRY"}


def forms(command: str, rest: str = "5") -> dict:
    """The forms of `/<command> <rest>` that a messaging app reads as it."""
    shout, mixed = command.upper(), command.title()
    return {"capitals": f"/{shout} {rest}", "this bot": f"/{command}@my_bot {rest}", "another bot": f"/{command}@other_bot {rest}",
            "line break": f"/{command}\n{rest}", "no-break space": f"/{command}\u00a0{rest}", "all together": f"/{mixed}@My_Bot\u00a0\n {rest}",
            "in quotes": f'"/{shout}@b {rest}"'}


def settled(rig) -> bool:
    return all(not t.is_alive() for t in rig.bridge.threads)


def answers(rig, line, who=OWNER) -> list:
    """What the sender is sent for one line while the agent is free."""
    before = len(texts(rig, who))
    deliver(rig, line, who)
    assert until(lambda: len(texts(rig, who)) > before and settled(rig), LINE_TAKES), (line, texts(rig, who))
    return texts(rig, who)[before:]


def policies(rig, **profiles) -> None:
    """The project's file written and accepted again with these profiles changed."""
    accept(rig.world["path"], policies={**PROFILES2, **profiles}, messaging={"senders": SENDERS2}, **({} if rig.language == "en" else {"language": "pt-BR"}))


# --- 1: each brake, in each form ----------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("command", COMMANDS)
def test_a_brake_in_any_form_runs_while_the_agent_holds_the_slot(rig, monkeypatch, command):
    calls = operations_recorded(monkeypatch)
    let_go = hold_agent(rig)
    try:
        for count, (form, line) in enumerate(forms(command).items(), start=1):
            deliver(rig, line)
            assert until(lambda: said(rig, KEYS[command], n=5) == count, LINE_TAKES), (form, texts(rig)[count - 1:])
            assert calls == [(COMMANDS[command], 5)] * count and len(texts(rig)) == count, form
            assert rig.bridge.exclusive and not rig.asked and not rig.bridge.waiting, form
    finally:
        let_go()


@pytest.mark.parametrize("command", COMMANDS)
def test_a_brake_in_any_form_runs_with_the_agent_free(rig, monkeypatch, command):
    calls = operations_recorded(monkeypatch)
    plain = answers(rig, f"/{command} 5")
    assert plain == [phrases.text(KEYS[command], {"language": rig.language}, n=5)]
    for count, (form, line) in enumerate(forms(command).items(), start=2):
        assert answers(rig, line) == plain, form
        assert calls == [(COMMANDS[command], 5)] * count and not rig.asked, form


# --- 2: the other commands with the agent free, and /ask's own right ------------------------------------------------------------------------------------------


def reads_recorded(monkeypatch) -> list:
    calls = []

    def status(project, channel=None, sender=None):
        calls.append(("status", sender))
        return {"invented": 1}

    def ask(project, text, channel=None, sender=None):
        calls.append(("ask", text, sender))
        return {"reply": "an invented answer", "run_id": None}
    monkeypatch.setattr(ops, "status", status)
    monkeypatch.setattr(ops, "ask", ask)
    return calls


def test_status_and_ask_in_a_form_answer_as_the_plain_form(rig, monkeypatch):
    calls = reads_recorded(monkeypatch)
    for plain, form in (("/status", "/STATUS"), ("/status", "/Status@b"), ("/ask when is it", "/ASK@b\nwhen is it")):
        calls.clear()
        first = answers(rig, plain)
        assert answers(rig, form) == first, form
        assert len(calls) == 2 and calls[0] == calls[1], (form, calls)


def test_ask_in_a_form_needs_the_group_ask_and_not_talk(rig, monkeypatch):
    calls = reads_recorded(monkeypatch)
    policies(rig, bare=["read", "ask"])
    assert answers(rig, "/ASK when is it", BARE) == answers(rig, "/ask when is it", BARE) == ["an invented answer"]
    assert len(calls) == 2 and calls[0] == calls[1]
    policies(rig, bare=["read", "talk"])
    calls.clear()
    refused = answers(rig, "/ask when is it", BARE)
    assert answers(rig, "/ASK@b\u00a0when is it", BARE) == refused == [rig.say_for["refusal"]] and calls == []


# --- 4: what takes the slot is still refused or kept while the agent works -------------------------------------------------------------------------------------


@pytest.mark.parametrize("line", ["/status", "/STATUS", "/progress"])
def test_a_command_that_is_no_brake_still_gets_still_working(rig, monkeypatch, line):
    calls = operations_recorded(monkeypatch)
    let_go = hold_agent(rig)
    try:
        deliver(rig, line)
        assert until(lambda: said(rig, "STILL_WORKING") == 1), texts(rig)
        assert len(texts(rig)) == 1 and calls == [] and not rig.bridge.waiting
    finally:
        let_go()


@pytest.mark.parametrize("line", ["/NEW an invented idea", "/ask@b when is it"])
def test_new_and_ask_with_their_text_are_still_kept_while_the_agent_works(rig, line):
    let_go = hold_agent(rig)
    try:
        deliver(rig, line)
        assert until(lambda: len(rig.bridge.waiting) == 1), texts(rig)
        rig.bridge.waiting = []
    finally:
        let_go()


# --- 5: the rights are the plain form's ---------------------------------------------------------------------------------------------------------------------


def lines_of(command: str) -> dict:
    return {"plain": f"/{command} 5", **forms(command)}


@pytest.mark.parametrize("command", COMMANDS)
def test_a_form_from_a_sender_without_the_right_is_refused_or_gets_nothing(rig, monkeypatch, command):
    calls = operations_recorded(monkeypatch)
    let_go = hold_agent(rig)
    try:
        for count, (form, line) in enumerate(lines_of(command).items(), start=1):
            deliver(rig, line, UNLISTED)
            rig.bridge.handle({"update_id": 2, "sender": OWNER, "chat": "a-group", "private": False, "text": line, "action": None, "action_ref": None, "reply_to": None})
            deliver(rig, line, BARE)
            assert until(lambda: len(texts(rig, BARE)) == count), (form, texts(rig, BARE))
            assert texts(rig, BARE)[-1] == rig.say_for["refusal"], form
            assert texts(rig, UNLISTED) == [] and texts(rig, "a-group") == [] and texts(rig, OWNER) == [], form
        assert calls == []
    finally:
        let_go()


@pytest.mark.parametrize("command", COMMANDS)
def test_a_forwarded_form_is_never_acted_on(rig, monkeypatch, command):
    calls = operations_recorded(monkeypatch)
    for count, (form, line) in enumerate(lines_of(command).items(), start=1):
        rig.bridge.handle({"update_id": 1, "sender": OWNER, "chat": OWNER, "private": True, "text": line, "action": None, "action_ref": None, "reply_to": None, "forwarded": True})
        assert until(lambda: said(rig, "FWD_NOT_A_REQUEST") == count and settled(rig)), (form, texts(rig))
        assert len(texts(rig)) == count and calls == [], form


@pytest.mark.parametrize("channel", ["page", "mcp", "terminal"])
def test_off_a_messaging_app_capitals_and_blanks_are_the_plain_command_and_a_bot_name_is_not(rig, monkeypatch, channel):
    calls = operations_recorded(monkeypatch)
    path = rig.project["path"]
    plain = ops.say(path, "/cancel 5", channel=channel)["reply"]
    before = list(calls)
    for line in ("/CANCEL 5", "/Cancel\n5", "/cancel\u00a05"):
        calls.clear()
        assert ops.say(path, line, channel=channel)["reply"] == plain and calls == before, line
    calls.clear()
    assert ops.say(path, "/cancel@b 5", channel=channel)["reply"] != plain and calls == []


# --- 6: typed approvals in the forms -------------------------------------------------------------------------------------------------------------------------


def approve_forms(number: int, digest: str) -> list:
    return [f"/APPROVE {number} {digest}", f"/approve@b\n{number} {digest}", f"/Approve@My_Bot\u00a0{number}\u00a0{digest}"]


def test_a_typed_approve_in_a_form_is_bound_to_the_card_and_its_hash_as_the_plain_one(bridge_world):
    w = bridge_world
    w.items[1] = decision("plan", 1)
    w.items[7] = decision("effect", 7, title="Pull request", payload_sha256="e" * 64)
    w.bridge.tick()
    w.fake.answers["approve"] = {"approved": True}

    def outcome(line):
        calls, sent = len(w.calls("approve")), len(w.texts())
        w.say(line)
        assert len(w.texts()) == sent + 1, (line, w.texts()[sent:])
        return [c[2] for c in w.calls("approve")[calls:]], w.texts()[-1]

    right = outcome(f"/approve 1 {PLAN_HASH}")
    assert right[0] == [{"pending_id": 1, "sha256": PLAN_HASH, "channel": "messaging"}]
    wrong = outcome(f"/approve 1 {'0' * 64}")
    assert wrong[0] == [] and pk.said(wrong[1], "WRONG_HASH", None)
    effect = outcome(f"/approve 7 {'e' * 64}")
    assert effect[0] == [] and effect == outcome("/approve 7")
    for plain, number, digest in ((right, 1, PLAN_HASH), (wrong, 1, "0" * 64), (effect, 7, "e" * 64)):
        for line in approve_forms(number, digest):
            assert outcome(line) == plain, line
