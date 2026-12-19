"""A post with an image on a messaging card (package PB19; runtime/messaging_post_image.py, `Bridge._send_card`, `Bridge.approve_effect`): the image goes first, as a
file of kind `document` of its own, and the card offers its approval, and can be approved, only in a chat where the provider confirmed that image. The bridge world, the
stand-in operations object and the stand-in messenger are those of test_messaging.py; `post_image` is a helper of the operations layer and not a row, so each test gives
the stand-in its own. Offline, no model, no network; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_messaging_post_image.py
"""
from __future__ import annotations

import hashlib

import pytest

import standin_tree as st
from test_messaging import OPEN_POLICY, SENDER, decision, world  # noqa: F401  (the bridge world of test_messaging.py)

ops = st.load("ops")
messaging_post_image = st.load("messaging_post_image")

OTHER = "550011223344"
PNG = b"\x89PNG\r\n\x1a\n" + b"the cover image of the release"
IMAGE_SHA = hashlib.sha256(PNG).hexdigest()
HASH = "d" * 64
GRANTED = [*OPEN_POLICY, "approve-effect-publish"]
APPROVE = st.load("phrases").en("EFFECT_LABEL")      # the label of the approve button of an effect card (messaging_cards EFFECT_LABEL)
CAPS = {"send_files": True, "max_send_bytes": 1 << 20, "send_types": ["png"], "buttons": True, "documents": True}


def post(number=7, sha=IMAGE_SHA, **more):
    fields = {"payload_sha256": HASH, "effect_word": "publish", "effect_on_cards": True, "effect_image_sha256": sha, **more}
    return decision("effect", number, title="Publish the post", body="Platform: linkedin\nWe shipped the release.", **fields)


def given(world, data=PNG, sha=IMAGE_SHA, caps=CAPS, policy=GRANTED, senders=(SENDER, OTHER)):
    """The world with granted senders, a provider with `caps`, and an image the operations layer answers with `data` (an OpsError when None)."""
    world.config["channels"]["messaging"] = list(policy)
    world.config["messaging"]["senders"] = {"telegram": list(senders)}
    world.caps(**caps)
    world.asked = []

    def post_image(project, pending_id, channel=None, sender=None):
        world.asked.append((pending_id, channel, sender))
        if data is None:
            raise ops.OpsError("the post's image is not the one it was prepared with", 1)
        return {"name": "post-0123456789ab.png", "kind": "document", "data": data, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    world.fake.post_image = post_image
    world.items[7] = post(sha=sha)


def files(world, chat=None):
    return [s["message"] for s in world.sent() if s["message"].get("file") and (chat is None or s["chat"] == chat)]


def cards_of(world, chat):
    return [s["message"] for s in world.sent() if not s["message"].get("file") and s["chat"] == chat]


def ledger_cards(world, chat):
    return [c for c in world.bridge.ledger.data["cards"] if c["chat"] == chat]


def approvals(world):
    return [c[2] for c in world.calls("approve")]


def labels(card):
    return [a["label"] for a in card["actions"]]


def send_to(world, chat):
    world.bridge.notify_project(world.projects[0], only_chat=chat)


def test_ac_12_two_chats_the_confirmed_one_gets_the_button_and_the_failed_one_none(world):
    given(world)
    send_to(world, SENDER)
    (world.standin / "file_fail.json").write_text("true")
    send_to(world, OTHER)
    [a] = ledger_cards(world, SENDER)
    [b] = ledger_cards(world, OTHER)
    assert a["whole"] is True and a["approvable"] is True and a["image_sha256"] == IMAGE_SHA and a["blocked"] is None
    assert b["whole"] is False and b["approvable"] is False and b["blocked"] == "image" and b["image_sha256"] is None
    [card_a] = cards_of(world, SENDER)
    [card_b] = cards_of(world, OTHER)
    assert APPROVE in labels(card_a)
    assert APPROVE not in labels(card_b) and not any(v == "approve" for v in b["actions"].values())
    assert "image did not arrive in this chat" in card_b["text"]
    world.say(f"/approve 7 {HASH}", sender=OTHER, chat=OTHER)
    assert approvals(world) == []
    [button] = [x["id"] for x in card_a["actions"] if x["label"] == APPROVE]
    world.say(None, action=button)
    assert [(c["pending_id"], c.get("sha256")) for c in approvals(world)] == [(7, HASH)]


def test_ac_12_a_card_sent_again_sends_the_image_again_first(world):
    given(world)
    send_to(world, SENDER)
    assert len(files(world, SENDER)) == 1
    assert world.bridge.resend(world.projects[0], SENDER, 7, force=True) is True
    sent = [s for s in world.sent() if s["chat"] == SENDER]
    assert [bool(s["message"].get("file")) for s in sent] == [True, False, True, False], "the image goes before every card"
    assert ledger_cards(world, SENDER)[-1]["image_sha256"] == IMAGE_SHA
    # a failure, then /pending: the image is sent again first, and the card is approvable
    world.items[7] = post(7, payload_sha256="c" * 64)
    (world.standin / "file_fail.json").write_text("true")
    send_to(world, SENDER)
    assert ledger_cards(world, SENDER)[-1]["blocked"] == "image"
    (world.standin / "file_fail.json").write_text("false")
    before = len(files(world, SENDER))
    world.say("/pending")
    assert len(files(world, SENDER)) == before + 1
    last = ledger_cards(world, SENDER)[-1]
    assert last["image_sha256"] == IMAGE_SHA and last["approvable"] is True


def test_ac_12_an_image_changed_after_preparation_sends_nothing_and_shows_no_button(world):
    given(world, data=None)
    send_to(world, SENDER)
    assert files(world) == []
    [card] = cards_of(world, SENDER)
    assert APPROVE not in labels(card)
    [record] = ledger_cards(world, SENDER)
    assert record["whole"] is False and record["blocked"] == "image" and record["image_sha256"] is None


def test_the_image_goes_as_a_document_never_a_photo_with_its_exact_bytes(world):
    given(world)
    send_to(world, SENDER)
    [sent] = files(world)
    assert sent["file"]["kind"] == "document" and bytes.fromhex(sent["file"]["bytes_hex"]) == PNG
    assert world.asked == [(7, "messaging", "telegram:" + SENDER)]


def test_bytes_that_do_not_hash_to_the_decisions_image_are_not_sent(world):
    given(world, data=PNG + b"x")      # the operations layer answers other bytes than the decision names
    send_to(world, SENDER)
    assert files(world) == [] and ledger_cards(world, SENDER)[-1]["blocked"] == "image"
    given(world)
    real = world.fake.post_image

    def lying(*a, **k):
        return {**real(*a, **k), "sha256": "e" * 64}      # its own sha256 field differs from the bytes
    world.fake.post_image = lying
    world.items[7] = post(7, payload_sha256="c" * 64)
    send_to(world, SENDER)
    assert files(world) == [] and ledger_cards(world, SENDER)[-1]["blocked"] == "image"


def test_a_provider_that_cannot_send_files_gives_a_card_with_no_button(world):
    given(world, caps={"buttons": True, "documents": True})
    send_to(world, SENDER)
    assert files(world) == [] and ledger_cards(world, SENDER)[-1]["whole"] is False
    assert APPROVE not in labels(cards_of(world, SENDER)[-1])


def test_a_provider_that_cannot_tell_if_the_file_arrived_gives_a_card_with_no_button(world, monkeypatch):
    given(world)
    monkeypatch.setattr(world.bridge, "deliver_file", lambda chat, message, attachment, guard_text=False: "m1")      # a plain str: the provider never said
    send_to(world, SENDER)
    [record] = ledger_cards(world, SENDER)
    assert record["blocked"] == "image" and record["image_sha256"] is None and record["approvable"] is False
    assert APPROVE not in labels(cards_of(world, SENDER)[-1])


def test_an_image_over_what_the_app_takes_is_not_sent(world):
    given(world, caps=dict(CAPS, max_send_bytes=10))
    send_to(world, SENDER)
    assert files(world) == [] and ledger_cards(world, SENDER)[-1]["blocked"] == "image"


def test_a_deferred_image_keeps_the_card_and_records_nothing(world, monkeypatch):
    given(world)
    providers = st.load("messaging_provider")
    deferred = []

    def refuse(chat, message, guard_text=False):
        raise providers.MessengerError("deferred", "not now")
    monkeypatch.setattr(world.bridge, "deliver", refuse)
    monkeypatch.setattr(world.bridge, "defer", lambda project, item, chat: deferred.append(item["id"]))
    assert world.bridge._send_card(world.projects[0], world.bridge.settings(world.projects[0]), world.items[7], SENDER) is False
    assert deferred == [7] and world.sent() == [] and world.bridge.ledger.data["cards"] == []


def test_a_sender_without_the_grant_is_sent_no_image_and_post_image_is_never_asked(world):
    given(world, policy=OPEN_POLICY)
    send_to(world, SENDER)
    assert files(world) == [] and world.asked == []
    [record] = ledger_cards(world, SENDER)
    assert record["approvable"] is False and record["image_sha256"] is None


def test_a_text_only_post_is_sent_as_before(world):
    given(world)
    world.items[7] = post(7)
    del world.items[7]["effect_image_sha256"]
    send_to(world, SENDER)
    assert files(world) == [] and world.asked == [] and messaging_post_image.applies(world.items[7]) is False
    assert messaging_post_image.applies(post()) is True and messaging_post_image.applies(post(effect_on_cards=False)) is False
    assert messaging_post_image.applies(post(sha="nothex")) is False
    assert APPROVE in labels(cards_of(world, SENDER)[-1])


@pytest.mark.parametrize("record", [{"image_sha256": None}, {"image_sha256": "f" * 64}, {}])
def test_limit_44_a_forged_or_stale_record_approves_nothing(world, record):
    given(world)
    send_to(world, SENDER)
    card = ledger_cards(world, SENDER)[-1]
    card.pop("image_sha256", None)
    card.update(record)      # whole and approvable stay True: a forged or legacy record
    [button] = [a["id"] for a in cards_of(world, SENDER)[-1]["actions"] if a["label"] == APPROVE]
    world.say(None, action=button)
    world.say(f"/approve 7 {HASH}")
    assert approvals(world) == []
    assert any("did not arrive in this chat with this card" in t for t in world.texts())


def test_a_card_word_on_the_failed_card_approves_nothing(world):
    given(world, caps=dict(CAPS, buttons=False))      # no buttons: a word decides a whole card, so the word is what PB19 must stop
    send_to(world, SENDER)
    (world.standin / "file_fail.json").write_text("true")
    send_to(world, OTHER)
    world.say("yes", sender=OTHER, chat=OTHER)
    world.say("approve", sender=OTHER, chat=OTHER)
    assert approvals(world) == []
    world.say("yes", sender=SENDER, chat=SENDER)
    assert [(c["pending_id"], c.get("sha256")) for c in approvals(world)] == [(7, HASH)]


def test_a_tick_never_resends_a_card_whose_image_failed_and_pending_does_once(world):
    given(world, senders=(SENDER,))
    (world.standin / "file_fail.json").write_text("true")
    world.bridge.tick()
    n = len(world.sent())
    world.bridge.tick()
    assert len(world.sent()) == n, "a tick does not try a blocked card again"
    (world.standin / "file_fail.json").write_text("false")
    world.say("/pending")
    assert len(world.sent()) > n and ledger_cards(world, SENDER)[-1]["approvable"] is True
