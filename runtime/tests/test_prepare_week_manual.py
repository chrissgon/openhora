"""Tests of a week published by hand (`prepare-week` in manual mode: runtime/step_prepare_week.py, runtime/manual_document.py, runtime/handover_record.py,
`HandOvers` of runtime/ops_step_handover.py, runtime/week_document.py, runtime/week_summary.py, `_check_flow` of runtime/ops_routines.py; package PB29). The world is
test_publish_post.py's (a stand-in publisher and scheduler, the publishing skill's real script) with a publisher that resolves for no platform where the test says so. In
manual mode the week opens no decision, adds no `week-post` task, schedules no job and never asks the publisher for its check or its dry run: the posts become hand-over
records that the messaging bridge sends (test_messaging_handover.py). Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_prepare_week_manual.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

import standin_tree as st
from test_channel_grants import accept
from test_prepare_week import (COMMENTS, FIRST, HEAD, SLOTS, WEEK, children, data_dir, deliver, open_decisions, path_of, project_file, records, row, run_parent,  # noqa: F401
                               run_week, store, week_task, write_calendar, write_content, write_week)
from test_publish_post import PNG, calls, ops, ops_core, ops_steps, scheduled_jobs, steps, world  # noqa: F401

ops_step_seams = st.load("ops_step_seams")
ops_step_handover = st.load("ops_step_handover")
ops_handover = st.load("ops_handover")
handover_record = st.load("handover_record")
manual_document = st.load("manual_document")
week_summary = st.load("week_summary")
week_document = st.load("week_document")
phrases = st.load("phrases")

NOW = "2027-10-04T09:00:00-03:00"      # the Monday of the week before: nothing is late
INSTAGRAM_HEAD = HEAD.replace("linkedin", "instagram")
JPEG = b"\xff\xd8\xff\xe0" + b"the cover image of the launch"
IMAGE_PATH = "docs/assets/launch.jpg"
A = "telegram:830461975213"
B = "telegram:550011223344"
PLATFORMS = st.REPO / "shared" / "references" / "platforms"


class NoPublisher:
    """A project that has no publisher for the platform: `provider` raises what the real reader raises, and `check` and `preview` are never to be called."""

    def __init__(self):
        self.seen = []

    def provider(self, platform):
        self.seen.append("provider")
        raise ops_step_seams.StepServiceError("not_configured", "no provider")

    def check(self, platform):
        self.seen.append("check")
        raise AssertionError("manual mode never asks the publisher for its check")

    def preview(self, content, platform):
        self.seen.append("preview")
        raise AssertionError("manual mode never asks the publisher for a dry run")


class Spy:
    """The real publisher reader of the world, with every call recorded: a week with the argument `manual` must not reach it at all."""

    def __init__(self, real):
        self.real, self.seen = real, []

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.seen.append(name)
            return getattr(self.real, name)(*args, **kwargs)
        return call


def set_clock(monkeypatch, moment):
    for module in (ops_steps, ops_handover, ops_step_handover):
        monkeypatch.setattr(module, "_now", lambda: moment)
    monkeypatch.setattr(ops_handover, "PLATFORMS_DIR", str(PLATFORMS))


@pytest.fixture
def manual(world, monkeypatch):  # noqa: F811
    """The world with no publisher for any platform, the clock a week before, and the data files of the repository."""
    set_clock(monkeypatch, NOW)
    nobody = NoPublisher()
    current = ops_step_seams.services
    monkeypatch.setattr(ops_step_seams, "services", lambda ctx: {**current(ctx), "publisher": nobody})
    world["nobody"] = nobody
    yield world


def instagram_week(world, keys=("2027-10-11-launch", "2027-10-13-tips"), image=None, head=INSTAGRAM_HEAD):
    """A calendar of the keys (rows in the order given) and a content file for each, with no first comment (the platform takes none)."""
    write_calendar(world, rows=[row(i + 1, SLOTS[key], path_of(key)) for i, key in enumerate(keys)], head=head)
    for key in keys:
        write_content(world, key, comment=None, image=image if key == keys[0] else None)


def plant_attach(world, request, entries, refused=()):
    """An `attach-image` task of the request that is done, as that step leaves it (only its kind, state and result matter to the service)."""
    s, conn = store(world)
    now = "2027-10-01T00:00:00Z"
    result = {"attached": entries, "refused": list(refused), "text_only": []}
    conn.execute("INSERT INTO tasks (parent_id, key, step_kind, state, title, text, created_at, updated_at, step_state, agent) "
                 "VALUES (?, 'attach', 'attach-image', 'done', 't', 'x', ?, ?, ?, 'runtime')",
                 (request, now, now, json.dumps({"steps": {"attach": {"status": "done", "result": result}}})))
    conn.commit()


def prepare(world, args=None, image=True, platform="instagram", keys=("2027-10-11-launch", "2027-10-13-tips")):
    """Prepare the week by hand: returns (task, request, the parent's answer). With `image`, the first post names a JPEG that an attach task of the request recorded."""
    if platform == "instagram":
        instagram_week(world, keys, image=IMAGE_PATH if image else None)
    else:
        write_week(world)
    if image:
        project_file(world, IMAGE_PATH, "")
        Path(world["path"], IMAGE_PATH).write_bytes(JPEG)
    task, request = week_task(world, {"week": WEEK, "platform": platform, **(args or {})})
    if image:
        plant_attach(world, request, [{"post": path_of(keys[0]), "image": IMAGE_PATH, "sha256": hashlib.sha256(JPEG).hexdigest()}])
    return task, request, run_parent(world, task)


def result_of(world, task, step="open"):
    s, conn = store(world)
    return s.task_get(conn, task)["step_state"]["steps"][step]["result"]


def waiting(world):
    return handover_record.records(data_dir(world))


# --- the two ways into manual mode (I5) -----------------------------------------------------------------------------------------------------


def test_a_platform_with_no_publisher_runs_manual_none_and_opens_nothing(manual):
    task, request, out = prepare(manual)
    assert out["ok"] is True and out["task_state"] == "done", json.dumps(out, default=str)
    assert result_of(manual, task, "read")["mode"] == "manual-none"
    assert children(manual, request) == [] and open_decisions(manual) == [] and scheduled_jobs(manual) == [], "no task, no decision, no job"
    assert manual["nobody"].seen == ["provider"], "the one question: does a publisher resolve"
    assert calls(manual) == [], "the publisher stand-in was never started"
    opened = result_of(manual, task)
    assert opened["handovers"] == 2 and opened["cards"] == 0 and opened["earlier"] == 0
    assert {r["mode"] for r in waiting(manual)} == {"manual-none"}


def test_the_manual_argument_wins_over_a_resolving_publisher_and_the_publisher_is_never_called(world, monkeypatch):  # noqa: F811
    set_clock(monkeypatch, NOW)
    spies = []
    current = ops_step_seams.services

    def wrapped(ctx):
        services = current(ctx)
        spies.append(Spy(services["publisher"]))
        return {**services, "publisher": spies[-1]}
    monkeypatch.setattr(ops_step_seams, "services", wrapped)
    task, request, out = prepare(world, {"manual": "yes"}, image=False, platform="linkedin")
    assert out["ok"] is True and out["task_state"] == "done", json.dumps(out, default=str)
    assert result_of(world, task, "read")["mode"] == "manual-chosen"
    assert [s for spy in spies for s in spy.seen] == [], "not even the resolution of the publisher is asked"
    assert calls(world) == [] and children(world, request) == [] and open_decisions(world) == [] and scheduled_jobs(world) == []
    assert [r["key"] for r in waiting(world)] == list(SLOTS), "the three posts of the week, each handed over"


def test_a_resolving_publisher_without_the_argument_runs_the_pb22_path_unchanged(world, monkeypatch):  # noqa: F811
    set_clock(monkeypatch, NOW)
    write_week(world)
    task, request, out = run_week(world)
    assert out["ok"] is True and result_of(world, task, "read")["mode"] == "publish"
    assert len(children(world, request)) == 3 and len(open_decisions(world)) == 3
    [record] = records(world)
    assert record["mode"] == "publish" and record["lead_minutes"] is None and record["handover_chats"] is None and record["earlier"] == []
    assert {p["status"] for p in record["posts"]} == {"card"}
    assert not (Path(data_dir(world)) / "handovers").exists(), "a week with a publisher writes no hand-over"
    assert result_of(world, task) == {"cards": 3, "refused": 0, "late": 0, "after_token": 0, "missing": 0, "summary": "written", "handovers": 0, "earlier": 0}


def test_preparing_the_week_sends_nothing_and_writes_one_waiting_record_per_post(manual):
    task, request, out = prepare(manual)
    assert out["ok"] is True
    assert not (Path(manual["tmp"]) / "standin").exists()
    found = waiting(manual)
    assert [(r["key"], r["state"], r["due_at"], r["lead_minutes"]) for r in found] == [
        ("2027-10-11-launch", "waiting", "2027-10-11T08:45:00-03:00", 15), ("2027-10-13-tips", "waiting", "2027-10-13T08:45:00-03:00", 15)]
    assert found[0]["image"] == {"source": IMAGE_PATH, "sha256": hashlib.sha256(JPEG).hexdigest()} and found[1]["image"] is None
    files = [p.read_text() for p in (Path(data_dir(manual)) / "handovers" / "instagram").glob("*.json")]
    s, conn = store(manual)
    states = [json.dumps(t.get("step_state")) for t in s.tasks_list(conn, request)]
    for key in FIRST:
        for text in files + states:
            assert FIRST[key] not in text and "The rest of the post" not in text, "no caption in a record or a step's state (I10)"


def test_the_summary_says_manual_lists_each_slot_and_the_lead_and_has_no_token_or_approval_line(manual):
    prepare(manual, {"lead_minutes": 30})
    [(chat, text, kw)] = deliver(manual).sent
    assert "by hand: the platform cannot publish on instagram yet." in text
    assert text.count("Handed over here 30 minutes before its slot, to post by hand.") == 2
    assert "Launch day is here" in text and "Mon 09:00 UTC-03:00" in text.replace(" (image", "").replace("Mon 09:00 UTC-03:00: Launch", "Mon 09:00 UTC-03:00") or "09:00 UTC-03:00" in text
    for banned in ("approval card", "token", "Approve", "approve"):
        assert banned not in text.replace("the permission to approve posts", ""), banned


def test_the_summary_says_manual_chosen_for_the_argument(world, monkeypatch):  # noqa: F811
    set_clock(monkeypatch, NOW)
    prepare(world, {"manual": "yes"}, image=False, platform="linkedin")
    [(chat, text, kw)] = deliver(world).sent
    assert "by hand: that is how this project posts on linkedin." in text and "cannot publish on" not in text


def test_the_summary_says_when_no_chat_may_receive_the_hand_overs(manual):
    raw = json.loads((Path(manual["path"]) / "docs" / "workbench" / "runtime.json").read_text())
    assert "senders" not in (raw.get("messaging") or {}), "the world lists no sender"
    prepare(manual)
    [record] = records(manual)
    assert record["handover_chats"] == 0
    [(chat, text, kw)] = deliver(manual).sent
    assert "Nobody may receive the posts to publish by hand yet" in text


def test_the_summary_counts_the_chats_that_may_receive_the_hand_overs(manual):
    file = Path(manual["path"]) / "docs" / "workbench" / "runtime.json"
    raw = json.loads(file.read_text())
    raw["messaging"] = {"senders": {"telegram": ["830461975213", "550011223344"]}, "notices": "text", "page_url": None}
    file.write_text(json.dumps(raw))
    accept(manual["path"], {"messaging": ["read", "approve-effect-publish"]})
    prepare(manual)
    [record] = records(manual)
    assert record["handover_chats"] == 2
    [(chat, text, kw)] = deliver(manual).sent
    assert "Nobody may receive" not in text


def test_a_slot_more_than_an_hour_past_is_late_and_gets_no_record(manual, monkeypatch):
    set_clock(monkeypatch, "2027-10-11T10:00:01-03:00")
    task, request, out = prepare(manual)
    assert out["ok"] is True
    [record] = records(manual)
    assert {p["key"]: p["status"] for p in record["posts"]} == {"2027-10-11-launch": "late", "2027-10-13-tips": "handover"}
    assert [r["key"] for r in waiting(manual)] == ["2027-10-13-tips"]
    [(chat, text, kw)] = deliver(manual).sent
    assert "Its slot passed more than an hour ago: no hand-over." in text


def test_a_slot_within_the_hour_after_it_is_still_handed_over(manual, monkeypatch):
    set_clock(monkeypatch, "2027-10-11T10:00:00-03:00")
    prepare(manual)
    assert [r["key"] for r in waiting(manual)] == ["2027-10-11-launch", "2027-10-13-tips"]


def test_the_image_record_is_the_sha256_attach_image_recorded(manual):
    task, request, out = prepare(manual)
    [first, second] = waiting(manual)
    assert first["image"]["sha256"] == hashlib.sha256(JPEG).hexdigest() and first["image_problem"] is None
    assert result_of(manual, task) and [p.get("image_state") for p in records(manual)[0]["posts"]] == ["ok", None]
    # a post whose Image line names another file than the one attached
    other = Path(manual["path"]) / "docs" / "assets" / "other.jpg"
    other.write_bytes(JPEG + b"x")
    write_content(manual, "2027-10-11-launch", comment=None, image="docs/assets/other.jpg")
    task2, request2 = week_task(manual, {"week": WEEK, "platform": "instagram"})
    plant_attach(manual, request2, [{"post": path_of("2027-10-11-launch"), "image": IMAGE_PATH, "sha256": hashlib.sha256(JPEG).hexdigest()}])
    run_parent(manual, task2)
    assert handover_record.read(data_dir(manual), "instagram", "2027-10-11-launch")["image_problem"] == "other_image"
    assert handover_record.read(data_dir(manual), "instagram", "2027-10-11-launch")["image"] is None
    # a post with an Image line and no attach task at all
    write_content(manual, "2027-10-13-tips", comment=None, image=IMAGE_PATH)
    task3, request3 = week_task(manual, {"week": WEEK, "platform": "instagram"})
    run_parent(manual, task3)
    assert handover_record.read(data_dir(manual), "instagram", "2027-10-13-tips")["image_problem"] == "not_attached"


def test_a_record_that_was_sent_is_kept_when_the_week_is_prepared_again(manual):
    task, request, out = prepare(manual)
    ops_handover.handover_sent(manual["path"], "instagram/2027-10-11-launch", ["telegram:830461975213"], False, channel="messaging")
    task2, request2 = week_task(manual, {"week": WEEK, "platform": "instagram"})
    out = run_parent(manual, task2)
    assert out["ok"] is True and result_of(manual, task2)["handovers"] == 2
    found = {r["key"]: r["state"] for r in waiting(manual)}
    assert found == {"2027-10-11-launch": "sent", "2027-10-13-tips": "waiting"}


def test_instagram_has_no_first_comment_and_its_limits_read():
    data = json.loads((PLATFORMS / "instagram.json").read_text(encoding="utf-8"))
    assert data["post"]["first_comment"] is None
    assert week_document.limits(data) == {"post": 2200, "comment": None, "comment_supported": False}


def test_a_first_comment_on_a_platform_that_takes_none_is_refused_as_before(manual):
    instagram_week(manual)
    write_content(manual, "2027-10-11-launch", comment="a comment")
    task, request = week_task(manual, {"week": WEEK, "platform": "instagram"})
    run_parent(manual, task)
    [record] = records(manual)
    assert {p["key"]: (p["status"], p.get("reason")) for p in record["posts"]}["2027-10-11-launch"] == ("refused", "no_comment_here")
    assert [r["key"] for r in waiting(manual)] == ["2027-10-13-tips"]


# --- the arguments, checked when a task is planned and when a routine is made (AC) ----------------------------------------------------


def test_the_optional_arguments_are_checked_and_an_absent_one_stays_absent():
    kind = steps.kind_of("prepare-week")
    assert kind.check({"week": "2027-W41", "platform": "Instagram"}) == {"week": "2027-10-11", "platform": "instagram"}
    assert kind.check({"week": "2027-W41", "platform": "x", "manual": " YES ", "lead_minutes": "30", "account_kind": "a company page"}) == {
        "week": "2027-10-11", "platform": "x", "manual": "yes", "lead_minutes": 30, "account_kind": "a company page"}
    for name, value in (("manual", "maybe"), ("lead_minutes", "4"), ("lead_minutes", 121), ("lead_minutes", True), ("account_kind", "")):
        with pytest.raises(steps.StepFailure) as e:
            kind.check({"week": "2027-W41", "platform": "x", name: value})
        assert e.value.code == "bad_args" and e.value.field == name and e.value.next


FLOW = {"flow": "week-by-hand", "title": "A week by hand",
        "params": {"lead_minutes": {"description": "minutes before a slot that its hand-over is sent", "type": "text"}},
        "tasks": [{"key": "prepare", "title": "Prepare the week by hand", "text": "Prepare it.", "step": "prepare-week", "depends_on": [], "milestone": False,
                   "args": {"week": "{next_monday}", "platform": "instagram", "manual": "yes", "lead_minutes": "{lead_minutes}"}}]}


def test_lead_minutes_outside_5_to_120_is_refused_when_the_routine_is_created(manual):
    flows = Path(manual["path"]) / "docs" / "workbench" / "flows"
    flows.mkdir(parents=True, exist_ok=True)
    (flows / "week-by-hand.json").write_text(json.dumps(FLOW), encoding="utf-8")
    kw = dict(name="by-hand", flow="week-by-hand", every="week", weekday=1, at="08:00", model="m", channel="terminal")
    for bad in ("4", "121", "fifteen"):
        with pytest.raises(ops.OpsError) as e:
            ops.routine_create(manual["path"], params=[f"lead_minutes={bad}"], **kw)
        assert "lead_minutes" in str(e.value) and "unknown key" not in str(e.value), bad
    made = ops.routine_create(manual["path"], params=["lead_minutes=15"], **kw)
    assert made["routine"]["flow"] == "week-by-hand" if "routine" in made else made


def test_posts_already_open_or_approved_with_a_publisher_get_no_hand_over_when_the_week_is_run_again_by_hand(world, monkeypatch):  # noqa: F811
    """A week prepared with a publisher (a card per post), two posts approved and scheduled, then the same week run with `manual=yes`: no post of it is handed over, so none is posted twice."""
    from test_prepare_week import approve, decision_of
    set_clock(monkeypatch, NOW)
    write_week(world)
    run_week(world)
    for key in ("2027-10-11-launch", "2027-10-15-recap"):
        approve(world, decision_of(world, key))
    task, request = week_task(world, {"week": WEEK, "platform": "linkedin", "manual": "yes"})
    out = run_parent(world, task)
    assert out["ok"] is True and result_of(world, task, "read")["mode"] == "manual-chosen"
    assert waiting(world) == [], "the approved posts are scheduled and the third has its card open: none is handed over"
    [record] = [r for r in records(world) if r["mode"] == "manual-chosen"]
    assert {p["status"] for p in record["posts"]} == {"already_open"}
