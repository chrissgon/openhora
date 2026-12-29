"""The calendar's `Network` line, read before the week is paid for (runtime/week_document.py `network_problem`, runtime/week_network.py, the steps `topics-card`,
`attach-image` and `prepare-week`). The line fits when, of the platforms openhora knows, it names the one asked for and no other. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_week_network.py
"""
from __future__ import annotations

from pathlib import Path

import pytest

import standin_tree as st
from test_topics_card import CALENDAR, add, approve, calendar, ops_core, pending_of, run_task, world  # noqa: F401  (the fixture)

week_document = st.load("week_document")
week_network = st.load("week_network")
refusal_note = st.load("refusal_note")
phrases = st.load("phrases")
steps = st.load("steps")

NAMES = week_document.platform_names(str(st.REPO / "shared" / "references" / "platforms"))


@pytest.mark.parametrize("line, found", [
    (None, None),
    ('LinkedIn, company page "Acme Tools"', None),
    ("linkedin.com/company/x", None),
    ("LinkedIn and Instagram", "two"),
    ("Instagram, not LinkedIn", "two"),
    ("Instagram", "other"),
    ("company page", "none"),
    ("Mastodon", "none"),
    ("Linked In", "none"),
    ("mylinkedinpage", "none"),      # a known name inside another word is not a name
])
def test_the_line_fits_only_when_it_names_the_platform_asked_for_and_no_other(line, found):
    text = "# Calendar\n" + (f"- Network: {line}\n" if line else "") + "\n## Week\n"
    assert week_document.network_problem(text, "linkedin", NAMES) == found


def test_a_new_data_file_in_the_folder_is_known_with_no_change_of_code(tmp_path):
    (tmp_path / "mastodon.json").write_text("{}", encoding="utf-8")
    (tmp_path / "linkedin.fetch.json").write_text("{}", encoding="utf-8")
    assert week_document.platform_names(str(tmp_path)) == {"mastodon", "linkedin"}


def task_of(world, task):  # noqa: F811
    ctx = ops_core.context(world["path"])
    return ctx["store"].task_get(ctx["conn"], task)


def with_line(world, line, text=None):  # noqa: F811
    text = text or calendar()
    head, sep, rest = text.partition("\n## ")
    head = "\n".join(x for x in head.split("\n") if not x.startswith("- Network:")) + f"\n- Network: {line}\n"
    Path(world["path"], CALENDAR).write_text(head + sep + rest, encoding="utf-8")


def topics(world, line, platform="linkedin", text=None):  # noqa: F811
    with_line(world, line, text)
    task = add(world, {"platform": platform} if platform else None)
    return task, run_task(world, task)


def test_topics_card_with_another_network_fails_and_opens_and_tells_nothing(world):  # noqa: F811
    task, out = topics(world, "Instagram")
    assert out["ok"] is False and out["code"] == "platform_differs"
    assert pending_of(world, task) == [] and world["notice"].said == []
    failure = task_of(world, task)["step_state"]["failure"]
    assert failure["next"] == phrases.en("WEEK_NETWORK_OTHER").format(platform="linkedin")
    assert refusal_note.note(task_of(world, task), None, "pt-BR") == phrases.TABLE["pt-BR"]["WEEK_NETWORK_OTHER"].format(platform="linkedin")
    assert refusal_note.whole([{**task_of(world, task), "note": refusal_note.note(task_of(world, task))}])[task].startswith("The calendar is not for linkedin")


def test_two_networks_are_told_apart(world):  # noqa: F811
    task, out = topics(world, "LinkedIn and Instagram")
    assert out["code"] == "platform_differs" and task_of(world, task)["step_state"]["failure"]["next"] == phrases.en("WEEK_NETWORK_TWO").format(platform="linkedin")


def test_the_line_repaired_and_the_task_retried_opens_the_approval(world):  # noqa: F811
    task, out = topics(world, "Instagram")
    with_line(world, "LinkedIn, company page")
    ctx = ops_core.context(world["path"])
    ctx["store"].task_retry(ctx["conn"], task)
    assert run_task(world, task).get("stopped") == "approval" and len(pending_of(world, task)) == 1


def test_a_platform_with_no_image_size_stops_at_the_topics_unless_every_slot_is_text_only(world):  # noqa: F811
    task, out = topics(world, "TikTok", "tiktok")
    assert out["code"] == "platform_key_missing"
    assert task_of(world, task)["step_state"]["failure"]["next"] == phrases.en("WEEK_NETWORK_NO_IMAGES").format(platform="tiktok")
    task, out = topics(world, "TikTok", "tiktok", calendar().replace("docs/notes/2026-12.md, Small tools [4]", "text only"))
    assert out.get("stopped") == "approval", out


def test_topics_card_with_no_platform_is_as_before_whatever_the_line(world):  # noqa: F811
    task, out = topics(world, "Mastodon", None)
    assert out.get("stopped") == "approval"


def step(world, kind, args, key):  # noqa: F811
    ctx = ops_core.context(world["path"])
    task = steps.add_task(ctx["store"], ctx["conn"], kind, args, key=key, title=key, text="Do it.")["task"]
    return task, run_task(world, task)


def test_a_week_of_text_only_posts_goes_from_the_topics_to_the_preparation_on_a_platform_with_no_image_size(world):  # noqa: F811
    text = calendar().replace("docs/notes/2026-12.md, Small tools [4]", "text only")
    task, out = topics(world, "TikTok", "tiktok", text)
    assert out.get("stopped") == "approval", out
    [item] = pending_of(world, task)
    approve(world, item)
    run_task(world, task)
    lines = []
    for line in Path(world["path"], CALENDAR).read_text(encoding="utf-8").split("\n"):
        cells = line.split("|")
        if len(cells) == 12 and cells[10].strip() == "topic-approved":
            key = f"2026-12-{cells[2].strip()[8:10]}-post"
            content = f"docs/marketing/content/{key}.md"
            Path(world["path"], content).parent.mkdir(parents=True, exist_ok=True)
            Path(world["path"], content).write_text(f"# {key}\n\n- Slot: {cells[2].strip()}\n- Status: draft\n- Network: tiktok\n\n```post\nHello from {key}.\n```\n",
                                                    encoding="utf-8")
            cells[9], cells[10] = f" {content} ", " drafted "
            line = "|".join(cells)
        lines.append(line)
    Path(world["path"], CALENDAR).write_text("\n".join(lines), encoding="utf-8")
    _task, out = step(world, "attach-image", {"platform": "tiktok", "week": "2026-W51"}, "attach")
    assert out["ok"] is True and out.get("done") is True, out
    task, out = step(world, "prepare-week", {"platform": "tiktok", "week": "2026-W51", "manual": "yes"}, "publish")
    assert out["ok"] is True and out.get("done") is True, out
    assert task_of(world, task)["step_state"]["steps"]["open"]["result"]["handovers"] == 3


def test_a_platform_with_no_data_file_is_refused_at_the_topics_even_when_every_slot_is_text_only(world):  # noqa: F811
    task, out = topics(world, "YouTube", "youtube", calendar().replace("docs/notes/2026-12.md, Small tools [4]", "text only"))
    assert out["ok"] is False and out["code"] == "platform_unknown" and pending_of(world, task) == []
    assert task_of(world, task)["step_state"]["failure"]["next"] == phrases.en("WEEK_NETWORK_NO_IMAGES").format(platform="youtube")
