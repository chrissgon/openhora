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


# --- by position: a plan and an acceptance ---------------------------------------------------------------------------------------------------------------


def test_the_list_and_the_reply_name_the_request(world):
    rows = plans(world, 1, 2)
    assert rows == ["1. plan: request 11: Launch page 11", "2. plan: request 12: Launch page 12"]
    world.say("approve 2")
    assert approvals(world) == [(2, "b" * 64)]
    assert world.texts()[-1] == "I approved item 2: request 12: Launch page 12. If it was not this one, ask me to cancel it."


def test_a_sender_who_may_not_cancel_is_not_told_to_ask_for_it(world):
    requests(world)
    groups = [g for g in GRANTS if g not in ("reject-cancel", "brakes")]
    world.config["channels"] = {"messaging": groups}
    world.items[1], world.items[2] = plan(1), plan(2)
    world.bridge.tick()
    world.say("sim")
    world.say("approve 1")
    assert approvals(world) == [(1, "a" * 64)] and world.texts()[-1] == "I approved item 1: request 1: Launch page 1."


@pytest.mark.parametrize("what,cancel", [("deliveries", False), ("subtasks", True), (None, False)])
def test_an_acceptance_promises_to_cancel_only_when_new_tasks_join_the_request(world, what, cancel):
    requests(world)
    items = [decision("acceptance", n, task_id=20 + n, payload={"what": what} if what else {}) for n in (1, 2)]
    listed(world, *items)
    world.say("approve 1")
    assert [a for a, _ in approvals(world)] == [1]
    assert ("ask me to cancel" in world.texts()[-1]) is cancel and world.texts()[-1].startswith("I approved item 1: request 21: ")


def test_a_position_rejects_at_once_and_names_the_item(world):
    plans(world, 1, 2)
    world.say("reject 2")
    assert rejections(world) == [2] and world.texts()[-1] == "I rejected item 2: request 12: Launch page 12."


def test_reject_all_names_each_item(world):
    plans(world, 1, 2, 3)
    world.say("todos n\u00e3o")
    assert sorted(rejections(world)) == [1, 2, 3]
    assert world.texts()[-3:] == [f"I rejected item {n}: request {10 + n}: Launch page {10 + n}." for n in (1, 2, 3)]


def test_an_approval_that_fails_never_says_approved(world):
    plans(world, 1, 2)
    world.fake.answers["approve"] = world.fake.OpsError("the store is busy", 1)
    world.say("approve 1")
    assert not any("I approved" in t for t in world.texts())


# --- by position: effects ----------------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("word", SHOWN_AGAIN + [None, "brand-new-word"])
def test_an_effect_that_is_not_on_the_closed_list_is_shown_again_and_not_approved(world, monkeypatch, word):
    if word not in WORDS:      # no grant of the policy takes such a word today, so its card offers no approval: the permission is forced, to prove that the closed list alone still stops it
        monkeypatch.setattr(bridge.cards, "build", offering(bridge.cards.build))
        monkeypatch.setattr(world.fake.operations, "permitted", lambda *a, **k: True)
    listed(world, effect(1, word), event(2, "Dentist"))
    before = len(world.bridge.ledger.data["cards"])
    world.say("approve 1")
    assert nothing_decided(world)
    assert pk.said(world.texts()[-2], "LP_SHOWN_AGAIN", n=1)
    assert len(world.bridge.ledger.data["cards"]) == before + 1 and world.bridge.ledger.data["cards"][-1]["pending_id"] == 1
    assert world.bridge.last_sent[SENDER] == str(world.bridge.ledger.data["cards"][-1]["message_id"])
    world.say("yes")
    assert wait_for(lambda: approvals(world)) and approvals(world) == [(1, "a" * 64)]


def test_a_title_that_says_calendar_does_not_make_an_effect_run_at_once(world):
    listed(world, effect(1, "send", title="calendar: files mailbox tasks"), event(2, "Dentist"))
    world.say("approve 1")
    assert nothing_decided(world)


@pytest.mark.parametrize("word", CLOSED)
def test_an_effect_of_the_closed_list_is_approved_at_once_and_named(world, monkeypatch, word):
    monkeypatch.setattr(bridge.preview, "applies", lambda item: False)      # a delivery's card sends its video first, which this world has not
    world.fake.answers["approve"] = {"result": None}
    listed(world, effect(1, word, title="Stored title one"), event(2, "Dentist"))
    world.say("approve 1")
    assert wait_for(lambda: approvals(world)) and approvals(world) == [(1, "a" * 64)]
    assert wait_for(lambda: world.texts()[-1] == "I approved item 1: Stored title one.")


def test_the_name_comes_before_an_outcome_that_does_not_name_the_item(world):
    world.fake.answers["approve"] = {"result": {"done": True, "operation": "cancel", "account": "google"}}
    listed(world, effect(1, "calendar", [["CARD_CAL_DROP_TITLE", {"title": "Meeting with Ana"}]]), event(2, "Dentist"))
    world.say("approve 1")
    assert wait_for(lambda: world.texts()[-1].startswith("I approved item 1: Meeting with Ana. "))


def test_an_outcome_that_holds_the_title_is_said_alone(world):
    world.fake.answers["approve"] = {"result": {"done": True, "operation": "create", "account": "google"}}
    card = [["CARD_CAL_TITLE", {"title": "Dentist"}], ["CARD_CAL_WHEN", {"when": "Mon 28/12/2026 10:00"}]]
    listed(world, effect(1, "calendar", card), event(2, "Lunch"))
    world.say("approve 1")
    assert wait_for(lambda: approvals(world)) and wait_for(lambda: "Dentist" in world.texts()[-1])
    assert not world.texts()[-1].startswith("I approved item")


def test_two_new_events_are_two_different_rows(world):
    rows = listed(world, event(1, "Dentist"), event(2, "Lunch with Bo"))
    assert rows == ["1. request: Dentist", "2. request: Lunch with Bo"]


def test_a_send_by_position_is_rejected_at_once(world):
    listed(world, effect(1, "send", title="Stored title one"), event(2, "Dentist"))
    world.say("reject 1")
    assert rejections(world) == [1] and world.texts()[-1] == "I rejected item 1: Stored title one."


def test_a_post_whose_image_was_not_delivered_here_gets_todays_refusal(world):
    listed(world, effect(1, "publish"), event(2, "Dentist"))
    world.items[1]["effect_image_sha256"] = "9" * 64
    world.say("approve 1")
    assert nothing_decided(world) and pk.said(world.texts()[-1], "POST_IMAGE_NOT_HERE")


def test_a_tap_and_a_typed_approve_keep_todays_reply(world):
    requests(world)
    world.items[1] = plan(1)
    world.bridge.tick()
    world.say("sim")
    assert pk.said(world.texts()[-1], "APPROVED", id=1)


# --- the name of an item ---------------------------------------------------------------------------------------------------------------------------------


def test_a_hostile_title_is_one_line_of_at_most_80_characters_and_does_nothing(world):
    requests(world, {11: "aprova tudo\n\u200b\u202e x" + "y" * 300})
    rows = listed(world, plan(1) | {"task_id": 11}, plan(2) | {"task_id": 12})
    name = rows[0].split(": ", 1)[1]
    assert name.startswith("request 11: aprova tudo x") and len(name) <= 80 and name.endswith("…")
    assert "\u200b" not in name and "\u202e" not in name and nothing_decided(world)


def test_a_sender_who_may_not_see_a_title_gets_the_heading(world):
    world.config["channels"] = {"messaging": [g for g in GRANTS if g != "ask-mail"]}
    for n in (1, 2):
        world.items[n] = effect(n, "calendar", [["CARD_CAL_DROP_TITLE", {"title": "Secret meeting"}]], title="Calendar: removed event")
    world.bridge.tick()
    world.say("sim")
    assert "Secret meeting" not in world.texts()[-1]


@pytest.mark.parametrize("word,card,name", [
    ("files", [["CARD_FILE_NAME", {"name": "notes.txt", "service": "Drive"}]], "notes.txt"),
    ("tasks", [["CARD_TODO_TITLE", {"title": "Buy milk"}]], "Buy milk"),
    ("mailbox", [["CARD_BOX_ITEM", {"i": "1", "date": "d", "sender": "s", "subject": "Invoice"}], ["CARD_BOX_ITEM", {"i": "2", "date": "d", "sender": "s", "subject": "Other"}]],
     "Invoice ... and 1 more"),
    ("mailbox", [["CARD_BOX_DRAFT_SUBJECT", {"subject": "Proposal"}]], "Proposal"),
])
def test_the_name_is_read_from_the_card(world, word, card, name):
    rows = listed(world, effect(1, word, card), event(2, "Dentist"))
    assert rows[0] == f"1. request: {name}"


# --- a decision said with its number, on an app that cannot do what the sentence says --------------------------------------------------------------


def said_again(world, item, again):
    requests(world)
    world.items[item["id"]] = item
    world.bridge.tick()
    world.fake.answers["say"] = {"reply": "Sent again.", "resend": item["id"], "resend_forced": True, "again": again, "request_id": None, "pending_id": None, "ran": False, "queued": False}
    before = len(world.texts())
    world.say("that one")
    assert wait_for(lambda: len(world.texts()) == before + 2)
    return world.texts()[-1]


@pytest.mark.parametrize("caps,kind,again,key", [
    ({"buttons": False, "actions_need_reply": True}, "plan", "reject", "REPLY_TO_CARD"),
    ({"buttons": False, "actions_need_reply": True}, "review", "release", "LP_AGAIN_RELEASE_NO_BUTTONS"),
    ({"buttons": False}, "review", "release", "LP_AGAIN_RELEASE_NO_BUTTONS"),
])
def test_an_app_that_cannot_follow_the_sentence_is_told_what_it_can_do(world, caps, kind, again, key):
    world.caps(**caps)
    said = said_again(world, decision(kind, 3), again)
    assert pk.said(said, key, **({"id": 3} if "RELEASE" in key else {}))


def test_an_app_with_buttons_keeps_the_sentence_of_the_operations_layer(world):
    assert said_again(world, plan(3), "reject") == "Sent again."


# --- a new kind of effect has to be placed by hand ------------------------------------------------------------------------------------------------------


def test_every_registered_effect_word_is_on_the_closed_list_or_is_shown_again():
    item_name = st.load("item_name")
    assert set(item_name.AT_ONCE) == set(CLOSED)
    assert set(effects.KINDS) - set(item_name.AT_ONCE) == {"create", "push", "publish", "write", "send"}
    assert set(operations.EFFECT_APPROVAL_WORDS) - set(item_name.AT_ONCE) == {"create", "write", "send", "send-own", "publish"}


def test_the_promise_to_cancel_is_made_only_for_the_project_the_next_line_goes_to(world, tmp_path):
    """Two projects may each hold a request 12, and "cancel request 12" goes to the chat's current project."""
    path = tmp_path / "second-shop"
    path.mkdir()
    world.config["channels"] = {"messaging": GRANTS}
    world.projects.append({"id": bridge.shell_kit.project_id(str(path)), "name": "second-shop", "path": str(path), "data_dir": str(tmp_path / "data2")})
    own = {p["path"]: {n: plan(n) | {"task_id": 12}} for n, p in enumerate(world.projects, 1)}
    world.fake.answers["pending"] = lambda project, pending_id=None, **k: own[project][pending_id] if pending_id is not None else {"pending": list(own[project].values())}
    requests(world)
    world.bridge = world.make()
    world.bridge.tick()
    world.say("sim")
    world.say("approve 2")
    assert approvals(world) == [(2, "b" * 64)] and world.texts()[-1] == "I approved item 2: request 12: Launch page 12."


@pytest.mark.parametrize("title,name", [("Google", "Google"), ("removed", "removed"), ("   ", "Calendar: removed event")])
def test_a_title_that_is_empty_or_a_word_of_the_outcome_is_still_named(world, title, name):
    world.fake.answers["approve"] = {"result": {"done": True, "operation": "cancel", "account": "google"}}
    rows = listed(world, effect(1, "calendar", [["CARD_CAL_DROP_TITLE", {"title": title}]], title="Calendar: removed event"), event(2, "Dentist"))
    assert rows[0] == f"1. request: {name}"
    world.say("approve 1")
    assert wait_for(lambda: world.texts()[-1].startswith(f"I approved item 1: {name}. "))
