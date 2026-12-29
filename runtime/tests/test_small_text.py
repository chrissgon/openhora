"""Text too small on a post's image is told on the card of the run that made it, and nothing is held (package S6: runtime/small_text.py).
Every file and name below is invented. No model call.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_small_text.py
"""
from __future__ import annotations

import json
import time

import pytest

import standin_tree as st
from test_step_attach_image import png

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
phrases = st.load("phrases")
plan = st.load("plan")
project_config = st.load("project_config")
small_text = st.load("small_text")

WEEK = "2027-W01"
FOLDER = f"docs/design/results/social-{WEEK}"
RESULTS = f"docs/design/results/social-{WEEK}.md"
ATTACH = {"id": 9, "step_kind": "attach-image", "depends_on": [1], "step_args": {"platform": "linkedin", "week": WEEK}}


def put(project, rel, content):
    path = project / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))


def frame(project, name, css="", head="", body="", width=1080):
    """One image of the week, its HTML and the shared stylesheet of the folder."""
    put(project, f"{FOLDER}/{name}.png", png(width, 1350))
    put(project, f"{FOLDER}/{name}.html", f'<html><head><link rel="stylesheet" href="frame.css">{head}</head><body>{body}</body></html>')
    put(project, f"{FOLDER}/frame.css", css)


def listed(project, *names):
    put(project, RESULTS, "".join(f"| {FOLDER}/{name}.png |\n" for name in names))


def told(project, setting=None, returned=(RESULTS,), tasks=(ATTACH,)):
    return small_text.notice(str(project), setting, list(tasks), 1, [{"path": p} for p in returned])


@pytest.mark.parametrize("css, head, body, found", [
    (".line { font-size: 13px; } h1 { font-size: 64px }", "", "", 13),
    ("h1 { font-size: 64px }", "<style>.line { FONT-SIZE:13.5px }</style>", "", 13.5),
    ("h1 { font-size: 64px }", "", '<p style="font-size: 20px">invented</p>', 20),
    ("h1 { font-size: 36px }", "", "", None),
    ("/* .old { font-size: 9px } */ h1 { font-size: 40px }", "<!-- <style>p{font-size:9px}</style> -->", "", None),
    (".a { --note-font-size: 9px; font-size: 0px } .b { font-size: 2em }", "", "<p>font-size: 9px</p>", None),
])
def test_the_smallest_size_in_px_of_the_html_and_its_stylesheet(tmp_path, css, head, body, found):
    frame(tmp_path, "one", css, head, body)
    listed(tmp_path, "one")
    assert told(tmp_path) == ([] if found is None else [{"path": f"{FOLDER}/one.png", "found": found, "wanted": 36}])


def test_the_limit_is_a_thirtieth_of_the_images_own_width(tmp_path):
    frame(tmp_path, "one", "p { font-size: 36px }", width=1200)
    listed(tmp_path, "one")
    assert told(tmp_path) == [{"path": f"{FOLDER}/one.png", "found": 36, "wanted": 40}]


def test_a_project_changes_the_number_or_turns_the_notice_off(tmp_path):
    frame(tmp_path, "one", "p { font-size: 30px }")
    listed(tmp_path, "one")
    assert told(tmp_path, 40) == [{"path": f"{FOLDER}/one.png", "found": 30, "wanted": 40}]
    assert told(tmp_path, 24) == [] and told(tmp_path, False) == []


def test_after_one_image_is_made_again_the_others_are_still_told_of(tmp_path):
    frame(tmp_path, "one", "p { font-size: 13px }")
    frame(tmp_path, "two", "p { font-size: 13px }")
    listed(tmp_path, "one", "two")
    assert [n["path"] for n in told(tmp_path, returned=[f"{FOLDER}/two.html"])] == [f"{FOLDER}/one.png", f"{FOLDER}/two.png"]
    assert told(tmp_path, returned=["docs/design/briefs/social.md"]) == []      # a run that made nothing of the week


def test_only_the_image_of_the_newest_round_is_looked_at(tmp_path):
    frame(tmp_path, "round-1/a/one", head="<style>p { font-size: 13px }</style>")
    frame(tmp_path, "round-2/a/one", head="<style>p { font-size: 14px }</style>")
    listed(tmp_path, "round-1/a/one", "round-2/a/one")
    assert [n["path"] for n in told(tmp_path)] == [f"{FOLDER}/round-2/a/one.png"]


def test_only_a_task_an_attach_image_step_waits_for(tmp_path):
    frame(tmp_path, "one", "p { font-size: 13px }")
    listed(tmp_path, "one")
    assert told(tmp_path, tasks=()) == []
    assert told(tmp_path, tasks=[{**ATTACH, "depends_on": [2]}]) == []
    assert told(tmp_path, tasks=[{**ATTACH, "step_kind": "prepare-week"}]) == []


def test_an_attach_step_with_its_posts_listed(tmp_path):
    frame(tmp_path, "one", "p { font-size: 13px }")
    task = {**ATTACH, "step_args": {"platform": "linkedin", "posts": [{"post": "docs/marketing/content/one.md", "image": f"{FOLDER}/one.png"},
                                                                      {"post": "docs/marketing/content/two.md", "image": None}]}}
    assert [n["path"] for n in told(tmp_path, returned=[f"{FOLDER}/one.png"], tasks=[task])] == [f"{FOLDER}/one.png"]


def test_nothing_is_said_with_no_html_no_image_width_or_a_stylesheet_out_of_the_folder(tmp_path):
    put(tmp_path, f"{FOLDER}/bare.png", png(1080, 1350))
    put(tmp_path, f"{FOLDER}/broken.png", b"not an image")
    put(tmp_path, f"{FOLDER}/broken.html", "<style>p { font-size: 13px }</style>")
    put(tmp_path, "docs/design/results/far.css", "p { font-size: 9px }")
    put(tmp_path, f"{FOLDER}/up.png", png(1080, 1350))
    put(tmp_path, f"{FOLDER}/up.html", '<link rel="stylesheet" href="../far.css"><link rel="stylesheet" href="linked.css">')
    (tmp_path / FOLDER / "linked.css").symlink_to(tmp_path / "docs" / "design" / "results" / "far.css")
    listed(tmp_path, "bare", "broken", "up", "absent")
    assert told(tmp_path) == []


def test_no_link_on_the_way_is_followed(tmp_path):
    frame(tmp_path, "one", "p { font-size: 13px }")
    listed(tmp_path, "one")
    real = tmp_path / FOLDER
    real.rename(tmp_path / "elsewhere")
    real.symlink_to(tmp_path / "elsewhere")
    assert told(tmp_path) == []


def test_a_file_that_cannot_be_read_says_nothing_and_stops_nothing(tmp_path, monkeypatch):
    frame(tmp_path, "one", "p { font-size: 13px }")
    frame(tmp_path, "two", "p { font-size: 13px }")
    listed(tmp_path, "one", "two")
    real = small_text.smallest

    def smallest(project, image, *rest):
        if image.endswith("one.png"):
            raise ValueError("invented")
        return real(project, image, *rest)
    monkeypatch.setattr(small_text, "smallest", smallest)
    assert [n["path"] for n in told(tmp_path)] == [f"{FOLDER}/two.png"]


@pytest.mark.parametrize("css, width", [
    (".frame { width: 1080px; zoom: 2 } p { font-size: 13px }", 1080),
    (".frame { transform: scale(3) } p { font-size: 13px }", 1080),
    (".frame { transform: scaleX(2) } p { font-size: 13px }", 1080),
    ("html, body { width: 540px } p { font-size: 18px }", 1080),      # a page of half the size, rendered at scale 2
])
def test_an_enlarged_page_says_nothing(tmp_path, css, width):
    frame(tmp_path, "one", css, width=width)
    listed(tmp_path, "one")
    assert told(tmp_path) == []


@pytest.mark.parametrize("css", [".frame { width: 1080px } .owl { width: 96px; stroke-width: 2px } p { font-size: 13px }",
                                 ".a { max-width: 500px; border-width: 1px; text-transform: lowercase } p { font-size: 13px }"])
def test_a_page_of_the_images_size_is_judged(tmp_path, css):
    frame(tmp_path, "one", css)
    listed(tmp_path, "one")
    assert [n["found"] for n in told(tmp_path)] == [13]


@pytest.mark.parametrize("text", ["/* ", "font-size:" + "1" * 90, "width: " + "9" * 90, "<", "font-size" + " " * 90])
def test_a_large_file_made_to_be_slow_ends_at_once(tmp_path, text):
    big = (text * (small_text.TEXT_MAX // len(text)))[:small_text.TEXT_MAX]
    frame(tmp_path, "one", big)
    put(tmp_path, f"{FOLDER}/one.html", ('<link rel="stylesheet" href="frame.css">' + big)[:small_text.TEXT_MAX])
    listed(tmp_path, "one")
    started = time.monotonic()
    told(tmp_path)
    assert time.monotonic() - started < 10


def test_a_frame_written_as_a_custom_property_is_judged(tmp_path):
    frame(tmp_path, "one", ":root{--w:1080px} html,body{width:var(--w)} .a{width:72px} p{font-size:20px}")
    listed(tmp_path, "one")
    assert [n["found"] for n in told(tmp_path)] == [20]


def test_a_shared_stylesheet_and_each_image_are_read_once(tmp_path, monkeypatch):
    frame(tmp_path, "one", "p { font-size: 13px }")
    frame(tmp_path, "two", "p { font-size: 13px }")
    listed(tmp_path, "one", "two")
    real, read = small_text._read, []

    def counted(project, rel, limit):
        read.append(rel.rsplit("/", 1)[-1])
        return real(project, rel, limit)
    monkeypatch.setattr(small_text, "_read", counted)
    assert len(told(tmp_path)) == 2
    assert [read.count(name) for name in ("frame.css", "one.png", "two.png")] == [1, 1, 1]


def round_two(project, href):
    """An image made again in a folder of its own, whose page links a stylesheet by `href`."""
    put(project, f"{FOLDER}/round-2/a/two.png", png(1080, 1350))
    put(project, f"{FOLDER}/round-2/a/two.html", f'<link rel="stylesheet" href="{href}"><style>.copy {{ width: 824px }} h1 {{ font-size: 46px }}</style>')
    listed(project, "round-2/a/two")
    put(project, RESULTS, f"| {FOLDER}/two.png |\n")
    task = {**ATTACH, "step_args": {"platform": "linkedin", "posts": [{"post": "p.md", "image": f"{FOLDER}/round-2/a/two.png"}]}}
    return told(project, returned=[f"{FOLDER}/round-2/a/two.png"], tasks=[task])


SHEET = "html { width: 1080px } p { font-size: 13px }"


@pytest.mark.parametrize("href", ["../../round-1/frame.css", "../../round-1/frame.css?v=2", "../../../social-2027-W01/round-1/frame.css"])
def test_a_stylesheet_of_another_folder_of_the_week_is_read(tmp_path, href):
    put(tmp_path, f"{FOLDER}/round-1/frame.css", SHEET)
    assert [n["found"] for n in round_two(tmp_path, href)] == [13]


@pytest.mark.parametrize("href", ["../../../social-2027-W02/frame.css", "../../../frame.css", "../../linked/frame.css", "../../linked.css",
                                  "{root}/docs/design/results/social-2027-W01/round-1/frame.css", "/docs/design/results/social-2027-W01/round-1/frame.css",
                                  "file:../../round-1/frame.css", "https://example.invalid/frame.css"])
def test_no_other_stylesheet_is_read(tmp_path, href):
    put(tmp_path, f"{FOLDER}/round-1/frame.css", SHEET)
    put(tmp_path, "docs/design/results/social-2027-W02/frame.css", SHEET)
    put(tmp_path, "docs/design/results/frame.css", SHEET)
    put(tmp_path, "docs/design/frame.css", SHEET)
    (tmp_path / FOLDER / "linked").symlink_to(tmp_path / FOLDER / "round-1")
    (tmp_path / FOLDER / "linked.css").symlink_to(tmp_path / FOLDER / "round-1" / "frame.css")
    assert round_two(tmp_path, href.format(root=tmp_path)) == []


def test_an_image_whose_width_cannot_be_read_says_nothing_with_a_fixed_number_too(tmp_path):
    frame(tmp_path, "one", "p { font-size: 13px }")
    put(tmp_path, f"{FOLDER}/one.png", b"not an image")
    listed(tmp_path, "one")
    assert told(tmp_path, 40) == [] and told(tmp_path) == []


def config(tmp_path, **more):
    project = tmp_path / "project"
    project.mkdir(exist_ok=True)
    put(project, "docs/workbench/runtime.json", json.dumps({
        "workbench": str(tmp_path / "bench"), "data_dir": str(tmp_path / "data"), "store_db": str(tmp_path / "data" / "s.sqlite"),
        "sources_dir": str(tmp_path / "sources"), **more}))
    return str(project)


@pytest.mark.parametrize("given, loaded", [({}, None), ({"small_text_px": False}, False), ({"small_text_px": 40}, 40), ({"small_text_px": 1}, 1),
                                           ({"small_text_px": 500}, 500)])
def test_the_setting_as_it_is_loaded(tmp_path, given, loaded):
    value = project_config.load(config(tmp_path, **given))["small_text_px"]
    assert value == loaded and type(value) is type(loaded)


@pytest.mark.parametrize("value", [0, 501, -3, True, 36.5, "36", None])
def test_a_setting_out_of_range_is_refused_by_its_name(tmp_path, value):
    with pytest.raises(project_config.ConfigError, match="small_text_px"):
        project_config.load(config(tmp_path, small_text_px=value))


# --- on the card ------------------------------------------------------------------------------------------------------------------


@pytest.fixture
def world(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    tree = built["tree"]
    st.skill(tree, "demo-images", "docs/workbench/state.md", RESULTS)
    (tree / "flows" / "images-demo.json").write_text(json.dumps({"flow": "images-demo", "title": "Demo", "tasks": [
        {"key": "render", "skill": "demo-images", "title": "Render", "text": "render."},
        {"key": "attach", "step": "attach-image", "args": {"platform": "linkedin", "week": WEEK}, "title": "Attach", "text": "attach.",
         "depends_on": ["render"]}]}), encoding="utf-8")
    monkeypatch.setattr(ops_core, "ROOT", str(tree))
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: ["demo-images"])
    adapter = built["adapter"] / "run-prompt.sh"
    (built["adapter"] / "one.png").write_bytes(png(1080, 1350))
    script = adapter.read_text(encoding="utf-8").replace('n=1; while', '[ -d "$cwd/.h/skills/demo-images" ] && skill=demo-images\nn=1; while').replace(
        'case "$skill" in\n  demo-asks)', f'''case "$skill" in
  demo-images) mkdir -p "$cwd/{FOLDER}"; cp "$here/one.png" "$cwd/{FOLDER}/one.png"; printf '<style>p {{ font-size: 13px }}</style>\\n' > "$cwd/{FOLDER}/one.html"; printf '| {FOLDER}/one.png |\\n' > "$cwd/{RESULTS}"; echo "The images are made." > "$out/response.md" ;;
  demo-asks)''')
    adapter.write_text(script, encoding="utf-8")
    return str(built["project"])


def test_the_card_says_it_first_and_keeps_what_it_found(world):
    ops.accept_config(world, project_config.load(world)["sha256"])
    request = ops.request(world, "Invented request.", title="Invented")["request"]
    pending = ops.route(world, request, "images-demo")["pending_id"]
    ops.approve(world, pending, ops.pending(world, pending)["payload"]["plan_sha256"])
    out = ops.run_next(world)
    assert out["status"] == "ok", out
    item = ops.pending(world, out["pending_id"])
    assert item["payload"]["notes"][0] == ["RUN_IMAGE_SMALL_TEXT", {}]
    assert item["payload"]["small_text"] == [{"path": f"{FOLDER}/one.png", "found": 13, "wanted": 36}]
    assert item["body"].startswith(phrases.en("RUN_IMAGE_SMALL_TEXT") + "\n\n")
