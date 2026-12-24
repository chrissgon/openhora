"""STATUS-PRIVATE (#1417): the failure of a write to the person's own accounts can quote a name, an address or a subject, and a reader who may not read the person's
mail (the MCP mode, a messaging sender without the group `ask-mail`, a call that names no reader) gets the step, the code and the field, by every read that shows a
note: `status`, `progress`, `task` and the answer about the state. The terminal, the page, the conversation and a sender who holds the group read it whole.

Over the real operations layer and store; a failed task of each kind of account write is written in the store as the step engine leaves it. No provider, no model.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_status_private.py
"""
from __future__ import annotations

import inspect
import json
import sqlite3

import pytest

import standin_tree as st
from test_channel_grants_mailbox import accept

lab, ops, ops_actor, ops_core, ops_say, operations, phrases, steps = (
    st.load(name) for name in ("lab", "ops", "ops_actor", "ops_core", "ops_say", "operations", "phrases", "steps"))

HOLDER, OTHER = "telegram:830461975213", "telegram:777"
NAME = "Zanzibar invoice of ana@clinic.example"
CODE = "prepare: refused name"
ACCOUNT_KINDS = {"calendar-event": {"operation": "create"}, "file-write": {"operation": "create"}, "mailbox-change": {"operation": "move"},
                 "send-email": {"account": "google", "to": "ana@clinic.example"}, "tasks-item": {"operation": "add"}}
BLIND = [("mcp", None), ("messaging", OTHER), ("messaging", None), (None, None), ("", None), ("elsewhere", None)]
WHOLE = [("terminal", None), ("page", None), ("chat", None), ("messaging", HOLDER)]


@pytest.fixture
def world(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    path = str(built["project"])
    accept(path, {"messaging": ["read", "ask-mail"]})      # HOLDER's own profile holds the group; the channel, and so OTHER, has `read` alone
    return {**built, "path": path}


def failed(world, kind, args, note=f"{CODE} -- {NAME} is taken: choose another one") -> int:
    """A request with one failed task of that step kind, as the engine leaves it."""
    made = ops.request(world["path"], "Invented request.", title="Invented")["request"]
    record = {"kind": kind, "failure": {"step": "prepare", "code": "refused", "field": "name", "provider": "", "next": note.partition(" -- ")[2], "at": "2026-12-23T10:00:00Z"}}
    with sqlite3.connect(str(world["db"])) as conn:
        conn.execute("UPDATE tasks SET state = 'planned' WHERE id = ?", (made,))
        return conn.execute("INSERT INTO tasks (parent_id, key, title, text, state, note, step_kind, step_args, step_state, created_at, updated_at) "
                            "VALUES (?, 'one', 'A change', 'x', 'failed', ?, ?, ?, ?, '2026-12-23T10:00:00Z', '2026-12-23T10:00:00Z')",
                            (made, note, kind, json.dumps(args), json.dumps(record))).lastrowid


def read(world, name, channel, sender, **args):
    """The operation as a shell calls it: the channel, and the sender on a messaging app, when its row says that it takes them."""
    row = operations.by_name(name)
    if row.get("channel_arg") and channel is not None:
        args.update({"channel": channel}, **({"sender": sender} if sender else {}))
    return getattr(ops, row["call"])(world["path"], **args)


def test_every_shell_names_the_reader_of_both_reads():
    """`channel_arg` makes each shell pass its own channel; the bridge and the conversation pass the sender to a function that has the parameter."""
    for name in ("status", "progress"):
        row = operations.by_name(name)
        assert row.get("channel_arg") is True and {"channel", "sender"} <= set(inspect.signature(getattr(ops, row["call"])).parameters)


def test_the_kinds_of_an_account_write_are_these():
    steps.load_builtin()
    own = {kind.name for kind in (getattr(st.load(path.stem), "KIND", None) for path in st.RUNTIME.glob("step_*.py")) if kind is not None}      # not the stand-in kinds another test registered
    assert {name for name in own if steps.is_account_step(name, ACCOUNT_KINDS.get(name))} == set(ACCOUNT_KINDS)


@pytest.mark.parametrize("kind", ACCOUNT_KINDS)
@pytest.mark.parametrize("name", ["status", "progress"])
def test_a_reader_without_the_mail_gets_the_code_and_the_others_the_whole_note(world, kind, name):
    failed(world, kind, ACCOUNT_KINDS[kind])
    for channel, sender in BLIND:
        shown = json.dumps(read(world, name, channel, sender))
        assert "Zanzibar" not in shown and "ana@" not in shown and CODE in shown, (channel, sender)
    for channel, sender in WHOLE:
        assert NAME in json.dumps(read(world, name, channel, sender)), (channel, sender)


@pytest.mark.parametrize("kind", ACCOUNT_KINDS)
def test_the_answer_about_the_state_and_the_task_say_no_name_to_that_reader(world, kind):
    task = failed(world, kind, ACCOUNT_KINDS[kind])
    for channel in (None, "terminal", "page", "messaging", "mcp"):      # the conversation keeps this answer, so everybody gets the code, a reader of mail too
        said = ops_say.state_reply(world["path"], channel=channel)
        assert CODE in said and "Zanzibar" not in said, channel
    for channel, sender in BLIND[:3]:
        assert "Zanzibar" not in json.dumps(ops.task(world["path"], task, channel=channel, sender=sender)["task"])
    for channel, sender in WHOLE:
        assert NAME in ops.task(world["path"], task, channel=channel, sender=sender)["task"]["note"]


@pytest.mark.parametrize("kind, args", [("send-email", {"to": "ana@clinic.example"}), (None, None)])
def test_any_other_task_keeps_its_note_for_every_reader(world, kind, args):
    failed(world, kind, args)
    for channel, sender in BLIND + WHOLE:
        for name in ("status", "progress"):
            assert NAME in json.dumps(read(world, name, channel, sender)), (name, channel, sender)


def test_the_page_over_the_local_network_loses_nothing(world):
    task = failed(world, "file-write", {})
    with ops_actor.on_lan():
        assert all(NAME in json.dumps(ops.task(world["path"], task, channel="page") if name == "task" else read(world, name, "page", None)) for name in ("status", "progress", "task"))


def test_a_step_kind_this_checkout_does_not_have_counts_as_an_account_write(world):
    task = failed(world, "future-write", {})
    for name in ("status", "progress"):
        assert NAME not in json.dumps(read(world, name, "mcp", None)) and NAME in json.dumps(read(world, name, "page", None))
    assert NAME not in json.dumps(ops.task(world["path"], task, channel="mcp")["task"])


@pytest.mark.parametrize("line", ["/status", "/progress"])
def test_an_older_answer_of_the_conversation_is_a_neutral_line_for_the_mcp_mode(world, line):
    failed(world, "file-write", {})
    assert NAME in ops.say(world["path"], line, channel="terminal")["reply"]
    for channel in ("mcp", None):
        shown = [m["text"] for m in ops.conversation(world["path"], channel=channel)["messages"]]
        assert shown == [line, phrases.en("STATUS_PRIVATE_LINE")], channel
        last = ops.conversation(world["path"], channel="terminal")["messages"][0]["id"]
        assert [m["text"] for m in ops.conversation(world["path"], after=last, channel=channel)["messages"]] == [phrases.en("STATUS_PRIVATE_LINE")]
    ctx = ops_core.context(world["path"])
    typed = f"why does it say {CODE} -- {NAME}?"
    ctx["store"].message_add(ctx["conn"], conversation=ops_say.CONVERSATION, role="user", text=typed)
    assert ops.conversation(world["path"], channel="mcp")["messages"][-1]["text"] == typed, "only an answer is replaced"
    for channel in ("terminal", "page"):
        assert NAME in ops.conversation(world["path"], channel=channel)["messages"][1]["text"]


@pytest.mark.parametrize("line", ["/status", "/progress"])
def test_a_command_typed_through_the_mcp_mode_gets_the_code(world, line):
    failed(world, "file-write", {})
    said = ops.say(world["path"], line, channel="mcp")["reply"]
    assert CODE in said and "Zanzibar" not in said
    assert CODE in ops.conversation(world["path"], channel="mcp")["messages"][1]["text"], "an answer that holds only the code is shown as it is"


@pytest.mark.parametrize("text, found", [
    ("Stuck: task 2 failed: send: refused -- Ana is not known", True), ('"note": "calendar: target_changed start -- the event moved"', True),
    ("upload: refused -- a step of a kind this checkout does not have", True), ("prepare: refused name", False), ("Next: write the brief -- then ask", False), (None, False)])
def test_a_note_is_told_by_its_form(text, found):
    assert steps.quotes_failure(text) is found


def test_the_stored_note_is_untouched(world):
    task = failed(world, "file-write", {})
    read(world, "status", "mcp", None), read(world, "progress", "mcp", None)
    ctx = ops_core.context(world["path"])
    assert NAME in ctx["store"].task_get(ctx["conn"], task)["note"]
