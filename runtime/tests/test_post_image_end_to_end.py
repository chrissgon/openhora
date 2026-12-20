"""A post with an image, approved from a messaging card, end to end (package PB19, AC-12): the real messaging bridge over the real operations layer, in the publish world of
test_publish_post.py, with the stand-in messenger of test_messaging.py and two listed telegram senders. The chat that received the image can approve, which schedules ONE job
and publishes nothing; the chat that did not cannot; an image changed after a confirmed card publishes nothing. Offline, no model, no network; every name and id is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_post_image_end_to_end.py
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

import pytest

import standin_tree as st
from test_channel_grants import accept
from test_messaging import FIXTURE
from test_publish_post import IMAGE, PNG, confirmed, fire, opened, posts, scheduled_jobs, world  # noqa: F401  (the post world of test_publish_post.py)

bridge = st.load("messaging_bridge")
ledgers = st.load("messaging_ledger")
providers = st.load("messaging_provider")
shell_kit = st.load("shell_kit")
ops = st.load("ops")

A = "830461975213"
B = "550011223344"
WAIT = 20.0
APPROVE = st.load("phrases").en("EFFECT_LABEL")


def wait_for(condition, seconds=WAIT):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture
def rig(world, tmp_path, monkeypatch):  # noqa: F811
    root = tmp_path / "bench"
    (root / "providers" / "messenger").mkdir(parents=True)
    shutil.copy(st.REPO / "providers" / "resolve.py", root / "providers" / "resolve.py")
    shutil.copy(FIXTURE, root / "providers" / "messenger" / "standin.py")
    folder = tmp_path / "standin"
    folder.mkdir()
    monkeypatch.setenv("STANDIN_DIR", str(folder))
    monkeypatch.setenv("OPENHORA_STATE_DIR", str(tmp_path / "state"))
    (folder / "caps.json").write_text(json.dumps({"send_files": True, "max_send_bytes": 1 << 20, "send_types": ["png"], "buttons": True, "documents": True}))
    file = Path(world["path"]) / "docs" / "workbench" / "runtime.json"
    raw = json.loads(file.read_text())
    raw["messaging"] = {"senders": {"telegram": [A, B]}, "notices": "text", "page_url": None}
    file.write_text(json.dumps(raw))
    accept(world["path"], {"messaging": ["read", "approve-effect-publish"]})
    data = ops.config(world["path"])["data_dir"]
    project = {"id": shell_kit.project_id(world["path"]), "name": "northwind-shop", "path": world["path"], "data_dir": data}
    b = bridge.Bridge(ops, [project], providers.Messenger("telegram", root=str(root)), ledgers.Ledger(data, "telegram"), "telegram", [].append, clock=lambda: "2026-10-17T10:00:00+00:00")

    class Rig:
        pass
    r = Rig()
    r.bridge, r.project, r.folder = b, project, folder

    def sent():
        path = folder / "sent.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []
    r.sent = sent
    r.say = lambda text, sender: b.handle({"update_id": 1, "sender": sender, "chat": sender, "private": True, "text": text, "action": None, "action_ref": None, "reply_to": None})
    r.tap = lambda action, sender: b.handle({"update_id": 1, "sender": sender, "chat": sender, "private": True, "text": None, "action": action, "action_ref": "ref-1", "reply_to": None})
    r.cards = lambda chat: [c for c in b.ledger.data["cards"] if c["chat"] == chat and c.get("kind") == "effect"]
    yield r
    b.stopping.set()
    for thread in list(b.threads):
        thread.join(WAIT)


def jobs_now(world):
    try:
        return len(scheduled_jobs(world))
    except ValueError:      # the scheduler's stand-in is writing its file at this moment
        return -1


def idle(rig):
    assert wait_for(lambda: all(not t.is_alive() for t in list(rig.bridge.threads)))


def test_ac_12_end_to_end_confirmed_chat_schedules_failed_chat_cannot(world, rig):  # noqa: F811
    task, item = opened(world)
    rig.bridge.notify_project(rig.project, only_chat=A)
    (rig.folder / "file_fail.json").write_text("true")
    rig.bridge.notify_project(rig.project, only_chat=B)
    [card_a], [card_b] = rig.cards(A), rig.cards(B)
    assert card_a["image_sha256"] and card_a["approvable"] is True and card_b["image_sha256"] is None and card_b["approvable"] is False
    rig.say(f"/approve {item['id']} {item['payload_sha256']}", B)
    idle(rig)
    assert scheduled_jobs(world) == [] and confirmed(world) == [] and ops.pending(world["path"], item["id"])["status"] == "open"
    [button] = [action for action, op in card_a["actions"].items() if op == "approve"]
    rig.tap(button, A)
    assert wait_for(lambda: jobs_now(world) == 1), "the confirmed chat's tap scheduled one job"
    idle(rig)
    assert confirmed(world) == [] and posts(world) == [], "approving publishes nothing: the job does, at the slot"
    assert fire(world) == 0 and len(posts(world)) == 1


def test_ac_12_end_to_end_image_changed_after_a_confirmed_card_publishes_nothing(world, rig):  # noqa: F811
    task, item = opened(world)
    rig.bridge.notify_project(rig.project, only_chat=A)
    [card_a] = rig.cards(A)
    assert card_a["image_sha256"]
    Path(world["path"], IMAGE).write_bytes(PNG + b"changed after the card")
    [button] = [action for action, op in card_a["actions"].items() if op == "approve"]
    rig.tap(button, A)
    idle(rig)
    assert scheduled_jobs(world) == [] and confirmed(world) == [] and posts(world) == []
    files_before = len([s for s in rig.sent() if s["message"].get("file")])
    rig.say("/pending", A)
    idle(rig)
    assert len([s for s in rig.sent() if s["message"].get("file")]) == files_before, "the changed image is not sent"
    assert ops.pending(world["path"], item["id"])["status"] != "open", "the stale approval closed the decision (PB18): nothing was scheduled"
    assert rig.bridge.resend(rig.project, A, item["id"], force=True) is False      # a closed decision gets no card again, so no image and no button
    assert len([s for s in rig.sent() if s["message"].get("file")]) == files_before


def test_a_week_post_card_with_an_image_gets_its_image_first_and_no_button_in_a_chat_without_a_confirmed_delivery(world, rig):  # noqa: F811
    """PB22's `week-post` decisions are decisions of the word `publish` with publish documents: they get the image, the per-chat button and the check unchanged."""
    import hashlib

    from test_prepare_week import IMAGE_PATH, decision_of, run_week, write_week
    write_week(world, **{"2027-10-11-launch": {"image": IMAGE_PATH}})
    Path(world["path"], IMAGE_PATH).write_bytes(PNG)
    run_week(world)
    item = decision_of(world, "2027-10-11-launch")
    sha = hashlib.sha256(PNG).hexdigest()
    assert ops.pending(world["path"], item["id"])["effect_image_sha256"] == sha
    rig.bridge.notify_project(rig.project, only_chat=A)
    (rig.folder / "file_fail.json").write_text("true")
    rig.bridge.notify_project(rig.project, only_chat=B)
    card_a = [c for c in rig.cards(A) if c["pending_id"] == item["id"]][-1]
    card_b = [c for c in rig.cards(B) if c["pending_id"] == item["id"]][-1]
    assert card_a["image_sha256"] == sha and card_a["approvable"] is True
    assert card_b["image_sha256"] is None and card_b["approvable"] is False and card_b["blocked"] == "image"
    assert not any(op == "approve" for op in card_b["actions"].values())
    rig.say(f"/approve {item['id']} {item['payload_sha256']}", B)
    idle(rig)
    assert scheduled_jobs(world) == [] and ops.pending(world["path"], item["id"])["status"] == "open"


def test_a_forged_card_record_in_the_failed_chat_is_refused_by_the_image_check_over_the_real_ops(world, rig):  # noqa: F811
    task, item = opened(world)
    rig.bridge.notify_project(rig.project, only_chat=A)
    (rig.folder / "file_fail.json").write_text("true")
    rig.bridge.notify_project(rig.project, only_chat=B)
    [card_b] = rig.cards(B)
    assert card_b["image_sha256"] is None and card_b["blocked"] == "image"
    card_b.update({"whole": True, "approvable": True})      # forged: whole (so TOO_LONG does not stop it) and approvable, but no image confirmed in this chat
    before = len(rig.sent())
    rig.say(f"/approve {item['id']} {card_b['content_sha256']}", B)
    idle(rig)
    texts = [s["message"].get("text", "") for s in rig.sent()[before:] if s["chat"] == B]
    assert any("did not arrive in this chat with this card" in t for t in texts), texts      # POST_IMAGE_NOT_HERE, not TOO_LONG
    assert scheduled_jobs(world) == [] and confirmed(world) == [] and ops.pending(world["path"], item["id"])["status"] == "open"
