"""A week with one image that cannot go out is repaired and started again, through the task itself: `attach-image` fails with nothing written, the image is
repaired, the failed task is retried, and `prepare-week` offers every post. A post can be marked `text only` instead, after the topics were approved.
Every name is invented. No model call.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_attach_image_repair.py
"""
from __future__ import annotations

from pathlib import Path

import pytest

import standin_tree as st
from test_step_attach_image import png
from test_topics_card import CALENDAR, approve, calendar, pending_of, world  # noqa: F401  (the fixture)
from test_week_network import step, task_of, topics

phrases = st.load("phrases")
refusal_note = st.load("refusal_note")

WEEK = "2026-W51"
DIR = f"docs/design/results/social-{WEEK}/"
ARGS = {"platform": "linkedin", "week": WEEK}


def write(world, rel, data):  # noqa: F811
    path = Path(world["path"], rel)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


def drafted(world):  # noqa: F811
    """The week after its topics were approved and its posts written: {content key: content path}, and each calendar row's number."""
    task, out = topics(world, "LinkedIn", "linkedin", calendar())
    assert out.get("stopped") == "approval", out
    [item] = pending_of(world, task)
    approve(world, item)
    assert task_of(world, task)["state"] == "done"
    posts, numbers, lines = {}, [], []
    for line in Path(world["path"], CALENDAR).read_text(encoding="utf-8").split("\n"):
        cells = line.split("|")
        if len(cells) == 12 and cells[10].strip() == "topic-approved":
            key = f"2026-12-{cells[2].strip()[8:10]}-post"
            content = f"docs/marketing/content/{key}.md"
            write(world, content, f"# {key}\n\n- Slot: {cells[2].strip()}\n- Status: draft\n- Network: linkedin\n\n```post\nHello from {key}.\n```\n")
            posts[key], cells[9], cells[10] = content, f" {content} ", " drafted "
            numbers.append(int(cells[1]))
            line = "|".join(cells)
        lines.append(line)
    write(world, CALENDAR, "\n".join(lines))
    return posts, numbers


def images(world, posts, wrong=None):  # noqa: F811
    named = []
    for key in posts:
        rel = f"{DIR}round-1/plain/{key}.png"
        write(world, rel, png(1200 if key == wrong else 1080, 1350))
        named.append(f"| {rel} |\n")
    write(world, f"docs/design/results/social-{WEEK}.md", "# Results\n\n" + "".join(named))


def texts(world, posts):  # noqa: F811
    return {key: Path(world["path"], rel).read_text(encoding="utf-8") for key, rel in posts.items()}


def refused(world, posts, numbers):  # noqa: F811
    first = sorted(posts)[0]
    images(world, posts, wrong=first)
    before = texts(world, posts)
    task, out = step(world, "attach-image", ARGS, "attach")
    assert out["ok"] is False and out["code"] == "images_not_ready", out
    assert texts(world, posts) == before
    values = {"count": "1", "total": str(len(posts)), "column": "Material and source", "missing": "-", "several": "-", "wrong": str(numbers[0])}
    row = task_of(world, task)
    assert row["state"] == "failed" and row["step_state"]["failure"]["next"] == phrases.en("WEEK_IMAGES_NOT_READY").format(**values)
    assert refusal_note.note(row, None, "pt-BR") == phrases.TABLE["pt-BR"]["WEEK_IMAGES_NOT_READY"].format(**values)
    shown = {**row, "note": refusal_note.note(row, None, "pt-BR")}
    with phrases.scope("pt-BR"):
        assert refusal_note.whole([shown])[task] == shown["note"].rstrip(".")
    return task, first


def run_again(world, task):  # noqa: F811
    ctx = st.load("ops_core").context(world["path"])
    ctx["store"].task_retry(ctx["conn"], task)
    return st.load("ops_steps").run_step(world["path"], task)


def prepared(world):  # noqa: F811
    task, out = step(world, "prepare-week", {**ARGS, "manual": "yes"}, "publish")
    assert out["ok"] is True and out.get("done") is True, out
    return task_of(world, task)["step_state"]["steps"]["open"]["result"]["handovers"]


def test_the_image_repaired_and_the_task_retried_attaches_all_and_the_week_is_prepared(world):  # noqa: F811
    posts, numbers = drafted(world)
    task, _first = refused(world, posts, numbers)
    images(world, posts)
    out = run_again(world, task)
    assert out["ok"] is True and out.get("done") is True, out
    for text in texts(world, posts).values():
        assert "- Image: " in text and "blocked" not in text
    assert prepared(world) == len(posts)


def test_a_line_marked_text_only_after_the_topics_were_approved_is_attached_past_and_prepared(world):  # noqa: F811
    posts, numbers = drafted(world)
    task, first = refused(world, posts, numbers)
    calendar_path = Path(world["path"], CALENDAR)
    lines = calendar_path.read_text(encoding="utf-8").split("\n")
    for i, line in enumerate(lines):
        if posts[first] in line:
            cells = line.split("|")
            cells[7] = " text only "
            lines[i] = "|".join(cells)
    calendar_path.write_text("\n".join(lines), encoding="utf-8")
    out = run_again(world, task)
    assert out["ok"] is True and out.get("done") is True, out
    assert "Image:" not in texts(world, posts)[first]
    assert prepared(world) == len(posts)


def test_a_text_only_post_the_old_code_left_blocked_goes_back_to_draft_and_is_prepared(world):  # noqa: F811
    posts, numbers = drafted(world)
    first = sorted(posts)[0]
    path = Path(world["path"], posts[first])
    path.write_text(path.read_text(encoding="utf-8").replace("- Status: draft", "- Status: blocked (image missing)"), encoding="utf-8")
    calendar_path = Path(world["path"], CALENDAR)
    lines = calendar_path.read_text(encoding="utf-8").split("\n")
    for i, line in enumerate(lines):
        if posts[first] in line:
            cells = line.split("|")
            cells[7] = " text only "
            lines[i] = "|".join(cells)
    calendar_path.write_text("\n".join(lines), encoding="utf-8")
    images(world, {key: rel for key, rel in posts.items() if key != first})
    _task, out = step(world, "attach-image", ARGS, "attach")
    assert out["ok"] is True and out.get("done") is True, out
    text = texts(world, posts)[first]
    assert "- Status: draft" in text and "blocked" not in text and "Image:" not in text
    assert prepared(world) == len(posts)
