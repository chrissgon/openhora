"""Tests of the rules of a week published by hand (runtime/manual_document.py, runtime/handover_record.py; package PB29). Pure: no store, no messenger, no network. The
address rule is held against the platform data files that are in the repository, and against the check the job that publishes makes (runtime/publish_job.py). Every name is
invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_manual_document.py
"""
from __future__ import annotations

import importlib.util
import json
import os
import re

import pytest

import standin_tree as st

manual_document = st.load("manual_document")
handover_record = st.load("handover_record")
publish_job = st.load("publish_job")
publish_document = st.load("publish_document")
topics_document = st.load("topics_document")

PLATFORMS = st.REPO / "shared" / "references" / "platforms"
INSTAGRAM = json.loads((PLATFORMS / "instagram.json").read_text(encoding="utf-8"))
LINKEDIN = json.loads((PLATFORMS / "linkedin.json").read_text(encoding="utf-8"))
FORMS = {"instagram": manual_document.url_form(INSTAGRAM), "linkedin": manual_document.url_form(LINKEDIN)}
SLOT = "2027-10-11T09:00:00-03:00"


def check(text, platform="instagram"):
    return manual_document.check_address(text, FORMS[platform])


# --- the routine's arguments ----------------------------------------------------------------------------------------------------------------


def test_lead_minutes_takes_5_to_120_and_refuses_the_rest():
    for bad in (4, 121, "15.0", True, "", "-5", "٣", None, 15.0, "1e1", " 15 ", "0005x"):
        with pytest.raises(ValueError, match="lead_minutes"):
            manual_document.lead_minutes(bad)
    assert manual_document.lead_minutes("5") == 5 and manual_document.lead_minutes(120) == 120 and manual_document.lead_minutes("015") == 15
    assert manual_document.manual_arg(" Yes ") == "yes" and manual_document.manual_arg("NO") == "no"
    for bad in ("maybe", "", None, True, 1):
        with pytest.raises(ValueError, match="manual"):
            manual_document.manual_arg(bad)
    assert manual_document.account_kind(" a company page ") == "a company page"
    for bad in ("", " ", "x" * 61, "line\nbreak", "_x", None, "https://x.example"):
        with pytest.raises(ValueError, match="account_kind"):
            manual_document.account_kind(bad)
    assert manual_document.mode_of("yes", True) == "manual-chosen" and manual_document.mode_of("yes", False) == "manual-chosen"
    assert manual_document.mode_of("no", True) == "publish" and manual_document.mode_of("no", False) == "manual-none"


# --- the address of a post (I3) -------------------------------------------------------------------------------------------------------------


def test_check_address_accepts_a_post_of_the_data_file_and_drops_query_and_fragment():
    assert check("https://www.instagram.com/p/Cx1aB2dE3f/") == (None, "https://www.instagram.com/p/Cx1aB2dE3f/")
    assert check("https://www.instagram.com/reel/Cx1aB2dE3f") == (None, "https://www.instagram.com/reel/Cx1aB2dE3f")
    assert check("  https://www.instagram.com/p/Cx1aB2dE3f/?igsh=MTIzNDU2  ") == (None, "https://www.instagram.com/p/Cx1aB2dE3f/")
    assert check("https://www.instagram.com/p/Cx1aB2dE3f/#x") == (None, "https://www.instagram.com/p/Cx1aB2dE3f/")
    assert check("https://WWW.Instagram.com/p/Cx1aB2dE3f/") == (None, "https://www.instagram.com/p/Cx1aB2dE3f/")
    urn = "https://www.linkedin.com/feed/update/urn:li:share:7123456789012345678/"
    assert check(urn + "?utm_source=share&utm_medium=member_desktop", "linkedin") == (None, urn)
    assert check("https://linkedin.com/posts/northwind-co_launch-activity-7123456789012345678-AbCd", "linkedin")[0] is None


def test_check_address_refuses_another_host_path_scheme_user_port_and_text_around():
    cases = [
        ("https://instagram.com/p/Cx1aB2dE3f/", "host"),
        ("https://www.instagram.com.evil.example/p/Cx1aB2dE3f/", "host"),
        ("https://www.instagram.com@evil.example/p/Cx1aB2dE3f/", "not_an_address"),
        ("https://user:pw@www.instagram.com/p/Cx1aB2dE3f/", "not_an_address"),
        ("https://www.instagram.com:443/p/Cx1aB2dE3f/", "not_an_address"),
        ("http://www.instagram.com/p/Cx1aB2dE3f/", "scheme"),
        ("//www.instagram.com/p/Cx1aB2dE3f/", "scheme"),
        ("https://www.instagram.com/stories/northwind/123/", "path"),
        ("https://www.instagram.com/p/Cx1aB2dE3f/extra/", "path"),
        ("https://www.instagram.com/", "path"),
        ("https://lnkd.in/abcDEF", "host"),
        ("here it is https://www.instagram.com/p/Cx1aB2dE3f/ thanks", "not_an_address"),
        ("https://www.instagram.com/p/Cx1aB2dE3f/ https://www.instagram.com/p/Zz9/", "not_an_address"),
        ("https://www.instagr\u0430m.com/p/Cx1aB2dE3f/", "not_an_address"),      # a Cyrillic letter inside the host
        ("https://www.instagram.com./p/Cx1aB2dE3f/", "host"),
        ("www.instagram.com/p/Cx1aB2dE3f/", "scheme"),
        ("", "not_an_address"),
        ("https://" + "a" * 3000, "not_an_address"),
        ("https://www.instagram.com/p/x\x00y", "not_an_address"),
    ]
    for text, reason in cases:
        assert check(text) == (reason, None), text
    assert check("https://www.linkedin.com/in/someone/", "linkedin") == ("path", None)
    assert check(None) == ("not_an_address", None)
    assert manual_document.check_address("https://www.instagram.com/p/Cx1aB2dE3f/", None) == ("no_form", None)
    assert manual_document.url_form({"post": {}}) is None and manual_document.url_form({"post": {"url": {"scheme": "https", "hosts": [], "path_pattern": "x"}}}) is None
    assert manual_document.url_form({"post": {"url": {"scheme": "https", "hosts": ["a.example"], "path_pattern": "("}}}) is None


def test_check_address_never_accepts_what_the_publish_job_refuses():
    accepted = [check(t, p) for p, t in (("instagram", "https://www.instagram.com/p/Cx1aB2dE3f/?igsh=1"), ("instagram", "https://www.instagram.com/reel/Cx1aB2dE3f#a"),
                                          ("linkedin", "https://www.linkedin.com/feed/update/urn:li:ugcPost:7123456789012345678?x=1"),
                                          ("linkedin", "https://linkedin.com/posts/northwind_launch-AbCd/"))]
    for (reason, address), platform in zip(accepted, ("instagram", "instagram", "linkedin", "linkedin")):
        assert reason is None
        assert publish_job.address_in_form(address, str(PLATFORMS / f"{platform}.json")) is True, address


def test_no_platform_host_or_path_is_a_constant_of_the_manual_modules():
    hosts = set()
    for file in PLATFORMS.glob("*.json"):
        if file.name.endswith(".fetch.json"):
            continue
        form = (json.loads(file.read_text(encoding="utf-8")).get("post") or {}).get("url") or {}
        hosts |= set(form.get("hosts") or [])
    names = {f.stem for f in PLATFORMS.glob("*.json") if not f.name.endswith(".fetch.json")}
    assert {"instagram", "linkedin"} <= names and "www.instagram.com" in hosts
    for module in ("manual_document.py", "ops_handover.py", "messaging_handover.py", "step_prepare_week.py", "handover_record.py"):
        source = (st.RUNTIME / module).read_text(encoding="utf-8")
        lowered = source.lower()
        for host in hosts:
            assert host not in lowered, (module, host)
        for name in names:
            assert name not in lowered, (module, name)
        assert "/p/" not in source and "/reel/" not in source and "feed/update" not in source, module


def test_image_line_is_payload_s_own():
    spec = importlib.util.spec_from_file_location("payload_under_test", st.REPO / "skills" / "mkt-publish" / "scripts" / "payload.py")
    payload = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(payload)
    assert manual_document.IMAGE_LINE.pattern == payload.IMAGE_LINE.pattern
    head = "# Post\n\n- Slot: " + SLOT + "\n- Image: docs/assets/cover.jpg\n\n```post\ntext\n- Image: docs/assets/other.jpg\n```\n"
    assert manual_document.image_of(head) == "docs/assets/cover.jpg"
    assert manual_document.image_of("# Post\n\n```post\ntext\n```\n") is None
    with pytest.raises(ValueError, match="image_lines"):
        manual_document.image_of("- Image: a.png\n- Image: b.png\n```post\nx\n```\n")


# --- the times ------------------------------------------------------------------------------------------------------------------------------


def record(**changes):
    base = {"version": 1, "id": "instagram/2027-10-11-launch", "platform": "instagram", "key": "2027-10-11-launch", "content": "docs/marketing/content/2027-10-11-launch.md",
            "task": 4, "mode": "manual-none", "account_kind": None, "slot": SLOT, "lead_minutes": 15, "due_at": "2027-10-11T08:45:00-03:00", "image": None,
            "image_problem": None, "state": "waiting", "sent_at": None, "late": False, "sent_to": [], "reminded_at": None, "address": None, "marked_at": None, "listed": False}
    return {**base, **changes}


def test_phase_waits_sends_sends_late_and_misses():
    assert manual_document.due_at(SLOT, 15) == "2027-10-11T08:45:00-03:00"
    wait, send = "2027-10-11T08:44:59-03:00", "2027-10-11T08:45:00-03:00"
    assert manual_document.phase(record(), wait) == "wait" and manual_document.phase(record(), send) == "send"
    assert manual_document.phase(record(), "2027-10-11T09:00:00-03:00") == "send"
    assert manual_document.phase(record(), "2027-10-11T09:00:01-03:00") == "send-late"
    assert manual_document.phase(record(), "2027-10-11T10:00:00-03:00") == "send-late"
    assert manual_document.phase(record(), "2027-10-11T10:00:01-03:00") == "missed"
    assert manual_document.phase(record(), "2027-10-11T13:00:01Z") == "missed", "a clock in another zone is compared as a time"
    assert manual_document.phase(record(state="missed"), "2027-10-12T10:00:00-03:00") == "done"
    assert manual_document.phase(record(), "not a time") == "done"
    assert manual_document.too_late(SLOT, "2027-10-11T10:00:00-03:00") is False and manual_document.too_late(SLOT, "2027-10-11T10:00:01-03:00") is True
    assert manual_document.too_late("nope", "2027-10-11T10:00:00-03:00") is True


def test_remind_at_is_21h_local_or_an_hour_after_the_slot():
    assert manual_document.remind_at(SLOT) == "2027-10-11T21:00:00-03:00"
    assert manual_document.remind_at("2027-10-11T20:30:00-03:00") == "2027-10-11T21:30:00-03:00"
    sent = record(state="sent", sent_at="2027-10-11T08:45:00-03:00", sent_to=["telegram:830461975213"])
    assert manual_document.phase(sent, "2027-10-11T20:59:59-03:00") == "done"
    assert manual_document.phase(sent, "2027-10-11T21:00:00-03:00") == "remind"
    assert manual_document.phase({**sent, "reminded_at": "2027-10-11T21:00:00-03:00"}, "2027-10-11T22:00:00-03:00") == "done", "the reminder goes once"
    assert manual_document.phase({**sent, "address": "https://www.instagram.com/p/x/"}, "2027-10-11T22:00:00-03:00") == "done"
    assert manual_document.earlier_status(sent, "2027-10-11T20:00:00-03:00") is None
    assert manual_document.earlier_status(sent, "2027-10-12T09:00:00-03:00") == "unmarked"
    assert manual_document.earlier_status({**sent, "listed": True}, "2027-10-12T09:00:00-03:00") is None
    assert manual_document.earlier_status(record(state="missed"), "2027-10-12T09:00:00-03:00") == "missed"
    assert manual_document.earlier_status(record(), "2027-10-12T09:00:00-03:00") == "missed", "a waiting record past its hour was never sent"
    assert manual_document.earlier_status(record(state="marked", address="https://www.instagram.com/p/x/"), "2027-10-12T09:00:00-03:00") is None
    assert manual_document.slot_parts(SLOT) == {"weekday": 0, "time": "09:00", "zone": "UTC-03:00"}


# --- the calendar cell (I8) -----------------------------------------------------------------------------------------------------------------

CONTENT = "docs/marketing/content/2027-10-11-launch.md"
HEAD = "# Calendar\n\n- Network: instagram\n- Topics: topics approved (2027-10-01)\n\n## Slots\n\n"
TABLE = "| # | When | Pillar | Language | Topic | Serves | Material and source | Approval | Content | Status |\n|---|---|---|---|---|---|---|---|---|---|\n"


def row(n, content, status):
    return f"| {n} | 2027-10-1{n}T09:00:00-03:00 | product | en | topic {n} | goal | note | action | {content} | {status} |\n"


def calendar(*rows):
    return HEAD + TABLE + "".join(rows)


def test_mark_manual_changes_one_cell_and_nothing_else():
    for status in ("drafted", "topic-approved"):
        before = calendar(row(1, "docs/marketing/content/2027-10-09-other.md", "drafted"), row(2, CONTENT, status), row(3, "", "proposed"))
        after, outcome, found = manual_document.mark_manual(before, CONTENT)
        assert (outcome, found) == ("set", status)
        old, new = before.splitlines(keepends=True), after.splitlines(keepends=True)
        assert len(old) == len(new) and [i for i in range(len(old)) if old[i] != new[i]] == [old.index(row(2, CONTENT, status))]
        assert new[old.index(row(2, CONTENT, status))] == row(2, CONTENT, "manual")
    already = calendar(row(2, CONTENT, "manual"))
    assert manual_document.mark_manual(already, CONTENT) == (already, "already", "manual")
    published = calendar(row(2, CONTENT, "published"))
    assert manual_document.mark_manual(published, CONTENT) == (published, "kept", "published")
    none = calendar(row(2, "docs/marketing/content/2027-10-09-other.md", "drafted"))
    assert manual_document.mark_manual(none, CONTENT) == (none, "no_row", None)
    two = calendar(row(1, CONTENT, "drafted"), row(2, CONTENT, "drafted"))
    assert manual_document.mark_manual(two, CONTENT) == (two, "no_row", None)
    padded = calendar(row(2, CONTENT, "drafted").replace("| drafted |", "|   drafted   |"))
    assert "| manual |" in manual_document.mark_manual(padded, CONTENT)[0]
    with pytest.raises(ValueError):
        manual_document.mark_manual(calendar("| 1 | when | only | three |\n"), CONTENT)


# --- the records on disk --------------------------------------------------------------------------------------------------------------------


def test_a_hand_over_record_is_closed_and_the_ledger_lists_by_time(tmp_path):
    good = record()
    assert manual_document.check_handover(good) is good
    for bad in ({**good, "extra": 1}, {k: v for k, v in good.items() if k != "listed"}, record(mode="publish"), record(state="gone"), record(lead_minutes=4),
                record(id="instagram/other"), record(image={"source": "docs/a.jpg"}), record(image={"source": "../a.jpg", "sha256": "0" * 64}), record(sent_to=["nobody"]),
                record(address="two words"), record(slot="2027-10-11"), record(content="docs/marketing/content/x.md"), record(late="no")):
        with pytest.raises(ValueError):
            manual_document.check_handover(bad)
    assert handover_record.read(str(tmp_path), "instagram", good["key"]) is None
    path = handover_record.write(str(tmp_path), good)
    assert oct(os.stat(path).st_mode & 0o777) == "0o600" and oct(os.stat(os.path.dirname(path)).st_mode & 0o777) == "0o700"
    assert handover_record.read(str(tmp_path), "instagram", good["key"]) == good
    later = record(id="instagram/2027-10-13-tips", key="2027-10-13-tips", content="docs/marketing/content/2027-10-13-tips.md", due_at="2027-10-13T08:45:00-03:00",
                   slot="2027-10-13T09:00:00-03:00")
    handover_record.write(str(tmp_path), later)
    assert [r["key"] for r in handover_record.records(str(tmp_path))] == ["2027-10-11-launch", "2027-10-13-tips"]
    (tmp_path / "handovers" / "instagram" / "2027-10-15-bad.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "handovers" / "instagram" / "2027-10-16-big.json").write_text(" " * 20000, encoding="utf-8")
    os.symlink(tmp_path / "handovers" / "instagram" / "2027-10-13-tips.json", tmp_path / "handovers" / "instagram" / "2027-10-17-link.json")
    assert len(handover_record.records(str(tmp_path), "instagram")) == 2
    with pytest.raises(ValueError):
        handover_record.write(str(tmp_path), {**good, "extra": 1})
    assert handover_record.read(str(tmp_path), "../x", "2027-10-11-launch") is None


def test_the_ledger_replaces_an_address_and_lists_the_posts_since_a_time(tmp_path):
    data = str(tmp_path)
    assert handover_record.publish(data, "instagram", "2027-10-11-launch", "https://www.instagram.com/p/aaa/", "2027-10-11T12:00:00Z") is None
    assert handover_record.publish(data, "instagram", "2027-10-11-launch", "https://www.instagram.com/p/bbb/", "2027-10-11T13:00:00Z") == "https://www.instagram.com/p/aaa/"
    handover_record.publish(data, "instagram", "2027-10-09-older", "https://www.instagram.com/p/ccc/", "2027-10-09T10:00:00Z")
    assert handover_record.published_since(data, "instagram", "2027-10-10T00:00:00Z") == [
        {"idempotency_key": "2027-10-11-launch", "post_url": "https://www.instagram.com/p/bbb/", "published_at": "2027-10-11T13:00:00Z", "by_hand": True}]
    assert [p["idempotency_key"] for p in handover_record.published_since(data, "instagram", "2027-10-01T00:00:00Z")] == ["2027-10-09-older", "2027-10-11-launch"]
    assert handover_record.published_since(data, "linkedin", "2027-10-01T00:00:00Z") == []
    with pytest.raises(ValueError):
        handover_record.publish(data, "instagram", "2027-10-11-launch", "not an address", "2027-10-11T13:00:00Z")
    kept = (tmp_path / "published-by-hand" / "instagram" / "2027-10-11-launch.json").read_text(encoding="utf-8")
    assert re.fullmatch(r'\{.*\}\n', kept) and "caption" not in kept
