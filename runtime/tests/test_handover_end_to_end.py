"""A week published by hand, end to end (package PB29): the routine's week prepared with no publisher, the hand-over sent by the real bridge at its time, the address sent back, the
post listed as published by hand, and the week after saying what was missed or never marked. The rig is the one of test_messaging_handover.py. Offline; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_handover_end_to_end.py
"""
from __future__ import annotations

import json

import standin_tree as st
from test_messaging_handover import A, B, GOOD, ID, IN_WINDOW, ready, record, rig  # noqa: F401
from test_prepare_week import children, data_dir, deliver, open_decisions, path_of, records, row, run_parent, week_task, write_calendar, write_content
from test_prepare_week_manual import INSTAGRAM_HEAD, manual, ops_handover, prepare, set_clock, world  # noqa: F401
from test_publish_post import scheduled_jobs  # noqa: F401

ops_core = st.load("ops_core")
ops_step_seams = st.load("ops_step_seams")


def test_the_week_by_hand_from_the_summary_to_the_address_and_the_next_week(rig, monkeypatch):  # noqa: F811
    world = rig.world
    task, request, out = prepare(world)
    assert out["ok"] is True and children(world, request) == [] and open_decisions(world) == [] and scheduled_jobs(world) == []
    set_clock(monkeypatch, IN_WINDOW)
    rig.bridge.handovers.deliver()
    assert len(rig.texts()) == 2 and len(rig.files()) == 1 and record(rig)["state"] == "sent"
    rig.reply(GOOD)
    assert record(rig)["state"] == "marked" and rig.texts()[-1].startswith("Recorded: " + GOOD)
    assert scheduled_jobs(world) == [], "still no job, no decision, no approval"
    cfg = ops_core.context(world["path"])["cfg"]
    monkeypatch.setattr(ops_step_seams.PublisherReader, "provider", lambda self, platform: (_ for _ in ()).throw(ops_step_seams.StepServiceError("not_configured", "none")))
    found = ops_step_seams.PublishedPosts(cfg, str(st.REPO)).posts("instagram", "2000-01-01T00:00:00+00:00")
    assert [(p["idempotency_key"], p["post_url"], p["by_hand"]) for p in found["posts"]] == [("2027-10-11-launch", GOOD, True)]
    # the week after: the second post of the first week was never handed over (this computer was off), the first was marked
    set_clock(monkeypatch, "2027-10-17T09:00:00-03:00")
    write_calendar(world, rows=[row(1, "2027-10-18T09:00:00-03:00", path_of("2027-10-11-launch"))], head=INSTAGRAM_HEAD)
    write_content(world, "2027-10-11-launch", comment=None)
    task2, request2 = week_task(world, {"week": "2027-W42", "platform": "instagram"})
    assert run_parent(world, task2)["ok"] is True
    [record2] = [r for r in records(world) if r["week"] == "2027-10-18"]
    assert [(e["key"], e["status"]) for e in record2["earlier"]] == [("2027-10-13-tips", "missed")]
    one = deliver(world)
    two = deliver(world)
    sentall = one.sent + two.sent      # one summary a tick: the first week's, then the second's
    hits = [s for s in sentall if "2027-10-13-tips" in s[1]]
    assert len(hits) == 1, [s[1] for s in sentall]
    [(chat, text, kw)] = hits
    assert "it was not sent to you to post, because the platform was off at that time" in text
    # listed once: the next preparation does not list it again
    task3, request3 = week_task(world, {"week": "2027-W42", "platform": "instagram"})
    run_parent(world, task3)
    assert [r for r in records(world) if r["week"] == "2027-10-18"][-1]["earlier"] == []
