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
from test_calendar_write import world as calendar_world  # noqa: F401
from test_cancel_running import make_request, running
from test_commands_in_words import OTHER, OWNER, BARE, PROFILES2, SENDERS2, docs, make_question, op, rig, status_of, world  # noqa: F401
from test_file_read import drives  # noqa: F401
from test_messaging import PLAN_HASH, SENDER, decision, world as bridge_world  # noqa: F401
from test_messaging_brake_leg import deliver, hold_agent, until
from test_messaging_brake_typed import COMMANDS, UNLISTED, operations_recorded, real, said, state_of, texts  # noqa: F401

ops = st.load("ops")
operations = st.load("operations")
shell_kit = st.load("shell_kit")
inbound = st.load("messaging_inbound")
bridge = st.load("messaging_bridge")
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


# --- 3: a line that starts with "/" and is not understood ---------------------------------------------------------------------------------------------------


UNREAD = ["/stop-task", "/stop-task x", "/cancle 5", "/cancel #5", "/cancel 5.", "/cancel 5\n/cancel 6", "/", "/ cancel 5", "/home/ana/notes.txt has the plan", "/costs",
          "/new", "/ask", "/new --after 3"]


def not_understood(rig) -> str:
    cfg = {"language": rig.language}
    return phrases.text("CMD_NOT_UNDERSTOOD", cfg) + "\n\n" + phrases.text("HELP", cfg)


@pytest.mark.parametrize("busy", [True, False])
def test_a_command_not_understood_gets_the_phones_help_at_once_and_is_never_kept(rig, monkeypatch, busy):
    calls = operations_recorded(monkeypatch)
    let_go = hold_agent(rig) if busy else (lambda: None)
    try:
        for count, line in enumerate(UNREAD, start=1):
            deliver(rig, line)
            assert until(lambda: len(texts(rig)) >= count and (busy or settled(rig)), LINE_TAKES), line
            assert texts(rig)[count - 1:] == [not_understood(rig)], line
            assert calls == [] and rig.asked == [] and not rig.bridge.waiting, line
    finally:
        let_go()


@pytest.mark.parametrize("busy", [True, False])
def test_a_command_not_understood_from_a_sender_who_may_not_talk_gets_the_refusal(rig, busy):
    policies(rig, bare=["read"])
    let_go = hold_agent(rig) if busy else (lambda: None)
    try:
        for count, line in enumerate(("/cancle 5", "/stop-task", "/new"), start=1):
            deliver(rig, line, BARE)
            assert until(lambda: len(texts(rig, BARE)) >= count and (busy or settled(rig)), LINE_TAKES), line
            assert texts(rig, BARE)[count - 1:] == [rig.say_for["refusal"]], line
            assert rig.asked == [] and not rig.bridge.waiting, line
    finally:
        let_go()


@pytest.mark.parametrize("channel", ["page", "mcp", "terminal"])
def test_off_a_messaging_app_a_command_not_understood_gets_the_list_it_always_got(rig, channel):
    assert ops.say(rig.project["path"], "/cancle 5", channel=channel)["reply"] == operations.chat_help()


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_the_phones_help_names_the_three_brakes(language):
    text = phrases.text("HELP", {"language": language})
    for command in COMMANDS:
        assert f"\n/{command} 12 \u2014 " in text, command


@pytest.mark.parametrize("busy", [True, False])
def test_a_command_not_understood_says_that_the_waiting_question_ended(rig, monkeypatch, busy):
    """An unread line ends a plan that waits for its OK, as any other line does: the person is told so in the same message."""
    calls = operations_recorded(monkeypatch)
    rig.model["text"] = op("stop-task", {"id": "7"})
    asked = "para a tarefa 7" if rig.language == "pt-BR" else "stop task 7"
    ended = "\n\n" + phrases.text("PLAN_ENDED", {"language": rig.language})
    for count, line in enumerate(("/cancle 5", "/new"), start=1):
        rig.line(OWNER, asked, model=rig.model["text"], confirm=False)
        assert len(rig.plan_cards(OWNER)) == count, texts(rig)
        let_go = hold_agent(rig) if busy else (lambda: None)
        try:
            sent = len(texts(rig))
            deliver(rig, line)
            assert until(lambda: len(texts(rig)) > sent and (busy or settled(rig)), LINE_TAKES), line
            assert texts(rig)[sent:] == [not_understood(rig) + ended] and calls == [], line
        finally:
            let_go()
        assert until(lambda: not rig.bridge.exclusive and settled(rig), LINE_TAKES), line


def test_a_command_not_understood_is_not_kept_when_other_lines_already_wait(rig):
    let_go = hold_agent(rig)
    try:
        deliver(rig, "/ask when is it")
        assert until(lambda: len(rig.bridge.waiting) == 1), texts(rig)
        kept = list(rig.bridge.waiting)
        sent = len(texts(rig))
        deliver(rig, "/new")
        assert until(lambda: len(texts(rig)) > sent), texts(rig)
        assert texts(rig)[sent:] == [not_understood(rig)] and rig.bridge.waiting == kept
        rig.bridge.waiting = []
    finally:
        let_go()


def test_a_bot_name_is_taken_off_a_command_sent_as_a_reply(rig, monkeypatch):
    calls = operations_recorded(monkeypatch)
    rig.bridge.handle({"update_id": 1, "sender": OWNER, "chat": OWNER, "private": True, "text": "/cancel@my_bot 5", "action": None, "action_ref": None, "reply_to": "77"})
    assert until(lambda: len(texts(rig)) == 1 and settled(rig), LINE_TAKES), texts(rig)
    assert calls == [("cancel", 5)] and texts(rig) == [phrases.text("CMD_CANCELLED", {"language": rig.language}, n=5)]


# The control characters the operations layer turns into a space before it reads a line (runtime/ops_core.py `_text`), and U+0085, which it takes off the ends.
CONTROLS = ["\u001c", "\u001d", "\u001e", "\u001f", "\u0085", "\u0000", "\u007f"]


def test_a_control_character_in_a_raw_line_is_a_space_to_the_bridge_as_to_the_operations_layer(rig, monkeypatch):
    """Else the bridge would read an unknown word where the operations layer reads a command: `/ask` would run its model call in a job that takes no slot, and a typed
    decision would miss the card's binding."""
    calls = operations_recorded(monkeypatch)
    for mark in CONTROLS:
        assert inbound.parse({"text": f"/reject{mark}5"}) == {"kind": "reject", "id": 5, "note": None}, ascii(mark)
        assert inbound.parse({"text": f"/ask{mark}when"}) == {"kind": "text", "text": "/ask when"}, ascii(mark)
    let_go = hold_agent(rig)
    try:
        for count, mark in enumerate(CONTROLS, start=1):
            deliver(rig, f"/ask{mark}when is it")
            assert until(lambda: len(rig.bridge.waiting) == 1), (ascii(mark), texts(rig))
            rig.bridge.waiting = []
    finally:
        let_go()
    assert calls == []


def test_a_command_that_is_understood_ends_a_waiting_question_without_the_note(rig, monkeypatch):
    calls = operations_recorded(monkeypatch)
    rig.line(OWNER, "para a tarefa 7" if rig.language == "pt-BR" else "stop task 7", model=op("stop-task", {"id": "7"}), confirm=False)
    assert len(rig.plan_cards(OWNER)) == 1, texts(rig)
    assert answers(rig, "/cancel 5") == [phrases.text("CMD_CANCELLED", {"language": rig.language}, n=5)] and calls == [("cancel", 5)]


def test_a_command_not_understood_sent_as_a_reply_to_a_card_is_not_its_answer(rig):
    question = make_question(rig)
    rig.bridge.notify_project(rig.project)
    card = [c for c in rig.bridge.ledger.data["cards"] if c["pending_id"] == question and c["chat"] == OWNER][-1]
    sent = len(texts(rig))
    rig.bridge.handle({"update_id": 1, "sender": OWNER, "chat": OWNER, "private": True, "text": "/cancle 5", "action": None, "action_ref": None, "reply_to": card["message_id"]})
    assert until(lambda: len(texts(rig)) > sent and settled(rig), LINE_TAKES), texts(rig)
    assert texts(rig)[sent:] == [not_understood(rig)] and status_of(rig, question) == "open"


def test_the_help_a_command_not_understood_gets_is_in_the_senders_language(rig):
    theirs = {"en": "pt-BR", "pt-BR": "en"}[rig.language]
    policies(rig, owner={"groups": PROFILES2["owner"], "sentence_language": theirs})
    cfg = {"language": theirs}
    assert answers(rig, "/cancle 5") == [phrases.text("CMD_NOT_UNDERSTOOD", cfg) + "\n\n" + phrases.text("HELP", cfg)]


def test_a_command_not_understood_is_answered_in_the_senders_current_project(bridge_world, tmp_path):
    world = bridge_world
    other = tmp_path / "other-shop"
    other.mkdir()
    world.projects.append({"id": shell_kit.project_id(str(other)), "name": "other-shop", "path": str(other), "data_dir": str(tmp_path / "data")})
    world.bridge = world.make()
    world.bridge.chosen[SENDER] = world.projects[1]["id"]
    world.say("/cancle 5")
    assert until(lambda: world.calls("say"), LINE_TAKES), world.texts()
    assert [c[1] for c in world.calls("say")] == [str(other)]


# A control character before the slash: the operations layer reads a command there, so the bridge does too.
LEADING = ["\u0000", "\u007f", "\u001b"]


def test_a_control_character_before_the_slash_is_read_as_the_operations_layer_reads_it(rig, monkeypatch):
    calls = operations_recorded(monkeypatch)
    plain = [phrases.text("CMD_CANCELLED", {"language": rig.language}, n=5)]
    for count, mark in enumerate(LEADING, start=1):
        assert inbound.parse({"text": f"{mark}/cancel 5"}) == inbound.parse({"text": "/cancel 5"}), ascii(mark)
        assert bridge.queueable(f"{mark}/ask when") and not bridge.queueable(f"{mark}/cancel 5"), ascii(mark)
        assert answers(rig, f"{mark}/cancel 5") == plain, ascii(mark)
        assert calls == [("cancel", 5)] * count, ascii(mark)
    let_go = hold_agent(rig)
    try:
        for mark in LEADING:
            deliver(rig, f"{mark}/ask when is it")
            assert until(lambda: len(rig.bridge.waiting) == 1), (ascii(mark), texts(rig))
            rig.bridge.waiting = []
    finally:
        let_go()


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


def test_a_raw_line_with_the_bot_name_is_read_as_one_that_may_wait():
    """The row of a text over the limit (runtime/messaging_turn.py `text_too_long`) asks `queueable` with the text of the update itself, the bot's name still on it."""
    assert all(bridge.queueable(line) for line in ("/ask@b when is it", "/ASK@My_Bot\nwhen is it", "/new@b an idea"))
    assert not any(bridge.queueable(line) for line in ("/approve@b 2", "/status@b", "/cancel@b 5"))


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


# --- 7: a retry of a task that has nothing to retry ----------------------------------------------------------------------------------------------------------

# The sentence holds for a task of any such state, for a request's number and while a stop is still ending the run: it says who can run again, never what happened to this one.
CANNOT_RUN = {"en": "Number {} cannot run again now: only a task that failed or was stopped can.",
              "pt-BR": "O número {} não pode rodar de novo agora: só uma tarefa que falhou ou foi parada pode."}      # validate: allow english-only -- the Portuguese sentence under test


def test_a_second_retry_says_the_task_is_already_ready_and_any_other_state_says_there_is_nothing_to_run(rig, real):
    _, ids = make_request(real)
    task = ids["a"]
    cfg = {"language": rig.language}
    running(real, task)
    real["store"].task_stop(real["conn"], task, by="user")
    real["store"].task_stopped(real["conn"], task)
    assert answers(rig, f"/retry {task}") == [phrases.text("CMD_TASK_RETRY", cfg, n=task)]
    assert answers(rig, f"/retry {task}") == [phrases.text("RETRY_READY", cfg, number=task)]

    def put(state):
        real["conn"].execute("UPDATE tasks SET state = ? WHERE id = ?", (state, task))
        real["conn"].commit()
    for state in ("requested", "planned", "running", "waiting", "done", "cancelled"):
        put(state)
        assert answers(rig, f"/retry {task}") == [phrases.text("RETRY_NOTHING", cfg, number=task)], state
        assert state_of(real, task) == state
    for state in ("failed", "blocked"):
        put(state)
        assert answers(rig, f"/RETRY {task}") == [phrases.text("CMD_TASK_RETRY", cfg, n=task)], state


def test_a_retry_of_a_requests_number_or_of_a_task_still_stopping_says_it_cannot_run(rig, real):
    request, ids = make_request(real)
    task = ids["a"]
    cfg = {"language": rig.language}
    running(real, task)
    real["store"].task_stop(real["conn"], task, by="user")      # asked for, and the run has not ended yet
    for number in (task, request):
        before = state_of(real, number)
        assert answers(rig, f"/retry {number}") == [CANNOT_RUN[rig.language].format(number)]
        assert state_of(real, number) == before
