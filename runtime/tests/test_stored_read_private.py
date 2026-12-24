"""REFUSAL-NOTE-2 (#1426 point 2, #1391): a decision asked for in plain words at the person's own shells is answered whole, and what the conversation keeps of it is what the MCP mode's
own call reads: nothing of a private line of the card (phrases.CARD_PRIVATE, CARD_PRIVATE_OWNER). Every later reader takes the stored text: the MCP mode, a call that names no channel, the
page, whose chat is drawn from it, and the person's own shells when they show the conversation again. (The router's memory leaves these replies out today; it is held here too.)

Over the real operations layer and store, with the file worlds of their own tests. The planning agent's turn is a stand-in that names the operation. No network, no model.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_stored_read_private.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
import test_file_trash as trash
import test_files_write as files
import test_ops_natural_writes_files as held
from test_file_trash import desk, ops, phrases  # noqa: F401  (the world of the trash)
from test_board_mirror import tree  # noqa: F401  (the world of the failed tasks)
from test_files_write import world  # noqa: F401  (the files world, which the trash world stands on)
from test_status_private import ACCOUNT_KINDS, failed

ops_core, ops_natural, ops_say, refusal_note = (st.load(name) for name in ("ops_core", "ops_natural", "ops_say", "refusal_note"))
OWN = ("terminal", "page", "chat")


def trash_started(desk) -> int:
    return trash.started_of(desk, trash.say(desk, "Remova o arquivo openhora-ma do drive"))["pending"]


def trash_card(request) -> tuple:
    desk = request.getfixturevalue("desk")
    return desk["path"], trash_started(desk), ("openhora-mark.png", "Arquivos")


def save_card(request) -> tuple:
    world = request.getfixturevalue("world")
    return world["path"], ops.file_save(world["path"], "google", files.hold(world))["pending"], ("File sent",)      # the start of the private line: with the name's first letters it is what fits in the cut


CARDS = {"trash": trash_card, "save": save_card}


@pytest.fixture(params=sorted(CARDS))
def card(request):
    return CARDS[request.param](request)


def read(monkeypatch, path, number, channel, name="pending", param="pending_id") -> str:
    """The live answer to a line the planning agent's turn reads as `<name> <number>`; the line, the answer and what is kept of it go through the real `say`."""
    line = f"what does decision {number} say, in short"

    def routed(project, ctx, said, line_id, channel, answer_to=None, sender=None, extras=None, **_moment):
        return ops_natural.run(project, ctx, name, {param: number}, said, channel, sender, extras), None, None, False, None
    monkeypatch.setattr(ops_say, "_say_route", routed)
    return ops.say(path, line, channel=channel)["reply"]


@pytest.mark.parametrize("channel", OWN)
def test_the_live_answer_is_whole_at_the_persons_own_shells(card, monkeypatch, channel):
    path, number, private = card
    whole = ops_natural._render("pending", ops.pending(path, number, channel="chat"), ops_core.context(path)["cfg"], channel)
    assert read(monkeypatch, path, number, channel) == whole and private[0] in whole


@pytest.mark.parametrize("channel", OWN)
def test_no_later_reader_gets_a_private_line_of_the_card(card, monkeypatch, channel):
    path, number, private = card
    read(monkeypatch, path, number, channel)
    ctx = ops_core.context(path)
    kept = ctx["store"].messages_list(ctx["conn"], ops_say.CONVERSATION, limit=500)[-1]
    later = {"stored": kept["text"], "memory": ops_say._with_memory(ctx, "and now?", None),
             "memory of a line with a request": ops_say.chat_memory([dict(kept, task_id=1)], set()),
             **{f"conversation {reader}": json.dumps(ops.conversation(path, channel=reader)["messages"][-1], ensure_ascii=False) for reader in ("mcp", None, *OWN)}}
    assert {where: word for where, text in later.items() for word in private if word in text} == {}


@pytest.mark.parametrize("channel", OWN)
def test_what_is_kept_is_what_the_mcp_mode_reads(card, monkeypatch, channel):
    path, number, _private = card
    read(monkeypatch, path, number, channel)
    ctx = ops_core.context(path)
    kept = ctx["store"].messages_list(ctx["conn"], ops_say.CONVERSATION, limit=500)[-1]["text"]
    note = phrases.text("NAT_KEPT_CUT", ctx["cfg"], id=number)
    assert kept == ops_natural._render("pending", ops.pending(path, number, channel="mcp"), ctx["cfg"], "mcp") + "\n" + note and f"id: {number}" in kept


def test_what_is_kept_says_in_the_persons_language_that_a_part_is_left_out_and_where_it_is(card, monkeypatch):
    path, number, _private = card
    kept = {}
    for tag in ("en", "pt-BR"):
        with phrases.scope(tag):
            read(monkeypatch, path, number, "terminal")
            note = phrases.text("NAT_KEPT_CUT", None, id=number)
        kept[tag] = ops.conversation(path, channel="mcp")["messages"][-1]["text"]
        assert kept[tag].endswith("\n" + note) and note.count(str(number)) == 2
    assert kept["en"] != kept["pt-BR"]


@pytest.mark.parametrize("channel", OWN)
def test_a_task_shows_the_card_of_its_decision_and_keeps_it_without_the_private_line(card, monkeypatch, channel):
    path, number, private = card
    said = read(monkeypatch, path, ops.pending(path, number)["task_id"], channel, "task", "task_id")
    kept = ops.conversation(path, channel=channel)["messages"][-1]["text"]
    assert private[0] in said and not any(word in kept for word in private) and kept.endswith(phrases.text("NAT_KEPT_CUT", ops_core.context(path)["cfg"], id=number))


def test_a_refused_pull_request_is_kept_in_the_language_it_was_said_in(desk, monkeypatch):  # noqa: F811
    path, ctx = desk["path"], ops_core.context(desk["path"])
    task = ops.pending(path, trash_started(desk))["task_id"]
    said = ["REFUSED_PR_NO_CHANGES", {}]
    body = refusal_note.opening("It has no changes to send", said) + "\n\nThe text."
    payload = {"effect": {"opened": False, "why": "It has no changes to send", "said": said}}
    number = ctx["conn"].execute("INSERT INTO pending_decisions (task_id, kind, title, body, payload, created_at) VALUES (?, 'review', 'A review', ?, ?, '2026-12-24T00:00:00Z')",
                                 (task, body, json.dumps(payload))).lastrowid
    ctx["conn"].commit()
    with phrases.scope("pt-BR"):
        live = read(monkeypatch, path, number, "terminal")
    assert phrases.TABLE["pt-BR"]["REFUSED_PR_NOT_OPENED"] in live and ops.conversation(path, channel="terminal")["messages"][-1]["text"] == live


def test_the_sender_of_a_held_file_reads_its_name_and_the_conversation_does_not_keep_it(world):  # noqa: F811
    """A sender with no group for private lines is shown the name of the file they sent (phrases.CARD_PRIVATE_OWNER)."""
    held.policy(world)
    number = ops.file_save(world["path"], "google", files.hold(world, sender="830461975213"))["pending"]
    ctx, extras = ops_core.context(world["path"]), {}
    said = ops_natural.run(world["path"], ctx, "pending", {"pending_id": number}, "a line", "messaging", held.OWNER, extras, confirmed=True)
    assert "File sent" in said and "File sent" not in extras["stored"]


def test_a_decision_with_no_private_line_is_kept_as_it_was_said(desk, monkeypatch):  # noqa: F811
    path = desk["path"]
    said = read(monkeypatch, path, None, "terminal")      # the list of what waits: no card's line is in it
    assert ops.conversation(path, channel="mcp")["messages"][-1]["text"] == said


@pytest.mark.parametrize("kind", ACCOUNT_KINDS)
def test_the_task_of_a_failed_account_write_is_said_and_kept_without_its_sentence(tree, monkeypatch, kind):  # noqa: F811
    path = str(tree["project"])
    task = failed({**tree, "path": path}, kind, ACCOUNT_KINDS[kind])
    said = read(monkeypatch, path, task, "terminal", "task", "task_id")
    ctx = ops_core.context(path)
    kept = ctx["store"].messages_list(ctx["conn"], ops_say.CONVERSATION, limit=500)[-1]["text"]
    assert f"id {task}" in said and "Zanzibar" not in said + kept, "the lines of a task hold no note: it stays so"
