"""Tests of the week's topics approved in the chat (runtime/step_topics_card.py, runtime/effect_topics.py, runtime/topics_document.py, the notice service of
runtime/ops_step_seams.py; package PB20). The calendar and the state file are fixtures in the shape `mkt-content-plan` writes them, every name is invented, and
no model, platform or provider is called.

What is held, by the issue's own cases:
  * AC-39: a plan that ended with 3 slots `proposed` gives one decision with the 3 topics; approved by its hash (from the chat, once the project granted the
    group), the 3 slots read `topic-approved`, the header reads `topics approved (<date>)`, the state file's calendar row reads `approved`, the decision is
    recorded, and nothing else of either file changes.
  * AC-33 (the notice) and EDGE-17: a week with no `proposed` slot from the run day on sends ONE notice "no posts planned for week <week>" (the step's
    `week` argument, else the Monday after the run day), opens no decision, writes no file.
  * the card's week is the week of the slots offered, never the run day's; a slot dated before the run day, or of a later week, is not offered.
  * EDGE-22: a decision nobody answers stays open, and nothing is written.
  * AC-40: contracts/project-layout.md holds the line about approval fields.
  * the effect is the person's: another hash, a calendar edited after the card, a replay after a half write (only of the very same fields), a half write put
    back when the state file cannot be written, the sources-folder guard, and a refusal that writes nothing for each way the approval can be refused.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_topics_card.py
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

import phrase_kit as pk
import standin_tree as st
from test_channel_grants import accept

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_steps = st.load("ops_steps")
effects = st.load("effects")
effect_topics = st.load("effect_topics")
topics_document = st.load("topics_document")
step_topics_card = st.load("step_topics_card")
operations = st.load("operations")
cards = st.load("messaging_cards")
steps = st.load("steps")

REPO = st.REPO
SENDER = "telegram:830461975213"
RUN_DAY = "2026-12-10"
CALENDAR, STATE = "docs/marketing/calendar.md", "docs/workbench/state.md"

HEAD = """# Content calendar: Dana Example

- Owner: mkt-content-plan
- Language: en
- Status: {status}
- Updated: 2026-12-07
- Reads: strategy, state
- Network: LinkedIn
- Rhythm: 3 posts per week, mon, wed, fri at 09:00 (America/Sao_Paulo)
"""
TABLE_HEAD = """| # | When | Pillar | Language | Topic | Serves | Material and source | Approval | Content | Status |
|---|------|--------|----------|-------|--------|---------------------|----------|---------|--------|
"""


def row(n, topic, status="proposed", pillar="Small tools", at="2026-12-14T09:00:00-03:00", material="docs/notes/2026-12.md, Small tools [4]"):
    return f"| {n} | {at} | {pillar} | EN | {topic} | backend engineers | {material} | plan | — | {status} |\n"


def calendar(statuses=("proposed", "proposed", "proposed"), topics=("tinykv 0.6 keeps zero dependencies", "Why the README went from 200 lines to 60",
                                                                   "Schema in the prompt: invented columns in 4 of 10 answers"), header="proposed"):
    text = HEAD.format(status=header)
    text += "\n## Week 1: 2026-12-07 (rotation A)\n\n" + TABLE_HEAD + row(1, "tinykv 0.5: TTL without a dependency", status="published", at="2026-12-07T09:00:00-03:00")
    text += "\n## Week 2: 2026-12-14 (rotation B)\n\n" + TABLE_HEAD
    for i, (status, topic) in enumerate(zip(statuses, topics)):
        text += row(2 + i, topic, status=status, pillar=("Small tools", "Database performance", "AI for databases")[i % 3], at=f"2026-12-1{4 + 2 * i}T09:00:00-03:00")
    return text + "\n## Sources\n[4] docs/notes/2026-12.md, Dana's notes.\n"


STATE_FILE = """# Workbench state

- Project: Dana Example
- Current flow: none
- Current phase: none
- Updated: 2026-12-07
- Docs in git: code

## Artifacts

| Artifact | Owner skill | Status | Updated |
|----------|-------------|--------|---------|
| docs/brand/strategy.md | brand-strategy | approved | 2026-12-01 |
| docs/marketing/calendar.md | mkt-content-plan | draft | 2026-12-07 |

## Decisions

- 2026-12-01: Posting days are mon, wed, fri at 09:00. (user)

## Open questions

- [ ] none
"""


class Notice:
    """The chat's notice service as a test sees it: what it was told, and how many chats it reached."""

    def __init__(self, reached=1):
        self.said, self.reached = [], reached

    def send(self, text):
        self.said.append(text)
        return self.reached


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("WB_LOCAL_EVIDENCE_DIR", str(tmp_path / "evidence"))
    built = st.build(tmp_path, monkeypatch, lab)
    project = built["project"]
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    (project / "docs" / "marketing").mkdir(parents=True)
    (project / CALENDAR).write_text(calendar(), encoding="utf-8")
    (project / STATE).write_text(STATE_FILE, encoding="utf-8")
    ops.accept_config(str(project), ops.project_config.load(str(project))["sha256"])
    notice = Notice()
    real_services = st.load("ops_step_seams").services
    monkeypatch.setattr(st.load("ops_step_seams"), "services", lambda ctx: {**real_services(ctx), "notice": notice})
    monkeypatch.setattr(effect_topics, "today", lambda: "2026-12-10")
    monkeypatch.setattr(ops_steps, "_now", lambda: RUN_DAY + "T08:00:00+00:00")      # the engine's clock: the run day is fixed, a Thursday
    yield {**built, "path": str(project), "tmp": tmp_path, "notice": notice}


def read(world, rel):
    return Path(world["path"], rel).read_text(encoding="utf-8")


def add(world, args=None):
    ctx = ops_core.context(world["path"])
    return steps.add_task(ctx["store"], ctx["conn"], "topics-card", args or {}, key="topics", title="Approve the topics", text="Approve them.")["task"]


def run_task(world, task):
    ctx = ops_core.context(world["path"])
    if ctx["store"].task_get(ctx["conn"], task)["state"] == "failed":
        ctx["store"].task_retry(ctx["conn"], task)
    return ops_steps.run_step(world["path"], task)


def pending_of(world, task, status="open"):
    ctx = ops_core.context(world["path"])
    return ctx["store"].pending_list(ctx["conn"], status, task)


def state_of(world, task):
    ctx = ops_core.context(world["path"])
    return ctx["store"].task_get(ctx["conn"], task)["state"]


def opened(world):
    task = add(world)
    out = run_task(world, task)
    assert out["ok"] is True and out["task_state"] == "waiting", out
    found = pending_of(world, task)
    assert len(found) == 1
    return task, found[0]


def approve(world, item, channel="terminal", sha=None):
    return ops.approve(world["path"], item["id"], sha256=sha or item["payload_sha256"], channel=channel, sender=SENDER if channel == "messaging" else None)


def card_of(world, item):
    full = ops.pending(world["path"], item["id"])
    found = ops.config(world["path"])
    return cards.build("studio", full, {"buttons": True, "max_buttons": 6, "max_text": 4096, "documents": False, "url_buttons": True, "reply_context": True},
                       found["channels"], "text", None, operations=operations)


# --- the document and its edits (pure) ---------------------------------------------------------------------------------------------------------


def test_the_calendar_is_read_as_the_plan_writes_it_and_only_proposed_slots_with_a_topic_are_offered():
    text = calendar(statuses=("proposed", "drafted", "proposed"), topics=("a topic", "another", ""))
    found, left_out, week = topics_document.proposed(text, RUN_DAY + "T08:00:00+00:00")
    assert [s["n"] for s in found] == [2] and left_out == [4] and week == "2026-12-14"
    assert found[0]["pillar"] == "Small tools" and found[0]["material"].startswith("docs/notes/2026-12.md")


def test_a_row_with_another_number_of_cells_is_not_read_at_all():
    text = calendar().replace("| backend engineers |", "| backend | engineers |", 1)
    with pytest.raises(ValueError):
        topics_document.parse_calendar(text)


def test_approving_the_calendar_changes_the_asked_rows_and_the_header_and_nothing_else():
    before = calendar()
    after = topics_document.approve_calendar(before, [2, 3, 4], "2026-12-10")
    assert after.count("| topic-approved |") == 3 and "| proposed |" not in after and "| published |" in after
    assert "- Status: topics approved (2026-12-10)" in after and "- Status: proposed" not in after
    assert [a for a, b in zip(after.splitlines(), before.splitlines()) if a != b].__len__() == 4, "three rows and the header"
    assert topics_document.half_written(before, after, [2, 3, 4]) and not topics_document.half_written(before, before, [2, 3, 4])
    assert not topics_document.half_written(before, after.replace("| plan |", "| other |", 1), [2, 3, 4]), "one cell more edited is no half write"
    with pytest.raises(ValueError):
        topics_document.approve_calendar(after, [2], "2026-12-11")      # a row that is not proposed is never approved twice


def test_approving_the_state_sets_the_calendars_row_and_adds_one_decision_line():
    after = topics_document.approve_state(STATE_FILE, [2, 3, 4], "2026-12-10")
    assert "| docs/marketing/calendar.md | mkt-content-plan | approved | 2026-12-10 |" in after
    assert "| docs/brand/strategy.md | brand-strategy | approved | 2026-12-01 |" in after
    lines = after.splitlines()
    assert lines.index("- 2026-12-10: Topics approved for calendar rows 2, 3, 4. (mkt-content-plan, approved by user)") == lines.index("- 2026-12-01: Posting days are mon, wed, fri at 09:00. (user)") + 1
    assert len(after.splitlines()) == len(STATE_FILE.splitlines()) + 1
    assert topics_document.state_applied(after, [2, 3, 4]) and not topics_document.state_applied(STATE_FILE, [2, 3, 4])
    with pytest.raises(ValueError):
        topics_document.approve_state("# Workbench state\n\n## Decisions\n\n- x\n", [2], "2026-12-10")


def test_a_state_file_without_a_decisions_section_gets_one():
    bare = STATE_FILE.replace("## Decisions\n\n- 2026-12-01: Posting days are mon, wed, fri at 09:00. (user)\n\n", "")
    after = topics_document.approve_state(bare, [2], "2026-12-10")
    assert after.rstrip().endswith("- 2026-12-10: Topics approved for calendar rows 2. (mkt-content-plan, approved by user)") and "## Decisions" in after


def test_a_document_that_is_not_well_formed_is_refused():
    slot = {"n": 2, "when": "w", "pillar": "p", "language": "EN", "topic": "t", "material": "m"}
    good = topics_document.build(task=1, week="2026-12-07", calendar_sha256="a" * 64, slots=[slot])
    assert topics_document.check(good) is good
    for broken in ({**good, "effect": "send"}, {**good, "slots": []}, {**good, "week": "last week"}, {**good, "extra": 1},
                   {**good, "calendar": {"path": "docs/other.md", "sha256": "a" * 64}}, {**good, "slots": [{**slot, "topic": "two\nlines"}]},
                   {**good, "left_out": [2]}):
        with pytest.raises(ValueError):
            topics_document.check(broken)


# --- AC-39: the card, the approval and the four writes -------------------------------------------------------------------------------------------


def test_the_task_opens_one_effect_with_every_topic_and_writes_nothing(world):
    before = (read(world, CALENDAR), read(world, STATE))
    task, item = opened(world)
    assert item["kind"] == "effect" and item["payload"]["step"] == {"kind": "topics-card", "step": "approval"} and item["payload"]["gate"] == "topics"
    body = item["body"]
    for needle in ("tinykv 0.6 keeps zero dependencies", "Why the README went from 200 lines to 60", "Schema in the prompt", "Small tools", "Database performance",
                   "AI for databases", "docs/notes/2026-12.md, Small tools [4]", item["payload_sha256"], "Nothing is published"):
        assert needle in body, needle
    assert "tinykv 0.5: TTL without a dependency" not in body, "a slot that is not proposed is not on the card"
    assert "tinykv 0.6" not in json.dumps(item["payload"]), "the state keeps counts and hashes, never a topic"
    assert item["payload"]["effect"]["slots"] == 3 and (read(world, CALENDAR), read(world, STATE)) == before
    assert state_of(world, task) == "waiting"
    assert len(ops.pending(world["path"])["pending"]) == 1, "one decision for the week, not one per topic"


def test_the_hash_is_the_hash_of_the_document_which_holds_the_slots_and_the_calendars_hash(world):
    task, item = opened(world)
    cfg = ops_core.context(world["path"])["cfg"]
    path = Path(st.load("ops_step_effects").effect_dir(cfg, task, 0)) / "effect.json"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == item["payload_sha256"] and oct(path.stat().st_mode & 0o777) == "0o600"
    doc = json.loads(path.read_text(encoding="ascii"))
    assert doc["effect"] == "topics" and [s["n"] for s in doc["slots"]] == [2, 3, 4] and doc["left_out"] == []
    assert doc["week"] == "2026-12-14", "the week of the slots, not the week of the run day (2026-12-07)"
    assert doc["calendar"] == {"path": CALENDAR, "sha256": hashlib.sha256(read(world, CALENDAR).encode("utf-8")).hexdigest()}
    assert "date" not in doc, "the day of the approval is read when it is approved"


def test_ac39_the_approve_button_in_the_chat_writes_the_four_things_once(world):
    task, item = opened(world)
    full = ops.pending(world["path"], item["id"])
    assert full["effect_word"] == "topics" and full["effect_on_cards"] is True
    with pytest.raises(ops.OpsError):
        approve(world, item, "messaging")          # the default policy of a messaging app approves no effect
    assert "| proposed |" in read(world, CALENDAR)
    accepted = accept(world["path"], {"messaging": ["read", "approve-effect-topics"]})
    assert [w["group"] for w in accepted["widened"]] == ["approve-effect-topics"] and "topics" in accepted["widened"][0]["means"]
    shown = card_of(world, item)
    assert any(pk.said(a["label"], "EFFECT_LABEL") for a in shown["message"]["actions"]), "the card carries the approve button"
    assert "Schema in the prompt" in shown["message"]["text"], "and the whole text it covers"
    with pytest.raises(ops.OpsError):
        approve(world, item, "messaging", sha="0" * 64)
    assert "| proposed |" in read(world, CALENDAR), "another hash approves nothing"
    done = approve(world, item, "messaging")
    assert done["task_state"] == "done" and state_of(world, task) == "done"
    after, state = read(world, CALENDAR), read(world, STATE)
    assert after.count("| topic-approved |") == 3 and "| proposed |" not in after and "- Status: topics approved (2026-12-10)" in after
    assert "| docs/marketing/calendar.md | mkt-content-plan | approved | 2026-12-10 |" in state
    assert "- 2026-12-10: Topics approved for calendar rows 2, 3, 4. (mkt-content-plan, approved by user)" in state
    assert "| published |" in after and "tinykv 0.5: TTL without a dependency" in after, "the earlier week keeps its row and status"
    with pytest.raises(ops.OpsError):
        approve(world, item, "messaging")
    assert read(world, STATE).count("Topics approved for calendar rows") == 1, "approved once"


def test_the_terminal_approves_it_too_and_no_skill_file_was_written(world):
    task, item = opened(world)
    assert approve(world, item)["task_state"] == "done"
    assert read(world, CALENDAR).count("| topic-approved |") == 3
    assert not Path(world["path"], "skills").exists() and not list(Path(world["tree"], "skills").glob("mkt-*")), "no skill was touched"


def test_a_slot_with_no_topic_yet_is_left_out_and_stays_proposed(world):
    Path(world["path"], CALENDAR).write_text(calendar(topics=("first topic", "second topic", "")), encoding="utf-8")
    task, item = opened(world)
    assert "rows 4" in item["body"] and "no topic yet" in item["body"]
    approve(world, item)
    after = read(world, CALENDAR)
    assert after.count("| topic-approved |") == 2 and after.count("| proposed |") == 1
    assert "rows 2, 3." in read(world, STATE)


def test_when_every_proposed_slot_lacks_its_topic_nothing_is_opened(world):
    Path(world["path"], CALENDAR).write_text(calendar(topics=("", "", "")), encoding="utf-8")
    task = add(world)
    out = run_task(world, task)
    assert out["ok"] is False and out["code"] == "topics_missing" and pending_of(world, task) == [] and world["notice"].said == []


def test_a_state_file_without_the_calendars_row_opens_nothing(world):
    Path(world["path"], STATE).write_text(STATE_FILE.replace("| docs/marketing/calendar.md | mkt-content-plan | draft | 2026-12-07 |\n", ""), encoding="utf-8")
    task = add(world)
    out = run_task(world, task)
    assert out["ok"] is False and out["code"] == "state_row_missing" and pending_of(world, task) == []


# --- AC-33's notice, EDGE-17 and EDGE-22 ---------------------------------------------------------------------------------------------------------


def zero_world(world, text=None):
    Path(world["path"], CALENDAR).write_text(text or calendar(statuses=("published", "published", "published")), encoding="utf-8")
    return add(world)


@pytest.mark.parametrize("make", ["no-proposed", "no-calendar"])
def test_a_week_with_no_slot_sends_one_notice_and_prepares_nothing(world, make):
    before = read(world, STATE)
    if make == "no-calendar":
        Path(world["path"], CALENDAR).unlink()
        task = add(world)
    else:
        task = zero_world(world)
    calendar_before = Path(world["path"], CALENDAR).read_text(encoding="utf-8") if make == "no-proposed" else None
    out = run_task(world, task)
    assert out["ok"] is True and out["nothing"] == "no_posts_planned" and state_of(world, task) == "cancelled", "no task after it runs"
    ctx = ops_core.context(world["path"])
    assert world["notice"].said == ["no posts planned for week 2026-12-14"], "one notice, with the Monday after the run day"
    assert pending_of(world, task, "all") == [], "no card and no approval"
    assert read(world, STATE) == before
    assert calendar_before is None or read(world, CALENDAR) == calendar_before
    assert not Path(world["path"], "docs", "marketing", "content").exists(), "no content file"
    cfg = ctx["cfg"]
    assert not (Path(cfg["data_dir"]) / "step-effects").exists(), "no effect document"


def chain_of_three(world):
    """One request: `topics`, then two skill tasks, each after the one before."""
    ctx = ops_core.context(world["path"])
    made = ctx["store"].request_add(ctx["conn"], title="Week", text="Prepare the week.", flow="demo", tasks=[
        {"key": "topics", "step": "topics-card", "args": {}, "footprint": [], "title": "Topics", "text": "x", "depends_on": []},
        {"key": "copy", "skill": "demo-writes", "title": "Copy", "text": "x", "depends_on": ["topics"], "milestone": False},
        {"key": "brief", "skill": "demo-writes", "title": "Brief", "text": "x", "depends_on": ["copy"], "milestone": True}])
    return made["request"], {t["key"]: t["id"] for t in made["tasks"]}


def rows_of(world, request):
    ctx = ops_core.context(world["path"])
    return {row["id"]: row for row in ctx["store"].tasks_list(ctx["conn"], request)}


def test_a_week_with_no_post_closes_the_three_tasks_and_the_request_and_nothing_is_stuck(world):
    Path(world["path"], CALENDAR).write_text(calendar(statuses=("published", "published", "published")), encoding="utf-8")
    request, ids = chain_of_three(world)
    assert run_task(world, ids["topics"])["nothing"] == "no_posts_planned"
    rows = rows_of(world, request)
    assert {k: rows[i]["state"] for k, i in ids.items()} == {"topics": "cancelled", "copy": "cancelled", "brief": "cancelled"}
    assert {rows[i]["nothing_code"] for i in ids.values()} == {"no_posts_planned"}
    assert rows[request]["state"] == "cancelled" and rows[request]["nothing_code"] == "no_posts_planned"
    now = ops.progress(world["path"])["progress"]
    assert now["requests"] == [] and now["stuck"] == []


def test_a_cancel_that_comes_during_the_notice_wins(world, monkeypatch):
    Path(world["path"], CALENDAR).write_text(calendar(statuses=("published", "published", "published")), encoding="utf-8")
    request, ids = chain_of_three(world)

    def cancel_while_telling(text):
        ops.cancel(world["path"], request, channel="page")
        return 1
    monkeypatch.setattr(world["notice"], "send", cancel_while_telling)
    run_task(world, ids["topics"])
    rows = rows_of(world, request)
    assert {rows[i]["state"] for i in (request, *ids.values())} == {"cancelled"}
    assert {rows[i]["nothing_code"] for i in (request, *ids.values())} == {None}


def test_the_notice_names_the_monday_of_the_week():
    assert step_topics_card.monday_of("2026-12-10T08:00:00+00:00") == "2026-12-07"
    assert step_topics_card.monday_of("2026-12-07T00:00:00+00:00") == "2026-12-07"
    assert step_topics_card.monday_of("2026-12-13T23:59:59+00:00") == "2026-12-07"


def test_the_step_takes_no_argument_but_an_optional_week_that_is_a_date():
    assert step_topics_card.check({}) == {} and step_topics_card.check(None) == {} and step_topics_card.check({"week": "2026-12-21"}) == {"week": "2026-12-21"}
    for bad in ({"week": "x"}, {"week": "2026-13-40"}, {"week": 3}, {"week": "2026-12-21", "other": 1}, {"other": 1}, "week"):
        with pytest.raises(steps.StepFailure):
            step_topics_card.check(bad)


def test_a_notice_no_chat_could_be_told_ends_the_task_with_its_own_code(world):
    world["notice"].reached = 0
    task = zero_world(world)
    out = run_task(world, task)
    assert out["ok"] is False and out["code"] == "notice_not_sent"


def test_the_notice_service_goes_to_each_listed_sender_that_holds_reminders(world):
    raw = json.loads(read(world, "docs/workbench/runtime.json"))
    raw["messaging"] = {"senders": {"telegram": [{"id": "830461975213", "policy": "reader"}, "555000111222"]}, "notices": "text"}
    raw["policies"] = {"reader": ["read", "reminders"]}
    Path(world["path"], "docs/workbench/runtime.json").write_text(json.dumps(raw), encoding="utf-8")
    shown = ops.config(world["path"])
    ops.accept_config(world["path"], shown["sha256"], widen=shown.get("widening_sha256"))
    seams = st.load("ops_step_seams")
    sent = seams.ChatNotice(ops_core.context(world["path"])).send("no posts planned for week 2026-12-07")
    assert sent == 1, "the sender that does not hold the group is not told"
    ctx = ops_core.context(world["path"])
    rows = ctx["store"].reminders_list(ctx["conn"])
    assert [(r["platform"], r["chat"], r["text"]) for r in rows] == [("telegram", "830461975213", "no posts planned for week 2026-12-07")]


def test_ac_no_answer_leaves_the_card_open_and_nothing_prepared(world):
    task, item = opened(world)
    before = (read(world, CALENDAR), read(world, STATE))
    again = run_task(world, task)           # the task is started again with nobody answering: it is still the same decision
    assert again["ran"] is None or again["task_state"] == "waiting"
    assert state_of(world, task) == "waiting"
    assert [p["id"] for p in pending_of(world, task)] == [item["id"]]
    assert (read(world, CALENDAR), read(world, STATE)) == before and "| proposed |" in before[0]
    assert not Path(world["path"], "docs", "marketing", "content").exists(), "nothing is drafted"
    assert world["notice"].said == []


# --- what moves between the card and the approval ----------------------------------------------------------------------------------------------


def test_a_calendar_edited_after_the_card_is_stale_and_writes_nothing(world):
    task, item = opened(world)
    Path(world["path"], CALENDAR).write_text(read(world, CALENDAR).replace("Why the README went from 200 lines to 60", "A topic the person changed"), encoding="utf-8")
    edited, state = read(world, CALENDAR), read(world, STATE)
    with pytest.raises(ops.OpsError) as no:
        approve(world, item)
    assert "changed after the topics were shown" in str(no.value)
    assert read(world, CALENDAR) == edited and read(world, STATE) == state
    assert state_of(world, task) == "ready", "the task starts over from the step that reads the calendar"
    assert pending_of(world, task) == [], "the decision was answered by code"
    again = run_task(world, task)
    assert again["task_state"] == "waiting" and "A topic the person changed" in pending_of(world, task)[0]["body"], "the new card shows the calendar as it is now"


def fail_state_write(monkeypatch, then=None):
    """The write of the state file fails (after the calendar was written); `then` runs first, as a person's edit in between would."""
    real = effect_topics._write

    def fail_on_state(ctx, rel, text):
        if rel == STATE:
            if then:
                then()
            raise effects.EffectError("provider", "the state file could not be written")
        return real(ctx, rel, text)
    monkeypatch.setattr(effect_topics, "_write", fail_on_state)
    return real


def half_write(world):
    """What a crash between the two writes leaves: the calendar approved, the state file as it was."""
    Path(world["path"], CALENDAR).write_text(topics_document.approve_calendar(read(world, CALENDAR), [2, 3, 4], "2026-12-09"), encoding="utf-8")


def test_a_state_file_that_cannot_be_written_puts_the_calendar_back_and_approving_again_writes_both(world, monkeypatch):
    task, item = opened(world)
    before = (read(world, CALENDAR), read(world, STATE))
    real = fail_state_write(monkeypatch)
    with pytest.raises(ops.OpsError):
        approve(world, item)
    assert (read(world, CALENDAR), read(world, STATE)) == before, "the calendar was written first and is put back"
    assert state_of(world, task) != "done", "the decision stays open"
    monkeypatch.setattr(effect_topics, "_write", real)
    assert approve(world, item)["task_state"] == "done"
    assert read(world, CALENDAR).count("| topic-approved |") == 3
    assert "| docs/marketing/calendar.md | mkt-content-plan | approved | 2026-12-10 |" in read(world, STATE)
    assert read(world, STATE).count("Topics approved for calendar rows") == 1


def test_a_failed_state_write_followed_by_a_reject_leaves_the_calendar_as_it_was(world, monkeypatch):
    task, item = opened(world)
    before = (read(world, CALENDAR), read(world, STATE))
    fail_state_write(monkeypatch)
    with pytest.raises(ops.OpsError):
        approve(world, item)
    ops.reject(world["path"], item["id"])
    assert (read(world, CALENDAR), read(world, STATE)) == before and "| topic-approved |" not in read(world, CALENDAR)


def test_a_calendar_the_person_edited_meanwhile_is_not_overwritten_by_the_put_back(world, monkeypatch):
    task, item = opened(world)
    edit = lambda: Path(world["path"], CALENDAR).write_text(read(world, CALENDAR) + "\nA note the person added.\n", encoding="utf-8")      # noqa: E731
    fail_state_write(monkeypatch, then=edit)
    with pytest.raises(ops.OpsError):
        approve(world, item)
    assert "A note the person added." in read(world, CALENDAR) and read(world, CALENDAR).count("| topic-approved |") == 3, "what is not what was written stays"


def test_a_half_write_that_remains_is_finished_by_approving_again(world):
    task, item = opened(world)
    half_write(world)
    assert "| docs/marketing/calendar.md | mkt-content-plan | draft |" in read(world, STATE)
    assert approve(world, item)["task_state"] == "done"
    assert "| docs/marketing/calendar.md | mkt-content-plan | approved | 2026-12-10 |" in read(world, STATE)
    assert read(world, STATE).count("Topics approved for calendar rows") == 1 and read(world, CALENDAR).count("| topic-approved |") == 3


def test_a_half_write_followed_by_an_edited_approval_cell_is_stale_and_writes_nothing(world):
    task, item = opened(world)
    half_write(world)
    Path(world["path"], CALENDAR).write_text(read(world, CALENDAR).replace("| plan |", "| approved by Sam |", 1), encoding="utf-8")
    before = (read(world, CALENDAR), read(world, STATE))
    with pytest.raises(ops.OpsError) as no:
        approve(world, item)
    assert "changed after the topics were shown" in str(no.value) and (read(world, CALENDAR), read(world, STATE)) == before


def test_a_half_write_followed_by_a_new_approved_row_is_stale_and_writes_nothing(world):
    task, item = opened(world)
    half_write(world)
    Path(world["path"], CALENDAR).write_text(read(world, CALENDAR).replace("\n## Sources", row(5, "A row added by hand", status="topic-approved", at="2026-12-19T09:00:00-03:00") + "\n## Sources"), encoding="utf-8")
    before = (read(world, CALENDAR), read(world, STATE))
    with pytest.raises(ops.OpsError) as no:
        approve(world, item)
    assert "changed after the topics were shown" in str(no.value) and (read(world, CALENDAR), read(world, STATE)) == before


def test_a_half_write_with_the_copy_of_the_calendar_gone_is_stale(world):
    task, item = opened(world)
    cfg = ops_core.context(world["path"])["cfg"]
    for found in Path(cfg["data_dir"], "step-effects").rglob("*.orig"):
        found.unlink()
    half_write(world)
    before = (read(world, CALENDAR), read(world, STATE))
    with pytest.raises(ops.OpsError):
        approve(world, item)
    assert (read(world, CALENDAR), read(world, STATE)) == before


def test_the_copy_of_the_calendar_is_kept_beside_the_document_with_mode_0600(world):
    task, item = opened(world)
    cfg = ops_core.context(world["path"])["cfg"]
    copies = list(Path(cfg["data_dir"], "step-effects").rglob("*.orig"))
    assert len(copies) == 1 and oct(copies[0].stat().st_mode & 0o777) == "0o600"
    assert copies[0].read_bytes() == read(world, CALENDAR).encode("utf-8") and copies[0].name == item["payload"]["effect"]["calendar_sha256"] + ".orig"


def test_execute_given_no_guard_refuses_and_writes_nothing(world):
    task, item = opened(world)
    cfg = ops_core.context(world["path"])["cfg"]
    path = Path(st.load("ops_step_effects").effect_dir(cfg, task, 0)) / "effect.json"
    doc = json.loads(path.read_text(encoding="ascii"))
    before = (read(world, CALENDAR), read(world, STATE))
    with pytest.raises(effects.EffectError) as no:
        effect_topics.execute(doc, {}, None, "k", cfg["data_dir"], project=world["path"])
    assert no.value.kind == "deviation" and (read(world, CALENDAR), read(world, STATE)) == before


def test_a_half_write_followed_by_an_edited_topic_is_stale_and_writes_nothing(world):
    task, item = opened(world)
    half_write(world)
    Path(world["path"], CALENDAR).write_text(read(world, CALENDAR).replace("Why the README went from 200 lines to 60", "A topic the person changed"), encoding="utf-8")
    before = (read(world, CALENDAR), read(world, STATE))
    with pytest.raises(ops.OpsError) as no:
        approve(world, item)
    assert "changed after the topics were shown" in str(no.value) and (read(world, CALENDAR), read(world, STATE)) == before
    assert state_of(world, task) == "ready" and pending_of(world, task) == []


def test_rows_approved_by_someone_else_with_no_half_write_are_stale_and_write_nothing(world):
    task, item = opened(world)
    Path(world["path"], CALENDAR).write_text(read(world, CALENDAR).replace("| proposed |", "| topic-approved |"), encoding="utf-8")      # the header still reads proposed
    before = (read(world, CALENDAR), read(world, STATE))
    with pytest.raises(ops.OpsError) as no:
        approve(world, item)
    assert "changed after the topics were shown" in str(no.value) and (read(world, CALENDAR), read(world, STATE)) == before
    assert state_of(world, task) == "ready"


def test_the_state_file_may_change_between_the_card_and_the_approval(world):
    task, item = opened(world)
    Path(world["path"], STATE).write_text(read(world, STATE).replace("- Updated: 2026-12-07", "- Updated: 2026-12-09"), encoding="utf-8")
    assert approve(world, item)["task_state"] == "done"
    assert "- Updated: 2026-12-09" in read(world, STATE) and "approved | 2026-12-10 |" in read(world, STATE)


# --- AC-40 and the registry ------------------------------------------------------------------------------------


def test_ac40_the_layout_contract_holds_the_line_about_approval_fields():
    text = (REPO / "contracts" / "project-layout.md").read_text(encoding="utf-8")
    lines = [ln for ln in text.splitlines() if ln.startswith("- **Approval fields.**")]
    assert len(lines) == 1
    line = lines[0]
    for needle in ("only on the person's recorded approval", "`topics-card`", "`Decision:`", "PB29"):
        assert needle in line, needle


def test_the_kind_is_registered_and_the_word_is_an_effect_kind_with_its_group():
    kind = steps.kind_of("topics-card")
    assert kind.order == ("prepare", "approval") and kind.gates["approval"].word == "topics" and kind.unattended is True
    assert set(kind.footprint({})) == {CALENDAR, STATE}
    assert effects.module_for("topics") is effect_topics and "topics" in operations.EFFECT_APPROVAL_WORDS
    assert "approve-effect-topics" in operations.GROUPS and "approve-effect-topics" in operations.GRANTS["messaging"]
    with pytest.raises(steps.StepFailure):
        kind.check({"week": "x"})
    assert kind.check({}) == {}


# --- the kind runs inside a routine, and the routine alone approves nothing ---------------------------------------------------------------------


def test_the_kind_is_unattended_so_a_routine_may_start_it_and_the_dispatcher_does(world):
    assert steps.kind_of("topics-card").unattended is True and ops_steps.unattended("topics-card") is True
    task = add(world)
    ctx = ops_core.context(world["path"])
    assert ops_steps.may_dispatch(ctx, ctx["store"].task_get(ctx["conn"], task))


def test_started_by_a_routine_with_nobody_present_nothing_is_written_without_a_press(world):
    before = (read(world, CALENDAR), read(world, STATE))
    task = add(world)
    out = ops_steps.run_step(world["path"], task, unattended=True)       # as the dispatcher starts it
    assert out["ok"] is True and out["task_state"] == "waiting", out
    item = pending_of(world, task)[0]
    for _ in range(2):                                                    # the dispatcher comes round again: still the same open decision
        ops_steps.run_step(world["path"], task, unattended=True)
    assert [p["id"] for p in pending_of(world, task)] == [item["id"]] and state_of(world, task) == "waiting"
    assert (read(world, CALENDAR), read(world, STATE)) == before, "no press, nothing written"
    with pytest.raises(ops.OpsError):                                     # a hash that is not the card's is no press
        approve(world, item, sha="0" * 64)
    assert (read(world, CALENDAR), read(world, STATE)) == before
    approve(world, item)
    assert read(world, CALENDAR).count("| topic-approved |") == 3


# --- the week of the card, and the slots that are not offered ----------------------------------------------------------------------------------


def test_the_card_names_the_week_of_the_slots_not_the_week_of_the_run_day(world):
    task, item = opened(world)      # the run day is Thursday 2026-12-10; the slots are of the week of 2026-12-14
    assert "Topics for the week of 2026-12-14" in item["body"] and "2026-12-07" not in item["body"].split("\n")[0]
    assert item["payload"]["effect"]["week"] == "2026-12-14"


def test_a_slot_dated_the_run_day_is_offered(world, monkeypatch):
    monkeypatch.setattr(ops_steps, "_now", lambda: "2026-12-14T00:00:00+00:00")
    task, item = opened(world)
    assert item["payload"]["effect"]["slots"] == 3


def test_an_older_unanswered_week_and_a_later_week_are_not_offered_and_stay_as_they_are(world):
    text = calendar().replace("\n## Sources", "\n## Week 3: 2026-12-21 (rotation A)\n\n" + TABLE_HEAD + row(5, "A later week's topic", at="2026-12-21T09:00:00-03:00") + "\n## Sources")
    text = text.replace("\n## Week 2:", "\n## Week 0: 2026-11-30 (rotation B)\n\n" + TABLE_HEAD + row(9, "An old topic nobody answered", at="2026-12-02T09:00:00-03:00") + "\n## Week 2:")
    Path(world["path"], CALENDAR).write_text(text, encoding="utf-8")
    task, item = opened(world)
    assert "An old topic nobody answered" not in item["body"] and "A later week's topic" not in item["body"]
    assert item["payload"]["effect"]["slots"] == 3 and item["payload"]["effect"]["week"] == "2026-12-14"
    approve(world, item)
    after = read(world, CALENDAR)
    assert after.count("| topic-approved |") == 3 and after.count("| proposed |") == 2
    assert "An old topic nobody answered" in after and "Topics approved for calendar rows 2, 3, 4." in read(world, STATE)


def test_a_week_whose_only_proposed_rows_are_in_the_past_is_the_zero_slot_end(world):
    task = zero_world(world, calendar(statuses=("published", "published", "proposed")).replace("2026-12-18T09", "2026-12-08T09"))
    out = run_task(world, task)
    assert out["nothing"] == "no_posts_planned" and world["notice"].said == ["no posts planned for week 2026-12-14"]
    assert pending_of(world, task, "all") == []


def test_the_zero_slot_notice_names_the_week_of_the_step_argument(world):
    Path(world["path"], CALENDAR).write_text(calendar(statuses=("published", "published", "published")), encoding="utf-8")
    task = add(world, {"week": "2026-12-24"})      # a Thursday: the notice names its Monday
    out = run_task(world, task)
    assert out["nothing"] == "no_posts_planned" and world["notice"].said == ["no posts planned for week 2026-12-21"]


def test_a_slot_is_today_in_its_own_time_zone_not_in_utc(world, monkeypatch):
    local = calendar(statuses=("proposed", "published", "published")).replace("2026-12-14T09:00:00-03:00", "2026-12-13T09:00:00-03:00")
    Path(world["path"], CALENDAR).write_text(local, encoding="utf-8")
    monkeypatch.setattr(ops_steps, "_now", lambda: "2026-12-14T02:00:00+00:00")      # still the evening of the 13th at -03:00
    task, item = opened(world)
    assert item["payload"]["effect"]["slots"] == 1 and item["payload"]["effect"]["week"] == "2026-12-07"
    monkeypatch.setattr(ops_steps, "_now", lambda: "2026-12-14T05:00:00+00:00")      # the 14th at 02:00 there: the slot of the 13th is past
    task = add(world)
    task_out = run_task(world, task)
    assert task_out["nothing"] == "no_posts_planned"
    found, _, week = topics_document.proposed(local, "2026-12-14T02:00:00+00:00")
    assert [s["n"] for s in found] == [2] and week == "2026-12-07"
    assert topics_document.proposed(local, "2026-12-14T05:00:00Z")[2] is None


def test_a_proposed_slot_with_no_date_is_not_read(world):
    Path(world["path"], CALENDAR).write_text(calendar().replace("2026-12-14T09:00:00-03:00", "next Monday"), encoding="utf-8")
    task = add(world)
    out = run_task(world, task)
    assert out["ok"] is False and out["code"] == "calendar_unreadable" and pending_of(world, task, "all") == []


# --- the guard of the sources folder -----------------------------------------------------------------------------------------------------------


def test_the_effect_context_refuses_a_path_in_the_sources_folder_as_a_step_does(world):
    cfg = ops_core.context(world["path"])["cfg"]
    guard = effect_topics.caller(cfg, "")      # what the operation hands `execute`
    inside = os.path.join(cfg["sources_dir"], "anything.md")
    assert guard(cfg["sources_dir"]) is True and guard(inside) is True and guard(os.path.join(world["path"], CALENDAR)) is False
    assert guard(inside) == st.load("sources").inside(cfg, inside)


# --- a refusal writes nothing --------------------------------------------------------------------------------------------------------------------


def untouched(world, before):
    assert (read(world, CALENDAR), read(world, STATE)) == before


def test_the_state_file_gone_between_the_card_and_the_approval_refuses_and_writes_nothing(world):
    task, item = opened(world)
    before_calendar = read(world, CALENDAR)
    Path(world["path"], STATE).unlink()
    with pytest.raises(ops.OpsError) as no:
        approve(world, item)
    assert "nothing was approved" in str(no.value) and read(world, CALENDAR) == before_calendar and not Path(world["path"], STATE).exists()
    assert state_of(world, task) != "done"


def test_the_calendar_row_removed_from_the_state_file_between_the_card_and_the_approval_refuses_and_writes_nothing(world):
    task, item = opened(world)
    Path(world["path"], STATE).write_text(STATE_FILE.replace("| docs/marketing/calendar.md | mkt-content-plan | draft | 2026-12-07 |\n", ""), encoding="utf-8")
    before = (read(world, CALENDAR), read(world, STATE))
    with pytest.raises(ops.OpsError):
        approve(world, item)
    untouched(world, before)
    assert state_of(world, task) != "done"


def sender_world(world, staff_policy=("read", "answer")):
    path = world["path"]
    file = Path(path, "docs", "workbench", "runtime.json")
    raw = json.loads(file.read_text())
    raw["policies"] = {"owner": ["read", "answer", "approve-effect-topics"], "staff": list(staff_policy)}
    raw["messaging"] = {"senders": {"telegram": [{"id": "830461975213", "policy": "owner"}, {"id": "830461975214", "policy": "staff"}]}, "notices": "text"}
    file.write_text(json.dumps(raw))
    shown = ops.config(path)
    ops.accept_config(path, shown["sha256"], widen=shown.get("widening_sha256"))


@pytest.mark.parametrize("sender", ["telegram:830461975214", "telegram:999999999999"], ids=["listed-without-the-group", "not-listed"])
def test_a_sender_whose_profile_lacks_the_group_or_who_is_not_listed_approves_nothing(world, sender):
    sender_world(world)
    task, item = opened(world)
    before = (read(world, CALENDAR), read(world, STATE))
    with pytest.raises(ops.OpsError):
        ops.approve(world["path"], item["id"], sha256=item["payload_sha256"], channel="messaging", sender=sender)
    untouched(world, before)
    assert state_of(world, task) == "waiting" and [p["id"] for p in pending_of(world, task)] == [item["id"]]
    assert ops.approve(world["path"], item["id"], sha256=item["payload_sha256"], channel="messaging", sender="telegram:830461975213")["task_state"] == "done"


# --- limit L85 -----------------------------------------------------------------------------------------------------------------------------------


def test_limit_85_approval_fields_are_written_only_on_a_recorded_approval_of_the_cards_exact_hash(world):
    task, item = opened(world)
    before = (read(world, CALENDAR), read(world, STATE))
    untouched(world, before)      # preparing and opening the card writes no approval field
    with pytest.raises(ops.OpsError):
        approve(world, item, sha="0" * 64)
    untouched(world, before)      # another hash writes none
    for field in ("topic-approved", "topics approved", "Topics approved for calendar rows"):
        assert field not in before[0] + before[1]
    approve(world, item)          # the approval of the card's hash writes the four, through the effect module alone
    assert "topics approved (2026-12-10)" in read(world, CALENDAR) and "Topics approved for calendar rows 2, 3, 4." in read(world, STATE)
    step = Path(REPO, "runtime", "step_topics_card.py").read_text(encoding="utf-8")
    assert "steps.write_file(" not in step and "import effect_topics" not in step and "approve_calendar(" not in step, "the step never writes the fields"
