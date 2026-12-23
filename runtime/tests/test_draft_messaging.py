"""The draft of a new video on a messaging app (package VQ-P11-2; runtime/ops_media_preview.py `video_draft_preview`, runtime/ops_media_phone.py, runtime/messaging_video.py): the draft goes
only under the existing grant of the preview of a delivery, never under a new one, falls back to "it is on this computer's page" when there is no grant, no video type or the file is over the
cap; a reply `continue` to the draft's card approves the draft the card names by its hash, and a correction sends the video back for a new draft. Offline, real operations layer over the
renderer fake of media_kit; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_draft_messaging.py
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import standin_tree as st
from media_kit import ops, ops_core, open_items, run_task, sha, task_row, to_review, work_file, world  # noqa: F401  (world is a fixture)
from test_step_media_draft import ONE, answer_and_run, draft_name
from test_ops_media_preview import IDENT, POLICIES, READER, SENDER, accept, refused

preview = st.load("ops_media_preview")
phone = st.load("ops_media_phone")
messaging_video = st.load("messaging_video")
consent = st.load("ops_media_consent")
phrases = st.load("phrases")


def to_draft(world):
    world["engine"].draft_mode = "ok"
    task = to_review(world)
    out = answer_and_run(world, task)
    assert out["stopped"] == "draft-review", out
    return task


def grant(world, policy=("read", "answer", "approve-effect-deliver", "media-phone")):
    accept(world, policies={"approver": list(policy), "reader": ["read"]}, channels={"messaging": "approver"},
           messaging={"senders": {"telegram": [IDENT, {"id": READER, "policy": "reader"}]}})


def test_the_draft_goes_to_a_sender_under_the_grant_of_the_preview_of_a_delivery(world):
    grant(world)
    task = to_draft(world)
    got = preview.video_draft_preview(world["path"], task, channel="messaging", sender=SENDER)
    assert got["data"] == ONE and got["kind"] == "video" and got["sha256"] == sha(ONE) and got["name"] == f"draft-{sha(ONE)[:12]}.mp4"


def test_no_other_grant_and_no_other_channel_gets_the_draft(world):
    grant(world)
    task = to_draft(world)
    for channel, sender in ((None, SENDER), ("page", SENDER), ("messaging", None), ("messaging", f"telegram:{READER}")):
        refused(preview.video_draft_preview, world["path"], task, channel=channel, sender=sender)
    grant(world, policy=("read", "media-phone"))      # the group of captions is not the grant of the preview
    refused(preview.video_draft_preview, world["path"], task, channel="messaging", sender=SENDER)
    assert "messaging-preview" in consent.MESSAGING_WORDS and not any("draft" in w for w in consent.MESSAGING_WORDS), "no new grant word"


def test_a_video_that_waits_at_no_draft_has_none_to_send(world):
    grant(world)
    world["engine"].draft_mode = "unsupported"
    task = to_review(world)
    refused(preview.video_draft_preview, world["path"], task, channel="messaging", sender=SENDER)


def test_a_draft_over_the_cap_is_refused(world, monkeypatch):
    grant(world)
    task = to_draft(world)
    dd = st.load("deliver_document")
    monkeypatch.setattr(dd, "PREVIEW_MAX_BYTES", len(ONE) - 1)
    refused(preview.video_draft_preview, world["path"], task, channel="messaging", sender=SENDER)


def test_a_phone_continue_needs_the_grant_of_the_preview_and_the_approval_is_written_after_the_answer(world):
    grant(world)
    task = to_draft(world)
    [item] = open_items(world, task)
    assert item["payload"]["draft_sha256"] == sha(ONE) and item["payload"]["step"] == {"kind": "media", "step": "draft-review"}
    read = phone.video_phone_reply(world["path"], item["id"], "continue", channel="messaging", sender=SENDER)
    assert read == {"action": "continue", "task": task, "draft": True}
    assert not work_file(world, "draft-approved.json").exists(), "the reply writes nothing: the answer, after the bridge's permission check, is the word"
    with pytest.raises(ops.OpsError):      # a sender who may not answer: the answer is refused, so no approval is ever written
        ops.answer(world["path"], item["id"], "continue", channel="messaging", sender=f"telegram:{READER}")
    assert not work_file(world, "draft-approved.json").exists() and [i["id"] for i in open_items(world, task)] == [item["id"]]
    ops.answer(world["path"], item["id"], "continue", channel="messaging", sender=SENDER)
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "deliver", out      # the approval was written by the answered stop and the draft, its record and the word are deleted once the render exists
    assert not work_file(world, "draft-approved.json").exists()


def test_a_phone_continue_without_the_grant_is_refused_with_the_page_line_and_writes_nothing(world):
    grant(world, policy=("read", "answer", "media-phone"))      # a sender who may answer but holds no grant of the preview: the draft was never sent to this phone
    task = to_draft(world)
    [item] = open_items(world, task)
    read = phone.video_phone_reply(world["path"], item["id"], "continue", channel="messaging", sender=SENDER)
    assert read == {"action": "draft_on_page"}
    assert not work_file(world, "draft-approved.json").exists() and [i["id"] for i in open_items(world, task)] == [item["id"]]
    bridge, videos = sender(world, CAPS)
    card = {"pending_id": item["id"], "kind": "question", "project": "p"}
    videos.bridge.settings = lambda project: {"policy": {}}
    videos.bridge.ops.operations = SimpleNamespace(permitted=lambda *a, **k: True)
    videos.bridge.run_op = lambda project, op, **kw: phone.video_phone_reply(world["path"], kw["pending_id"], kw["text"], channel="messaging", sender=SENDER)
    assert videos.replied({"path": world["path"]}, IDENT, card, "continue") is True and bridge.said == ["VID_DRAFT_ON_PAGE"]


@pytest.mark.parametrize("policy, sent", [(("read", "answer", "approve-effect-deliver", "media-phone"), True), (("read", "answer", "media-phone"), False)])
def test_a_correction_at_the_draft_says_whether_the_new_draft_goes_to_the_phone(world, policy, sent):
    grant(world, policy=policy)
    task = to_draft(world)
    [item] = open_items(world, task)
    seen = st.load("ops_media_edit").view(ops_core.context(world["path"]), task)
    first = seen["view"]["words"][0]["text"]
    out = phone.video_phone_reply(world["path"], item["id"], f"{first} -> Maple", channel="messaging", sender=SENDER)
    assert out["action"] == "edited" and out["draft"] is True and out["sent"] is sent
    bridge, videos = sender(world, CAPS)
    videos._say = lambda chat, project, key, **fields: bridge.said.append(key)
    videos.bridge.settings = lambda project: {"policy": {}}
    videos.bridge.ops.operations = SimpleNamespace(permitted=lambda *a, **k: True)
    videos.bridge.run_op = lambda project, op, **kw: out if op == "video-phone-reply" else {"started": True}
    videos.bridge.start = lambda *a, **k: None
    videos.replied({"path": world["path"]}, IDENT, {"pending_id": item["id"], "kind": "question"}, f"{first} -> Maple")
    assert bridge.said == ["VID_EDITED_DRAFT" if sent else "VID_EDITED_DRAFT_PAGE"]


def test_a_pt_br_project_gets_the_pt_br_body_of_the_draft_question_and_the_english_is_the_stored_one(world):
    grant(world)
    task = to_draft(world)
    [item] = open_items(world, task)
    assert phrases.text("BODY_VIDEO_DRAFT", {"language": "en"}) == item["body"], "the English template is the stored body, character for character"
    assert phrases.text("TITLE_VIDEO_DRAFT", {"language": "en"}) == item["title"]
    pt = phrases.body(item["body"], {"language": "pt-BR"})
    assert pt == phrases.text("BODY_VIDEO_DRAFT", {"language": "pt-BR"}) and pt != item["body"] and "rascunho" in pt
    assert phrases.body(item["body"], {"language": "en"}) == item["body"]


class Bridge:
    """The part of the bridge the sender of a draft uses."""

    def __init__(self, world, caps, fail=None):
        self.ops, self.caps_, self.said, self.sent, self.fail = SimpleNamespace(OpsError=ops.OpsError, video_draft_preview=self._preview), caps, [], [], fail
        self.world = world
        self.messenger = SimpleNamespace(capabilities=lambda: caps)

    def _preview(self, project, task, channel=None, sender=None):
        return preview.video_draft_preview(project, task, channel=channel, sender=sender)

    def key(self, chat):
        return "telegram:" + chat

    def cfg(self, project):
        return {}

    def t(self, key, project=None, **fields):
        self.said.append(key)
        return key

    def deliver_file(self, chat, message, attachment):
        self.sent.append(attachment["name"])
        return SimpleNamespace(document_failed=False)

    def reply(self, chat, text, project, guard=False):
        self.said.append(text)


def sender(world, caps):
    bridge = Bridge(world, caps)
    videos = messaging_video.Videos(bridge)
    videos._say = lambda chat, project, key, **fields: bridge.said.append(key)
    return bridge, videos


CAPS = {"video_types": ["mp4"], "max_video_bytes": 1 << 20}


def test_the_bridge_sends_the_draft_as_a_video_and_else_says_it_is_on_the_page(world):
    grant(world)
    task = to_draft(world)
    project = {"path": world["path"]}
    bridge, videos = sender(world, CAPS)
    videos.draft(project, IDENT, task)
    assert bridge.sent == [f"draft-{sha(ONE)[:12]}.mp4"] and "VID_DRAFT_ON_PAGE" not in bridge.said
    for caps in ({"video_types": [], "max_video_bytes": 1 << 20}, {"video_types": ["mp4"], "max_video_bytes": 10}):      # no video type, over what the app takes
        bridge, videos = sender(world, caps)
        videos.draft(project, IDENT, task)
        assert bridge.sent == [] and bridge.said == ["VID_DRAFT_ON_PAGE"]
    grant(world, policy=("read", "media-phone"))      # no grant of the preview
    bridge, videos = sender(world, CAPS)
    videos.draft(project, IDENT, task)
    assert bridge.sent == [] and bridge.said == ["VID_DRAFT_ON_PAGE"]


def test_the_sentences_exist_in_both_languages_and_the_card_body_is_the_steps_own():
    for tag in ("en", "pt-BR"):
        for key in ("TITLE_VIDEO_DRAFT", "BODY_VIDEO_DRAFT", "VID_DRAFT_ON_PAGE", "VID_EDITED_DRAFT"):
            assert phrases.text(key, {"language": tag})
        assert "{size}" not in phrases.text("VID_DRAFT", {"language": tag}, size="2 MiB")
    step_media = st.load("step_media")
    assert phrases.text("BODY_VIDEO_DRAFT", {"language": "en"}).startswith("A draft of the edit is ready")


def test_a_continue_from_a_sender_who_answers_but_holds_no_preview_is_not_the_word_and_the_stop_asks_again(world):
    grant(world, policy=("read", "answer", "media-phone"))      # may answer, never saw the draft: the draft goes to a phone only under the grant of the preview
    task = to_draft(world)
    [item] = open_items(world, task)
    ops.answer(world["path"], item["id"], "continue", channel="messaging", sender=SENDER)
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "draft-review" and not world["engine"].of("render"), out
    [again] = open_items(world, task)
    assert again["id"] != item["id"] and again["body"].startswith("The draft can be seen on the platform's page (a page opened on a phone cannot show it yet); answer there, or press Render it.") and not work_file(world, "draft-approved.json").exists()
    ops.answer(world["path"], again["id"], "continue", channel="terminal")
    assert run_task(world, task)["stopped"] == "deliver"


def test_a_continue_from_a_sender_who_holds_the_preview_is_the_word_and_the_render_starts(world):
    grant(world)
    task = to_draft(world)
    [item] = open_items(world, task)
    ops.answer(world["path"], item["id"], "continue", channel="messaging", sender=SENDER)
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "deliver" and len(world["engine"].of("render")) == 1, out
