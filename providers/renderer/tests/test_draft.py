"""VQ-P11-1, the draft verb and its profile, offline: the presets block and its check, the draft's timeline equal to the render's, the same refusals, the golden argv, the held
overlay frames and the half-scale capture, the two file kinds kept apart by name, and the host's re-check of the draft's answer. The host-run legs at the end need ffmpeg and a
local Chromium (skipped with a reason without them). Synthetic and fictional."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import types
from pathlib import Path

import pytest

import renderer_kit as K
from renderer_kit import oh_defaults  # noqa: F401
import _audio
import _cdp
import _edl
import _frames
import _host
import _media
import _output
import _render
import _docker as D
from _text import Refusal
from _vocab import load_data, load_vocabulary

pytestmark = pytest.mark.usefixtures("oh_defaults")

DATA = load_data()
VOCAB = load_vocabulary(str(K.VOCABULARY))
GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "golden")
needs_all = pytest.mark.skipif(not (K.HAVE_FFMPEG and K.BROWSER), reason=K.SKIP_MEDIA + "; " + K.SKIP_BROWSER)
needs_browser = pytest.mark.skipif(not K.BROWSER, reason=K.SKIP_BROWSER)
AUDIO = {"bed": {"item": "calm-bed", "gain_db": -18, "duck": {"depth_db": 6, "threshold_db": -24, "ratio": 4, "attack_ms": 20, "release_ms": 250}, "dropouts": "turns"},
         "sfx_by_event": {"cut": "whoosh", "card": None, "keyword": "pop", "transition": "whoosh"}, "sfx": [{"id": "s1", "item": "ding", "word": 3, "gain_db": -6}],
         "loudness": {"integrated_lufs": -16, "true_peak_db": -1.5}}


def refused(fn, *a, **k) -> Refusal:
    with pytest.raises(Refusal) as caught:
        fn(*a, **k)
    return caught.value


# ---------------------------------------------------------------- the presets block

def test_the_draft_block_is_the_profile_the_brief_names_and_its_size_is_the_frames_times_the_device_scale():
    cfg = _media.draft_settings(DATA)
    assert cfg == {"width": 540, "height": 960, "device_scale": 0.5, "overlay_every": 2, "x264_preset": "veryfast", "crf": 30, "audio_kbps": 96, "time_limit_seconds": 900}
    assert (cfg["width"], cfg["height"]) == (DATA["frame"]["width"] // 2, DATA["frame"]["height"] // 2) and cfg["device_scale"] == 0.5
    assert "note" in DATA["draft"] and "PLACEHOLDER" not in DATA["draft"]["note"] and DATA["draft"]["time_limit_seconds"] == 900      # a measured figure (README, "The time limit and the measurement")


@pytest.mark.parametrize("bad", [{"width": 541}, {"height": 961}, {"width": True}, {"device_scale": 0}, {"device_scale": 1.5}, {"device_scale": 0.25, "width": 270, "height": 480}, {"device_scale": 0.6}, {"device_scale": 1}, {"width": 270, "height": 480}, {"width": 544, "height": 960}, {"device_scale": "0.5"}, {"overlay_every": 0}, {"overlay_every": 9},
                                 {"overlay_every": 1.5}, {"x264_preset": "slow"}, {"x264_preset": "placebo"}, {"crf": -1}, {"crf": 52}, {"audio_kbps": 8}, {"audio_kbps": 400},
                                 {"time_limit_seconds": 5}, {"time_limit_seconds": 5000}, {"extra": 1}])
def test_a_broken_draft_block_is_not_ready_and_names_the_block(bad):
    err = refused(_media.draft_settings, dict(DATA, draft=dict(DATA["draft"], **bad)))
    assert (err.code, err.field) == ("not_ready", "draft:settings")


@pytest.mark.parametrize("missing", ["width", "height", "device_scale", "overlay_every", "x264_preset", "crf", "audio_kbps", "time_limit_seconds"])
def test_a_draft_block_with_a_key_missing_or_no_block_at_all_is_not_ready(missing):
    block = {k: v for k, v in DATA["draft"].items() if k != missing}
    assert refused(_media.draft_settings, dict(DATA, draft=block)).code == "not_ready"
    assert refused(_media.draft_settings, {k: v for k, v in DATA.items() if k != "draft"}).code == "not_ready"


# ---------------------------------------------------------------- the draft's timeline is the render's

def write_library(folder: Path) -> dict:
    """The four library files the edit list's audio section names, in the library's own form (a canonical WAV, named by its digest)."""
    files = {}
    for item in ("calm-bed", "whoosh", "pop", "ding"):
        raw = b"\x01\x00" * (2 * 4800)
        wav = _audio.canonical_header(len(raw)) + raw
        digest = hashlib.sha256(wav).hexdigest()
        path = folder / ("audio-%s.wav" % digest[:12])
        path.write_bytes(wav)
        files[item] = (str(path), digest)
    return files


@pytest.fixture(scope="module")
def docs(tmp_path_factory):
    """The kit's fictional post as documents with sound, an `audio` section and one transition; and the library files its section names."""
    tmp = tmp_path_factory.mktemp("draft-docs")
    data, edl, beats, vocab = K.hf_documents(tmp)
    edl["source"]["has_audio"] = True
    edl["audio"] = copy.deepcopy(AUDIO)
    beats["transitions"] = [{"id": "t1", "kind": "glitch", "word": 8}]
    (tmp / "edl.json").write_text(json.dumps(edl))
    (tmp / "beats.json").write_text(json.dumps(beats))
    return {"tmp": tmp, "edl": edl, "beats": beats, "audio": write_library(tmp)}


def run_dry(docs, monkeypatch, tmp_path, profile="render", edl=None, beats=None, **over):
    monkeypatch.setattr(_render, "check_recording", lambda *a, **k: {})
    folder = tmp_path / ("w-" + profile)
    folder.mkdir(exist_ok=True)
    (folder / "edl.json").write_text(json.dumps(edl or docs["edl"]))
    (folder / "beats.json").write_text(json.dumps(beats or docs["beats"]))
    args = dict(edl_path=str(folder / "edl.json"), beats_path=str(folder / "beats.json"), src="unused.mp4", out=str(tmp_path / "out"), vocabulary_path=str(K.VOCABULARY),
                asset_files={}, asset_sha256s={}, ffmpeg="ffmpeg", ffprobe="ffprobe", browser={"path": "chrome"}, dry_run=True,
                audio_files={k: v[0] for k, v in docs["audio"].items()}, audio_sha256s={k: v[1] for k, v in docs["audio"].items()},
                platform_path=str(K.INSTAGRAM) if profile == "render" else None)
    args.update(over)
    return _render.render(profile=profile, **args)


ROWS = ("beats_drawn", "beats_dropped", "transitions_drawn", "blurs_drawn", "audio_drawn", "effects_dropped", "out_frames", "frame_jobs", "out_seconds", "layers", "unmatched_beats",
        "mentions", "fonts", "blocks", "advice")


def test_the_drafts_timeline_rows_are_the_renders_row_for_row(docs, monkeypatch, tmp_path):
    """A dry run: the documents, the timeline and the checks, with no frame drawn. The host-run pair leg (`pair`, below) is the real comparison of the two outputs."""
    render = run_dry(docs, monkeypatch, tmp_path, "render")
    draft = run_dry(docs, monkeypatch, tmp_path, "draft")
    assert render["beats_drawn"] and render["transitions_drawn"] and render["audio_drawn"]["sfx"]      # the case has something of each
    for key in ROWS:
        assert draft.get(key) == render.get(key), key
    assert draft["profile"] == "draft" and "profile" not in render and draft["ok"] is True and draft["platform_checked"] is False
    assert set(render) - set(draft) == set() and set(draft) - set(render) == {"profile", "platform_checked"}
    with_platform = run_dry(docs, monkeypatch, tmp_path, "draft", platform_path=str(K.INSTAGRAM))
    assert with_platform["platform_checked"] is True and all(with_platform.get(k) == render.get(k) for k in ROWS)


def test_a_draft_has_no_cover_and_its_dry_run_names_the_profiles_time_limit(docs, monkeypatch, tmp_path):
    draft = run_dry(docs, monkeypatch, tmp_path, "draft")
    assert draft["time_limit_seconds"] == DATA["draft"]["time_limit_seconds"]
    assert run_dry(docs, monkeypatch, tmp_path, "draft", time_limit=300)["time_limit_seconds"] == 300      # the caller's own limit wins
    assert refused(run_dry, docs, monkeypatch, tmp_path, "draft", cover_out=str(tmp_path / "c.png"), cover_offset_ms=100).code == "draft_takes_no_cover"
    assert refused(run_dry, docs, monkeypatch, tmp_path, "render", platform_path=None).code == "bad_platform"
    with pytest.raises(ValueError):
        _render.render(profile="preview", edl_path="x", beats_path="x", src="x", out="x", platform_path=None, vocabulary_path="x", asset_files={}, asset_sha256s={}, ffmpeg="f", ffprobe="p", browser={})


def platform_file(tmp_path, name, **changes):
    doc = json.loads(Path(K.INSTAGRAM).read_text())
    for key, value in changes.items():
        doc[key] = value
    return str(K.write_json(tmp_path / name, doc))


def test_a_platform_that_has_no_video_or_is_shorter_than_the_edit_is_refused_by_the_draft_as_by_the_render(docs, monkeypatch, tmp_path):
    no_video = platform_file(tmp_path, "text.json", post={"shape": "text"})
    short = platform_file(tmp_path, "short.json", video=dict(json.loads(Path(K.INSTAGRAM).read_text())["video"], max_seconds=1))
    for path, code in ((no_video, "platform_has_no_video"), (short, "longer_than_platform")):
        seen = [refused(run_dry, docs, monkeypatch, tmp_path, p, platform_path=path) for p in ("render", "draft")]
        assert [(e.code, e.field) for e in seen][0] == [(e.code, e.field) for e in seen][1] and seen[0].code == code
    low = platform_file(tmp_path, "fps.json", video=dict(json.loads(Path(K.INSTAGRAM).read_text())["video"], fps_min=60))
    seen = [refused(run_dry, docs, monkeypatch, tmp_path, p, platform_path=low) for p in ("render", "draft")]
    assert seen[0].code == seen[1].code == "fps_outside_platform"
    assert run_dry(docs, monkeypatch, tmp_path, "draft")["platform_checked"] is False      # with no file nothing of a platform is checked, and the answer says so


def test_the_platform_file_of_a_draft_never_sets_its_output_size_or_cap(docs, monkeypatch, tmp_path):
    small = platform_file(tmp_path, "cap.json", video=dict(json.loads(Path(K.INSTAGRAM).read_text())["video"], max_bytes=1000))
    answer = run_dry(docs, monkeypatch, tmp_path, "draft", platform_path=small)
    assert answer["platform_checked"] is True and answer["estimated_bytes"] == run_dry(docs, monkeypatch, tmp_path, "draft")["estimated_bytes"]


def mutated(docs, edit):
    edl, beats = copy.deepcopy(docs["edl"]), copy.deepcopy(docs["beats"])
    edit(edl, beats)
    return edl, beats


def secret_word(edl, beats):
    edl["words"][4]["text"] = "ghp_" + "Ab3" * 12


def extra_caption_key(edl, beats):
    edl["captions"]["style"] = "x"


def audio_on_a_silent_recording(edl, beats):
    edl["source"]["has_audio"] = False


def unused_picture_slot(edl, beats):
    pass


@pytest.mark.parametrize("edit, code", [(secret_word, "credential_shaped"), (extra_caption_key, "unknown_key"), (audio_on_a_silent_recording, "audio_without_sound")])
def test_a_document_the_render_refuses_the_draft_refuses_with_the_same_code_and_field(docs, monkeypatch, tmp_path, edit, code):
    edl, beats = mutated(docs, edit)
    seen = []
    for profile in ("render", "draft"):
        err = refused(run_dry, docs, monkeypatch, tmp_path, profile, edl=edl, beats=beats)
        seen.append((err.code, err.field))
    assert seen[0] == seen[1] and seen[0][0] == code
    assert "ghp_" not in repr(seen)


def test_a_slot_no_beat_uses_is_refused_by_both_and_a_missing_library_file_by_both(docs, monkeypatch, tmp_path):
    seen = [refused(run_dry, docs, monkeypatch, tmp_path, p, asset_files={"beat9": str(tmp_path / "x.png")}) for p in ("render", "draft")]
    assert [(e.code, e.field) for e in seen] == [("asset_unused", "beat9")] * 2
    short = {k: v for k, v in docs["audio"].items() if k != "ding"}
    seen = [refused(run_dry, dict(docs, audio=short), monkeypatch, tmp_path, p) for p in ("render", "draft")]
    assert seen[0].code == seen[1].code and seen[0].field == seen[1].field


def test_a_recording_that_is_not_the_one_the_list_was_made_from_is_refused_the_same(docs, monkeypatch, tmp_path):
    def check_recording(ffprobe, src, edl, limits):
        raise Refusal("recording_changed", "input")
    for profile in ("render", "draft"):
        monkeypatch.setattr(_render, "check_recording", check_recording)
        folder = tmp_path / profile
        folder.mkdir()
        (folder / "edl.json").write_text(json.dumps(docs["edl"]))
        (folder / "beats.json").write_text(json.dumps(docs["beats"]))
        args = dict(edl_path=str(folder / "edl.json"), beats_path=str(folder / "beats.json"), src="unused.mp4", out=str(tmp_path / "out"), vocabulary_path=str(K.VOCABULARY),
                    asset_files={}, asset_sha256s={}, ffmpeg="ffmpeg", ffprobe="ffprobe", browser={"path": "chrome"}, dry_run=True,
                    audio_files={k: v[0] for k, v in docs["audio"].items()}, audio_sha256s={k: v[1] for k, v in docs["audio"].items()},
                    platform_path=str(K.INSTAGRAM) if profile == "render" else None)
        err = refused(_render.render, profile=profile, **args)
        assert (err.code, err.field) == ("recording_changed", "input")


# ---------------------------------------------------------------- the compose argv

FACE = {"cx": 540, "cy": 760, "w": 600, "h": 480}
MIX = {"mix_file": "mix.wav", "loudness": {"integrated_lufs": -14, "true_peak_db": -1, "aac_margin_db": 0.5, "lra": 11},
       "measured": {"input_i": -22.4, "input_tp": -3.1, "input_lra": 5.2, "input_thresh": -33.0, "target_offset": 0.4}}


def plain_plan():
    return {"audio": MIX, "src": "/in/recording", "fps": 30, "size": [1080, 1920], "has_audio": True, "src_matrix": "bt709", "kept": [[25, 94], [121, 226], [249, 306]],
            "layers": ["beat", "caption"], "frames_dir": "frames", "pips": [], "pip_size": 380, "out_frames": 231, "max_bytes": 300000000,
            "out_name": "out.mp4", "zoom": {"mode": "alternate", "factor": 1.1, "push_in": 0.02, "anchor_y": 0.25}, "face": FACE, "anchor": (540.0, 760.0), "fade": 0.015}


def pip_plan():
    p = plain_plan()
    p.update(has_audio=False, src_matrix="auto", layers=["caption"], zoom={"mode": "alternate", "factor": 1.25, "push_in": 0.03, "anchor_y": 0.25},
             pips=[{"asset": "assets/beat8.png", "kind": "png", "start_frame": 60, "end_frame": 120, "x": 65, "y": 718, "w": 950, "h": 534, "radius": 24}])
    return p


def drafted(make):
    plan = make()
    plan["draft"] = _media.draft_plan(_media.draft_settings(DATA))
    return plan


@pytest.mark.parametrize("name, make", [("compose-draft", plain_plan), ("compose-draft-pip", pip_plan)])
def test_the_drafts_plan_gives_exactly_this_argv(name, make):
    argv = _media.compose_argv("/usr/bin/ffmpeg", drafted(make))
    path = os.path.join(GOLDEN, name + ".json")
    if os.environ.get("UPDATE_GOLDEN") == "1":
        with open(path, "w") as fh:
            json.dump(argv, fh, indent=1)
            fh.write("\n")
    assert argv == json.load(open(path))


def rich_plan():
    """A plan with something of everything the geometry reaches: two pips (an image and a clip), a split, a glass clip, a transition of each kind, a blurred shot."""
    plan = pip_plan()
    plan["layers"] = ["beat", "caption"]
    plan["pips"].append({"asset": "assets/beat9.mp4", "kind": "clip", "start_frame": 130, "end_frame": 170, "x": 65, "y": 301, "w": 950, "h": 534, "radius": 24})
    plan["splits"] = [{"start_frame": 180, "end_frame": 220, "crop": {"x": 101, "y": 351, "w": 878, "h": 601}, "at": {"x": 101, "y": 1103}}]
    plan["clips"] = [{"asset": "assets/beat7.mp4", "start_frame": 10, "end_frame": 40, "mode": "glass", "box": {"x": 65, "y": 523, "w": 950, "h": 534}, "radius": 24, "blur": 30,
                      "tint": "203040", "tint_alpha": 0.4}]
    kinds = DATA["transitions"]["kinds"]
    odd = {"blur_to_card": dict(kinds["blur_to_card"], sigma=22)}      # every blur in the plan has its own sigma, so no draft sigma can be taken for another's
    plan["transitions"] = [{"id": "t%d" % n, "kind": kind, "params": odd.get(kind, kinds[kind]), "color": "#101820", "frames": [[50 + 6 * n + k, 0.5 + 0.1 * k] for k in range(3)]}
                           for n, kind in enumerate(("glitch", "bloom", "zoom_blur", "blur_to_card", "dip"))]
    plan["blurs"] = [{"id": "b1", "start_frame": 190, "end_frame": 215, "params": dict(DATA["backdrop"]["blur"], sigma=25), "color": "#101820"}]
    return plan


def test_the_rich_plan_gives_exactly_this_argv_frozen_before_the_looks():
    """VQ-P10a part 0: pips, a clip, a split, every transition and a blur, with no draft key."""
    argv = _media.compose_argv("/usr/bin/ffmpeg", rich_plan())
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "golden", "compose-rich.json")
    if os.environ.get("UPDATE_GOLDEN") == "1":
        with open(path, "w") as fh:
            json.dump(argv, fh, indent=1)
            fh.write("\n")
    assert argv == json.load(open(path))


def numbers(graph, pattern):
    return [tuple(int(v) for v in m) for m in re.findall(pattern, graph)]


def graph_of(argv):
    return argv[argv.index("-filter_complex") + 1]


def test_draft_px_is_half_rounded_to_the_nearest_or_the_even_integer_and_a_fraction_stays_half():
    assert [_media.draft_px(v) for v in (0, 1, 2, 3, 65, 718, 950, 1080, 1920)] == [0, 1, 1, 2, 33, 359, 475, 540, 960]
    assert [_media.draft_px(v, True) for v in (1080, 1920, 950, 534, 65, 2)] == [540, 960, 476, 268, 32, 2]
    assert _media.draft_px(24.0) == 12.0 and _media.draft_px(7.5) == 3.75 and isinstance(_media.draft_px(40.0), float)


def test_every_pixel_value_the_drafts_plan_holds_is_draft_px_of_the_renders_at_the_same_place():
    plan = rich_plan()
    plan["draft"] = _media.draft_plan(_media.draft_settings(DATA))
    half = _media.draft_geometry(plan)
    px = _media.draft_px
    assert half["size"] == [540, 960] and plan["size"] == [1080, 1920]
    for r, d in zip(plan["pips"], half["pips"]):
        assert {k: d[k] for k in ("x", "y", "w", "h", "radius")} == {k: px(r[k]) for k in ("x", "y", "w", "h", "radius")}
        assert (d["start_frame"], d["end_frame"], d["kind"], d["asset"]) == (r["start_frame"], r["end_frame"], r["kind"], r["asset"])
    for r, d in zip(plan["splits"], half["splits"]):
        assert d["crop"] == {k: px(v) for k, v in r["crop"].items()} and d["at"] == {k: px(v) for k, v in r["at"].items()} and (d["start_frame"], d["end_frame"]) == (r["start_frame"], r["end_frame"])
    c, d = plan["clips"][0], half["clips"][0]
    assert d["box"] == {k: px(v) for k, v in c["box"].items()} and (d["radius"], d["blur"]) == (px(c["radius"]), px(float(c["blur"]))) and (d["tint"], d["tint_alpha"], d["mode"]) == (c["tint"], c["tint_alpha"], c["mode"])
    for r, d in zip(plan["transitions"], half["transitions"]):
        assert d["frames"] == r["frames"] and d["kind"] == r["kind"]
        assert d["params"] == {k: (px(float(v)) if k == "sigma" else px(v) if k == "shift_px" else v) for k, v in r["params"].items()}
    assert half["blurs"][0]["params"]["sigma"] == 12.5 == px(float(plan["blurs"][0]["params"]["sigma"])) and half["blurs"][0]["params"]["darken"] == plan["blurs"][0]["params"]["darken"]
    assert half["anchor"] == (px(plan["anchor"][0]), px(plan["anchor"][1])) and half["face"] == {k: px(v) for k, v in plan["face"].items()}
    for key in ("fps", "kept", "out_frames", "fade", "zoom", "audio", "has_audio", "layers", "frames_dir", "src", "src_matrix"):
        assert half[key] == plan[key], key                                                       # no frame, second, ratio or sound is touched
    assert plan == rich_plan() | {"draft": plan["draft"]}                                        # the render's plan is not changed by it


def test_every_pixel_value_in_the_drafts_argv_is_draft_px_of_the_renders_at_the_same_place():
    render, draft = rich_plan(), drafted(rich_plan)
    argv_render, argv_draft = _media.compose_argv("ffmpeg", render), _media.compose_argv("ffmpeg", draft)
    g_render, g_draft = graph_of(argv_render), graph_of(argv_draft)
    px = _media.draft_px
    for pattern in (r"overlay=(\d+):(\d+):format", r"crop=(\d+):(\d+):(\d+):(\d+)[,\[]", r"\[\d+:v\]scale=(\d+):(\d+):flags=\S+?,format=gbrp,loop", r"\bcolor=c=black:s=(\d+)x(\d+):r=\d+,geq=lum='if\(between"):
        a, b = (numbers(" ".join(map(str, argv_render)) + g_render, pattern), numbers(" ".join(map(str, argv_draft)) + g_draft, pattern)) if "between" in pattern else (numbers(g_render, pattern), numbers(g_draft, pattern))
        a, b = [r for r in a if r != (16, 16)], [r for r in b if r != (16, 16)]      # the clip's 16x16 seed of its mask is no geometry: it is scaled to the frame in the graph
        assert a and len(a) == len(b), pattern
        assert b == [tuple(px(v) for v in row) for row in a], pattern
    assert "overlay=0:0:format" in g_draft and set(numbers(g_draft, r"zoompan=[^\[]*:s=(\d+)x(\d+)")) == {(540, 960)}
    left = [seg for seg in g_draft.split(";") if not seg.startswith("[0:v:0]") and re.findall(r"\b(1080|1920)\b", seg)]      # the framing's cover scale and crop (twice the draft size) are the one place
    assert left == [], "a render pixel is left in the draft's graph: %s" % left
    assert numbers(g_draft, r"scale=(\d+):(\d+):flags=\S+?,format=yuv420p,setparams=[^\[]*\[vout\]") == []      # no last scale: the graph is laid out at the draft's size
    assert g_draft.count("scale=540:960") >= 3 and "scale=540:960:flags=%s,format=yuv420p,setparams" % _media.SWS not in g_draft
    sigmas = lambda g: sorted(float(v) for v in re.findall(r"gblur=sigma=([0-9.]+)", g))
    assert len(sigmas(g_render)) == len(sigmas(g_draft)) > 5 and all(abs(2 * d - r) < 1e-9 for d, r in zip(sigmas(g_draft), sigmas(g_render)))      # every sigma is the exact half, the odd ones too
    assert {12.5, 15.0, 12.0} <= set(sigmas(g_draft)) and {25.0, 30.0, 24.0} <= set(sigmas(g_render))      # the blurred shot's (25), the glass clip's (30) and its shadow's (24): three distinct sigmas
    flat = lambda argv, g: " ".join(map(str, argv)) + g
    anchor = lambda t: [float(v) for v in re.findall(r"zoompan=z='[^']*':x='([0-9.]+)\*\(1-1/zoom\)':y='([0-9.]+)\*", t)[0]]
    assert anchor(g_draft) == [px(v) for v in anchor(g_render)] and anchor(g_render) == [1080.0, 1520.0]
    radii = lambda t: [int(v) for v in re.findall(r"clip\(\((\d+)-hypot", t)]
    assert radii(flat(argv_render, g_render)) and radii(flat(argv_draft, g_draft)) == [px(v) for v in radii(flat(argv_render, g_render))] and 12 in radii(flat(argv_draft, g_draft))
    shifts = lambda g: [int(v) for v in re.findall(r"rgbashift=rh=-(\d+):bh=", g)]
    assert shifts(g_render) and [_media.js_round(_media.draft_px(4) * i) for i in (0.5, 0.6, 0.7)] == shifts(g_draft) and max(shifts(g_render)) == 3
    assert "floor(X/90)" in g_render and "floor(X/45)" in g_draft and "floor(Y/240)" in g_render and "floor(Y/120)" in g_draft and "floor(Y/32)" in g_render and "floor(Y/16)" in g_draft


def test_the_framing_is_the_renders_at_the_drafts_size_in_one_scale_and_the_encode_is_the_profiles():
    render, draft = _media.compose_argv("ffmpeg", plain_plan()), _media.compose_argv("ffmpeg", drafted(plain_plan))
    g_render, g_draft = graph_of(render), graph_of(draft)
    assert "[0:v:0]fps=30:start_time=0,%s,format=yuv420p[sv]" % _media.framing_filter(1080, 1920, "bt709") in g_render
    assert "[0:v:0]fps=30:start_time=0,%s,format=yuv420p[sv]" % _media.framing_filter(540, 960, "bt709") in g_draft      # one scale, the same centred crop, at the draft's size
    for argv, preset, crf, kbps in ((render, "medium", "18", "160k"), (draft, "veryfast", "30", "96k")):
        assert argv[argv.index("-preset") + 1] == preset and argv[argv.index("-crf") + 1] == crf and argv[argv.index("-b:a") + 1] == kbps
    assert render[:render.index("-filter_complex")] == draft[:draft.index("-filter_complex")]      # the same inputs, in the same order
    same = lambda argv, kind: [("*" if argv[k - 1] in ("-preset", "-crf", "-b:a") else a) for k, a in enumerate(argv) if k > argv.index("-map")]
    assert same(render, "r") == same(draft, "d")      # the x264 pinning, the tags, the size cap and the container flags are the render's


def test_a_draft_whose_size_is_not_the_renders_halved_is_not_ready():
    plan = plain_plan()
    plan["draft"] = dict(_media.draft_plan(_media.draft_settings(DATA)), size=[544, 960])
    assert refused(_media.compose_argv, "ffmpeg", plan).code == "not_ready"


def test_a_draft_without_sound_has_no_audio_option_and_the_no_overlay_path_is_laid_out_at_the_drafts_size():
    plan = drafted(plain_plan)
    plan.update(has_audio=False, layers=[], audio=None)
    argv = _media.compose_argv("ffmpeg", plan)
    assert "-c:a" not in argv and "[cvt]%s[vout]" % _media.TAGS in graph_of(argv)


# ---------------------------------------------------------------- the frame loop: held frames and the half-scale capture

class FakePage:
    def __init__(self, chrome, scale):
        self.chrome, self.scale = chrome, scale

    def open(self, path, cfg):
        pass

    def evaluate(self, js):
        pass

    def set_backdrop(self, color):
        pass

    def frame(self, t, payload):
        self.chrome.asked += 1
        return {"html": "<p>%.4f</p>" % t, "boxes": [{"zone": "caption", "x": 100, "y": self.chrome.bottom - 100, "w": 800, "h": 100}]}      # a state that is new at every frame

    def screenshot(self):
        self.chrome.shots += 1
        return _render.blank_png(round(1080 * self.scale), round(1920 * self.scale))


class FakeChrome:
    bottom = 1560
    pages = []

    flags = []

    def __init__(self, browser, serve, workdir, time_limit=None, extra_flags=None):
        self.blocked, self.page_errors, self.sandbox, self.log_path = [], [], "on", workdir + "/log"
        self.proc = type("P", (), {"pid": 1})()
        self.asked = self.shots = 0
        FakeChrome.flags.append(list(extra_flags or []))

    def start(self):
        return {"product": "fake"}

    def new_page(self, w, h, scale=1):
        FakeChrome.pages.append((w, h, scale))
        return FakePage(self, scale)

    def close(self):
        pass


def caption_case():
    doc = K.build_transcript()
    analysis = {"facts": {"duration": doc["duration"], "sha256": "e" * 64, "width": 1080, "height": 1920, "has_audio": True}, "silences": None}
    edl, _ = _edl.build_base(doc, analysis, DATA, {})
    beats = {"schema_version": 1, "threshold": 0.6, "slots": [], "report": [], "unmatched": [], "fallbacks": [], "layouts": [], "overlays": []}
    return edl, _edl.resolve_timeline(edl, beats, VOCAB, DATA)


def draw(tmp_path, monkeypatch, name, bottom=1560, **kw):
    edl, timeline = caption_case()
    FakeChrome.pages = []
    monkeypatch.setattr(_frames._cdp, "Chrome", type("C", (FakeChrome,), {"bottom": bottom}))
    folder = tmp_path / name
    layers, facts = _frames.draw_frames(data=DATA, edl=edl, timeline=timeline, serve={}, theme_fonts_urls={}, assets={}, browser="unused", jobs_n=kw.pop("jobs_n", 1),
                                        frames_dir=str(folder), workdir=str(tmp_path), time_limit=60, templates={"caption": "oh/caption/renderat.html"}, png_blank=_render.blank_png, **kw)
    return edl, timeline, folder, facts


def owned(timeline, out_frames):
    """{frame: entry number} of the caption track, and the entries' first frames."""
    _, jobs = _frames.frame_jobs(timeline, out_frames)
    return {f: k for f, track, k in jobs if track == "caption"}


def test_the_render_draws_every_frame_the_page_changes_and_no_page_is_told_a_scale(tmp_path, monkeypatch):
    edl, timeline, folder, facts = draw(tmp_path, monkeypatch, "r")
    assert facts["frames_rendered"] == facts["frame_jobs"] > 100 and facts["frames_reused"] == 0
    assert FakeChrome.pages == [(1080, 1920)] or all(len(p) == 2 or p[2] == 1 for p in FakeChrome.pages) and all(p[:2] == (1080, 1920) for p in FakeChrome.pages)
    assert _output.png_size(str(folder / "blank.png")) == (1080, 1920)


def test_the_draft_draws_even_frames_and_holds_each_odd_one_on_the_even_frame_before_it(tmp_path, monkeypatch):
    edl, timeline, folder, facts = draw(tmp_path, monkeypatch, "d", scale=0.5, hold=2)
    own = owned(timeline, edl["out_frames"])
    starts = {}
    for f, k in own.items():
        starts[k] = min(starts.get(k, f), f)
    held = [f for f, k in own.items() if f % 2 == 1 and f - 1 >= starts[k] and own.get(f - 1) == k]
    assert any(s % 2 == 1 for s in starts.values())                                            # an entry that starts on an odd frame is in the case
    assert facts["frame_jobs"] == len(own) and facts["frames_reused"] == len(held) and facts["frames_rendered"] == len(own) - len(held)
    assert facts["frames_rendered"] + facts["frames_reused"] == facts["frame_jobs"] and facts["frames_reused"] > facts["frame_jobs"] // 3
    for f in held:
        a, b = folder / ("cap_%06d.png" % f), folder / ("cap_%06d.png" % (f - 1))
        assert os.path.samefile(a, b), f                                                         # the held frame is the drawn one, not a copy
    for k, first in starts.items():
        if first % 2 == 1:                                                                      # an entry's first frame is drawn, never held: no beat starts later than the render starts it
            assert first - 1 not in own or own[first - 1] != k
            assert not os.path.samefile(folder / ("cap_%06d.png" % first), folder / ("cap_%06d.png" % (first - 1))) if (folder / ("cap_%06d.png" % (first - 1))).exists() else True
    assert FakeChrome.pages and all(p == (1080, 1920, 0.5) for p in FakeChrome.pages)


def test_a_draft_rasters_each_page_as_one_tile_and_a_render_keeps_the_browsers_tiles(tmp_path, monkeypatch):
    """VQ-P11-fix: at half scale the browser's 256-texel tiles meet at device column 509, where two drafts of one edit list differed. A draft asks for one tile
    that covers the page; a render passes no flag, so its bytes are as they were."""
    FakeChrome.flags = []
    draw(tmp_path, monkeypatch, "r1")
    draw(tmp_path, monkeypatch, "d1", scale=0.5, hold=2)
    assert FakeChrome.flags == [[], ["--default-tile-width=2048", "--default-tile-height=2048"]]
    assert _frames.tile_flags(1080, 1920, 1) == []
    assert _frames.tile_flags(1080, 1920, 0.5) == ["--default-tile-width=2048", "--default-tile-height=2048"]
    assert _frames.tile_flags(8000, 4000, 0.5) == ["--default-tile-width=4032", "--default-tile-height=4032"]      # the page and its border texels always fit one tile


def test_the_held_frames_change_no_advice_the_page_is_still_asked_for_every_frame(tmp_path, monkeypatch):
    plain = draw(tmp_path, monkeypatch, "a", bottom=1561)[3]
    held = draw(tmp_path, monkeypatch, "b", bottom=1561, scale=0.5, hold=2)[3]
    assert plain["advice"] == held["advice"] and plain["advice"][0]["code"] == "caption_below_line"


def test_the_held_frames_do_not_depend_on_how_many_workers_draw(tmp_path, monkeypatch):
    names = {}
    for jobs_n in (1, 3, 7):
        edl, timeline, folder, facts = draw(tmp_path, monkeypatch, "j%d" % jobs_n, scale=0.5, hold=2, jobs_n=jobs_n)
        names[jobs_n] = (facts["frames_rendered"], facts["frames_reused"], sorted(os.listdir(folder)),
                         [os.path.samefile(folder / ("cap_%06d.png" % f), folder / ("cap_%06d.png" % (f - 1))) for f in sorted(owned(timeline, edl["out_frames"])) if f > 0 and f % 2])
    assert names[1] == names[3] == names[7]


# ---- an admitted (second contract) page: held on odd frames in a draft too, so its alpha-gate advice is approximate

def rgba_png(w, h, dot=None):
    """A transparent RGBA PNG of w x h with one opaque pixel at (x, y) = `dot`."""
    import struct
    import zlib
    rows = []
    for y in range(h):
        row = bytearray(4 * w)
        if dot is not None and y == dot[1]:
            row[4 * dot[0]:4 * dot[0] + 4] = b"\xff\xff\xff\xff"
        rows.append(b"\x00" + bytes(row))

    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"".join(rows), 1)) + chunk(b"IEND", b"")


class OddPage:
    """An admitted page that draws one pixel 10 CSS rows below the line, on odd frames only."""

    def __init__(self, scale, line):
        self.scale, self.line = scale, line

    def open_admitted(self, path, ready, fonts, timeout_s=30):
        pass

    def close(self):
        pass

    def seek_admitted(self, t):
        frame = round(t * 30)
        dot = (3, int((self.line + 10) * self.scale)) if frame % 2 else None
        return rgba_png(round(1080 * self.scale), round(1920 * self.scale), dot)


def admitted_draw(tmp_path, monkeypatch, name, scale, hold):
    class Chrome(FakeChrome):
        def new_page(self, w, h, scale=1, contract=None):
            assert contract == "admitted"
            return OddPage(scale, 1560)
    monkeypatch.setattr(_frames._cdp, "Chrome", Chrome)
    beat = {"id": "b4", "preset": "keyword", "block": "hf:demo", "start_frame": 4, "end_frame": 16, "face": {"x": 0, "y": 0, "w": 10, "h": 10}, "params": {"text": "x"}}
    edl = {"fps": 30, "size": [1080, 1920], "out_frames": 20, "words": [], "theme": {"colors": {}}}
    admitted = {"pages": {"hf:demo": {0: "/h/b0/index.html"}}, "ready": "READY", "fonts": {"faces": [], "system": []}}
    folder = tmp_path / name
    layers, facts = _frames.draw_frames(data=DATA, edl=edl, timeline={"captions": [], "beats": [beat], "dropped": []}, serve={}, theme_fonts_urls={}, assets={}, browser="x", jobs_n=1,
                                        frames_dir=str(folder), workdir=str(tmp_path), time_limit=60, templates={"hf:demo": None}, png_blank=_render.blank_png, admitted=admitted,
                                        scale=scale, hold=hold)
    return folder, facts, edl, beat, admitted


@pytest.mark.skipif(not K.HAVE_FFMPEG, reason=K.SKIP_MEDIA)
def test_an_admitted_page_that_crosses_the_line_only_on_odd_frames_is_missed_by_the_draft_which_documents_it(tmp_path, monkeypatch):
    """The draft holds an admitted page's odd frames on the even frame before them (VQ-P11), so its alpha-gate advice is approximate: it may miss a crossing that
    happens only on an odd frame. The render's own full gate runs before delivery."""
    found = {}
    for name, scale, hold in (("render", 1, 1), ("draft", 0.5, 2)):
        folder, facts, edl, beat, admitted = admitted_draw(tmp_path, monkeypatch, name, scale, hold)
        if name == "render":
            assert facts["frames_rendered"] == 12 and facts["frames_reused"] == 0
            assert all(os.stat(folder / ("beat_%06d.png" % f)).st_nlink == 1 for f in range(4, 16))
        else:
            assert facts["frames_rendered"] == 6 and facts["frames_reused"] == 6      # frames 4, 6, ..., 14 are drawn; each odd frame is a link of the even one before it
            assert all(os.stat(folder / ("beat_%06d.png" % f)).st_nlink == 2 for f in range(4, 16))
        tl = {"captions": [], "beats": [dict(beat, face=dict(beat["face"]))], "dropped": []}
        found[name] = _render.check_admitted_layer(DATA, edl, tl, admitted, str(folder), "ffmpeg", scale)
    assert any(r["code"] == "drawn_below_line" and r["value"] == 6 for r in found["render"])      # the render counts the six odd frames
    assert not any(r["code"] == "drawn_below_line" for r in found["draft"])                       # the documented approximation: the draft never drew them


def test_the_alpha_line_of_a_draft_is_the_first_device_row_wholly_below_it(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(_render._alpha_gate, "check_range", lambda frames_dir, start, end, line_y, w, h, *a: seen.append(line_y) or [])
    for line in (1560, 1561, 1559):
        _render._alpha_gate.check_layer(str(tmp_path), [{"start": 0, "end": 3, "line_y": line}], 1080, 1920, "ffmpeg", "beat", 0.5)
    assert seen == [780, 781, 780]      # ceil(line / 2): a page that draws above the line in CSS is never reported; one that crosses it by a single CSS row may be missed


def test_the_page_is_captured_at_the_drafts_size_and_the_blank_frame_is_that_size(tmp_path, monkeypatch):
    edl, timeline, folder, facts = draw(tmp_path, monkeypatch, "s", scale=0.5, hold=2)
    assert _output.png_size(str(folder / "blank.png")) == (540, 960)
    drawn = sorted(p for p in os.listdir(folder) if p.startswith("cap_"))
    assert drawn and {_output.png_size(str(folder / p)) for p in drawn} == {(540, 960)}


def test_the_alpha_gate_runs_on_the_drafts_pixels_with_its_line_scaled_by_half(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(_render._alpha_gate, "check_range", lambda frames_dir, start, end, line_y, w, h, *a: seen.append((line_y, w, h)) or [])
    _render._alpha_gate.check_layer(str(tmp_path), [{"start": 0, "end": 3, "line_y": 1560, "id": "x"}, {"start": 3, "end": 5, "line_y": None}], 1080, 1920, "ffmpeg", "beat", 0.5)
    assert seen == [(780.0, 540, 960), (None, 540, 960)]
    seen.clear()
    _render._alpha_gate.check_layer(str(tmp_path), [{"start": 0, "end": 3, "line_y": 1560}], 1080, 1920, "ffmpeg", "beat")
    assert seen == [(1560, 1080, 1920)]                                                          # a render's call is what it was


def test_the_gate_refuses_a_frame_that_is_not_the_drafts_size(tmp_path):
    (tmp_path / "beat_000000.png").write_bytes(_render.blank_png(1080, 1920))
    err = refused(_render._alpha_gate.check_range, str(tmp_path), 0, 1, 100, 540, 960, "ffmpeg", "beat")
    assert err.code == "frame_not_rgba"


@needs_browser
def test_a_real_page_captured_at_half_scale_is_540_by_960():
    with tempfile.TemporaryDirectory(prefix="draft-scale-") as work:
        page_html = b"<!doctype html><meta charset=utf-8><body><div id=a></div><script>window.renderAt=(t,d)=>{document.getElementById('a').textContent='x'}</script>"
        serve = {"/t/x.html": (page_html, "text/html")}
        with _cdp.Chrome(K.BROWSER, serve, work, time_limit=60) as ch:
            sizes = {}
            for scale in (1, 0.5):
                pg = ch.new_page(1080, 1920, scale=scale)
                pg.open("/t/x.html", {"colors": {"accent": "#07B6F0"}, "fonts": {}, "images": {}})
                png = pg.screenshot()
                sizes[scale] = (int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big"))
    assert sizes == {1: (1080, 1920), 0.5: (540, 960)}


# ---------------------------------------------------------------- the two file kinds are kept apart by name

DIGEST = "ab" * 32


def test_a_video_has_the_name_of_its_kind_and_a_name_of_the_other_kind_is_refused():
    assert _output.video_name("render", DIGEST) == "render-abababababab.mp4" and _output.video_name("draft", DIGEST) == "draft-abababababab.mp4"
    for kind in ("preview", "", None):
        assert refused(_output.video_name, kind, DIGEST).code == "container_result_invalid"
    for digest in ("", "AB" * 32, "ab" * 31, None):
        assert refused(_output.video_name, "draft", digest).code == "container_result_invalid"
    assert _output.check_video_name("/o/draft-abababababab.mp4", "draft") == "draft-abababababab.mp4"
    assert refused(_output.check_video_name, "/o/render-abababababab.mp4", "draft").field == "kind"
    assert refused(_output.check_video_name, "/o/draft-abababababab.mp4", "render").field == "kind"
    for odd in ("draft-abababababab.mp4.part", "xdraft-abababababab.mp4", "draft-ABABABABABAB.mp4", "draft-abab.mp4", "render-draft-abababababab.mp4"):
        assert refused(_output.check_video_name, "/o/" + odd, "draft").code == "container_result_invalid"


def test_a_render_never_starts_from_a_draft_file_by_its_name_or_by_the_name_it_resolves_to(tmp_path):
    assert refused(_output.refuse_draft_input, "/x/draft-abababababab.mp4", "in").code == "draft_not_input"
    _output.refuse_draft_input("/x/render-abababababab.mp4", "in")
    _output.refuse_draft_input("/x/recording.mp4", "in")
    import ffmpeg
    real = tmp_path / "draft-abababababab.mp4"
    real.write_bytes(b"0" * 16)
    link = tmp_path / "recording.mp4"
    link.symlink_to(real)      # a symlink under another name is the same file
    assert (refused(_output.refuse_draft_input, str(link), "in").code, refused(_output.refuse_draft_input, str(link), "in").field) == ("draft_not_input", "in")
    for verb in (ffmpeg.verb_render, ffmpeg.verb_draft):
        make = lambda p, edl="e.json": types.SimpleNamespace(input=str(p), edl=edl, asset=None, asset_sha256=None, audio=None, audio_sha256=None, cover_out=None, cover_offset_ms=None, cpuset=None,
                                                             platform_file=None, time_limit=None)
        for name in (tmp_path / "draft-abababababab.mp4", link):
            err = refused(verb, make(name))
            assert (err.code, err.field) == ("draft_not_input", "in")
        err = refused(verb, make(tmp_path / "rec.mp4", str(link)))
        assert (err.code, err.field) == ("draft_not_input", "edl")


def test_the_container_has_no_name_check_that_could_never_match_and_the_host_is_where_the_name_is_read():
    import inspect
    import _inner
    assert "refuse_draft_input" not in inspect.getsource(_inner)


# ---------------------------------------------------------------- the host's tail: the draft's answer is read as untrusted

class StubJob:
    """The drawing container's job folder: `collect` copies what the container left under its name, hashed."""
    image = {"id": "sha256:" + "cd" * 32, "tag": "openhora-renderer:test"}

    def __init__(self, root: Path, files: dict):
        self.root = str(root)
        self.files = files

    def collect(self, name, dest, *, max_bytes, mode=0o600, expect_sha256=None, exclusive=False):
        if name not in self.files:
            raise Refusal("container_file_unreadable", name[:40])
        if os.path.exists(dest):
            os.unlink(dest)
        Path(dest).write_bytes(self.files[name])
        os.chmod(dest, mode)
        assert expect_sha256 is None or hashlib.sha256(self.files[name]).hexdigest() == expect_sha256
        return dest


class StubChecker:
    """The fresh container: `run` answers what the test says; what it was asked is kept."""
    asked = []
    verdict = {}

    def __init__(self, args, timeout, verb):
        self.verb = verb

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def mount_recording(self, path):
        return path

    def run(self, inner, schema):
        StubChecker.asked.append((inner, schema))
        return copy.deepcopy(StubChecker.verdict)


BYTES = b"\x00\x00\x00\x18ftypmp42" + b"d" * 500


def facts_of(data: bytes, **over) -> dict:
    base = {"container": "mov,mp4,m4a,3gp,3g2,mj2", "codec": "h264", "profile": "High", "pix_fmt": "yuv420p", "width": 540, "height": 960, "fps": 30.0, "duration": 1.0, "bytes": len(data),
            "audio_codec": "aac", "faststart": True, "color": ["bt709", "bt709", "bt709", "tv"], "frames": "30", "audio_rate": 48000, "audio_channels": 2}
    base.update(over)
    return base


def stages_of(out_frames=30, layers=("beat",), audio=True) -> dict:
    """A valid `stage_sha256` for `out_frames` frames, the tracks in `layers`, with or without sound (VQ-P11-fix)."""
    window = max(1, -(-out_frames // 64))
    count = -(-out_frames // window)
    frames = {"window": window}
    for t in layers:
        frames[t] = "a" * 64
        frames[t + "_windows"] = ["%012x" % i for i in range(count)]
    return {"frames": frames, "video": "b" * 64, **({"mix": "c" * 64, "audio": "d" * 64} if audio else {})}


@pytest.fixture
def tail(tmp_path, monkeypatch):
    """(call, result, verdict, job): `call(**over)` runs `_host.finish_draft` on a container answer and a checker verdict that agree, each changeable by name."""
    digest = hashlib.sha256(BYTES).hexdigest()
    job_root = tmp_path / "job"
    job_root.mkdir()
    monkeypatch.setattr(_host, "Job", StubChecker)
    StubChecker.asked = []

    def call(result=None, verdict=None, files=None, out=tmp_path / "out"):
        answer = dict({"ok": True, "profile": "draft", "sha256": digest, "bytes": len(BYTES), "out_frames": 30, "output": facts_of(BYTES), "layers": ["beat"],
                       "stage_sha256": stages_of()}, **(result or {}))
        StubChecker.verdict = dict({"ok": True, "sha256": digest, "output": facts_of(BYTES)}, **(verdict or {}))
        job = StubJob(job_root, files if files is not None else {"draft-%s.mp4" % digest[:12]: BYTES})
        return _host.finish_draft(types.SimpleNamespace(), job, answer, out_dir=str(out), byte_cap=1 << 20, out_frames=30, fps=30, has_audio=True)
    return call, digest


def test_a_draft_that_passes_both_checks_is_stored_as_a_draft_0400_and_a_second_one_is_a_replay(tail, tmp_path):
    call, digest = tail
    out = call()
    path = Path(out["path"])
    assert path == tmp_path / "out" / ("draft-%s.mp4" % digest[:12]) and out["file"] == path.name and stat.S_IMODE(path.stat().st_mode) == 0o400
    assert out["verified"] is True and out["replayed"] is False and out["bytes"] == len(BYTES) and out["image"]["tag"] == "openhora-renderer:test"
    assert call()["replayed"] is True and not list((tmp_path / "out").glob("render-*"))
    (inner, schema), = StubChecker.asked[:1]
    assert schema == "draft-verify" and inner[0] == "draft-verify" and inner[inner.index("--expect-frames") + 1] == "30" and inner[inner.index("--audio") + 1] == "yes"
    assert "--platform-file" not in inner


@pytest.mark.parametrize("what, over", [
    ("the draft says a wrong size", {"result": {"output": facts_of(BYTES, width=1080, height=1920)}}),
    ("the checker finds a wrong size", {"verdict": {"output": facts_of(BYTES, width=720, height=1280)}}),
    ("the draft says other frames", {"result": {"output": facts_of(BYTES, frames="31")}}),
    ("the checker finds other frames", {"verdict": {"output": facts_of(BYTES, frames="29")}}),
    ("the draft counts other frames", {"result": {"out_frames": 31}}),
    ("the draft is not a draft", {"result": {"profile": "render"}}),
    ("the digest is not hex", {"result": {"sha256": "Z" * 64}}),
    ("the digest is short", {"result": {"sha256": "ab" * 10}}),
    ("the checker names another digest", {"verdict": {"sha256": "cd" * 32}}),
    ("the checker's bytes are not the file's", {"verdict": {"output": facts_of(BYTES, bytes=len(BYTES) + 1)}}),
    ("the draft's bytes are not the checker's", {"result": {"bytes": 7}}),
    ("the container left a render's name", {"files": {"render-%s.mp4" % hashlib.sha256(BYTES).hexdigest()[:12]: BYTES}}),
    ("the container left nothing", {"files": {}}),
])
def test_the_host_refuses_a_draft_whose_answer_is_not_the_file_the_profile_and_the_edit_list(tail, tmp_path, what, over):
    call, digest = tail
    err = refused(call, **over)
    assert err.code in ("container_result_invalid", "container_file_unreadable"), what
    assert not (tmp_path / "out").exists() or list((tmp_path / "out").iterdir()) == [], what      # a refused draft is not kept


FACT_CASES = [("fps", dict(fps=24.0)), ("fps missing", dict(fps=None)), ("codec", dict(codec="h265")), ("profile", dict(profile="Main")), ("pix_fmt", dict(pix_fmt="yuv444p")),
              ("colour matrix", dict(color=["smpte170m", "bt709", "bt709", "tv"])), ("colour range", dict(color=["bt709", "bt709", "bt709", "pc"])), ("no audio though the recording has sound", dict(audio_codec=None)),
              ("audio codec", dict(audio_codec="mp3")), ("audio rate", dict(audio_rate=44100)), ("audio channels", dict(audio_channels=1)), ("container", dict(container="matroska,webm")),
              ("faststart", dict(faststart=False)), ("a fact missing", dict(codec=Ellipsis))]


@pytest.mark.parametrize("who", ["the draft's own account", "the checker's answer"])
@pytest.mark.parametrize("what, change", FACT_CASES)
def test_the_host_re_checks_every_fact_of_both_answers_against_the_profile(tail, tmp_path, who, what, change):
    call, digest = tail
    facts = facts_of(BYTES)
    for k, v in change.items():
        if v is Ellipsis:
            del facts[k]
        else:
            facts[k] = v
    over = {"result": {"output": facts}} if who.startswith("the draft") else {"verdict": {"output": facts}}
    err = refused(call, **over)
    assert (err.code, err.field) == ("container_result_invalid", "draft"), what
    assert not (tmp_path / "out").exists() or list((tmp_path / "out").iterdir()) == []


def test_a_silent_recording_has_a_draft_with_no_audio_stream_and_a_draft_without_one_is_refused_when_the_recording_has_sound(tail, tmp_path):
    call, digest = tail
    silent = facts_of(BYTES, audio_codec=None, audio_rate=None, audio_channels=None)
    assert refused(call, result={"output": silent}, verdict={"output": silent}).field == "draft"      # the recording has sound (the leg's case): a silent draft is wrong
    StubChecker.verdict = {"ok": True, "sha256": digest, "output": silent}
    StubChecker.asked = []
    answer = {"ok": True, "profile": "draft", "sha256": digest, "bytes": len(BYTES), "out_frames": 30, "output": silent, "layers": ["beat"], "stage_sha256": stages_of(audio=False)}
    out = _host.finish_draft(types.SimpleNamespace(), StubJob(tmp_path / "job", {"draft-%s.mp4" % digest[:12]: BYTES}), answer, out_dir=str(tmp_path / "silent"), byte_cap=1 << 20,
                             out_frames=30, fps=30, has_audio=False)
    assert out["verified"] is True and StubChecker.asked[0][0][StubChecker.asked[0][0].index("--audio") + 1] == "no"


@pytest.mark.parametrize("verb", ["verify", "preview", "cover"])
def test_a_verb_that_reads_a_stored_render_refuses_a_draft_by_its_name_and_by_the_name_it_resolves_to(verb, tmp_path):
    run = getattr(_host, "verb_" + verb)
    args = lambda p: types.SimpleNamespace(input=str(p), sha256=None, edl=None, platform_file=str(K.INSTAGRAM), out=str(tmp_path / "o"), offset_ms=0)
    draft = tmp_path / "draft-abababababab.mp4"
    draft.write_bytes(b"0" * 16)
    link = tmp_path / "render-abababababab.mp4"
    link.symlink_to(draft)                    # a render's name over a draft's file
    other = tmp_path / "recording.mp4"
    other.write_bytes(b"0" * 16)
    for path in (draft, link, other):
        err = refused(run, args(path))
        assert (err.code, err.field) == ("bad_render", "kind"), (verb, path.name)


def test_analyse_refuses_a_draft_as_the_recording(tmp_path):
    named = tmp_path / "draft-abababababab.mp4"
    named.write_bytes(b"0" * 16)
    err = refused(_host.verb_analyse, types.SimpleNamespace(input=str(named), out=None, noise_db=-30, min_silence=0.5))
    assert (err.code, err.field) == ("draft_not_input", "in")


def test_a_draft_is_never_copied_out_under_a_render_name_and_a_render_never_under_a_draft_name(tail, tmp_path, monkeypatch):
    call, digest = tail
    monkeypatch.setattr(_output, "video_name", lambda kind, d: "render-%s.mp4" % d[:12])      # a copy-out that would name the draft as a render
    assert refused(call).field == "kind"
    assert not (tmp_path / "out").exists() or list((tmp_path / "out").iterdir()) == []
    # and the render's tail, given a draft's name, is refused before the fresh container is started
    monkeypatch.setattr(_output, "video_name", lambda kind, d: "draft-%s.mp4" % d[:12])
    job = StubJob(tmp_path / "job", {"draft-%s.mp4" % digest[:12]: BYTES})
    StubChecker.asked = []
    result = {"sha256": digest}
    with pytest.raises(Refusal) as caught:
        _host.finish_render(types.SimpleNamespace(platform_file=str(K.INSTAGRAM)), job, result, out_dir=str(tmp_path / "out2"), byte_cap=1 << 20, out_seconds=1.0, out_frames=30)
    assert (caught.value.code, caught.value.field) == ("container_result_invalid", "kind")
    assert not (tmp_path / "out2").exists()


# ---------------------------------------------------------------- VQ-P11-fix: the evidence of each stage

def make_frames(folder, out_frames, tracks=("beat", "cap"), linked=True):
    """A frames folder: every second frame of a track is a hard link to the one before it when `linked`; returns the number of distinct files."""
    folder.mkdir(parents=True, exist_ok=True)
    distinct = 0
    for t in tracks:
        for f in range(out_frames):
            path = folder / ("%s_%06d.png" % (t, f))
            if linked and f % 2 == 1:
                os.link(folder / ("%s_%06d.png" % (t, f - 1)), path)
            else:
                path.write_bytes(("%s-%d" % (t, f)).encode())
                distinct += 1
    return distinct


def test_frames_digests_hash_each_inode_once_and_cut_the_output_into_at_most_64_windows(tmp_path, monkeypatch):
    distinct = make_frames(tmp_path / "frames", 100)
    reads = []
    real_open = open
    monkeypatch.setattr("builtins.open", lambda path, *a, **k: (reads.append(str(path)), real_open(path, *a, **k))[1])
    out = _frames.frames_digests(str(tmp_path / "frames"), 100, {"beat", "caption"})
    monkeypatch.undo()
    assert out["window"] == 2 and len(out["beat_windows"]) == 50 and len(out["caption_windows"]) == 50
    assert len([r for r in reads if r.endswith(".png")]) == distinct == 100      # 50 distinct files in each track, one read each
    assert all(re.fullmatch(r"[0-9a-f]{12}", w) for w in out["beat_windows"] + out["caption_windows"])
    lines = "".join(hashlib.sha256(("beat-%d" % (f - f % 2)).encode()).hexdigest() + "\n" for f in range(100))
    assert out["beat"] == hashlib.sha256(lines.encode()).hexdigest()
    assert out["beat_windows"][0] == hashlib.sha256(lines[:130].encode()).hexdigest()[:12]      # two lines of 65 characters


def test_frames_digests_name_the_window_a_changed_frame_is_in(tmp_path):
    make_frames(tmp_path / "frames", 100, linked=False)
    before = _frames.frames_digests(str(tmp_path / "frames"), 100, {"beat"})
    (tmp_path / "frames" / "beat_000037.png").write_bytes(b"changed")
    after = _frames.frames_digests(str(tmp_path / "frames"), 100, {"beat"})
    assert before["beat"] != after["beat"]
    assert [i for i, (x, y) in enumerate(zip(before["beat_windows"], after["beat_windows"])) if x != y] == [18]      # frame 37 // window 2


def test_frames_digests_refuse_a_missing_frame_and_skip_an_undrawn_track(tmp_path):
    make_frames(tmp_path / "frames", 10, linked=False)
    out = _frames.frames_digests(str(tmp_path / "frames"), 10, {"beat"})
    assert "caption" not in out and "caption_windows" not in out and set(out) == {"window", "beat", "beat_windows"}
    (tmp_path / "frames" / "cap_000004.png").unlink()
    err = refused(_frames.frames_digests, str(tmp_path / "frames"), 10, {"caption"})
    assert (err.code, err.field) == ("frame_failed", "frames")


def test_a_layer_of_the_plan_with_no_drawn_frame_has_an_empty_window_list_and_the_host_accepts_it(tmp_path):
    make_frames(tmp_path / "frames", 10, tracks=("beat",), linked=False)
    out = _frames.frames_digests(str(tmp_path / "frames"), 10, {"beat", "caption"}, {"beat"})      # the plan has a caption track, no frame of it was drawn
    assert out["caption_windows"] == [] and out["caption"] == hashlib.sha256(b"").hexdigest() and len(out["beat_windows"]) == 10
    stages = {"frames": out, "video": "b" * 64, "mix": "c" * 64, "audio": "d" * 64}
    _host.check_stage_digests({"layers": ["beat", "caption"], "stage_sha256": stages}, out_frames=10, has_audio=True)
    plan = {"layers": ["beat", "caption"], "audio": {"mix_file": "mix.wav"}}
    (tmp_path / "mix.wav").write_bytes(b"m")
    real = _media.packet_hashes
    try:
        _media.packet_hashes = lambda *a, **k: "e" * 64
        done = _render.stage_digests("ffprobe", str(tmp_path), str(tmp_path / "frames"), 10, {"beat"}, plan, "out.mp4", 60)
    finally:
        _media.packet_hashes = real
    assert done["frames"]["caption_windows"] == [] and _render.EVIDENCE_TIMEOUT == 60


@pytest.mark.parametrize("out_frames", [1, 63, 64, 65, 412, 4556, 9000])
def test_the_window_rule_is_one_on_the_host_and_in_the_container(out_frames):
    window = _frames.digest_window(out_frames)
    assert -(-out_frames // window) <= 64 and window >= 1
    _host.check_stage_digests({"layers": ["beat", "caption"], "stage_sha256": stages_of(out_frames, ("beat", "caption"))}, out_frames=out_frames, has_audio=True)
    wrong = stages_of(out_frames, ("beat",))
    wrong["frames"]["window"] = window + 1
    assert refused(_host.check_stage_digests, {"layers": ["beat"], "stage_sha256": wrong}, out_frames=out_frames, has_audio=True).field == "stage_sha256"


def json_run(packets, seen=None):
    def run(argv, timeout, cwd=None, cancel=None):
        if seen is not None:
            seen.append(argv)
        return (packets if isinstance(packets, str) else json.dumps({"packets": packets})), ""
    return run


def test_packet_hashes_are_in_presentation_order_and_refuse_a_packet_that_is_not_one(monkeypatch):
    h = [("%02x" % i) * 32 for i in range(1, 5)]
    forward = [{"pts": 0, "data_hash": "SHA256:" + h[0], "side_data_list": [{}]}, {"pts": 512, "data_hash": "SHA256:" + h[1].upper()},
               {"pts": 1024, "data_hash": "sha256:" + h[2]}, {"pts": 1536, "data_hash": "SHA256:" + h[3]}]
    seen = []
    monkeypatch.setattr(_media, "run", json_run(forward, seen))
    one = _media.packet_hashes("ffprobe", "x.mp4", "v:0")
    assert seen[0][seen[0].index("-of") + 1] == "json" and "csv=p=0" not in seen[0]      # the CSV row that ffprobe 5.1 breaks across lines is never asked for
    monkeypatch.setattr(_media, "run", json_run(list(reversed(forward))))
    assert _media.packet_hashes("ffprobe", "x.mp4", "v:0") == one
    assert one == hashlib.sha256("".join(x + "\n" for x in h).encode()).hexdigest()
    for bad in ([{"data_hash": "SHA256:" + h[0]}], [{"pts": 0}], [{"pts": "0", "data_hash": "SHA256:" + h[0]}], [{"pts": 0, "data_hash": "SHA256:" + "ab" * 31 + "a"}], [], "not json", "[]"):
        monkeypatch.setattr(_media, "run", json_run(bad))
        err = refused(_media.packet_hashes, "ffprobe", "x.mp4", "v:0")
        assert (err.code, err.field) == ("tool_failed", "ffprobe"), bad


def test_packet_hashes_read_the_images_ffprobe_5_1_answer_whose_first_audio_packet_has_side_data():
    text = (Path(GOLDEN) / "ffprobe_audio_packets.json").read_text()
    doc = json.loads(text)
    assert doc["packets"][0]["pts"] == -1024 and doc["packets"][0]["side_data_list"] == [{}]
    rows = sorted((p["pts"], p["data_hash"].partition(":")[2]) for p in doc["packets"])
    assert _media.packet_hashes_of(text) == hashlib.sha256("".join(d + "\n" for _, d in rows).encode()).hexdigest()


@pytest.mark.skipif(not K.HAVE_FFMPEG, reason=K.SKIP_MEDIA)
def test_packet_hashes_on_the_hosts_ffprobe_are_stable_and_name_both_streams(tmp_path):
    src = tmp_path / "a.mp4"
    subprocess.run([K.FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=64x64:rate=10:duration=1", "-f", "lavfi", "-i", "sine=duration=1",
                    "-c:v", "libx264", "-c:a", "aac", "-shortest", str(src)], check=True)
    again = tmp_path / "b.mp4"
    subprocess.run([K.FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-c", "copy", "-movflags", "+faststart", str(again)], check=True)
    got = {s: _media.packet_hashes(K.FFPROBE, str(src), s) for s in ("v:0", "a:0")}
    assert all(re.fullmatch(r"[0-9a-f]{64}", v) for v in got.values()) and got["v:0"] != got["a:0"]
    assert {s: _media.packet_hashes(K.FFPROBE, str(src), s) for s in ("v:0", "a:0")} == got
    assert {s: _media.packet_hashes(K.FFPROBE, str(again), s) for s in ("v:0", "a:0")} == got      # a re-mux of the same packets: the same two hashes


def test_stage_digests_read_the_mix_and_the_audio_only_with_sound(tmp_path, monkeypatch):
    make_frames(tmp_path / "frames", 4, tracks=("beat",))
    (tmp_path / "mix.wav").write_bytes(b"mix")
    monkeypatch.setattr(_media, "packet_hashes", lambda ffprobe, path, stream, timeout=60: stream * 32)
    with_sound = _render.stage_digests("ffprobe", str(tmp_path), str(tmp_path / "frames"), 4, {"beat"}, {"audio": {"mix_file": "mix.wav"}}, "out.mp4", 30)
    assert set(with_sound) == {"frames", "video", "mix", "audio"} and with_sound["mix"] == hashlib.sha256(b"mix").hexdigest()
    assert with_sound["video"] == "v:0" * 32 and with_sound["audio"] == "a:0" * 32
    silent = _render.stage_digests("ffprobe", str(tmp_path), str(tmp_path / "frames"), 4, {"beat"}, {}, "out.mp4", 30)
    assert set(silent) == {"frames", "video"}
    seen = _render.cpus_seen()
    assert set(seen) == {"affinity", "online"} and seen["online"] >= 1 and 1 <= seen["affinity"] <= seen["online"]


def _drop(path):
    def f(a):
        node = a
        for k in path[:-1]:
            node = node[k]
        del node[path[-1]]
    return f


def _put(path, value):
    def f(a):
        node = a
        for k in path[:-1]:
            node = node[k]
        node[path[-1]] = value
    return f


STAGE_BREAKS = [
    ("no stage_sha256", _drop(["stage_sha256"])),
    ("no frames", _drop(["stage_sha256", "frames"])),
    ("a wrong window", _put(["stage_sha256", "frames", "window"], 2)),
    ("one window too few", lambda a: a["stage_sha256"]["frames"]["beat_windows"].pop()),
    ("a 13-hex window", _put(["stage_sha256", "frames", "beat_windows", 0], "0" * 13)),
    ("a frames key for a layer not in layers", _put(["stage_sha256", "frames", "caption"], "e" * 64)),
    ("a layer's key missing", _drop(["stage_sha256", "frames", "beat"])),
    ("a non-hex video", _put(["stage_sha256", "video"], "z" * 64)),
    ("audio missing with sound", _drop(["stage_sha256", "audio"])),
    ("an unknown stage key", _put(["stage_sha256", "extra"], "f" * 64)),
]


@pytest.mark.parametrize("what, change", STAGE_BREAKS)
def test_the_host_refuses_a_draft_whose_stage_digests_are_missing_or_malformed(tail, tmp_path, what, change):
    call, digest = tail
    answer = {"stage_sha256": stages_of()}
    change(answer)
    result = {"stage_sha256": answer.get("stage_sha256")}      # `call` merges over its base: None stands for an answer with no evidence
    err = refused(call, result=result)
    assert (err.code, err.field) == ("container_result_invalid", "stage_sha256"), what
    assert not (tmp_path / "out").exists() or list((tmp_path / "out").iterdir()) == [], what


def test_the_host_refuses_mix_without_sound_and_a_missing_layer_key(tail, tmp_path):
    call, digest = tail
    silent = facts_of(BYTES, audio_codec=None, audio_rate=None, audio_channels=None)
    with_mix = stages_of()      # a silent recording whose answer still carries `mix` and `audio`
    StubChecker.verdict = {"ok": True, "sha256": digest, "output": silent}
    err = refused(_host.finish_draft, types.SimpleNamespace(), StubJob(tmp_path / "job", {"draft-%s.mp4" % digest[:12]: BYTES}),
                  {"ok": True, "profile": "draft", "sha256": digest, "bytes": len(BYTES), "out_frames": 30, "output": silent, "layers": ["beat"], "stage_sha256": with_mix},
                  out_dir=str(tmp_path / "silent"), byte_cap=1 << 20, out_frames=30, fps=30, has_audio=False)
    assert (err.code, err.field) == ("container_result_invalid", "stage_sha256")
    err = refused(call, result={"layers": ["beat", "caption"]})      # the container named a layer the evidence lacks
    assert (err.code, err.field) == ("container_result_invalid", "stage_sha256")
    assert not (tmp_path / "silent").exists()


def test_the_render_tail_checks_the_stage_digests_after_its_verify_and_before_the_copy(tmp_path, monkeypatch):
    digest = hashlib.sha256(BYTES).hexdigest()
    (tmp_path / "job").mkdir()
    class RenderChecker(StubChecker):
        def stage(self, name, path):
            return name

    monkeypatch.setattr(_host, "Job", RenderChecker)
    StubChecker.asked = []
    StubChecker.verdict = {"ok": True, "output": facts_of(BYTES)}
    base = {"ok": True, "sha256": digest, "layers": ["beat"]}
    job = StubJob(tmp_path / "job", {"render-%s.mp4" % digest[:12]: BYTES})
    args = types.SimpleNamespace(platform_file=str(K.INSTAGRAM))
    out = _host.finish_render(args, job, dict(base, stage_sha256=stages_of()), out_dir=str(tmp_path / "out"), byte_cap=1 << 20, out_seconds=1.0, out_frames=30)
    assert Path(out["path"]).name == "render-%s.mp4" % digest[:12]
    err = refused(_host.finish_render, args, job, dict(base), out_dir=str(tmp_path / "out2"), byte_cap=1 << 20, out_seconds=1.0, out_frames=30)
    assert (err.code, err.field) == ("container_result_invalid", "stage_sha256") and StubChecker.asked      # after the verify ran
    assert not (tmp_path / "out2").exists()


# ---------------------------------------------------------------- the schemas and the host verb

def test_the_drafts_answer_is_a_closed_schema_with_the_renders_keys_that_apply_and_none_of_the_platforms_or_the_covers():
    schema = D.RESULT_SCHEMAS["draft"][1]
    render = D.RESULT_SCHEMAS["render"][1]
    assert set(render) - set(schema) == {"cover"} and set(schema) - set(render) == {"profile", "platform_checked"}
    for key in ("beats_drawn", "transitions_drawn", "blurs_drawn", "audio_drawn", "loudness_measured", "effects_dropped", "advice", "sha256", "bytes", "seconds", "frames_rendered", "frames_reused"):
        assert key in schema, key
    row = {"ok": True, "profile": "draft", "cover": {"offset_ms": 1, "sha256": "x"}, "platform": "instagram", "extra": 1, "out_frames": 30, "sha256": "a" * 64}
    assert D.sanitise(row, D.RESULT_SCHEMAS["draft"], "draft") == {"ok": True, "profile": "draft", "out_frames": 30, "sha256": "a" * 64}
    check = D.RESULT_SCHEMAS["draft-verify"]
    assert D.sanitise({"ok": True, "sha256": "a" * 64, "output": facts_of(BYTES), "x": 1}, check, "draft-verify")["output"]["audio_rate"] == 48000
    for name in ("draft", "render"):      # VQ-P11-fix: the evidence is in both answers, and a key the schema does not list is dropped, inside `stage_sha256` too
        assert "stage_sha256" in D.RESULT_SCHEMAS[name][1] and "cpus_seen" in D.RESULT_SCHEMAS[name][1], name
    stages = stages_of()
    stages["frames"]["extra"] = "x"
    stages["extra"] = "x"
    kept = D.sanitise({"ok": True, "stage_sha256": stages, "cpus_seen": {"affinity": 2, "online": 8, "x": 1}}, D.RESULT_SCHEMAS["draft"], "draft")
    assert kept == {"ok": True, "stage_sha256": stages_of(), "cpus_seen": {"affinity": 2, "online": 8}}


@pytest.fixture
def world(tmp_path):
    import docker_kit as DK
    (tmp_path / "home").mkdir()
    return DK.World(tmp_path)


def dry_draft(world, tmp_path, *more, env=None):
    recording = tmp_path / "rec.mp4"
    recording.write_bytes(b"0" * 16)
    args = ["draft", "--edl", K.write_json(tmp_path / "e.json", {"out_frames": 30, "fps": 30, "source": {"has_audio": True}}), "--beats", K.write_json(tmp_path / "b.json", {}),
            "--in", recording, "--out", tmp_path / "out", "--vocabulary", K.VOCABULARY, "--dry-run", *more]
    return world.host(*args, env=env)


def test_the_host_draft_verb_takes_the_renders_inputs_and_an_optional_platform_file_and_starts_no_container_in_a_dry_run(world, tmp_path):
    rc, out, err = dry_draft(world, tmp_path, "--cpus", "4", "--cpuset", "0-3")
    assert rc == 0, err
    command = out["command"]
    assert out["profile"] == "draft" and out["time_limit_seconds"] == DATA["draft"]["time_limit_seconds"] and command[command.index("--cpuset-cpus") + 1] == "0-3"
    inner = command[command.index("draft"):]
    assert inner[0] == "draft" and "--platform-file" not in command and "--cover-out" not in command and inner[inner.index("--time-limit") + 1] == "900"      # no platform file unless it is given
    assert world.runs() == []
    rc, out, err = dry_draft(world, tmp_path, "--time-limit", "120")
    assert rc == 0 and out["time_limit_seconds"] == 120
    rc, out, err = dry_draft(world, tmp_path, "--platform-file", K.INSTAGRAM)
    assert rc == 0, err
    inner = out["command"][out["command"].index("draft"):]
    assert inner[inner.index("--platform-file") + 1].endswith("/platform.json")                # staged as the render stages its own
    rc, out, err = dry_draft(world, tmp_path, "--platform-file", tmp_path / "missing.json")
    assert rc == 1 and err.startswith("refused:")
    rc, out, err = dry_draft(world, tmp_path, "--cover-out", tmp_path / "c.png")
    assert rc == 2
    rc, out, err = dry_draft(world, tmp_path, "--cpuset", "x")
    assert rc == 1 and err.startswith("refused: bad_cpuset")


def test_the_host_draft_verb_stages_the_audio_files_like_the_render_and_refuses_the_same_bad_ones(world, tmp_path):
    good = tmp_path / "audio-0123456789ab.wav"
    good.write_bytes(b"RIFF" + b"\0" * 40)
    other = tmp_path / "tone.wav"
    other.write_bytes(b"RIFF" + b"\0" * 40)
    digest = "0123456789ab" + "0" * 52
    rc, out, err = dry_draft(world, tmp_path, "--audio", "calm=%s" % other)
    assert rc == 1 and err.startswith("refused: bad_audio")
    rc, out, err = dry_draft(world, tmp_path, "--audio-sha256", "calm=" + digest)
    assert rc == 1 and err.startswith("refused: bad_audio audio-sha256")
    rc, out, err = dry_draft(world, tmp_path, "--audio", "calm=%s" % good, "--audio-sha256", "calm=" + digest)
    assert rc == 0, err
    assert any(w.startswith("calm=") and "/audio/calm" in w for w in out["command"]) and ("calm=" + digest) in out["command"]


def test_the_host_draft_and_render_verbs_refuse_a_draft_file_as_the_recording_or_the_edit_list(world, tmp_path):
    folder = tmp_path / "d"
    folder.mkdir()
    named = folder / "draft-0123456789ab.mp4"
    named.write_bytes(b"0" * 16)
    rc, out, err = world.host("draft", "--edl", K.write_json(tmp_path / "e.json", {"out_frames": 30, "fps": 30, "source": {"has_audio": True}}), "--beats", K.write_json(tmp_path / "b.json", {}),
                              "--in", named, "--out", tmp_path / "out", "--vocabulary", K.VOCABULARY, "--dry-run")
    assert rc == 1 and err.startswith("refused: draft_not_input in")
    rc, out, err = world.host("render", "--edl", K.write_json(tmp_path / "e.json", {"out_frames": 30, "fps": 30}), "--beats", K.write_json(tmp_path / "b.json", {}),
                              "--in", named, "--out", tmp_path / "out", "--platform-file", K.INSTAGRAM, "--vocabulary", K.VOCABULARY, "--dry-run")
    assert rc == 1 and err.startswith("refused: draft_not_input in")
    assert world.runs() == []


# ---------------------------------------------------------------- the host runs it for real (ffmpeg and a local Chromium; the container's own entry point on the host)

@pytest.fixture(scope="module")
def pair(tmp_path_factory):
    """The kit's short case with sound, rendered and drafted by the entry point on the host: (files, render answer, draft answer, seconds of each)."""
    import time
    tmp = tmp_path_factory.mktemp("draft-pair")
    files = K.pipeline(tmp, K.build_transcript(K.SHORT_SENTENCES), K.SHORT_POST)
    files["slots"] = (3, 4)
    started = time.time()
    rc, render, err = K.run_verb(*K.render_args(files, tmp / "r", "--jobs", "2", slots=files["slots"]))
    assert rc == 0, err
    took_render = time.time() - started
    started = time.time()
    rc, draft, err = K.run_verb("draft", "--edl", files["edl"], "--beats", files["beats"], "--in", files["src"], "--out", tmp / "d", "--vocabulary", K.VOCABULARY, "--jobs", "2",
                                *[x for slot in files["slots"] for x in ("--asset", "%s=%s" % (slot, files["asset"]))])
    assert rc == 0, err
    return files, render, draft, (took_render, time.time() - started)


@needs_all
def test_the_host_made_draft_is_540_by_960_at_the_renders_rate_and_length_and_is_named_stored_and_checked_as_a_draft(pair):
    files, render, draft, _ = pair
    path = Path(draft["path"])
    assert path.name == "draft-%s.mp4" % draft["sha256"][:12] and path.parent.name == "d" and stat.S_IMODE(path.stat().st_mode) == 0o400
    assert _media.sha256_file(str(path)) == draft["sha256"] and draft["bytes"] == path.stat().st_size and draft["bytes"] < render["bytes"]
    out = draft["output"]
    assert (out["width"], out["height"]) == (540, 960) and out["fps"] == render["output"]["fps"] and out["frames"] == render["output"]["frames"] == str(render["out_frames"])
    assert (out["codec"], out["profile"], out["pix_fmt"], out["color"]) == ("h264", "High", "yuv420p", ["bt709", "bt709", "bt709", "tv"])
    assert (out["audio_codec"], out["audio_rate"], out["audio_channels"]) == ("aac", 48000, 2) and out["faststart"] is True
    assert not any(p.name.startswith("render-") for p in path.parent.iterdir()) and not any(p.name.startswith("draft-") for p in Path(render["path"]).parent.iterdir())
    assert not any(p.name.startswith(".render-") for p in path.parent.iterdir())               # the work folder is gone


ALPHA_GATE_ROWS = ("drawn_below_line", "block_not_drawn")      # the rows an admitted page's alpha gate writes: approximate in a draft, which holds its odd frames


def advice_without_alpha_gate(answer):
    return [r for r in answer.get("advice") or [] if r["code"] not in ALPHA_GATE_ROWS]


@needs_all
def test_the_host_made_drafts_timeline_is_the_renders_and_it_drew_half_the_overlay_frames(pair):
    files, render, draft, _ = pair
    for key in ROWS + ("assets_dropped", "loudness_measured", "effects_dropped", "unmatched_beats"):
        assert draft.get(key) == render.get(key), key
    assert advice_without_alpha_gate(draft) == advice_without_alpha_gate(render)
    assert draft["frames_rendered"] + draft["frames_reused"] == draft["frame_jobs"] and draft["frames_reused"] > render["frames_reused"]
    assert draft["frames_rendered"] < render["frames_rendered"]
    assert "cover" not in draft and draft["platform_checked"] is False and "cover" in render


@needs_all
def test_a_second_draft_of_the_same_bytes_is_the_same_file_and_draft_verify_checks_it_against_the_profile(pair, tmp_path):
    files, render, draft, _ = pair
    rc, again, err = K.run_verb("draft", "--edl", files["edl"], "--beats", files["beats"], "--in", files["src"], "--out", Path(draft["path"]).parent, "--vocabulary", K.VOCABULARY, "--jobs", "3",
                                *[x for slot in files["slots"] for x in ("--asset", "%s=%s" % (slot, files["asset"]))])
    assert rc == 0, err
    assert again["sha256"] == draft["sha256"] and again["replayed"] is True                    # one jobs count or another, the same bytes
    frames = draft["output"]["frames"]
    args = ["--in", draft["path"], "--sha256", draft["sha256"], "--expect-frames", frames, "--expect-fps", "30", "--audio", "yes"]
    rc, out, err = K.run_verb("draft-verify", *args)
    assert rc == 0 and out["output"]["width"] == 540, err
    for wrong, expected in ((["--expect-frames", str(int(frames) + 1)], "frames"), (["--audio", "no"], "audio"), (["--expect-fps", "25"], "fps")):
        rc, out, err = K.run_verb("draft-verify", *[*args[:0], *replace(args, wrong)])
        assert rc == 1 and err.startswith("refused: draft_spec") and expected in err
    rc, out, err = K.run_verb("draft-verify", *replace(args, ["--sha256", "0" * 64]))
    assert rc == 1 and err.startswith("refused: render_differs")
    rc, out, err = K.run_verb("draft-verify", *replace(args, ["--in", render["path"], "--sha256", render["sha256"]]))      # a render is 1080x1920: not a draft
    assert rc == 1 and err.startswith("refused: draft_spec") and "size" in err


def replace(args: list, pairs_: list) -> list:
    """`args` (a list of flag, value pairs) with the flags of `pairs_` set to its values."""
    out = list(args)
    for k in range(0, len(pairs_), 2):
        out[out.index(pairs_[k]) + 1] = pairs_[k + 1]
    return out


@needs_all
def test_a_draft_renamed_as_a_render_fails_verify_on_size_in_the_container(pair, tmp_path):
    files, render, draft, _ = pair
    renamed = tmp_path / ("render-%s.mp4" % draft["sha256"][:12])
    shutil.copy(draft["path"], renamed)
    rc, out, err = K.run_verb("verify", "--in", renamed, "--platform-file", K.INSTAGRAM, "--sha256", draft["sha256"])
    assert rc == 1 and err.startswith("refused: platform_spec") and "size" in err
    rc, out, err = K.run_verb("verify", "--in", render["path"], "--platform-file", K.INSTAGRAM, "--sha256", render["sha256"])
    assert rc == 0, err                                                                         # the real render still passes


def test_the_browsers_extra_flags_reach_its_launch_argv_and_a_launch_without_them_has_none(tmp_path, monkeypatch):
    seen = []

    class Stop(Exception):
        pass

    def fake_popen(argv, **kw):
        seen.append(list(argv))
        raise Stop()

    monkeypatch.setattr(_cdp.subprocess, "Popen", fake_popen)
    for extra in (["--default-tile-width=2048", "--default-tile-height=2048"], None):
        with pytest.raises(Stop):
            _cdp.Chrome("/no/browser", {}, str(tmp_path / ("w%d" % len(seen))), extra_flags=extra).start()
    with_flags, without = seen
    assert "--default-tile-width=2048" in with_flags and "--default-tile-height=2048" in with_flags
    assert not [a for a in without if a.startswith("--default-tile")]


@needs_all
def test_a_draft_of_a_document_the_render_refuses_is_refused_with_the_same_code_by_the_entry_point(pair, tmp_path):
    files, render, draft, _ = pair
    edl = json.loads(Path(files["edl"]).read_text())
    edl["words"][4]["text"] = "ghp_" + "Ab3" * 12
    bad = K.write_json(tmp_path / "bad.json", edl)
    base = ["--beats", files["beats"], "--in", files["src"], "--out", tmp_path / "o", "--vocabulary", K.VOCABULARY]
    rc, out, err = K.run_verb("draft", "--edl", bad, *base)
    assert rc == 1 and err.startswith("refused: credential_shaped") and "ghp_" not in err and not (tmp_path / "o").exists()
    rc, out, err = K.run_verb("render", "--edl", bad, "--platform-file", K.INSTAGRAM, *base)
    assert rc == 1 and err.startswith("refused: credential_shaped")


@needs_all
def test_the_per_stage_seconds_of_a_draft_against_a_render_of_the_same_case_are_reported(pair, capsys):
    files, render, draft, (took_render, took_draft) = pair
    with capsys.disabled():
        print("\n[draft host-only] render %.2fs %s | draft %.2fs %s | bytes render %d draft %d | frames draft rendered %d reused %d, render rendered %d reused %d"
              % (took_render, render["seconds"], took_draft, draft["seconds"], render["bytes"], draft["bytes"], draft["frames_rendered"], draft["frames_reused"],
                 render["frames_rendered"], render["frames_reused"]))
    assert draft["seconds"]["total"] > 0
