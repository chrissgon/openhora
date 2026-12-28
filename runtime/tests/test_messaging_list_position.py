"""What a list position decides, what is shown again, and the card a person named (issue 1381; limits L54 and L64), over the stand-in operations object and the stand-in
messenger of test_messaging.py. Offline, no model, no network; every name is invented.

A position on the numbered list rejects at once, and approves at once a plan, an acceptance and an effect of the closed list `item_name.AT_ONCE`; every other effect, and an
effect with no word or a word nobody listed, has its card sent again and nothing is approved until the next word or the button. The word comes from the effect document
(`effect_word`), never from a title or a body. A card the person named is decided by the next word also when other cards wait. Each negative case counts the calls itself.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_messaging_list_position.py
"""
from __future__ import annotations

import pytest

import phrase_kit as pk
import standin_tree as st
from test_messaging import OPEN_POLICY, SENDER, decision, wait_for, world  # noqa: F401  (the bridge world of test_messaging.py)
from test_messaging_card_words import approvals, decided, nothing_decided, plan, rejections

bridge = st.load("messaging_bridge")
effects = st.load("effects")
operations = st.load("operations")

WORDS = ["create", "write", "send", "send-own", "publish", "calendar", "files", "mailbox", "tasks", "deliver", "topics"]
CLOSED = ["calendar", "files", "mailbox", "tasks", "deliver", "topics"]
SHOWN_AGAIN = ["send", "send-own", "publish", "create", "write", "push"]
GRANTS = [*OPEN_POLICY, *[f"approve-effect-{w}" for w in WORDS], "ask-mail"]


def effect(number, word, card=None, title=None, sha=None, **more):
    return decision("effect", number, title=title or f"Effect {number}", body="Do it.\n\nNothing else.", payload_sha256=sha or chr(96 + number) * 64,
                    effect_word=word, effect_on_cards=True, payload={"card": card} if card else {}, **more)


def event(number, title, **more):
    return effect(number, "calendar", [["CARD_CAL_TITLE", {"title": title}]], title="Calendar: new event", **more)


def requests(world, titles=None):
    titles = titles or {}

    def task(project, task_id, **kwargs):
        return {"task": {"id": task_id, "title": titles.get(task_id, f"Launch page {task_id}"), "text": ""}}
    world.fake.answers["task"] = task


def listed(world, *items):
    """The cards of `items` are sent and a bare word brings the numbered list."""
    world.config["channels"] = {"messaging": GRANTS}
    for item in items:
        world.items[item["id"]] = item
    world.bridge.tick()
    world.say("sim")
    return world.texts()[-1].split("\n")[1:]


def plans(world, *numbers):
    requests(world)
    return listed(world, *[plan(n) | {"task_id": 10 + n} for n in numbers])


def offering(build):
    def wrapped(*args, **kwargs):
        card = build(*args, **kwargs)
        if card.get("gated"):
            card.update(approvable=True, offers=["approve", "reject"])
        return card
    return wrapped


def name_it(world, number):
    """The card of `number` is sent because the person named it: the line's result says `resend_forced`, as "approve 3" does."""
    world.fake.answers["say"] = {"reply": "Here it is.", "resend": number, "resend_forced": True, "request_id": None, "pending_id": None, "ran": False, "queued": False}
    before = len(world.bridge.ledger.data["cards"])
    world.say("show me that one again")
    assert wait_for(lambda: len(world.bridge.ledger.data["cards"]) == before + 1 and world.texts()[-1] == "Here it is.")
    assert wait_for(lambda: world.bridge.last_sent[SENDER] == str(world.bridge.ledger.data["cards"][-1]["message_id"]))


# --- the card the person named is decided by the next word -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("word,expected", [("sim", ([(1, "a" * 64)], [])), ("n\u00e3o", ([], [1]))])
def test_a_named_card_is_decided_by_the_next_word_while_another_card_waits(world, word, expected):
    plans(world, 1, 2)
    name_it(world, 1)
    world.say(word)
    assert decided(world) == expected


def test_a_message_after_the_named_card_ends_it(world):
    plans(world, 1, 2)
    name_it(world, 1)
    world.bridge.reply(SENDER, "A reminder: water the plants.")
    world.say("sim")
    assert nothing_decided(world)


def test_a_named_card_that_changed_approves_nothing(world):
    plans(world, 1, 2)
    name_it(world, 1)
    world.items[1] = plan(1, "Plan 1")
    world.items[1]["payload"] = {"plan_sha256": "z" * 64}
    world.say("sim")
    assert nothing_decided(world) and any(pk.said(t, "CHANGED") for t in world.texts())


def test_a_plan_question_that_waits_stops_the_named_card(world, monkeypatch):
    plans(world, 1, 2)
    name_it(world, 1)
    monkeypatch.setattr(world.bridge, "plan_waits", lambda listed, chat: True)
    world.say("sim")
    assert nothing_decided(world) and pk.said(world.texts()[-1], "PLAN_TWO_OPEN")


def test_a_restart_forgets_which_card_was_named(world):
    plans(world, 1, 2)
    name_it(world, 1)
    world.bridge = world.make()
    world.say("sim")
    assert nothing_decided(world)


def test_a_second_card_that_arrived_by_itself_is_not_named(world):
    world.items[1] = plan(1)
    world.bridge.tick()
    world.items[2] = plan(2)
    world.bridge.tick()
    world.say("sim")
    assert nothing_decided(world) and pk.said(world.texts()[-1].split("\n")[0], "WORD_LIST_HEAD")
