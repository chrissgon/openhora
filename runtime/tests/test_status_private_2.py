"""STATUS-PRIVATE-2 (#1421): who really reads decides what is shown, not the word of the channel. A line typed through the MCP mode is done as `chat`, and reads no more than
the MCP mode's own calls; the task board, which other people may read, gets the step, the code and the field of a failed write to the person's own accounts.

Over the real operations layer and store, with the calendar world and the local board provider of their own tests. No network, no model.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_status_private_2.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
from test_board_mirror import tree  # noqa: F401  (the board world)
from test_calendar_write import TITLE, made_event, ops, world  # noqa: F401  (the calendar world)
from test_status_private import ACCOUNT_KINDS, CODE, NAME, failed

ops_actor, ops_core, ops_say, phrases = (st.load(name) for name in ("ops_actor", "ops_core", "ops_say", "phrases"))


def changed(world) -> int:
    """A card that changes an event, with the title the calendar holds now: a line of phrases.CARD_PRIVATE."""
    made = made_event(world)
    return ops.event_change(world["path"], "google", f"created:{made['pending']}", title="Haircut with Pat")["pending"]


def test_a_card_read_by_a_line_of_the_mcp_mode_hides_what_its_own_call_hides(world):  # noqa: F811
    card = changed(world)
    assert TITLE not in json.dumps(ops.pending(world["path"], card, channel="mcp"))
    said = ops.say(world["path"], f"/pending {card}", channel="mcp")["reply"]
    assert TITLE not in said and "CARD_CAL_NOW_WHEN" in said
    assert "CARD_CAL_NOW_WHEN" in ops.conversation(world["path"], channel="mcp")["messages"][-1]["text"], "a card with no private line left is shown as it is"
    for channel in ("terminal", "page"):
        assert TITLE in ops.say(world["path"], f"/pending {card}", channel=channel)["reply"], channel


def test_the_conversation_does_not_give_the_mcp_mode_a_card_the_person_read(world):  # noqa: F811
    card = changed(world)
    assert TITLE in ops.say(world["path"], f"/pending {card}", channel="terminal")["reply"]
    for channel in ("mcp", None):
        assert ops.conversation(world["path"], channel=channel)["messages"][-1]["text"] == phrases.en("STATUS_PRIVATE_LINE"), channel
    for channel in ("terminal", "page"):
        assert TITLE in ops.conversation(world["path"], channel=channel)["messages"][-1]["text"], channel


PUBLIC_CARD = [["CARD_CAL_CREATE", {}]]


@pytest.mark.parametrize("text, private", [
    (json.dumps({"kind": "effect", "effect_word": "write", "payload": {"cycle": 0}}), False),      # a write-back has no card
    (json.dumps({"kind": "effect", "effect_word": "calendar", "payload": {"cycle": 0}}), True),
    (json.dumps({"kind": "effect", "effect_word": "write", "payload": {"card": [["CARD_NOT_A_KEY", {}]]}}), True),
    (json.dumps({"kind": "effect", "effect_word": "calendar", "payload": {"card": PUBLIC_CARD}}), False),
    (json.dumps({"kind": "effect", "effect_word": "calendar", "payload": {"card": PUBLIC_CARD, "result": {"asker": "telegram:777"}}}), True),
    (json.dumps({"kind": "review", "payload": {"card": "no card"}}), False), (json.dumps({"kind": "effect", "payload": None}), False),
    ("{not json", False), ('{"a":' * 12000, False)])
def test_which_stored_decisions_are_private(world, text, private):  # noqa: F811
    ctx = ops_core.context(world["path"])
    ctx["store"].message_add(ctx["conn"], conversation=ops_say.CONVERSATION, role="assistant", text=text)
    [shown] = ops.conversation(world["path"], channel="mcp")["messages"]
    assert shown["text"] == (phrases.en("STATUS_PRIVATE_LINE") if private else text)


@pytest.mark.parametrize("kind", ACCOUNT_KINDS)
def test_a_task_read_by_a_line_of_the_mcp_mode_is_reduced(tree, kind):  # noqa: F811
    path = str(tree["project"])
    task = failed({**tree, "path": path}, kind, ACCOUNT_KINDS[kind])
    with ops_actor.carried_by("mcp"):
        assert NAME not in json.dumps(ops.task(path, task, channel="chat")["task"])
    for carrier in ("terminal", "page"):
        with ops_actor.carried_by(carrier):
            assert NAME in json.dumps(ops.task(path, task, channel="chat")["task"])


@pytest.mark.parametrize("kind", ACCOUNT_KINDS)
def test_the_board_gets_the_code_of_a_failed_account_write(tree, kind):  # noqa: F811
    path = str(tree["project"])
    failed({**tree, "path": path}, kind, ACCOUNT_KINDS[kind])
    assert ops.sync(path)["board"]["failed"] == []
    written = "\n".join(p.read_text(encoding="utf-8") for p in tree["board"].glob("*.md"))
    assert CODE in written and "Zanzibar" not in written


def test_the_board_keeps_the_whole_note_of_any_other_task(tree):  # noqa: F811
    path = str(tree["project"])
    failed({**tree, "path": path}, "export-csv", {}, note=f"render: refused name -- {NAME}")
    ops.sync(path)
    assert any(NAME in p.read_text(encoding="utf-8") for p in tree["board"].glob("*.md"))
