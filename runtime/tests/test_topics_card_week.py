"""Tests of the week argument of the topics card (PB23, I-13): `topics_document.proposed` takes an optional Monday and then offers only the `proposed` rows of that
week, so that a Monday's card offers the prepared week's topics and never an older week's leftovers; the step passes the Monday of its `week` argument. On the stand-in
world of test_topics_card.py. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_topics_card_week.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
from test_topics_card import (CALENDAR, HEAD, RUN_DAY, TABLE_HEAD, add, opened, pending_of, read, row, run_task, state_of, topics_document, world)  # noqa: F401

NOW = RUN_DAY + "T08:00:00+00:00"       # a Thursday: the week of 2026-12-07 is the current one, 2026-12-14 the next


def with_leftovers(next_week_rows=True):
    """The current week still holds a `proposed` row dated after the run day (nobody answered last Monday's card); the next week holds three."""
    text = HEAD.format(status="proposed")
    text += "\n## Week 1: 2026-12-07 (rotation A)\n\n" + TABLE_HEAD
    text += row(1, "tinykv 0.5: TTL without a dependency", status="published", at="2026-12-07T09:00:00-03:00")
    text += row(2, "A leftover topic of the current week", status="proposed", at="2026-12-11T09:00:00-03:00")
    if next_week_rows:
        text += "\n## Week 2: 2026-12-14 (rotation B)\n\n" + TABLE_HEAD
        for i, topic in enumerate(("Next week's first topic", "Next week's second topic", "Next week's third topic")):
            text += row(3 + i, topic, status="proposed", at=f"2026-12-1{4 + 2 * i}T09:00:00-03:00")
    return text


def test_i_13_the_card_offers_only_the_week_of_its_argument(world):
    text = with_leftovers()
    # the pure function: with a week, only that week's rows; without, the earliest week, as before
    slots, left_out, week = topics_document.proposed(text, NOW, "2026-12-14")
    assert week == "2026-12-14" and [s["n"] for s in slots] == [3, 4, 5] and left_out == []
    slots, left_out, week = topics_document.proposed(text, NOW)
    assert week == "2026-12-07" and [s["n"] for s in slots] == [2]
    assert topics_document.proposed(text, NOW, "2026-12-07")[2] == "2026-12-07"
    # the step, with the week of its argument (any date of the week: its Monday is taken)
    open(f"{world['path']}/{CALENDAR}", "w", encoding="utf-8").write(text)
    task = add(world, {"week": "2026-12-16"})
    out = run_task(world, task)
    assert out["ok"] is True and out["task_state"] == "waiting", out
    item = pending_of(world, task)[0]
    assert item["payload"]["effect"]["slots"] == 3
    for needle in ("Next week's first topic", "Next week's third topic"):
        assert needle in item["body"]
    assert "A leftover topic of the current week" not in item["body"]
    assert read(world, CALENDAR) == text, "nothing is written before the approval, and the leftover keeps `proposed`"
    assert "| proposed |" in read(world, CALENDAR).split("## Week 2")[0]


def test_i_13_a_prepared_week_with_no_row_is_the_zero_slot_end_even_with_leftovers(world):
    text = with_leftovers(next_week_rows=False)
    open(f"{world['path']}/{CALENDAR}", "w", encoding="utf-8").write(text)
    assert topics_document.proposed(text, NOW, "2026-12-14") == ([], [], None)
    task = add(world, {"week": "2026-12-14"})
    out = run_task(world, task)
    assert out["nothing"] == "no_posts_planned" and out["task_state"] == "cancelled", out
    assert world["notice"].said == ["no posts planned for week 2026-12-14"]
    assert pending_of(world, task) == [] and read(world, CALENDAR) == text
    assert state_of(world, task) == "cancelled"


def test_a_week_whose_topics_are_already_approved_gets_no_notice_and_fails(world):
    text = with_leftovers(next_week_rows=False)
    text += "\n## Week 2: 2026-12-14 (rotation B)\n\n" + TABLE_HEAD + row(3, "Approved before", status="topic-approved", at="2026-12-14T09:00:00-03:00")
    open(f"{world['path']}/{CALENDAR}", "w", encoding="utf-8").write(text)
    task = add(world, {"week": "2026-12-14"})
    out = run_task(world, task)
    assert out["ok"] is False and out["code"] == "topics_already_approved" and world["notice"].said == [], out
    assert state_of(world, task) == "failed" and read(world, CALENDAR) == text


def test_an_approved_slot_of_another_week_or_of_another_status_does_not_stop_the_notice(world):
    text = with_leftovers(next_week_rows=False)
    text += "\n## Week 2: 2026-12-14 (rotation B)\n\n" + TABLE_HEAD + row(3, "Already out", status="published", at="2026-12-14T09:00:00-03:00")
    text += row(4, "Another week", status="topic-approved", at="2026-12-21T09:00:00-03:00")
    open(f"{world['path']}/{CALENDAR}", "w", encoding="utf-8").write(text)
    task = add(world, {"week": "2026-12-14"})
    assert run_task(world, task)["nothing"] == "no_posts_planned"
    assert world["notice"].said == ["no posts planned for week 2026-12-14"]


def next_week(world, statuses):
    """A calendar whose week of 2026-12-14 holds one slot per status, and the step's task for that week."""
    text = with_leftovers(next_week_rows=False) + "\n## Week 2: 2026-12-14 (rotation B)\n\n" + TABLE_HEAD
    for i, status in enumerate(statuses):
        text += row(3 + i, f"Topic {i}", status=status, at=f"2026-12-1{4 + 2 * i}T09:00:00-03:00")
    open(f"{world['path']}/{CALENDAR}", "w", encoding="utf-8").write(text)
    return add(world, {"week": "2026-12-14"}), text


@pytest.mark.parametrize("statuses", [("drafted",) * 3, ("scheduled", "drafted", "drafted"), ("manual",) * 3, ("scheduled (publish-x)", "published", "published")])
def test_a_week_with_posts_still_in_work_is_never_closed_as_nothing_to_do(world, statuses):
    task, text = next_week(world, statuses)
    out = run_task(world, task)
    assert out["ok"] is False and out["code"] == "topics_already_approved" and world["notice"].said == [], out
    assert state_of(world, task) == "failed" and read(world, CALENDAR) == text


@pytest.mark.parametrize("statuses", [("Proposed",) * 3, ("published", "scheduled publish-x", "published")])
def test_a_status_the_calendar_does_not_know_is_an_unreadable_calendar(world, statuses):
    task, _ = next_week(world, statuses)
    out = run_task(world, task)
    assert out["ok"] is False and out["code"] == "calendar_unreadable" and world["notice"].said == [], out
    assert state_of(world, task) == "failed"


@pytest.mark.parametrize("statuses", [("published", "missed", "failed"), ("published (https://social.example/p/a_(1))",) * 3,
                                      ("failed (token expired)", "published", "missed")])
def test_a_week_whose_posts_are_all_over_is_nothing_to_do(world, statuses):
    task, _ = next_week(world, statuses)
    assert run_task(world, task)["nothing"] == "no_posts_planned"
