"""Tests of the operations helpers of a hand-over (runtime/ops_handover.py, runtime/handover_record.py; package PB29) and of the posts published by hand in `PublishedPosts`. The world
is the one of test_messaging_handover.py. An address is recorded only when it is the platform's own form, from a sender who got the hand-over and still holds the grant; whatever is refused
writes nothing. Offline; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_ops_handover.py
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

import standin_tree as st
from test_channel_grants import accept
from test_messaging_handover import A, B, C, GOOD, ID, IN_WINDOW, ready, record, rig  # noqa: F401
from test_prepare_week import data_dir, open_decisions
from test_publish_post import scheduled_jobs
from test_prepare_week_manual import IMAGE_PATH, JPEG, handover_record, manual, ops, ops_handover, prepare, set_clock, world  # noqa: F401

ops_core = st.load("ops_core")
ops_step_seams = st.load("ops_step_seams")
SENDER = "telegram:" + A
OTHER = "telegram:" + B
STRANGER = "telegram:" + C


def sent(rig, monkeypatch, to=(SENDER,)):
    prepare(rig.world)
    set_clock(monkeypatch, IN_WINDOW)
    ops_handover.handover_sent(rig.world["path"], ID, list(to), False, channel="messaging")


def mark(rig, text, sender=SENDER, channel="messaging", id=ID):
    return ops_handover.handover_mark(rig.world["path"], id, text, channel=channel, sender=sender)


def untouched(rig):
    calendar = Path(rig.world["path"]) / "docs" / "marketing" / "calendar.md"
    return calendar.read_bytes(), not (Path(data_dir(rig.world)) / "published-by-hand").exists(), record(rig)["state"]


@pytest.mark.parametrize("text", ["https://www.instagram.com.evil.example/p/Cabc123xyz/", "https://evil.example/p/Cabc123xyz/", "https://www.instagram.com/stories/x/1/",
                                  "https://user@www.instagram.com/p/Cabc123xyz/",
                                  "https://www.instagram.com:444/p/Cabc123xyz/", "http://www.instagram.com/p/Cabc123xyz/", "www.instagram.com/p/Cabc123xyz/", "", "  ", None, 5])
def test_another_host_or_path_records_nothing(rig, monkeypatch, text):
    sent(rig, monkeypatch)
    before = untouched(rig)
    with pytest.raises(ops_core.OpsError):
        mark(rig, text)
    assert untouched(rig) == before and record(rig)["address"] is None


def test_the_address_is_recorded_once_checked_with_the_ledger_the_record_and_the_calendar(rig, monkeypatch):
    sent(rig, monkeypatch)
    found = mark(rig, " " + GOOD + "\n")
    assert found == {"address": GOOD, "calendar": "set", "status": "drafted", "replaced": None}
    assert record(rig)["state"] == "marked" and record(rig)["address"] == GOOD
    again = mark(rig, "https://www.instagram.com/reel/Zzz999/")
    assert again["replaced"] == GOOD and again["calendar"] == "already"
    text = (Path(rig.world["path"]) / "docs" / "marketing" / "calendar.md").read_text(encoding="utf-8")
    assert text.count("| manual |") == 1 and text.count("| drafted |") == 1
    assert mark(rig, "https://www.instagram.com/reel/Zzz999/")["replaced"] is None


def test_only_a_sender_it_was_sent_to_who_still_holds_the_grant_records_an_address(rig, monkeypatch):
    sent(rig, monkeypatch)
    before = untouched(rig)
    for sender in (OTHER, STRANGER, None, ""):
        with pytest.raises(ops_core.OpsError):
            mark(rig, GOOD, sender=sender)
    with pytest.raises(ops_core.OpsError):
        mark(rig, GOOD, channel="terminal")
    with pytest.raises(ops_core.OpsError):
        mark(rig, GOOD, id="instagram/no-such-post")
    with pytest.raises(ops_core.OpsError):
        mark(rig, GOOD, id="../../etc/passwd")
    accept(rig.world["path"], {"messaging": ["read"]})
    with pytest.raises(ops_core.OpsError):
        mark(rig, GOOD)
    assert untouched(rig) == before


def test_an_address_before_the_hand_over_was_sent_is_refused(rig, monkeypatch):
    prepare(rig.world)
    set_clock(monkeypatch, IN_WINDOW)
    before = untouched(rig)
    with pytest.raises(ops_core.OpsError):
        mark(rig, GOOD)
    assert untouched(rig) == before


def test_the_parts_are_refused_to_a_sender_without_the_grant_and_before_the_time(rig, monkeypatch):
    prepare(rig.world)
    set_clock(monkeypatch, "2027-10-11T08:00:00-03:00")
    with pytest.raises(ops_core.OpsError):
        ops_handover.handover_parts(rig.world["path"], ID, channel="messaging", sender=SENDER)
    set_clock(monkeypatch, IN_WINDOW)
    parts = ops_handover.handover_parts(rig.world["path"], ID, channel="messaging", sender=SENDER)
    assert parts["image"] is not None and parts["image_sha256"] == hashlib.sha256(JPEG).hexdigest()
    for sender, channel in ((STRANGER, "messaging"), (SENDER, "terminal"), (None, "messaging")):
        with pytest.raises(ops_core.OpsError):
            ops_handover.handover_parts(rig.world["path"], ID, channel=channel, sender=sender)


def test_a_record_more_than_an_hour_past_its_slot_is_missed_and_never_sent(rig, monkeypatch):
    prepare(rig.world)
    set_clock(monkeypatch, "2027-10-11T10:01:00-03:00")
    assert [e["id"] for e in ops_handover.handovers_due(rig.world["path"], channel="messaging")] == []
    assert record(rig)["state"] == "missed"
    with pytest.raises(ops_core.OpsError):
        ops_handover.handover_parts(rig.world["path"], ID, channel="messaging", sender=SENDER)


def test_published_posts_lists_the_posts_published_by_hand_when_no_publisher_serves_the_platform(rig, monkeypatch):
    sent(rig, monkeypatch)
    mark(rig, GOOD)
    cfg = ops_core.context(rig.world["path"])["cfg"]

    def nothing(self, platform):
        raise ops_step_seams.StepServiceError("not_configured", "no provider")
    monkeypatch.setattr(ops_step_seams.PublisherReader, "provider", nothing)
    reader = ops_step_seams.PublishedPosts(cfg, str(st.REPO))
    found = reader.posts("instagram", "2000-01-01T00:00:00+00:00")
    assert found["posts"] == [{"idempotency_key": "2027-10-11-launch", "post_url": GOOD, "published_at": found["posts"][0]["published_at"], "by_hand": True}]
    assert reader.posts("instagram", "2999-01-01T00:00:00+00:00")["posts"] == []
    assert reader.posts("linkedin", "2000-01-01T00:00:00+00:00")["posts"] == []


@pytest.mark.parametrize("text", ["https://www.instagram.com/p/Cabc123xyz/?utm=1", "https://www.instagram.com/p/Cabc123xyz/#c", "https://www.instagram.com/p/Cabc123xyz?igsh=abc"])
def test_a_query_or_fragment_is_cut_before_the_address_is_recorded(rig, monkeypatch, text):
    sent(rig, monkeypatch)
    found = mark(rig, text)
    assert "?" not in found["address"] and "#" not in found["address"] and found["address"].startswith("https://www.instagram.com/p/Cabc123xyz")


def test_limit_88_a_post_published_by_hand_is_handed_over_and_its_address_recorded_only_so(rig, monkeypatch):
    """The two halves that no other test joins: the hand-over is a record the bridge's tick sends (no job, no decision), and an address of another host records nothing while the platform's own does."""
    sent(rig, monkeypatch)
    assert scheduled_jobs(rig.world) == [] and open_decisions(rig.world) == []
    before = untouched(rig)
    with pytest.raises(ops_core.OpsError):
        mark(rig, "https://evil.example/p/Cabc123xyz/")
    assert untouched(rig) == before
    assert mark(rig, GOOD)["address"] == GOOD and scheduled_jobs(rig.world) == []


def test_an_image_that_became_a_link_returns_no_bytes(rig, monkeypatch):
    prepare(rig.world)
    set_clock(monkeypatch, IN_WINDOW)
    image = Path(rig.world["path"]) / IMAGE_PATH
    elsewhere = Path(rig.world["path"]).parent / "elsewhere.jpg"
    elsewhere.write_bytes(JPEG)      # the same bytes, behind a link
    image.unlink()
    image.symlink_to(elsewhere)
    parts = ops_handover.handover_parts(rig.world["path"], ID, channel="messaging", sender=SENDER)
    assert parts["image"] is None and parts["image_problem"] in ("missing", "changed")


def test_an_image_changed_after_it_was_attached_returns_no_bytes_and_says_changed(rig, monkeypatch):
    prepare(rig.world)
    set_clock(monkeypatch, IN_WINDOW)
    Path(rig.world["path"], IMAGE_PATH).write_bytes(JPEG + b" changed")
    parts = ops_handover.handover_parts(rig.world["path"], ID, channel="messaging", sender=SENDER)
    assert parts["image"] is None and parts["image_problem"] == "changed" and parts["image_sha256"] == hashlib.sha256(JPEG).hexdigest()


def test_a_sender_who_was_delisted_but_keeps_the_grant_and_is_in_sent_to_is_refused(rig, monkeypatch):
    import json
    sent(rig, monkeypatch)
    before = untouched(rig)
    file = Path(rig.world["path"]) / "docs" / "workbench" / "runtime.json"
    raw = json.loads(file.read_text())
    raw["messaging"]["senders"] = {"telegram": [B]}      # A is no longer listed; the profile's grant stays
    file.write_text(json.dumps(raw))
    accept(rig.world["path"], {"messaging": ["read", "approve-effect-publish"]})
    with pytest.raises(ops_core.OpsError):
        mark(rig, GOOD)
    with pytest.raises(ops_core.OpsError):
        ops_handover.handover_parts(rig.world["path"], ID, channel="messaging", sender=SENDER)
    assert untouched(rig) == before
