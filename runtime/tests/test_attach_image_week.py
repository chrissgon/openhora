"""Tests of the week form of the step kind `attach-image` (PB23: runtime/step_attach_image.py): `{"platform", "week"}` reads the week's posts from the calendar and their
images from the week's results document, attaches each checked image on its post's `- Image:` line, leaves a post whose Material says `text only` alone, and
refuses, before anything is written, a week with a post whose image is missing, ambiguous or refused. The images are
generated here, offline; the week and the names are fictional.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_attach_image_week.py
"""
from __future__ import annotations

import hashlib
import re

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
    (project / DIR / name).parent.mkdir(parents=True, exist_ok=True)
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


def attached(task):
    return {x["post"]: x["image"] for x in result(task)["attached"]}


def sentence_values(total, missing=(), several=(), wrong=()):
    listed = lambda rows: ", ".join(map(str, rows)) or "-"
    return {"count": str(len(missing) + len(several) + len(wrong)), "total": str(total), "column": "Material and source", "missing": listed(missing), "several": listed(several), "wrong": listed(wrong)}


def refused_run(project, **groups):
    """Run the week form and expect the refusal that names these calendar rows by reason, with no file changed."""
    before = snapshot(project)
    out, task = run(project)
    assert (out["ok"], out["code"], out["field"]) == (False, "images_not_ready", "image"), out
    assert out["next"] == st.load("phrases").en("WEEK_IMAGES_NOT_READY").format(**sentence_values(2, **groups))
    assert snapshot(project) == before, "nothing is written"
    return out


@pytest.mark.parametrize("names, chosen", [
    (("{k}.png",), "{k}.png"),
    (("round-1/a/{k}.png",), "round-1/a/{k}.png"),
    (("round-1/a/{k}.png", "round-2/a/{k}.png"), "round-2/a/{k}.png"),
    (("round-2/a/{k}.png", "round-1/a/{k}.png"), "round-2/a/{k}.png"),
    (("round-9/a/{k}.png", "round-10/a/{k}.png"), "round-10/a/{k}.png"),
    (("round-1/a/{k}.png", "round-1/b/{k}.png"), None),
    (("{k}.png", "round-1/a/{k}.png"), None),
    (("round-1/a/{k}.png", "a/{k}.png"), None),
    (("round-1/a/{k}.png", "round-2/a/{k}.png", "round-2/b/{k}.png"), None),
])
def test_the_image_of_a_post_is_found_at_any_depth_and_the_highest_round_wins(project, names, chosen):
    tire = [put(project, n.format(k=TIRE), png(1080, 1350)) for n in names]
    results(project, *tire, put(project, f"{CHAIN}.png", png(1080, 1350)))
    if chosen is None:
        refused_run(project, several=(1,))
        return
    out, task = run(project)
    assert out["ok"] is True, out
    assert attached(task)[content_path(TIRE)] == DIR + chosen.format(k=TIRE)


def test_a_results_document_of_the_design_skills_own_shape_is_read(project):
    named = []
    for folder, key in (("round-1/ledger", TIRE), ("round-1/ledger", CHAIN), ("round-2/ledger", CHAIN)):
        for suffix in (".html", ".prompt.md"):
            named.append(put(project, f"{folder}/{key}{suffix}", b"x"))
        named.append(put(project, f"{folder}/{key}.png", png(1080, 1350)))
    results(project, *named)
    out, task = run(project)
    assert out["ok"] is True, out
    assert attached(task) == {content_path(TIRE): f"{DIR}round-1/ledger/{TIRE}.png", content_path(CHAIN): f"{DIR}round-2/ledger/{CHAIN}.png"}


def test_with_no_results_document_the_step_refuses_and_writes_nothing(project):
    refused_run(project, missing=(1, 2))


def test_results_that_name_only_html_pages_refuse_the_week(project):
    (project / DIR / f"{TIRE}.html").write_text("<p>x</p>", encoding="utf-8")
    results(project, DIR + f"{TIRE}.html", DIR + f"{CHAIN}.html")        # an engine-less run: the pages, no image
    refused_run(project, missing=(1, 2))


def test_one_png_of_the_wrong_size_holds_the_good_one_too(project):
    bad, good = put(project, f"{TIRE}.png", png(1200, 1350)), put(project, f"{CHAIN}.png", png(1080, 1350))
    results(project, bad, good)
    refused_run(project, wrong=(1,))


def test_an_image_that_is_named_and_not_there_refuses(project):
    results(project, DIR + f"round-1/a/{TIRE}.png", put(project, f"{CHAIN}.png", png(1080, 1350)))
    refused_run(project, missing=(1,))


def test_two_images_for_one_post_refuse_the_week(project):
    one, two = put(project, f"{TIRE}.png", png(1080, 1350)), put(project, f"{TIRE}.jpg", jpeg(1080, 1350))
    results(project, one, two, put(project, f"{CHAIN}.gif", gif(1080, 1350)))
    refused_run(project, several=(1,))


def test_each_reason_has_its_own_lines_and_the_one_who_started_the_step_is_told_the_limit(project):
    results(project, put(project, f"{TIRE}.png", png(1200, 1350)))
    out = refused_run(project, missing=(2,), wrong=(1,))
    assert out["detail"] == "line 1: width, found 1200, allowed 1080; line 2: missing, found 0, allowed 1"


def test_every_limit_word_falls_in_one_group_of_the_sentence():
    network = st.load("week_network")
    source = (st.REPO / "runtime" / "step_attach_image.py").read_text(encoding="utf-8")
    words = set(re.findall(r'return "([a-z]+)",', source)) | set(re.findall(r'"limit": "([a-z]+)"', source)) | set(re.findall(r'why = \("([a-z]+)"', source))
    assert words == set(step_attach.LIMITS) == set(network.LIMIT_GROUPS)
    assert set(network.LIMIT_GROUPS.values()) == {"missing", "several", "wrong"}


@pytest.mark.parametrize("status, after", [
    ("blocked (image missing)", "draft"),
    ("blocked (image width)", "draft"),
    ("blocked (waiting for the client)", "blocked (waiting for the client)"),
    ("blocked (image rights not cleared)", "blocked (image rights not cleared)"),
])
def test_a_status_the_old_code_blocked_goes_back_to_draft_and_a_persons_block_stays(project, status, after):
    (project / content_path(TIRE)).write_text(post_text(TIRE, status=f"- Status: {status}\n"), encoding="utf-8")
    results(project, put(project, f"{TIRE}.png", png(1080, 1350)), put(project, f"{CHAIN}.png", png(1080, 1350)))
    out, _task = run(project)
    assert out["ok"] is True, out
    assert f"- Status: {after}\n" in text_of(project, TIRE) and f"- Image: {DIR}{TIRE}.png" in text_of(project, TIRE)


@pytest.mark.parametrize("status", ["draft", "blocked (waiting for the client)", "blocked (image rights not cleared)"])
def test_a_text_only_post_with_no_block_of_this_step_is_not_written(project, status):
    text = post_text(REST, status=f"- Status: {status}\n").replace("- Network: linkedin\n", "- Network: linkedin\n- Image: docs/mine.png\n")
    (project / content_path(REST)).write_text(text, encoding="utf-8")
    results(project, put(project, f"{TIRE}.png", png(1080, 1350)), put(project, f"{CHAIN}.png", png(1080, 1350)))
    out, _task = run(project)
    assert out["ok"] is True and text_of(project, REST) == text


def test_a_post_marked_text_only_goes_without_an_image(project):
    results(project, put(project, f"{CHAIN}.png", png(1080, 1350)))
    calendar = project / "docs" / "marketing" / "calendar.md"
    calendar.write_text(calendar.read_text(encoding="utf-8").replace("topic 1 | goal | the maintenance notes", "topic 1 | goal | text only"), encoding="utf-8")
    out, task = run(project)
    assert out["ok"] is True, out
    assert result(task)["text_only"] == [content_path(TIRE), content_path(REST)] and "Image:" not in text_of(project, TIRE)


@pytest.mark.parametrize("what", ["the image", "a folder on the way"])
def test_a_link_fails_the_step_and_nothing_is_written(project, tmp_path, what):
    away = tmp_path / "away"
    away.mkdir()
    (away / f"{TIRE}.png").write_bytes(png(1080, 1350))
    if what == "the image":
        (project / DIR / "round-1").mkdir()
        (project / DIR / "round-1" / f"{TIRE}.png").symlink_to(away / f"{TIRE}.png")
    else:
        (project / DIR / "round-1").symlink_to(away)
    results(project, DIR + f"round-1/{TIRE}.png", put(project, f"{CHAIN}.png", png(1080, 1350)))
    before = snapshot(project)
    out, _task = run(project)
    assert out["ok"] is False and out["code"] == "path_unsafe", out
    assert snapshot(project) == before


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
    refused_run(project, missing=(1, 2))
    assert step_attach.week_images(results_text(f"docs/brand/{TIRE}.png", DIR + "../x.png", DIR + "round-1/../y.png", DIR + "./z.png"), WEEK) == {}


def test_the_week_form_takes_a_jpeg_named_in_the_outputs(project):
    a, b = put(project, f"{TIRE}.jpg", jpeg(1080, 1350)), put(project, f"{CHAIN}.jpg", jpeg(1080, 1350))
    results(project, a, b)
    _out, task = run(project)
    assert [x["image"] for x in result(task)["attached"]] == [a, b] and f"- Image: {a}" in text_of(project, TIRE)


def test_the_footprint_of_the_week_form_is_the_content_files_alone():
    kind = steps.kind_of("attach-image")
    assert steps.footprint_of(kind, {"platform": "linkedin", "week": WEEK}) == ["docs/marketing/content/<post>.md"]
    assert steps.in_footprint(("docs/marketing/content/<post>.md",), content_path(TIRE))
    assert not steps.in_footprint(("docs/marketing/content/<post>.md",), RESULTS)


@pytest.mark.parametrize("line, code", [('LinkedIn, company page "Acme"', None), ("LinkedIn and Instagram", "platform_differs")])
def test_the_week_form_reads_the_network_line_by_the_platforms_it_names(project, line, code):
    calendar = project / "docs" / "marketing" / "calendar.md"
    calendar.write_text(calendar.read_text(encoding="utf-8").replace("- Network: linkedin", f"- Network: {line}"), encoding="utf-8")
    results(project, put(project, f"{TIRE}.png", png(1080, 1350)), put(project, f"{CHAIN}.png", png(1080, 1350)))
    out, _task = run(project)
    assert out.get("code") == code and out["ok"] is (code is None)
    assert code is None or out["next"] == st.load("phrases").en("WEEK_NETWORK_TWO").format(platform="linkedin")
