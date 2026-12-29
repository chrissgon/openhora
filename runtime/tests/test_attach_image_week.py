"""Tests of the week form of the step kind `attach-image` (PB23: runtime/step_attach_image.py): `{"platform", "week"}` reads the week's posts from the calendar and their
images from the week's results document, attaches each checked image on its post's `- Image:` line, leaves a post whose Material says `text only` alone, and marks
a post whose image is missing, ambiguous or refused `blocked` so that the week's preparation never offers it without its image (EDGE-18). The images are
generated here, offline; the week and the names are fictional.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_attach_image_week.py
"""
from __future__ import annotations

import hashlib

import pytest

import standin_tree as st
from test_step_attach_image import gif, jpeg, png
from test_steps_engine import FakeTask

steps = st.load("steps")
step_attach = st.load("step_attach_image")
publish_document = st.load("publish_document")

WEEK = "2038-W41"
DIR = "docs/design/results/social-2038-W41/"
RESULTS = "docs/design/results/social-2038-W41.md"
TIRE, CHAIN, REST = "2038-10-13-tire-pressure", "2038-10-15-chain-wax", "2038-10-16-rest-day"
SLOTS = {TIRE: "2038-10-13T09:00:00-03:00", CHAIN: "2038-10-15T09:00:00-03:00", REST: "2038-10-16T09:00:00-03:00"}
HEAD = "# Calendar\n\n- Network: linkedin\n- Rhythm: 3 posts a week\n- Topics: topics approved (2038-10-01)\n\n## Slots\n\n"
TABLE = "| # | When | Pillar | Language | Topic | Serves | Material and source | Approval | Content | Status |\n|---|---|---|---|---|---|---|---|---|---|\n"
MATERIAL = {TIRE: "the maintenance notes", CHAIN: "the maintenance notes", REST: "text only — no image"}


def content_path(key):
    return f"docs/marketing/content/{key}.md"


def post_text(key, status="- Status: draft\n"):
    return f"# {key}\n\n- Slot: {SLOTS[key]}\n{status}- Network: linkedin\n\n```post\nHello from {key}.\n```\n"


def results_text(*images):
    lines = "".join(f"| 1 | Ledger | {path} | ok |\n" for path in images)
    return f"# Results\n\n- Decision: pending\n\n| Run | Direction | Outputs | Verdict |\n|---|---|---|---|\n{lines}"


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    (root / "docs" / "marketing" / "content").mkdir(parents=True)
    (root / DIR).mkdir(parents=True)
    rows = "".join(f"| {i} | {SLOTS[k]} | product | en | topic {i} | goal | {MATERIAL[k]} | action | {content_path(k)} | drafted |\n" for i, k in enumerate(SLOTS, 1))
    (root / "docs" / "marketing" / "calendar.md").write_text(HEAD + TABLE + rows, encoding="utf-8")
    for key in SLOTS:
        (root / content_path(key)).write_text(post_text(key), encoding="utf-8")
    return root


def put(project, name, data):
    (project / DIR / name).write_bytes(data)
    return DIR + name


def results(project, *images):
    (project / RESULTS).write_text(results_text(*images), encoding="utf-8")


def run(project, week=WEEK, platform="linkedin"):
    kind = steps.kind_of("attach-image")
    checked = kind.check({"platform": platform, "week": week})
    task = FakeTask()
    ctx = task.context(checked, services={}, project=str(project), footprint=steps.footprint_of(kind, checked))
    out = steps.run(ctx, kind, steps.new_state(kind))
    return out, task


def result(task):
    return task.saved["steps"]["attach"]["result"]


def text_of(project, key):
    return (project / content_path(key)).read_text(encoding="utf-8")


def snapshot(project):
    return {key: text_of(project, key) for key in SLOTS}


def test_ac_7_two_image_posts_name_their_image_and_the_text_only_post_names_none(project):
    a, b = put(project, f"{TIRE}.png", png(1080, 1350)), put(project, f"{CHAIN}.png", png(1080, 1350))
    results(project, a, b)
    before = snapshot(project)
    out, task = run(project)
    assert out["ok"] is True and out["done"] is True
    assert result(task) == {"attached": [{"post": content_path(TIRE), "image": a, "sha256": hashlib.sha256(png(1080, 1350)).hexdigest()},
                                {"post": content_path(CHAIN), "image": b, "sha256": hashlib.sha256(png(1080, 1350)).hexdigest()}], "refused": [],
                            "text_only": [content_path(REST)]}
    assert text_of(project, TIRE) == before[TIRE].replace("- Network: linkedin\n", f"- Network: linkedin\n- Image: {a}\n")
    assert f"- Image: {b}" in text_of(project, CHAIN) and "Image:" not in text_of(project, REST)
    assert text_of(project, REST) == before[REST], "the text-only post is not touched"
    for key in (TIRE, CHAIN):      # no other byte changed: dropping the one added line gives the original
        assert "\n".join(l for l in text_of(project, key).split("\n") if not l.startswith("- Image:")) == before[key]


def edge_18(project):
    """Run the week form, then say, per post, whether it has its image line or a blocked status."""
    out, task = run(project)
    return out, task, {k: (("- Image: " in text_of(project, k)), publish_document.header_facts(text_of(project, k))["blocked"]) for k in SLOTS}


def test_edge_18_no_image_post_is_left_without_its_image_or_a_block_when_the_results_are_missing(project):
    out, task, state = edge_18(project)     # no results document at all
    assert out["ok"] is True
    assert [(r["post"], r["limit"], r["found"], r["allowed"]) for r in result(task)["refused"]] == [(content_path(TIRE), "missing", 0, 1), (content_path(CHAIN), "missing", 0, 1)]
    assert state == {TIRE: (False, True), CHAIN: (False, True), REST: (False, False)}
    assert "- Status: blocked (image missing)" in text_of(project, TIRE)


def test_edge_18_results_that_name_only_html_pages_block_both_image_posts(project):
    (project / DIR / f"{TIRE}.html").write_text("<p>x</p>", encoding="utf-8")
    results(project, DIR + f"{TIRE}.html", DIR + f"{CHAIN}.html")        # an engine-less run: the pages, no image
    _out, task, state = edge_18(project)
    assert {r["limit"] for r in result(task)["refused"]} == {"missing"} and state[TIRE] == (False, True) and state[CHAIN] == (False, True)


def test_edge_18_a_png_of_the_wrong_size_is_refused_and_its_post_blocked_while_the_other_is_attached(project):
    bad, good = put(project, f"{TIRE}.png", png(1200, 1350)), put(project, f"{CHAIN}.png", png(1080, 1350))
    results(project, bad, good)
    _out, task, state = edge_18(project)
    assert result(task)["refused"] == [{"post": content_path(TIRE), "image": bad, "limit": "width", "found": 1200, "allowed": 1080}]
    assert state == {TIRE: (False, True), CHAIN: (True, False), REST: (False, False)}
    assert "- Status: blocked (image width)" in text_of(project, TIRE)


def test_edge_18_two_images_for_one_post_are_ambiguous_and_block_it(project):
    one, two = put(project, f"{TIRE}.png", png(1080, 1350)), put(project, f"{TIRE}.jpg", jpeg(1080, 1350))
    results(project, one, two, put(project, f"{CHAIN}.gif", gif(1080, 1350)))
    _out, task, state = edge_18(project)
    assert (result(task)["refused"][0]["limit"], result(task)["refused"][0]["found"]) == ("ambiguous", 2) and state[TIRE] == (False, True)
    assert state[CHAIN] == (True, False)


def test_edge_18_a_content_file_with_no_status_line_fails_before_any_write(project):
    a, b = put(project, f"{TIRE}.png", png(1200, 1350)), put(project, f"{CHAIN}.png", png(1080, 1350))
    results(project, a, b)
    (project / content_path(TIRE)).write_text(post_text(TIRE, status=""), encoding="utf-8")
    before = snapshot(project)
    out, _task = run(project)
    assert out["ok"] is False and out["code"] == "status_unwritable"
    assert snapshot(project) == before, "nothing is written, the good post's image line included"


def test_the_week_form_refuses_another_platform_and_a_bad_week(project):
    kind = steps.kind_of("attach-image")
    for week in ("2038-41", "2038-W54", "2038-W00", "week 41", 41):
        with pytest.raises(steps.StepFailure) as e:
            kind.check({"platform": "linkedin", "week": week})
        assert e.value.code == "bad_args" and e.value.field == "week", week
    with pytest.raises(steps.StepFailure) as e:
        kind.check({"platform": "linkedin", "week": "2038-W41", "posts": []})
    assert e.value.code == "bad_args"
    calendar = project / "docs" / "marketing" / "calendar.md"
    calendar.write_text(calendar.read_text(encoding="utf-8").replace("- Network: linkedin", "- Network: mastodon"), encoding="utf-8")
    out, _task = run(project)
    assert out["ok"] is False and out["code"] == "platform_differs" and out["field"] == "platform"
    (project / "docs" / "marketing" / "calendar.md").unlink()
    out, _task = run(project)
    assert out["ok"] is False and out["code"] == "calendar_missing"


def test_the_week_form_attaches_only_under_the_week_folder(project):
    (project / "docs" / "brand").mkdir(parents=True)
    (project / "docs" / "brand" / f"{TIRE}.png").write_bytes(png(1080, 1350))
    results(project, f"docs/brand/{TIRE}.png", f"docs/design/results/social-2038-W40/{CHAIN}.png")
    _out, task, state = edge_18(project)
    assert result(task)["attached"] == [] and {r["limit"] for r in result(task)["refused"]} == {"missing"}
    assert state[TIRE] == (False, True) and "docs/brand" not in text_of(project, TIRE)
    assert step_attach.week_images(results_text(f"docs/brand/{TIRE}.png", DIR + "../x.png", DIR + "sub/y.png"), WEEK) == {}


def test_the_week_form_takes_a_jpeg_named_in_the_outputs(project):
    a, b = put(project, f"{TIRE}.jpg", jpeg(1080, 1350)), put(project, f"{CHAIN}.jpg", jpeg(1080, 1350))
    results(project, a, b)
    _out, task, state = edge_18(project)
    assert [x["image"] for x in result(task)["attached"]] == [a, b] and state[TIRE] == (True, False)


def test_the_footprint_of_the_week_form_is_the_content_files_alone():
    kind = steps.kind_of("attach-image")
    assert steps.footprint_of(kind, {"platform": "linkedin", "week": WEEK}) == ["docs/marketing/content/<post>.md"]
    assert steps.in_footprint(("docs/marketing/content/<post>.md",), content_path(TIRE))
    assert not steps.in_footprint(("docs/marketing/content/<post>.md",), RESULTS)


def test_with_blocked_status_replaces_only_the_header_status_line():
    text = "# T\n\n- Status: draft\n- Slot: x\n\n```post\n- Status: not this\n```\n"
    assert step_attach.with_blocked_status(text, "bytes") == "# T\n\n- Status: blocked (image bytes)\n- Slot: x\n\n```post\n- Status: not this\n```\n"
    assert step_attach.with_blocked_status("# T\n\n```post\n- Status: x\n```\n", "bytes") is None


@pytest.mark.parametrize("line, code", [('LinkedIn, company page "Acme"', None), ("LinkedIn and Instagram", "platform_differs")])
def test_the_week_form_reads_the_network_line_by_the_platforms_it_names(project, line, code):
    calendar = project / "docs" / "marketing" / "calendar.md"
    calendar.write_text(calendar.read_text(encoding="utf-8").replace("- Network: linkedin", f"- Network: {line}"), encoding="utf-8")
    results(project, put(project, f"{TIRE}.png", png(1080, 1350)), put(project, f"{CHAIN}.png", png(1080, 1350)))
    out, _task = run(project)
    assert out.get("code") == code and out["ok"] is (code is None)
    assert code is None or out["next"] == st.load("phrases").en("WEEK_NETWORK_TWO").format(platform="linkedin")
