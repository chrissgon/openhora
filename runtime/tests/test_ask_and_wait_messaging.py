"""The reply card of `ask-and-wait` on the messaging bridge (package PB24, T-15): an unlisted sender, and a listed sender writing from a group chat, cannot answer it.
The kit is the bridge's own (runtime/tests/test_messaging.py).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_ask_and_wait_messaging.py
"""
from __future__ import annotations

from test_messaging import SENDER, decision, world  # noqa: F401


def test_an_unlisted_sender_and_a_group_chat_cannot_answer_a_reply_card(world):
    world.items[1] = decision("question", 1, payload={"reply": True, "lapse_at": "2026-12-19T20:00:00+00:00"})
    world.bridge.tick()
    before = len(world.sent())
    world.say("impressions 4821", sender="999000111", chat="999000111")
    world.say("impressions 4821", sender=SENDER, chat="-100777", private=False)
    assert world.calls("answer") == [] and len(world.sent()) == before
    assert world.log and set(world.log) == {"dropped an update from an unlisted sender"}
