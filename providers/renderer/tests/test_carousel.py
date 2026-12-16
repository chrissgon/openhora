"""The portrait carousel (video P4d): `oh:carousel`, a first-contract layout page that shows one to six of the speaker's pictures as tall cards over the speaker's blurred shot
(`backdrop` `blur`, the default, or `none`; a solid colour was removed on 2026-11-28). The page is a pure renderAt(t, data), passes the determinism lint, follows the picked timing
rule (each of n pictures is in front for D / n; the move takes the last `move_part` of that share) and moves as `ring`, `stack` or `row` (default `row`). The edit-list side of the
blur (`resolve_blurs`, `blurs_drawn`) is `test_backdrop_edl.py`; its compose side is `test_backdrop_compose.py`. Pictures are flat colours the tests write; drawing tests skip without
the kit's Chromium."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

import renderer_kit as K
import _blocks
import _cdp
import _edl
import _frames
import _render
import _vocab
from _lint import lint
from _text import Refusal
from _vocab import load_data, load_vocabulary
from test_cutaway_look import COLORS, decode, png
from test_transitions_edl import beats_of, entry, synthetic_edl

DATA = load_data()
VOCAB = load_vocabulary(str(K.VOCABULARY))
LOOKS = DATA["presets"]["carousel"]["looks"]
PRESET = DATA["presets"]["carousel"]
BLOCKS = Path(K.BLOCKS)
PAGE = BLOCKS / "oh" / "carousel" / "renderat.html"
REL = "oh/carousel/renderat.html"
needs_browser = pytest.mark.skipif(not K.BROWSER, reason=K.SKIP_BROWSER)
KEYS = ["asset", "asset2", "asset3", "asset4", "asset5", "asset6"]
SHADES = [(200, 40, 40), (40, 200, 60), (40, 70, 210), (220, 200, 30), (190, 50, 190), (40, 190, 190)]
D = 6.0


def refused(fn, *args) -> Refusal:
    with pytest.raises(Refusal) as caught:
        fn(*args)
    return caught.value


def block() -> dict:
    return json.loads((PAGE.parent / "block.json").read_text(encoding="utf-8"))


def pictures(n, **more):
    return dict({k: "a%d" % (i + 1) for i, k in enumerate(KEYS[:n])}, **more)


def carousel(bid, a, b, n=3, **params):
    return entry(bid, "carousel", pictures(n, **params), a, b)


def with_slots(beats, rows):
    """`beats` with the layouts `rows` and one described slot for each picture a layout names (the document check wants one per picture)."""
    beats["layouts"] = rows
    beats["slots"] = [{"slot": r["params"][k], "beat": r["beat"], "param": k, "type": "image", "description": "a flat colour picture"} for r in rows for k in KEYS if k in r["params"]]
    return beats


# ---------------------------------------------------------------- the page, the data and the block

def test_the_page_passes_the_determinism_lint_and_names_its_preset_parameters_and_looks():
    html = PAGE.read_text(encoding="utf-8")
    assert lint(html) == [] and "innerHTML" not in html and "window.renderAt" in html
    assert re.search(r'<meta name="pv-preset" content="([^"]*)">', html).group(1) == "carousel"
    assert set(re.search(r'<meta name="pv-params" content="([^"]*)">', html).group(1).split(",")) == set(block()["params"])
    assert set(re.search(r'<meta name="pv-looks" content="([^"]*)">', html).group(1).split(",")) == set(LOOKS)
    script = html.split("<script>", 1)[1]
    assert "backdrop" not in script and "solid" not in script and "'blur'" not in script          # the page is always transparent: the blur is ffmpeg's, never drawn here
    assert set(re.findall(r"\bL\.([a-z0-9_]+)", html)) <= set(LOOKS) and set(re.findall(r"\bM\.([a-z0-9_]+)", html)) <= {k for m in LOOKS["motions"].values() for k in m}


def test_the_look_holds_the_picked_constants_and_nothing_else():
    common = {"card_w": 460, "card_h": 740, "radius_px": 34, "center_y": 940, "perspective": 2000, "enter_seconds": 0.35, "exit_seconds": 0.25, "enter_from": 0.12, "move_part": 0.35}
    assert {k: LOOKS[k] for k in common} == common
    assert LOOKS["motions"] == {"ring": {"ring_radius": 560, "ring_min": 5, "front_scale": 1.3, "dim_min": 0.45},
                                "stack": {"slide_px": 900, "slide_tilt": 16, "fan_dx": 26, "fan_dy": 10, "fan_deg": 7, "stack_max": 3, "stack_shrink": 0.05, "dim_step": 0.14},
                                "row": {"gap": 36, "front_scale": 1.12, "side_shrink": 0.16, "dim_min": 0.55}}
    assert set(LOOKS) == set(common) | {"shadow_y_px", "shadow_blur_px", "shadow_color", "motions"}          # the shadow is the picture card's (the picked file has none)
    assert (LOOKS["shadow_y_px"], LOOKS["shadow_blur_px"], LOOKS["shadow_color"]) == tuple(DATA["presets"]["focus_card"]["looks"][k] for k in ("shadow_y_px", "shadow_blur_px", "shadow_color"))
    assert (PRESET["anchor"], PRESET["min_duration"], PRESET["max_duration"], PRESET["page_images"]) == ("window", 2.0, None, True)


def test_the_page_header_says_it_is_ours_and_no_registry_design_is_copied():
    head = PAGE.read_text(encoding="utf-8").split("<html>", 1)[0]
    assert "oh:carousel" in head and "ours" in head.lower() and "no registry design" in head
    notice = (K.RENDERER / "hf-runtime" / "NOTICE.md").read_text(encoding="utf-8") if hasattr(K, "RENDERER") else ""
    assert "oh:carousel" not in notice


def test_check_block_accepts_the_block_and_it_is_the_review_preset_as_a_frame_band_layout():
    doc = block()
    _blocks.check_block(doc, "oh/carousel/block.json", "oh", "carousel", _blocks.read_pins()[1])
    assert (doc["name"], doc["kind"], doc["preset"], doc["band"], doc["may_cross_face"], doc["natural_duration"]) == ("oh:carousel", "layout", "carousel", "frame", True, 4.0)
    assert doc["params"] == DATA["review_presets"]["carousel"]["params"] == VOCAB["presets"]["carousel"]["params"]
    assert list(doc["params"]) == KEYS + ["label", "motion", "backdrop"] and len(doc["params"]) <= 12
    assert doc["params"]["asset"] == {"type": "image", "required": True} and all(doc["params"][k] == {"type": "image"} for k in KEYS[1:])          # a clip is drawn only by oh:cutaway
    counts = {sum(1 for k in KEYS if k in s) for s in doc["samples"]}
    assert {1, 3, 6} <= counts and {s.get("motion") for s in doc["samples"]} >= {"ring", "stack", "row"}
    assert not any(s.get("backdrop") == "solid" for s in doc["samples"])
    for sample in doc["samples"]:
        assert _blocks.check_params(doc, sample, VOCAB) == sample


def test_the_motion_and_the_backdrop_defaults_equal_the_page_and_the_review_presets():
    params = DATA["review_presets"]["carousel"]["params"]
    assert params["motion"] == {"type": "choice", "values": ["ring", "stack", "row"], "default": "row"}
    assert params["backdrop"] == {"type": "choice", "values": ["blur", "none"], "default": "blur"}
    assert re.search(r"P\.motion === undefined \? '([a-z]+)'", PAGE.read_text(encoding="utf-8")).group(1) == "row"
    assert VOCAB["presets"]["carousel"]["review_only"] is True and VOCAB["presets"]["carousel"]["kind"] == "layout" and VOCAB["presets"]["carousel"]["main"] == "label"
    assert "carousel" not in json.loads(K.VOCABULARY.read_text(encoding="utf-8"))["presets"]


def test_the_block_is_pinned_catalogued_and_mapped_by_the_ffmpeg_engine():
    cat = _blocks.load_catalogue()
    row = cat["blocks"]["oh:carousel"]
    assert row["preset"] == "carousel" and "ffmpeg" in _blocks.engines_of(cat, row)
    assert cat["engines"]["ffmpeg"]["presets"]["carousel"] == "oh:carousel"
    assert _blocks.resolve(cat, "ffmpeg", "carousel", None, "beats.a1")["name"] == "oh:carousel"
    assert _blocks.resolve(cat, "ffmpeg", "carousel", "oh:carousel", "beats.a1")["name"] == "oh:carousel"
    assert {"oh/carousel/block.json", "oh/carousel/renderat.html"} <= set(_blocks.read_pins()[1])


# ---------------------------------------------------------------- the refusals and the choices

def test_one_to_six_pictures_are_accepted_and_a_seventh_is_refused():
    for n in range(1, 7):
        assert _edl.check_beats(with_slots(beats_of(), [carousel("a1", 4, 9, n)]), synthetic_edl(), VOCAB) is not None
        assert _vocab.check_params(VOCAB, "carousel", pictures(n))["asset"] == "a1"
    err = refused(_edl.check_beats, with_slots(beats_of(), [carousel("a1", 4, 9, 6, asset7="a7")]), synthetic_edl(), VOCAB)
    assert err.code == "undeclared_param" and err.field.endswith(".params.asset7")
    assert refused(_vocab.check_params, VOCAB, "carousel", dict(pictures(6), asset7="a7")).code == "undeclared_param"
    assert refused(_vocab.check_params, VOCAB, "carousel", {"asset2": "a2"}).code == "missing_param"          # the first picture is required


def test_a_solid_backdrop_is_refused_with_the_closed_value_code_and_never_mapped():
    err = refused(_edl.check_beats, with_slots(beats_of(), [carousel("a1", 4, 9, 3, backdrop="solid")]), synthetic_edl(), VOCAB)
    assert err.code == "bad_choice" and err.field.endswith(".params.backdrop")
    assert refused(_vocab.check_params, VOCAB, "carousel", pictures(3, backdrop="solid")).code == "bad_choice"
    for good in ("blur", "none"):
        assert _vocab.check_params(VOCAB, "carousel", pictures(3, backdrop=good))["backdrop"] == good
    assert refused(_vocab.check_params, VOCAB, "carousel", pictures(3, backdrop="glass")).code == "bad_choice"


def test_the_three_motions_are_accepted_and_any_other_is_refused():
    for motion in ("ring", "stack", "row"):
        assert _vocab.check_params(VOCAB, "carousel", pictures(2, motion=motion))["motion"] == motion
    for bad in ("fan", "A", "C", ""):
        assert refused(_vocab.check_params, VOCAB, "carousel", pictures(2, motion=bad)).code == "bad_choice", bad
    assert "motion" not in _vocab.check_params(VOCAB, "carousel", pictures(2))          # the default is the page's, as for the picture card's stamp


def test_a_script_naming_the_carousel_is_refused_and_the_skills_checker_does_not_know_it():
    import _align
    from test_renderer_review_presets import SCRIPT_TEMPLATE
    err = refused(_align.read_script, SCRIPT_TEMPLATE % ("Three ways to save", "carousel", "motion: ring"), VOCAB)
    assert err.code == "preset_review_only" and err.field == "beat1"
    assert "carousel" not in json.loads(K.VOCABULARY.read_text(encoding="utf-8"))["presets"]


# ---------------------------------------------------------------- the blur rows and S2

def resolve(layouts=(), overlays=()):
    return _edl.resolve_timeline(synthetic_edl(), beats_of(overlays=overlays, layouts=layouts), VOCAB, DATA)


def test_the_default_is_a_blur_row_with_the_beats_final_frames_and_none_gives_no_row():
    tl = resolve([carousel("a1", 4, 9)])
    (beat,) = tl["beats"]
    assert tl["blurs"] == [{"id": "a1", "start_frame": beat["start_frame"], "end_frame": beat["end_frame"]}]
    assert beat["end_frame"] - beat["start_frame"] >= round(PRESET["min_duration"] * 30)
    assert resolve([carousel("a1", 4, 9, 3, backdrop="blur")])["blurs"] == tl["blurs"]
    assert "blurs" not in resolve([carousel("a1", 4, 9, 3, backdrop="none")])


def test_a_post_with_no_p4_beat_is_unchanged_S2():
    plain = [entry("a1", "cutaway", {"asset": "a1"}, 4, 9)]
    tl = resolve(plain)
    assert "blurs" not in tl and _render._blur_summary(tl) == {}
    assert "blurs" not in resolve([entry("a1", "focus_card", {"asset": "a1"}, 4, 9)]) and "blurs" not in resolve([entry("a1", "title_card", {"text": "Interest"}, 4, 9)])
    assert "blurs" not in resolve()
    # the same beat file with the preset's looks at their defaults draws the same edit list: no key is added to a timeline that blurs nothing
    assert resolve(plain) == resolve(copy.deepcopy(plain))


@pytest.fixture(scope="module")
def kit_docs(tmp_path_factory):
    return K.hf_documents(tmp_path_factory.mktemp("carousel"))


def dry_run(kit_docs, tmp_path, monkeypatch, params, n=3):
    from test_dropped_beat_picture import a_png
    data, edl, beats, vocab = kit_docs
    beats = copy.deepcopy(beats)
    row = dict(entry("a1", "carousel", dict(pictures(n), **params), 22, 32), beat=7)
    row["params"] = {k: ("s%d" % (KEYS.index(k) + 1) if k in KEYS else v) for k, v in row["params"].items()}
    beats["layouts"] = [row]
    beats["slots"] = [{"slot": row["params"][k], "beat": 7, "param": k, "type": "image", "description": "a flat colour picture"} for k in KEYS[:n]]
    files = {}
    for k in KEYS[:n]:
        slot = row["params"][k]
        (tmp_path / (slot + ".png")).write_bytes(a_png(SHADES[KEYS.index(k)]))
        files[slot] = str(tmp_path / (slot + ".png"))
    (tmp_path / "edl.json").write_text(json.dumps(edl))
    (tmp_path / "beats.json").write_text(json.dumps(beats))
    monkeypatch.setattr(_render, "check_recording", lambda *a, **k: {})
    return _render.render(edl_path=str(tmp_path / "edl.json"), beats_path=str(tmp_path / "beats.json"), src="unused.mp4", out=str(tmp_path / "out"),
                          platform_path=str(K.INSTAGRAM), vocabulary_path=str(K.VOCABULARY), asset_files=files, asset_sha256s={},
                          ffmpeg="ffmpeg", ffprobe="ffprobe", browser={"path": "chrome"}, dry_run=True, blocks_dir=K.oh_blocks())


def test_a_dry_run_with_three_pictures_draws_the_carousel_and_names_the_blurred_span(kit_docs, tmp_path, monkeypatch):
    out = dry_run(kit_docs, tmp_path, monkeypatch, {})
    card = next(b for b in out["beats_drawn"] if b["id"] == "a1")
    assert (card["preset"], card["block"]) == ("carousel", "oh:carousel")
    assert [(b["id"], b["start_frame"], b["end_frame"]) for b in out["blurs_drawn"]] == [("a1", card["start_frame"], card["end_frame"])]
    assert "bk_" in " ".join(out["ffmpeg_argv"]) and "assets_dropped" not in out          # every one of the three pictures is used by the kept beat


def test_a_dry_run_with_no_backdrop_names_no_blurred_span(kit_docs, tmp_path, monkeypatch):
    out = dry_run(kit_docs, tmp_path, monkeypatch, {"backdrop": "none"})
    assert "blurs_drawn" not in out and "bk_" not in " ".join(out["ffmpeg_argv"])
    assert [b["preset"] for b in out["beats_drawn"] if b["id"] == "a1"] == ["carousel"]


def test_a_dry_run_with_one_and_with_six_pictures_draws_them(kit_docs, tmp_path, monkeypatch):
    for n in (1, 6):
        (tmp_path / str(n)).mkdir()
        out = dry_run(kit_docs, tmp_path / str(n), monkeypatch, {}, n=n)
        assert [b["preset"] for b in out["beats_drawn"] if b["id"] == "a1"] == ["carousel"] and len(out["blurs_drawn"]) == 1


def test_the_page_is_served_every_picture_the_beat_names_and_a_clip_on_any_is_refused(kit_docs, tmp_path, monkeypatch):
    from test_dropped_beat_picture import a_png
    data, edl, beats, vocab = kit_docs
    (tmp_path / "ok").mkdir()
    ok = dry_run(kit_docs, tmp_path / "ok", monkeypatch, {})
    assert ok["ok"] is True
    # a slot of the beat that holds no file is refused, whichever of the three it is: a missing third picture is `asset_missing`, never a blank card
    row = dict(entry("a1", "carousel", {"asset": "s1", "asset2": "s2", "asset3": "s3"}, 22, 32), beat=7)
    beats = copy.deepcopy(beats)
    beats["layouts"] = [row]
    beats["slots"] = [{"slot": "s%d" % i, "beat": 7, "param": KEYS[i - 1], "type": "image", "description": "a flat colour picture"} for i in (1, 2, 3)]
    (tmp_path / "edl.json").write_text(json.dumps(edl))
    (tmp_path / "beats.json").write_text(json.dumps(beats))
    for i in (1, 2):
        (tmp_path / ("s%d.png" % i)).write_bytes(a_png())
    monkeypatch.setattr(_render, "check_recording", lambda *a, **k: {})
    err = refused(lambda: _render.render(edl_path=str(tmp_path / "edl.json"), beats_path=str(tmp_path / "beats.json"), src="unused.mp4", out=str(tmp_path / "out2"),
                                         platform_path=str(K.INSTAGRAM), vocabulary_path=str(K.VOCABULARY), asset_files={"s1": str(tmp_path / "s1.png"), "s2": str(tmp_path / "s2.png")},
                                         asset_sha256s={}, ffmpeg="ffmpeg", ffprobe="ffprobe", browser={"path": "chrome"}, dry_run=True, blocks_dir=K.oh_blocks()))
    assert (err.code, err.field) == ("asset_missing", "s3")


# ---------------------------------------------------------------- drawing

def grey(shade):
    return png(300, 480, lambda x, y: shade)


def draws(tmp_path, n, times, motion=None, params=None, duration=D, names=None):
    """Draw the page at each time; returns a list of (facts, screenshot) with facts from the page's own box and each card's laid-out rectangle."""
    serve, _ = _frames.load_templates([REL])
    images = {}
    for i in range(n):
        serve["/assets/p%d.png" % i] = (grey(SHADES[i]), "image/png")
        images["p%d" % i] = _cdp.ORIGIN + "/assets/p%d.png" % i
    given = names or {k: "p%d" % i for i, k in enumerate(KEYS[:n])}
    out = []
    with _cdp.Chrome(K.BROWSER, serve, str(tmp_path / "chrome"), time_limit=300) as chrome:
        chrome.start()
        page = chrome.new_page(1080, 1920)
        page.open("/t/" + REL, {"colors": COLORS, "fonts": {}, "images": images})
        for t in times:
            p = dict(given, **(params or {}))
            if motion:
                p["motion"] = motion
            page.frame(t, {"params": p, "look": json.loads(json.dumps(LOOKS)), "zones": {}, "duration": duration, "success_check": DATA["success_check"]})
            facts = json.loads(page.evaluate("JSON.stringify({box: window.__box, bodies: Array.from(document.querySelectorAll('.body')).map(function (b) { const r = b.getBoundingClientRect(); "
                                             "const c = b.parentNode; return {x: r.x, y: r.y, w: r.width, h: r.height, o: parseFloat(c.style.opacity), dim: parseFloat(b.querySelector('.dim').style.opacity), z: parseInt(c.style.zIndex, 10), "
                                             "src: b.querySelector('img').src}; })})"))
            out.append((facts, page.screenshot()))
    return out


def alpha(shot, x, y):
    _, _, rows, bpp = shot
    return rows[y][x * bpp + 3]


def nearest_centre(facts):
    """The card whose centre is nearest the frame's middle: the one the carousel is at (a card sliding away in `stack` leaves the frame by design)."""
    return min(facts["bodies"], key=lambda b: abs(b["x"] + b["w"] / 2 - 540))


@needs_browser
@pytest.mark.parametrize("n", [1, 3, 6])
def test_each_picture_is_at_the_front_for_an_equal_share_and_the_move_takes_the_last_part_of_it(tmp_path, n):
    share, move = D / n, LOOKS["move_part"]
    settled = [(i + 0.5 * (1 - move)) * share for i in range(n)]                      # the middle of the still part of each share
    shots = draws(tmp_path, n, settled)
    assert [round(f["box"]["position"], 6) for f, _ in shots] == list(range(n))
    assert all(f["box"]["count"] == n for f, _ in shots)
    # the move: starts at (i + 1 - move) share, ends at (i + 1) share; halfway through it the position is halfway (easeInOut cubic is 0.5 at 0.5), and the last picture never moves
    mid = [(i + 1 - move / 2) * share for i in range(n - 1)] + [(n - 0.5 * move) * share]
    start = [(i + 1 - move) * share for i in range(n - 1)]
    end = [(i + 1) * share - 1e-6 for i in range(n - 1)]
    got = draws(tmp_path, n, mid + start + end)
    positions = [f["box"]["position"] for f, _ in got]
    for i in range(n - 1):
        assert positions[i] == pytest.approx(i + 0.5, abs=1e-6), i
        assert positions[n + i] == pytest.approx(i, abs=1e-6), i                      # the move has not begun
        assert positions[2 * n - 1 + i] == pytest.approx(i + 1, abs=1e-3), i          # and has ended when the next share begins
    assert positions[n - 1] == pytest.approx(n - 1)                                   # the last picture does not move


@needs_browser
def test_a_missing_middle_picture_is_skipped_and_the_others_close_up(tmp_path):
    names = {"asset": "p0", "asset3": "p1", "asset4": "p2"}
    shots = draws(tmp_path, 3, [0.5 * (1 - LOOKS["move_part"]) * D / 3, (1.5 - 0.5 * LOOKS["move_part"]) * D / 3], names=names)
    assert all(f["box"]["count"] == 3 for f, _ in shots) and [f["box"]["position"] for f, _ in shots] == [0, 1]
    two = draws(tmp_path, 2, [0.5], names={"asset": "p0", "asset6": "p1"})
    assert two[0][0]["box"]["count"] == 2


@needs_browser
@pytest.mark.parametrize("motion", ["ring", "stack", "row"])
def test_the_front_card_stays_inside_the_frame_at_every_sampled_time_and_is_centred_when_still(tmp_path, motion):
    n = 3
    times = [0.4 + 0.37 * k for k in range(int((D - 0.4) / 0.37))]
    shots = draws(tmp_path, n, times, motion=motion)
    for (facts, shot), t in zip(shots, times):
        front = nearest_centre(facts)
        assert front["x"] >= -1 and front["x"] + front["w"] <= 1081 and front["y"] >= -1 and front["y"] + front["h"] <= 1921, (motion, t, front)
        assert alpha(decode(shot), 3, 3) == 0 and alpha(decode(shot), 1076, 1916) == 0          # the page paints no backdrop of its own
    front = nearest_centre(shots[1][0])
    assert abs(front["x"] + front["w"] / 2 - 540) < 80 and abs(front["y"] + front["h"] / 2 - LOOKS["center_y"]) < 60


@needs_browser
def test_the_same_time_drawn_twice_is_the_same_picture_and_the_three_motions_differ(tmp_path):
    shots = draws(tmp_path, 3, [1.0, 0.0, 1.0, 1.0], motion="ring")
    assert shots[0][1] == shots[2][1] == shots[3][1] and shots[1][1] != shots[0][1]          # pure in (t, data)
    by_motion = {m: draws(tmp_path, 3, [1.2], motion=m)[0][1] for m in ("ring", "stack", "row")}
    assert len({v for v in by_motion.values()}) == 3
    default = draws(tmp_path, 3, [1.2])[0][1]
    assert default == by_motion["row"]                                                      # the default motion is the row


@needs_browser
def test_the_group_enters_with_opacity_and_scale_and_fades_at_the_end(tmp_path):
    e, x = LOOKS["enter_seconds"], LOOKS["exit_seconds"]
    shots = draws(tmp_path, 3, [0.0, e / 2, e + 0.05, D - x / 2, D], motion="row")
    opacity = [max([b["o"] for b in f["bodies"]] or [0]) for f, _ in shots]
    assert opacity[0] == 0 and 0 < opacity[1] < 1 and opacity[2] == 1 and 0 < opacity[3] < 1 and opacity[4] == 0
    widths = [max(b["w"] for b in f["bodies"]) for f, _ in shots[:3]]
    assert widths[0] < widths[1] < widths[2]                                                # scale from 1 - enter_from up to 1 over enter_seconds
    assert widths[0] == pytest.approx(LOOKS["motions"]["row"]["front_scale"] * LOOKS["card_w"] * (1 - LOOKS["enter_from"]), rel=0.01)
    assert alpha(decode(shots[0][1]), 540, LOOKS["center_y"]) == 0 and alpha(decode(shots[4][1]), 540, LOOKS["center_y"]) == 0
    assert alpha(decode(shots[2][1]), 540, LOOKS["center_y"]) == 255


@needs_browser
def test_cards_are_dimmed_by_depth_and_the_front_one_is_not(tmp_path):
    for motion, floor in (("row", LOOKS["motions"]["row"]["dim_min"]), ("ring", LOOKS["motions"]["ring"]["dim_min"])):
        (facts, _), = draws(tmp_path, 3, [0.4 * D / 3 / 1.0], motion=motion)
        by_depth = sorted(facts["bodies"], key=lambda b: -b["z"])
        assert by_depth[0]["dim"] == pytest.approx(0, abs=1e-3), motion
        assert all(b["dim"] == pytest.approx(1 - floor, abs=0.02) or b["dim"] < 1 - floor for b in by_depth[1:]), motion
    (stack, _), = draws(tmp_path, 4, [0.3], motion="stack")
    dims = [b["dim"] for b in sorted(stack["bodies"], key=lambda b: -b["z"])]
    assert dims == sorted(dims) and dims[0] == 0 and dims[1] == pytest.approx(LOOKS["motions"]["stack"]["dim_step"], abs=1e-3)


@needs_browser
def test_a_card_covers_its_frame_with_the_picture_cropped_not_stretched(tmp_path):
    # a 300 x 480 picture on a 460 x 740 card is the same ratio; a wide picture must be cropped to cover, never letterboxed
    serve, _ = _frames.load_templates([REL])
    serve["/assets/wide.png"] = (png(800, 200, lambda x, y: (200, 40, 40)), "image/png")
    with _cdp.Chrome(K.BROWSER, serve, str(tmp_path / "chrome"), time_limit=120) as chrome:
        chrome.start()
        page = chrome.new_page(1080, 1920)
        page.open("/t/" + REL, {"colors": COLORS, "fonts": {}, "images": {"w": _cdp.ORIGIN + "/assets/wide.png"}})
        page.frame(2.0, {"params": {"asset": "w", "motion": "row"}, "look": json.loads(json.dumps(LOOKS)), "zones": {}, "duration": D, "success_check": DATA["success_check"]})
        fit = page.evaluate("getComputedStyle(document.querySelector('.face > img')).objectFit")
        shot = decode(page.screenshot())
    assert fit == "cover"
    c = LOOKS["center_y"]
    for dx, dy in ((-200, -300), (200, -300), (-200, 300), (200, 300)):
        assert tuple(shot[2][c + dy][(540 + dx) * 4:(540 + dx) * 4 + 3])[0] > 100          # the card's corners, inside the rounded edge, are all picture
