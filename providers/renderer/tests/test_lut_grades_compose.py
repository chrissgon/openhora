"""VQ-P10a: the looks on the ffmpeg engine, the compose side. The speaker's look is drawn INSIDE `_media.base_graph`, per kept range, after the zoom and before the colour effects, on
segments (never with `enable`); a range that no row touches keeps its two lines byte for byte (the goldens frozen in part 0 and the line identity below prove it); a followed clip carries
the cube in its own chain. Frame by frame on the host's ffmpeg (framemd5 of `[vout]`, before the encoder), within one run of one binary: the host's ffmpeg is not the image's, so no
fixed bytes are compared. Offline; every name is fictional."""
from __future__ import annotations

import copy
import json
import os
import re
import subprocess

import pytest

import renderer_kit as K
import _lut_grade as L
import _media
from _text import Refusal
from _vocab import load_data
from test_clip_cutaway import GLASS, plan_with
from test_renderer_media import effects_plan, plain_plan
from test_transitions_compose import FPS, KEPT, OUT, band_layer, graph_of, make_source, plan_of, run_md5

DATA = load_data()
CFG = DATA["lut_grades"]
GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "golden")
needs_media = pytest.mark.skipif(not K.HAVE_FFMPEG, reason=K.SKIP_MEDIA)
MASKED = sorted(k for k, v in CFG["looks"].items() if "vignette" in v)


def row(i, look, a, b):
    return {"id": i, "look": look, "start_frame": a, "end_frame": b}


def graded(plan, rows):
    return dict(plan, lut_grades=rows, lut_masked=sorted({r["look"] for r in rows} & set(MASKED)))


def golden(name, argv):
    path = os.path.join(GOLDEN, name + ".json")
    if os.environ.get("UPDATE_GOLDEN") == "1":
        with open(path, "w") as fh:
            json.dump(argv, fh, indent=1)
            fh.write("\n")
    assert argv == json.load(open(path))


def effects_looked(draft=False):
    plan = graded(effects_plan(), [row("video", "cool-teal", 0, 60), row("g1", "mono-clean", 60, 80), row("video", "cool-teal", 80, 231)])      # g1 crosses the cut at output frame 69
    if draft:
        plan["draft"] = _media.draft_plan(_media.draft_settings(DATA))
    return plan


def video_looked():
    return graded(plain_plan(), [row("video", "warm-cinematic", 0, 231)])


def clip_looked():
    return plan_with([dict(GLASS, cube=L.cube_name("warm-cinematic"))])


@pytest.mark.parametrize("name, make", [("compose-lut-video", video_looked), ("compose-lut-effects", effects_looked), ("compose-lut-clip", clip_looked),
                                        ("compose-draft-lut", lambda: effects_looked(True))])
def test_a_plan_with_looks_gives_exactly_this_argv(name, make):
    golden(name, _media.compose_argv("/usr/bin/ffmpeg", make()))


def lines_of(plan):
    return graph_of(_media.compose_argv("ffmpeg", plan)).split(";")


def test_a_range_the_looks_do_not_touch_keeps_its_line_byte_for_byte():
    base = effects_plan(audio=True)
    looked = graded(base, [row("g1", "cool-teal", 80, 100)])      # inside range 1 (output frames 69 to 173) only
    before, after = lines_of(base), lines_of(looked)
    for k in (0, 2):
        mine = lambda lines: [l for l in lines if re.match(r"^\[s%d\]|^\[a%d\]|.*\[v%d\]$|.*\[a%d\]$" % (k, k, k, k), l) or l.startswith("[0:a]") and "[a%d]" % k in l]
        assert mine(before) == mine(after) and mine(before), k
    assert [l for l in before if "[v0]" in l or "[v2]" in l] == [l for l in after if "[v0]" in l or "[v2]" in l]
    assert [l for l in before if "[a0]" in l or "[a1]" in l or "[a2]" in l] == [l for l in after if "[a0]" in l or "[a1]" in l or "[a2]" in l]
    assert next(l for l in before if l.endswith("[v1]")) != next(l for l in after if l.endswith("[v1]"))


def test_the_look_is_drawn_after_the_zoom_and_before_the_effects_in_a_range_with_a_mono_a_tint_and_a_flash():
    plan = graded(effects_plan(), [row("video", "mono-clean", 0, 231)])
    plan["effects"][0]["grades"].append({"kind": "flash", "a": 30, "b": 33, "alphas": [0.8, 0.5, 0.2], "alpha": None, "color": None})
    line = next(l for l in lines_of(plan) if l.endswith("[v0]"))
    assert line.index("lut3d") < line.index("colorchannelmixer") < line.index("lutyuv")
    assert line.index("setsar=1") < line.index("lut3d")


def test_the_graph_has_no_enable_on_the_look_new_labels_no_path_and_a_plain_plan_with_a_look_still_ends_in_vout():
    plan = effects_looked()
    argv = _media.compose_argv("ffmpeg", plan)
    graph = graph_of(argv)
    for l in graph.split(";"):
        if "lut3d" in l or "blend=all_mode" in l:
            assert "enable=" not in re.sub(r"lutyuv=[^,;\[]*", "", re.sub(r"colorchannelmixer=[^,;\[]*", "", l)), l
    labels = set(re.findall(r"\[(l[rgmot][0-9_]+)\]", graph))
    assert {x[:2] for x in labels} == {"lr", "lg", "lm", "lo", "lt"}
    for needle in ("assets/", "/in/recording", ".png", ".jpg", "frames/", "/"):
        if needle != "/":
            assert needle not in graph.replace("lut_cool-teal_1080x1920.png", ""), needle
    assert "/" not in re.sub(r"1/30|/\(30\*TB\)|/[0-9a-z(]+", "", "".join(re.findall(r"file=[^:]*", graph)))
    files = re.findall(r"file=([^:]*)", graph)
    assert files and all(re.fullmatch(r"lut_[a-z][a-z0-9-]{0,31}\.cube", f) for f in files)
    video = graph_of(_media.compose_argv("ffmpeg", graded(plan_of("/in/rec", []), [row("video", "warm-cinematic", 0, OUT)])))
    assert video.endswith("[cvt]%s[vout]" % _media.TAGS)      # the no-overlay path is unchanged: the look lives in base_graph
    assert "lut3d=file=lut_warm-cinematic.cube" in video


def test_a_plan_with_a_partial_kept_list_never_carries_looks():
    with pytest.raises(ValueError):
        _media.base_graph(video_looked(), first_index=1)


def test_the_mask_inputs_come_after_the_clips_and_before_the_sound_and_a_plan_without_looks_has_none():
    plan = graded(effects_plan(audio=True), [row("video", "cool-teal", 0, 231)])
    argv = _media.compose_argv("ffmpeg", plan)
    png = [i for i, a in enumerate(argv) if a == "lut_cool-teal_1080x1920.png"]
    assert len(png) == 1 and argv[png[0] - 7:png[0]] == ["-f", "png_pipe", "-c:v", "png", "-protocol_whitelist", "file", "-i"][-7:]
    assert argv.index("mix.wav") > png[0] and "lut_cool-teal_1080x1920.png" not in graph_of(argv)
    assert re.search(r"\[\d:v\]format=gbrp,split=3\[lt0_0\]\[lt0_1\]\[lt0_2\]", graph_of(argv))
    assert "png_pipe" not in _media.compose_argv("ffmpeg", effects_plan(audio=True))


def test_graph_too_long_holds_for_ninety_nine_one_frame_spans_alternating_two_masked_looks(monkeypatch):
    rows = [row("g%d" % (k + 1), ("cool-teal", "bleach-bypass")[k % 2], 2 * k, 2 * k + 1) for k in range(99)]
    plan = graded(effects_plan(), rows)
    graph = graph_of(_media.compose_argv("ffmpeg", plan))
    print("graph of 99 one-frame spans:", len(graph.encode()), "bytes, cap", _media.GRAPH_MAX_BYTES)
    assert len(graph.encode()) < _media.GRAPH_MAX_BYTES
    monkeypatch.setattr(_media, "GRAPH_MAX_BYTES", len(graph.encode()) - 1)
    with pytest.raises(Refusal) as caught:
        _media.compose_argv("ffmpeg", plan)
    assert caught.value.code == "graph_too_long"


def test_the_clip_cube_is_the_last_filter_of_its_picture_and_only_a_checked_name_gets_in():
    graph = graph_of(_media.compose_argv("ffmpeg", clip_looked()))
    assert re.search(r"overlay=\d+:\d+:format=gbrp,lut3d=file=lut_warm-cinematic\.cube:interp=tetrahedral\[lay0\]", graph)
    assert "lut3d" not in graph_of(_media.compose_argv("ffmpeg", plan_with([GLASS])))
    cover = graph_of(_media.compose_argv("ffmpeg", plan_with([{"asset": "assets/beat3.mp4", "start_frame": 20, "end_frame": 80, "mode": "cover", "cube": "lut_cool-teal.cube"}])))
    assert "setsar=1,lut3d=file=lut_cool-teal.cube:interp=tetrahedral[lay0]" in cover
    for bad in ("../x.cube", "lut_x.cube;rm", "x", "lut_A.cube", "lut_a.cube/../b"):
        with pytest.raises(ValueError):
            _media.compose_argv("ffmpeg", plan_with([{"asset": "assets/beat3.mp4", "start_frame": 20, "end_frame": 80, "mode": "cover", "cube": bad}]))


def test_segments_cover_each_range_merge_neighbours_of_one_look_and_hold_the_whole_when_nothing_touches():
    plan = effects_plan()
    assert _media.look_segments(plan) == [[(0, 69, None)], [(0, 105, None)], [(0, 57, None)]]
    plan = graded(plan, [row("g1", "a", 60, 70), row("g2", "a", 70, 80), row("g3", "b", 80, 120)])
    assert _media.look_segments(plan) == [[(0, 60, None), (60, 69, "a")], [(0, 1, "a"), (1, 11, "a"), (11, 51, "b"), (51, 105, None)][:0] or [(0, 11, "a"), (11, 51, "b"), (51, 105, None)], [(0, 57, None)]]


# ---------------------------------------------------------------- frame by frame on the host's ffmpeg

SPAN = row("g1", "warm-cinematic", 40, 70)      # crosses the cut at output frame 50


@pytest.fixture(scope="module")
def media(tmp_path_factory):
    folder = tmp_path_factory.mktemp("lut")
    src = folder / "rec.mp4"
    make_source(src, seconds=11)
    frames = folder / "frames"
    frames.mkdir()
    band_layer(frames, "cap", 1700, 1800)
    L.write_files(str(folder), CFG, ["warm-cinematic", "cool-teal", "mono-clean"], (1080, 1920), ["warm-cinematic", "cool-teal"])
    return folder, src


def render_plan(src, rows, **more):
    return graded(plan_of(src, [], layers=["caption"], **more), rows)


@needs_media
def test_c5_frames_outside_the_span_are_the_frames_of_the_render_without_it_and_the_ones_inside_differ(media):
    folder, src = media
    plain = run_md5(plan_of(src, [], layers=["caption"]), folder)
    looked = run_md5(render_plan(src, [SPAN]), folder)
    assert len(plain) == len(looked) == OUT
    assert [k for k in range(OUT) if plain[k] != looked[k]] == list(range(40, 70))


@needs_media
def test_c5_the_caption_band_is_not_graded_and_a_video_look_changes_every_frame_but_the_band(media):
    folder, src = media
    band = (1080, 80, 0, 1710)      # inside the band's rows: the chroma of its edge rows is the video's
    plain = run_md5(plan_of(src, [], layers=["caption"]), folder, crop=band)
    span = run_md5(render_plan(src, [SPAN]), folder, crop=band)
    assert span == plain      # the band is the caption layer's pixels, drawn over the look
    full = run_md5(plan_of(src, [], layers=["caption"]), folder)
    video = run_md5(render_plan(src, [row("video", "cool-teal", 0, OUT)]), folder)
    assert all(a != b for a, b in zip(full, video))
    assert run_md5(render_plan(src, [row("video", "cool-teal", 0, OUT)]), folder, crop=band) == plain


def raw_frames(plan, cwd, size=(108, 160)):      # the top 1600 rows: the caption band under them is the layer's own
    argv = _media.compose_argv(K.FFMPEG, plan)
    g = graph_of(argv)
    assert g.endswith("[vout]")
    g = g[:-len("[vout]")] + ",crop=1080:1600:0:0,scale=%d:%d:flags=neighbor,format=rgb24[vout]" % size
    cut = argv.index("-filter_complex")
    cmd = argv[:cut + 1] + [g, "-map", "[vout]", "-frames:v", str(plan["out_frames"]), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    done = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=600)
    assert done.returncode == 0, done.stderr[-800:]
    n = size[0] * size[1] * 3
    return [done.stdout[i:i + n] for i in range(0, len(done.stdout), n)]


def effect(kind, a, b, **more):
    return {"first": 0, "frames": 50, "punches": [], "grades": [dict({"kind": kind, "a": a, "b": b, "alphas": None, "alpha": None, "color": None}, **more)]}


@needs_media
def test_the_effects_are_drawn_over_the_look_a_mono_stays_grey_a_flash_stays_white_and_a_tint_lands_on_its_frames(media):
    folder, src = media
    look = lambda: [row("video", "warm-cinematic", 0, OUT)]
    grey = raw_frames(render_plan(src, look(), effects={0: effect("mono", 10, 20)}), folder)
    for f in range(10, 20):
        px = grey[f]
        assert max(abs(px[i] - px[i + 1]) for i in range(0, len(px) - 3, 3)) <= 2 and max(abs(px[i + 1] - px[i + 2]) for i in range(0, len(px) - 3, 3)) <= 2, f
    flash = raw_frames(render_plan(src, [row("video", "cool-teal", 0, OUT)], effects={0: effect("flash", 30, 31, alphas=[1.0])}), folder)
    assert min(flash[30]) >= 250
    only = run_md5(render_plan(src, [row("g1", "mono-clean", 0, 20)]), folder)
    tinted = run_md5(render_plan(src, [row("g1", "mono-clean", 0, 20)], effects={0: effect("tint", 5, 15, alpha=0.35, color="#203040")}), folder)
    assert [k for k in range(OUT) if only[k] != tinted[k]] == list(range(5, 15))      # the inner retime keeps the effects on their frames


KEPT3 = [[25, 94], [121, 226], [249, 306]]


@needs_media
def test_locality_a_span_in_one_range_leaves_the_frames_of_the_others_alone(media):
    folder, src = media
    base = effects_plan()
    base.update(src=str(src), layers=["caption"], has_audio=False, src_matrix="auto")
    base["effects"] = {k: v for k, v in base["effects"].items()}
    plain = run_md5(base, folder)
    looked = run_md5(graded(base, [row("g1", "cool-teal", 80, 120)]), folder)
    assert [k for k in range(231) if plain[k] != looked[k]] == list(range(80, 120))
    assert all(plain[k] == looked[k] for k in list(range(0, 69)) + list(range(174, 231)))


@needs_media
def test_the_cube_through_lut3d_at_the_lattice_nodes_and_red_varies_fastest(tmp_path):
    cube = L.cube_bytes(CFG["looks"]["bleach-bypass"], 33)
    (tmp_path / "lut_bleach-bypass.cube").write_bytes(cube)
    rows = cube.decode().split("\n")[3:]
    corners = [(r, g, b) for b in (0, 1) for g in (0, 1) for r in (0, 1)]
    from test_transitions_compose import png_rgba
    px = b"".join(bytes((r * 255, g * 255, b * 255, 255)) for r, g, b in corners)
    (tmp_path / "in.png").write_bytes(png_rgba(8, 1, lambda y: px))
    done = subprocess.run([K.FFMPEG, "-y", "-loglevel", "error", *_media.asset_input("png", "in.png"), "-vf", "format=gbrp," + _media.lut_filter("bleach-bypass") + ",format=rgb24",
                           "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], cwd=tmp_path, capture_output=True, timeout=60)
    assert done.returncode == 0, done.stderr[-400:]
    for n, (r, g, b) in enumerate(corners):
        want = [float(v) for v in rows[r * 32 + g * 32 * 33 + b * 32 * 33 * 33].split()]
        assert all(abs(done.stdout[3 * n + c] - round(255 * want[c])) <= 1 for c in range(3)), (corners[n], list(done.stdout[3 * n:3 * n + 3]), want)


@needs_media
def test_the_mask_multiply_of_a_flat_grey_equals_floor_of_the_grey_times_the_mask(tmp_path):
    vg = CFG["looks"]["muted-editorial"]["vignette"]
    (tmp_path / "m.png").write_bytes(L.mask_png(vg, 1080, 1920))
    done = subprocess.run([K.FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0xC8C8C8:s=1080x1920:r=1:d=1,format=gbrp", *_media.asset_input("png", "m.png"),
                           "-filter_complex", "[1:v]format=gbrp[m];[0:v][m]blend=all_mode=multiply,format=rgb24", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                          cwd=tmp_path, capture_output=True, timeout=120)
    assert done.returncode == 0, done.stderr[-400:]
    rows = list(L.mask_rows(vg, 1080, 1920))
    for x, y in ((540, 960), (0, 0), (1079, 0), (0, 1919), (1079, 1919), (540, 0), (0, 960)):
        m = rows[y][x]
        got = done.stdout[(y * 1080 + x) * 3]
        assert abs(got - 200 * m // 255) <= 1, (x, y, got, m)
