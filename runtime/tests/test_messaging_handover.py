"""Tests of the hand-over on a messaging app (runtime/messaging_handover.py, row `reply` of runtime/messaging_turn.py; package PB29): the real bridge over the real operations layer, in
the manual world of test_prepare_week_manual.py, with the stand-in messenger of test_messaging.py and two listed telegram senders. A hand-over goes as separate messages with no button,
the image only as the bytes `attach-image` recorded, and only a listed sender's reply to one of them can record the post's address. Offline; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_messaging_handover.py
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import time
from pathlib import Path

import pytest

import standin_tree as st
from test_channel_grants import accept
from test_messaging import FIXTURE
from test_prepare_week import data_dir, path_of
from test_prepare_week_manual import IMAGE_PATH, JPEG, handover_record, ops, ops_handover, prepare, set_clock, manual, world  # noqa: F401

bridge = st.load("messaging_bridge")
ledgers = st.load("messaging_ledger")
providers = st.load("messaging_provider")
shell_kit = st.load("shell_kit")
week_document = st.load("week_document")

A = "830461975213"
B = "550011223344"
C = "990000111222"      # not listed
WAIT = 20.0
IN_WINDOW = "2027-10-11T08:50:00-03:00"
GOOD = "https://www.instagram.com/p/Cabc123xyz/"
ID = "instagram/2027-10-11-launch"


ops_core = st.load("ops_core")


def wait_for(condition, seconds=WAIT):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture
def rig(manual, tmp_path, monkeypatch):  # noqa: F811
    root = tmp_path / "bench"
    (root / "providers" / "messenger").mkdir(parents=True)
    shutil.copy(st.REPO / "providers" / "resolve.py", root / "providers" / "resolve.py")
    shutil.copy(FIXTURE, root / "providers" / "messenger" / "standin.py")
    folder = tmp_path / "standin"
    folder.mkdir()
    monkeypatch.setenv("STANDIN_DIR", str(folder))
    monkeypatch.setenv("OPENHORA_STATE_DIR", str(tmp_path / "state"))
    (folder / "caps.json").write_text(json.dumps({"send_files": True, "max_send_bytes": 1 << 20, "send_types": ["jpg", "jpeg", "png"], "buttons": True, "documents": True}))
    file = Path(manual["path"]) / "docs" / "workbench" / "runtime.json"
    raw = json.loads(file.read_text())
    raw["messaging"] = {"senders": {"telegram": [A, B]}, "notices": "text", "page_url": None}
    file.write_text(json.dumps(raw))
    accept(manual["path"], {"messaging": ["read", "approve-effect-publish"]})
    data = ops.config(manual["path"])["data_dir"]
    project = {"id": shell_kit.project_id(manual["path"]), "name": "northwind-shop", "path": manual["path"], "data_dir": data}
    log = []
    b = bridge.Bridge(ops, [project], providers.Messenger("telegram", root=str(root)), ledgers.Ledger(data, "telegram"), "telegram", log.append,
                      clock=lambda: "2027-10-11T11:50:00+00:00")

    class Rig:
        pass
    r = Rig()
    r.bridge, r.project, r.folder, r.world, r.log = b, project, folder, manual, log

    def sent():
        path = folder / "sent.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []
    r.sent = sent
    r.texts = lambda chat=A: [s["message"]["text"] for s in sent() if s["chat"] == chat and not s["message"].get("file")]
    r.files = lambda chat=A: [s["message"] for s in sent() if s["chat"] == chat and (s["message"].get("file") or s["message"].get("document"))]
    r.cards = lambda chat=A: [c for c in b.ledger.data["cards"] if c["chat"] == chat and c.get("kind") == "handover"]

    def reply(text, sender=A, chat=None, private=True, to=None):
        found = r.cards(sender)
        target = to if to is not None else (found[0]["message_id"] if found else "1")
        b.handle({"update_id": 1, "sender": sender, "chat": chat or sender, "private": private, "text": text, "action": None, "action_ref": None, "reply_to": target})
    r.reply = reply
    yield r
    b.stopping.set()
    for thread in list(b.threads):
        thread.join(WAIT)


def ready(rig, monkeypatch, at=IN_WINDOW, **kw):
    prepare(rig.world, **kw)
    set_clock(monkeypatch, at)
    rig.bridge.handovers.deliver()


def record(rig, key="2027-10-11-launch"):
    return handover_record.read(data_dir(rig.world), "instagram", key)


def test_a_due_hand_over_goes_as_separate_messages_with_no_button_and_the_image_as_a_document(rig, monkeypatch):
    ready(rig, monkeypatch)
    content = (Path(rig.world["path"]) / path_of("2027-10-11-launch")).read_text(encoding="utf-8")
    caption = week_document.blocks(content)["post"]
    texts = rig.texts()
    assert len(texts) == 2 and "To post by hand:" in texts[0] and texts[1] == caption, texts
    assert "Reply to this message with the post's address." in texts[0] and "instagram" in texts[0]
    [doc] = rig.files()
    assert doc["file"]["bytes_hex"] == JPEG.hex()
    assert all(not s["message"].get("actions") for s in rig.sent() if s["chat"] == A), "no button"
    assert len(rig.cards(A)) == 3 and len(rig.cards(B)) == 3, "each message is a ledger record of kind handover, for each listed chat"
    assert record(rig)["state"] == "sent"
    assert set(record(rig)["sent_to"]) == {"telegram:" + A, "telegram:" + B}
    assert record(rig, "2027-10-13-tips")["state"] == "waiting", "the second slot is not due yet"


def test_the_same_hand_over_is_not_sent_twice(rig, monkeypatch):
    ready(rig, monkeypatch)
    before = len(rig.sent())
    rig.bridge.handovers.deliver()
    assert len(rig.sent()) == before


def test_the_message_before_its_lead_is_not_sent(rig, monkeypatch):
    ready(rig, monkeypatch, at="2027-10-11T08:44:00-03:00")
    assert rig.sent() == [] and record(rig)["state"] == "waiting"


def test_a_late_hand_over_says_so_first(rig, monkeypatch):
    ready(rig, monkeypatch, at="2027-10-11T09:30:00-03:00")
    assert rig.texts()[0].startswith("Late: this post's slot, 09:00, has passed.")
    assert record(rig)["late"] is True


def test_an_image_whose_bytes_do_not_hash_to_the_record_is_not_sent(rig, monkeypatch):
    prepare(rig.world)
    Path(rig.world["path"], IMAGE_PATH).write_bytes(JPEG + b" changed after it was attached")
    set_clock(monkeypatch, IN_WINDOW)
    rig.bridge.handovers.deliver()
    assert rig.files() == [] and rig.files(B) == [], "no file went out, to any chat"
    assert any("it changed after it was attached" in t for t in rig.texts()), rig.texts()
    assert record(rig)["state"] == "sent", "the rest of the hand-over was sent"
    assert not any(JPEG.hex()[:20] in json.dumps(s) for s in rig.sent())


def test_an_image_the_attach_step_did_not_record_is_not_sent(rig, monkeypatch):
    prepare(rig.world, image=False)
    set_clock(monkeypatch, IN_WINDOW)
    Path(rig.world["path"], IMAGE_PATH).parent.mkdir(parents=True, exist_ok=True)
    Path(rig.world["path"], IMAGE_PATH).write_bytes(JPEG)
    rig.bridge.handovers.deliver()
    assert rig.files() == []


def test_an_app_set_to_counts_gets_the_head_only(rig, monkeypatch):
    prepare(rig.world)
    file = Path(rig.world["path"]) / "docs" / "workbench" / "runtime.json"
    raw = json.loads(file.read_text())
    raw["messaging"]["notices"] = "count"
    file.write_text(json.dumps(raw))
    accept(rig.world["path"], {"messaging": ["read", "approve-effect-publish"]})
    set_clock(monkeypatch, IN_WINDOW)
    rig.bridge.handovers.deliver()
    texts = rig.texts()
    assert len(texts) == 1 and "counts only" in texts[0] and rig.files() == []
    assert "Launch day" not in texts[0]


def test_a_reply_to_a_hand_over_with_the_posts_address_records_it_and_marks_the_calendar(rig, monkeypatch):
    ready(rig, monkeypatch)
    rig.reply(GOOD)
    assert record(rig)["state"] == "marked" and record(rig)["address"] == GOOD
    assert rig.texts()[-1] == f"Recorded: {GOOD}. Its calendar slot is now manual."
    calendar = (Path(rig.world["path"]) / "docs" / "marketing" / "calendar.md").read_text(encoding="utf-8")
    assert calendar.count("| manual |") == 1
    ledger = json.loads((Path(data_dir(rig.world)) / "published-by-hand" / "instagram" / "2027-10-11-launch.json").read_text())
    assert GOOD in json.dumps(ledger)


@pytest.mark.parametrize("text", ["http://www.instagram.com/p/Cabc123xyz/", "https://example.org/p/Cabc123xyz/", "https://www.instagram.com/explore/",
                                  "https://www.instagram.com/p/Cabc123xyz/ https://www.instagram.com/p/Other/", "done!"])
def test_a_reply_that_is_not_the_platforms_address_records_nothing(rig, monkeypatch, text):
    ready(rig, monkeypatch)
    calendar = Path(rig.world["path"]) / "docs" / "marketing" / "calendar.md"
    before = calendar.read_bytes()
    rig.reply(text)
    assert record(rig)["state"] == "sent" and record(rig)["address"] is None
    assert not (Path(data_dir(rig.world)) / "published-by-hand").exists() and calendar.read_bytes() == before
    assert rig.texts()[-1].startswith(("That is not", "The address must", "That address"))


def test_a_reply_from_an_unlisted_sender_or_a_group_chat_is_dropped(rig, monkeypatch):
    ready(rig, monkeypatch)
    target = rig.cards(A)[0]["message_id"]
    calendar = Path(rig.world["path"]) / "docs" / "marketing" / "calendar.md"
    before, sent_before = calendar.read_bytes(), len(rig.sent())
    rig.reply(GOOD, sender=C, to=target)      # a stranger replies to a message he cannot see, in his own chat
    rig.reply(GOOD, sender=A, chat="-1001234", private=False, to=target)      # a listed sender in a group chat
    rig.reply(GOOD, sender=B, to=target)      # a listed sender, in his own chat, to a message that was sent to the other chat
    assert record(rig)["state"] == "sent" and record(rig)["address"] is None
    assert not (Path(data_dir(rig.world)) / "published-by-hand").exists() and calendar.read_bytes() == before
    assert len(rig.sent()) == sent_before, "nothing is answered to a dropped line"


def test_a_sender_who_lost_the_grant_cannot_record_an_address(rig, monkeypatch):
    ready(rig, monkeypatch)
    accept(rig.world["path"], {"messaging": ["read"]})
    rig.reply(GOOD)
    assert record(rig)["state"] == "sent" and not (Path(data_dir(rig.world)) / "published-by-hand").exists()


def test_a_second_address_replaces_the_first_and_says_so(rig, monkeypatch):
    ready(rig, monkeypatch)
    rig.reply(GOOD)
    rig.reply("https://www.instagram.com/reel/Zzz999/")
    assert record(rig)["address"] == "https://www.instagram.com/reel/Zzz999/"
    assert rig.texts()[-1].endswith(f"It replaces {GOOD}.")


def test_a_reminder_goes_once_at_nine_in_the_evening_and_a_missed_one_goes_never(rig, monkeypatch):
    ready(rig, monkeypatch)
    before = len(rig.sent())
    set_clock(monkeypatch, "2027-10-11T20:59:00-03:00")
    rig.bridge.handovers.deliver()
    assert len(rig.sent()) == before
    set_clock(monkeypatch, "2027-10-11T21:00:00-03:00")
    rig.bridge.handovers.deliver()
    reminders = [t for t in rig.texts() if t.startswith("No address yet")]
    assert len(reminders) == 1 and record(rig)["reminded_at"] is not None
    rig.bridge.handovers.deliver()
    assert len([t for t in rig.texts() if t.startswith("No address yet")]) == 1
    # the second post's hand-over was never sent: past its hour it is missed and nothing goes
    set_clock(monkeypatch, "2027-10-13T10:01:00-03:00")
    count = len(rig.sent())
    rig.bridge.handovers.deliver()
    assert len(rig.sent()) == count and record(rig, "2027-10-13-tips")["state"] == "missed"


def test_a_chat_without_the_grant_gets_no_hand_over(rig, monkeypatch):
    prepare(rig.world)
    accept(rig.world["path"], {"messaging": ["read"]})
    set_clock(monkeypatch, IN_WINDOW)
    rig.bridge.handovers.deliver()
    assert rig.sent() == [] and record(rig)["state"] == "waiting"



def test_the_caption_goes_byte_for_byte(rig, monkeypatch):
    from test_prepare_week import write_content
    prepare(rig.world)
    caption = "Launch day \u2728 is here, caf\u00e9 #one #two\n\nSecond paragraph, with  two spaces and a line\nbreak.\n\n\u2014 the team"
    write_content(rig.world, "2027-10-11-launch", text=caption, comment=None, image=IMAGE_PATH)
    set_clock(monkeypatch, IN_WINDOW)
    rig.bridge.handovers.deliver()
    content = (Path(rig.world["path"]) / path_of("2027-10-11-launch")).read_text(encoding="utf-8")
    assert week_document.blocks(content)["post"] == caption
    assert rig.texts()[1] == caption


def test_a_reply_to_a_message_of_another_chat_goes_to_say(rig, monkeypatch):
    ready(rig, monkeypatch)
    said = []
    monkeypatch.setattr(rig.bridge, "say", lambda project, chat, text: said.append((chat, text)))
    other_chats_message = rig.cards(A)[0]["message_id"]      # a message of A's chat; B replies to it from B's own chat
    rig.reply(GOOD, sender=B, to=other_chats_message)
    assert record(rig)["state"] == "sent" and record(rig)["address"] is None
    assert not (Path(data_dir(rig.world)) / "published-by-hand").exists()
    assert said == [(B, GOOD)], "the ledger is chat-scoped: it is no hand-over message here, so it is an ordinary line"


# --- a mark while another writer holds the project's files (SERVICE-STARTS, #1532) ----------------------------------------------------------------------


def held_files(rig, monkeypatch, wait=0.2):
    """The write lock of the project, held: `close()` lets it go. `wait` is what a writer waits for it."""
    monkeypatch.setattr(ops_core, "WRITE_LOCK_WAIT", wait)
    fd = ops_core._try_lock(ops_core.context(rig.project["path"])["cfg"], "write.lock")
    assert fd is not None
    return lambda: os.close(fd)


def test_a_hand_over_whose_mark_met_busy_files_is_not_sent_again_and_is_marked_later(rig, monkeypatch):
    prepare(rig.world)
    set_clock(monkeypatch, IN_WINDOW)
    close = held_files(rig, monkeypatch)
    rig.bridge.tick_safely()
    sent = len(rig.cards(A))
    monkeypatch.setattr(ops_core, "WRITE_LOCK_WAIT", 40.0)      # the try of a later tick waits its own short time, never this one
    began = time.monotonic()
    rig.bridge.tick_safely()
    assert time.monotonic() - began < 15 and sent and len(rig.cards(A)) == sent and record(rig)["state"] == "waiting"
    close()
    rig.bridge.tick_safely()
    assert record(rig)["state"] == "sent" and len(rig.cards(A)) == sent


def test_a_reminder_of_a_hand_over_whose_mark_met_busy_files_goes_once(rig, monkeypatch):
    ready(rig, monkeypatch)
    set_clock(monkeypatch, "2027-10-11T21:00:00-03:00")
    close = held_files(rig, monkeypatch)
    for _ in range(2):
        rig.bridge.tick_safely()
    assert len([t for t in rig.texts() if t.startswith("No address yet")]) == 1 and record(rig)["reminded_at"] is None
    close()
    rig.bridge.tick_safely()
    assert len([t for t in rig.texts() if t.startswith("No address yet")]) == 1 and record(rig)["reminded_at"] is not None


def of_store():
    error = ops.OpsError("the store at x: database is locked", 1)
    error.of_store = True
    return error


@pytest.mark.parametrize("error", [sqlite3.OperationalError("database is locked"), of_store()], ids=["raw", "refusal of the store"])
def test_a_hand_over_cut_between_two_chats_reaches_the_second_later_and_nobody_twice(rig, monkeypatch, error):
    prepare(rig.world)
    set_clock(monkeypatch, IN_WINDOW)
    real, fail = ops.handover_parts, [error]

    def parts(*a, **kw):
        if kw["sender"].endswith(B) and fail:
            raise fail.pop()
        return real(*a, **kw)
    monkeypatch.setattr(ops, "handover_parts", parts)
    rig.bridge.handovers.deliver()
    first = len(rig.cards(A))
    assert first and not rig.cards(B) and record(rig)["state"] == "waiting"
    rig.bridge.handovers.deliver()
    assert len(rig.cards(A)) == first and rig.cards(B) and record(rig)["state"] == "sent"
    assert record(rig)["sent_to"] == [f"telegram:{A}", f"telegram:{B}"]


def test_the_first_mark_of_a_hand_over_waits_a_short_time_only(rig, monkeypatch):
    prepare(rig.world)
    set_clock(monkeypatch, IN_WINDOW)
    close = held_files(rig, monkeypatch, wait=40.0)
    began = time.monotonic()
    rig.bridge.tick_safely()
    took = time.monotonic() - began
    close()
    assert rig.cards(A) and took < 15


def test_the_first_mark_of_a_reminder_of_a_hand_over_waits_a_short_time_only(rig, monkeypatch):
    ready(rig, monkeypatch)
    set_clock(monkeypatch, "2027-10-11T21:00:00-03:00")
    close = held_files(rig, monkeypatch, wait=40.0)
    began = time.monotonic()
    rig.bridge.tick_safely()
    took = time.monotonic() - began
    close()
    assert took < 15 and record(rig)["reminded_at"] is None
