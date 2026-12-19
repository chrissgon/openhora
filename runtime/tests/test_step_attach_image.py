"""Tests of the step kind `attach-image` (runtime/step_attach_image.py, package PB21): the images a week's posts carry are checked by
their bytes against the platform's data file and named on the post's `- Image:` line, or refused with the post and the limit named. The
images are generated here (PNG, JPEG and GIF headers), offline; the names are fictional.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_step_attach_image.py
"""
from __future__ import annotations

import json
import os
import hashlib
import struct
import zlib
from pathlib import Path

import pytest

import standin_tree as st
from test_steps_engine import FakeTask

steps = st.load("steps")
step_attach = st.load("step_attach_image")

PLATFORMS = st.REPO / "shared" / "references" / "platforms"
CONTENT = "docs/marketing/content/{}.md"
RESULTS = "docs/design/results/social-2026-w50/"
POST = ("# Launch\n\n- Slot: 2026-12-14T09:00:00-03:00\n- Approval: plan\n- Status: ready\n\n```post\nHello there.\n```\n")


def png(width, height, filler=b""):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"\x00" * 8 + filler)) + chunk(b"IEND", b"")


def jpeg(width, height):
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, height, width, 1) + b"\x01\x11\x00"
    return b"\xff\xd8" + app0 + sof + b"\xff\xd9"


def gif(width, height):
    return b"GIF89a" + struct.pack("<HH", width, height) + b"\x00\x00\x00;"


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    (root / "docs" / "marketing" / "content").mkdir(parents=True)
    (root / RESULTS).mkdir(parents=True)
    return root


def write_post(project, name, text=POST):
    (project / CONTENT.format(name)).write_text(text, encoding="utf-8")


def write_image(project, name, data):
    (project / RESULTS / name).write_bytes(data)
    return RESULTS + name


def run(project, posts, platform="linkedin", services=None):
    args = {"platform": platform, "posts": posts}
    kind = steps.kind_of("attach-image")
    checked = kind.check(args)
    task = FakeTask()
    ctx = task.context(checked, services=services or {}, project=str(project), footprint=steps.footprint_of(kind, checked))
    out = steps.run(ctx, kind, steps.new_state(kind))
    return out, task


def result(task):
    return task.saved["steps"]["attach"]["result"]


def text_of(project, name):
    return (project / CONTENT.format(name)).read_text(encoding="utf-8")


def test_the_kind_is_registered_one_step_no_gate_and_unattended():
    kind = steps.kind_of("attach-image")
    assert kind.order == ("attach",) and kind.gates == {} and kind.effectful == () and kind.unattended is True


def test_ac28_a_1080_by_1350_png_is_attached_on_the_image_line(project):
    write_post(project, "launch")
    image = write_image(project, "launch.png", png(1080, 1350))
    out, task = run(project, [{"post": CONTENT.format("launch"), "image": image}])
    assert out["ok"] is True and out["done"] is True
    assert result(task)["attached"] == [{"post": CONTENT.format("launch"), "image": image, "sha256": hashlib.sha256(png(1080, 1350)).hexdigest()}] and result(task)["refused"] == []
    lines = text_of(project, "launch").splitlines()
    assert f"- Image: {image}" in lines
    assert lines.index(f"- Image: {image}") < lines.index("```post"), "the line is in the header, above the first block"
    assert "Hello there." in text_of(project, "launch"), "the post's text is untouched"


def test_ac28_a_1200_by_1350_png_is_refused_and_named(project):
    write_post(project, "wide")
    image = write_image(project, "wide.png", png(1200, 1350))
    out, task = run(project, [{"post": CONTENT.format("wide"), "image": image}])
    assert out["ok"] is True
    assert result(task)["attached"] == []
    assert result(task)["refused"] == [{"post": CONTENT.format("wide"), "image": image, "limit": "width", "found": 1200, "allowed": 1080}]
    assert "Image:" not in text_of(project, "wide"), "an image that fails a limit is not attached"


def test_a_height_that_differs_is_named_as_the_height(project):
    write_post(project, "tall")
    image = write_image(project, "tall.png", png(1080, 1351))
    _, task = run(project, [{"post": CONTENT.format("tall"), "image": image}])
    assert result(task)["refused"][0]["limit"] == "height" and result(task)["refused"][0]["found"] == 1351


def test_a_text_only_slot_gets_no_image_line(project):
    write_post(project, "words")
    out, task = run(project, [{"post": CONTENT.format("words"), "image": None}])
    assert out["ok"] is True and result(task)["text_only"] == [CONTENT.format("words")]
    assert text_of(project, "words") == POST


def test_each_post_is_judged_on_its_own(project):
    write_post(project, "good")
    write_post(project, "bad")
    good = write_image(project, "good.png", png(1080, 1350))
    bad = write_image(project, "bad.png", png(10, 10))
    _, task = run(project, [{"post": CONTENT.format("good"), "image": good}, {"post": CONTENT.format("bad"), "image": bad}])
    assert [a["post"] for a in result(task)["attached"]] == [CONTENT.format("good")]
    assert [r["post"] for r in result(task)["refused"]] == [CONTENT.format("bad")]
    assert f"- Image: {good}" in text_of(project, "good") and "Image:" not in text_of(project, "bad")


def test_a_second_run_replaces_the_line_and_writes_one_line_only(project):
    write_post(project, "again")
    first = write_image(project, "a.png", png(1080, 1350))
    second = write_image(project, "b.png", png(1080, 1350, b"x"))
    run(project, [{"post": CONTENT.format("again"), "image": first}])
    run(project, [{"post": CONTENT.format("again"), "image": second}])
    found = [line for line in text_of(project, "again").splitlines() if line.startswith("- Image:")]
    assert found == [f"- Image: {second}"]


def test_a_refused_image_leaves_the_line_that_was_there_untouched(project):
    write_post(project, "keep", POST.replace("- Status: ready", "- Status: ready\n- Image: docs/old.png"))
    image = write_image(project, "keep.png", png(5, 5))
    run(project, [{"post": CONTENT.format("keep"), "image": image}])
    assert "- Image: docs/old.png" in text_of(project, "keep")


def test_the_type_is_the_bytes_never_the_extension(project):
    write_post(project, "fake")
    image = write_image(project, "fake.png", b"not an image at all, only text")
    _, task = run(project, [{"post": CONTENT.format("fake"), "image": image}])
    assert result(task)["refused"][0]["limit"] == "type"


def test_a_jpeg_named_png_is_refused_because_the_publisher_would_refuse_its_name(project):
    write_post(project, "mislabelled")
    image = write_image(project, "mislabelled.png", jpeg(1080, 1350))
    _, task = run(project, [{"post": CONTENT.format("mislabelled"), "image": image}])
    assert result(task)["refused"][0]["limit"] == "extension"


def test_a_jpeg_and_a_gif_of_the_right_size_are_read_from_their_headers(project):
    write_post(project, "photo")
    write_post(project, "motion")
    photo = write_image(project, "photo.jpg", jpeg(1080, 1350))
    motion = write_image(project, "motion.gif", gif(1080, 1350))
    _, task = run(project, [{"post": CONTENT.format("photo"), "image": photo}, {"post": CONTENT.format("motion"), "image": motion}])
    assert len(result(task)["attached"]) == 2 and result(task)["refused"] == []


def test_a_wrong_size_jpeg_and_gif_are_named(project):
    write_post(project, "photo")
    write_post(project, "motion")
    photo = write_image(project, "photo.jpg", jpeg(1000, 1350))
    motion = write_image(project, "motion.gif", gif(1080, 1000))
    _, task = run(project, [{"post": CONTENT.format("photo"), "image": photo}, {"post": CONTENT.format("motion"), "image": motion}])
    assert [(r["limit"], r["found"]) for r in result(task)["refused"]] == [("width", 1000), ("height", 1000)]


def test_a_png_whose_header_is_cut_short_is_refused_as_unreadable(project):
    write_post(project, "cut")
    image = write_image(project, "cut.png", png(1080, 1350)[:20])
    _, task = run(project, [{"post": CONTENT.format("cut"), "image": image}])
    assert result(task)["refused"][0]["limit"] == "unreadable"


def custom_platform(tmp_path, mutate):
    folder = tmp_path / "platforms"
    folder.mkdir(exist_ok=True)
    data = json.loads((PLATFORMS / "linkedin.json").read_text(encoding="utf-8"))
    mutate(data)
    (folder / "linkedin.json").write_text(json.dumps(data), encoding="utf-8")
    return {"platforms_dir": str(folder)}


def test_the_limits_come_from_the_data_file_not_from_the_step(project, tmp_path):
    write_post(project, "square")
    image = write_image(project, "square.png", png(1000, 1000))
    services = custom_platform(tmp_path, lambda d: d["media"]["post_image"].update(width=1000, height=1000))
    _, task = run(project, [{"post": CONTENT.format("square"), "image": image}], services=services)
    assert len(result(task)["attached"]) == 1


def test_the_byte_limit_comes_from_the_data_file(project, tmp_path):
    write_post(project, "heavy")
    image = write_image(project, "heavy.png", png(1080, 1350, os.urandom(2000)))
    services = custom_platform(tmp_path, lambda d: d["media"].update(max_bytes=100))
    _, task = run(project, [{"post": CONTENT.format("heavy"), "image": image}], services=services)
    assert result(task)["refused"][0]["limit"] == "bytes" and result(task)["refused"][0]["allowed"] == 100


def test_a_missing_image_file_is_refused_and_named(project):
    write_post(project, "gone")
    _, task = run(project, [{"post": CONTENT.format("gone"), "image": RESULTS + "gone.png"}])
    assert result(task)["refused"][0]["limit"] == "missing"


def test_a_missing_post_file_fails_the_step(project):
    image = write_image(project, "x.png", png(1080, 1350))
    out, _ = run(project, [{"post": CONTENT.format("nothing"), "image": image}])
    assert out["ok"] is False and out["code"] == "post_missing"


@pytest.mark.parametrize("key", ["width", "height"])
def test_a_platform_without_the_pixel_size_refuses_with_the_missing_key_named(project, tmp_path, key):
    write_post(project, "p")
    image = write_image(project, "p.png", png(1080, 1350))
    services = custom_platform(tmp_path, lambda d: d["media"]["post_image"].pop(key))
    out, _ = run(project, [{"post": CONTENT.format("p"), "image": image}], services=services)
    assert out["ok"] is False and out["code"] == "platform_key_missing" and out["field"] == f"media.post_image.{key}"
    assert "Image:" not in text_of(project, "p")


def test_a_platform_without_post_image_at_all_is_refused(project, tmp_path):
    write_post(project, "p")
    image = write_image(project, "p.png", png(1080, 1350))
    services = custom_platform(tmp_path, lambda d: d["media"].pop("post_image"))
    out, _ = run(project, [{"post": CONTENT.format("p"), "image": image}], services=services)
    assert out["code"] == "platform_key_missing" and out["field"] == "media.post_image.width"


def test_the_real_instagram_file_is_read_by_the_same_step(project):
    """Instagram's data file today holds no image keys (PB30 adds them): the step refuses and names the first missing one."""
    data = json.loads((PLATFORMS / "instagram.json").read_text(encoding="utf-8"))
    write_post(project, "p")
    image = write_image(project, "p.png", png(1080, 1350))
    out, _ = run(project, [{"post": CONTENT.format("p"), "image": image}], platform="instagram")
    if "post_image" in data["media"] and any(t["name"] in ("png", "jpg") for t in data["media"]["types"]):
        assert out["ok"] is True
    else:
        assert out["ok"] is False and out["code"] == "platform_key_missing" and out["field"].startswith("media.")


def test_a_platform_that_has_no_data_file_is_refused(project):
    write_post(project, "p")
    image = write_image(project, "p.png", png(1080, 1350))
    out, _ = run(project, [{"post": CONTENT.format("p"), "image": image}], platform="nosuchplatform")
    assert out["ok"] is False and out["code"] == "platform_unknown"


def test_the_footprint_is_the_posts_named_and_nothing_else():
    plan = steps.plan_task("attach-image", {"platform": "linkedin", "posts": [
        {"post": CONTENT.format("a"), "image": RESULTS + "a.png"}, {"post": CONTENT.format("b"), "image": None}]}, key="k", title="t", text="x")
    assert plan["footprint"] == [CONTENT.format("a")], "a text-only post is never written"


@pytest.mark.parametrize("args", [
    {"platform": "linkedin"}, {"posts": []}, {"platform": "linkedin", "posts": []}, {"platform": "Linked In", "posts": [{"post": CONTENT.format("a"), "image": None}]},
    {"platform": "linkedin", "posts": [{"post": "docs/other/a.md", "image": None}]},
    {"platform": "linkedin", "posts": [{"post": CONTENT.format("a"), "image": "../outside.png"}]},
    {"platform": "linkedin", "posts": [{"post": CONTENT.format("a"), "image": "/abs/outside.png"}]},
    {"platform": "linkedin", "posts": [{"post": CONTENT.format("a"), "image": "other/a.png"}]},
    {"platform": "linkedin", "posts": [{"post": CONTENT.format("a"), "image": "docs/a b.png"}]},
    {"platform": "linkedin", "posts": [{"post": CONTENT.format("a")}]},
    {"platform": "linkedin", "posts": [{"post": CONTENT.format("a"), "image": None, "x": 1}]},
    {"platform": "linkedin", "posts": [{"post": CONTENT.format("a"), "image": None}, {"post": CONTENT.format("a"), "image": None}]},
    {"platform": "linkedin", "posts": "no"}, {"platform": "linkedin", "posts": [{"post": CONTENT.format("a"), "image": None}], "extra": 1},
    "no",
])
def test_the_arguments_are_checked_when_the_task_is_planned(args):
    with pytest.raises(steps.StepFailure) as refused:
        steps.plan_task("attach-image", args, key="k", title="t", text="x")
    assert refused.value.code == "bad_args"


def test_a_post_marked_in_a_link_is_not_followed(project, tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_text(POST, encoding="utf-8")
    (project / CONTENT.format("link")).symlink_to(outside)
    image = write_image(project, "l.png", png(1080, 1350))
    out, _ = run(project, [{"post": CONTENT.format("link"), "image": image}])
    assert out["ok"] is False and out["code"] in ("path_unsafe", "post_missing")
    assert outside.read_text(encoding="utf-8") == POST


def test_the_module_reads_no_limit_from_a_constant():
    source = Path(step_attach.__file__).read_text(encoding="utf-8")
    for number in ("1080", "1350", "8388608"):
        assert number not in source, f"{number} is a limit of a platform's data file"


def test_a_type_limit_smaller_than_the_platform_limit_refuses_an_image_between_the_two(project, tmp_path):
    write_post(project, "mid")
    image = write_image(project, "mid.png", png(1080, 1350, os.urandom(2000)))     # about 2 KB: over the type's 1000, under the platform's 5000
    services = custom_platform(tmp_path, lambda d: (d["media"].update(max_bytes=5000), d["media"]["types"][0].update(max_bytes=1000)))
    _, task = run(project, [{"post": CONTENT.format("mid"), "image": image}], services=services)
    refused = result(task)["refused"][0]
    assert refused["limit"] == "bytes" and refused["allowed"] == 1000 and refused["applied"] == "media.types[png].max_bytes"


def test_a_type_with_no_limit_of_its_own_uses_the_platform_limit(project, tmp_path):
    write_post(project, "own")
    image = write_image(project, "own.jpg", jpeg(1080, 1350) + os.urandom(2000))
    services = custom_platform(tmp_path, lambda d: (d["media"].update(max_bytes=5000), d["media"]["types"][0].update(max_bytes=1000)))
    _, task = run(project, [{"post": CONTENT.format("own"), "image": image}], services=services)
    assert len(result(task)["attached"]) == 1, "the jpg type has no max_bytes: media.max_bytes applies"
    heavy = write_image(project, "own2.jpg", jpeg(1080, 1350) + os.urandom(6000))
    _, task = run(project, [{"post": CONTENT.format("own"), "image": heavy}], services=services)
    assert result(task)["refused"][0]["applied"] == "media.max_bytes" and result(task)["refused"][0]["allowed"] == 5000


def test_a_type_limit_larger_than_the_platform_limit_changes_nothing(project, tmp_path):
    write_post(project, "big")
    image = write_image(project, "big.png", png(1080, 1350, os.urandom(2000)))
    services = custom_platform(tmp_path, lambda d: (d["media"].update(max_bytes=1000), d["media"]["types"][0].update(max_bytes=9000)))
    _, task = run(project, [{"post": CONTENT.format("big"), "image": image}], services=services)
    assert result(task)["refused"][0]["allowed"] == 1000


@pytest.mark.parametrize("value", [0, -5, "8000000", 1.5, True, None])
def test_a_type_limit_that_is_not_a_positive_integer_fails_the_step_naming_the_key(project, tmp_path, value):
    write_post(project, "bad")
    image = write_image(project, "bad.png", png(1080, 1350))
    services = custom_platform(tmp_path, lambda d: d["media"]["types"][0].update(max_bytes=value))
    out, _ = run(project, [{"post": CONTENT.format("bad"), "image": image}], services=services)
    assert out["ok"] is False and out["code"] == "platform_key_missing" and out["field"] == "media.types[png].max_bytes"
