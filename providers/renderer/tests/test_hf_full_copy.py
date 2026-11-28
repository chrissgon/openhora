"""P4c, the full copy of the registry designs: the `strike` and `cross` marks (strikethrough-replace) with their optional replacement word, and the sticker's `check` and `cross`
glyphs (success-check). What each page takes from its source is in its constants object (`STRIKE`, `CHECK`) and in the header of the page; the constants themselves are held in
test_renderer_review_presets.py. Here: the drawing. The X of the sticker never shows a frame that reads as a check mark or a V. Drawing tests skip without the kit's Chromium.
All texts are fictional."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import renderer_kit as K
import _cdp
import _frames
import _vocab
from _text import Refusal
from _vocab import load_data, load_vocabulary
from test_cutaway_look import COLORS, decode

DATA = load_data()
VOCAB = load_vocabulary(str(K.VOCABULARY))
BLOCKS = Path(K.BLOCKS)
MARK = "oh/mark/renderat.html"
STICKER = "oh/sticker/renderat.html"
needs_browser = pytest.mark.skipif(not K.BROWSER, reason=K.SKIP_BROWSER)
ZONES = {"card": [110, 600]}


def power2_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 2


def refused(fn, *args) -> Refusal:
    with pytest.raises(Refusal) as caught:
        fn(*args)
    return caught.value


def draw(tmp_path, rel, preset, params, times, probe, duration=2.0):
    """Open the page and draw it at each time. Returns a list of (probe's JSON, screenshot) per time."""
    serve, _ = _frames.load_templates([rel])
    out = []
    with _cdp.Chrome(K.BROWSER, serve, str(tmp_path / "chrome"), time_limit=120) as chrome:
        chrome.start()
        page = chrome.new_page(1080, 1920)
        page.open("/t/" + rel, {"colors": COLORS, "fonts": {}, "images": {}})
        for t in times:
            page.frame(t, {"params": params, "look": json.loads(json.dumps(DATA["presets"][preset]["looks"])), "zones": ZONES, "duration": duration, "success_check": DATA["success_check"]})
            out.append((json.loads(page.evaluate(probe)), page.screenshot()))
    return out


MARK_PROBE = ("(function () { const bars = Array.from(document.querySelectorAll('#mk rect')).map(function (r) { return {w: parseFloat(r.getAttribute('width')), h: parseFloat(r.getAttribute('height')),"
              "rx: parseFloat(r.getAttribute('rx')), fill: r.getAttribute('fill'), transform: r.getAttribute('transform')}; });"
              "const rp = document.querySelector('#txt .rp'), ln = document.querySelector('#txt .ln');"
              "return JSON.stringify({bars: bars, paths: document.querySelectorAll('#mk path').length, fs: parseFloat(document.getElementById('txt').style.fontSize),"
              "rp: rp ? {text: rp.textContent, opacity: parseFloat(rp.style.opacity), transform: rp.style.transform} : null, ln: ln ? ln.textContent : null,"
              "weight: document.getElementById('txt').style.fontWeight, spacing: document.getElementById('txt').style.letterSpacing,"
              "ln_w: ln ? ln.getBoundingClientRect().width : 0, row: document.getElementById('txt').style.display}); })()")


def scale_of(bar):
    return float(re.search(r"scale\(([-0-9.]+) 1\)", bar["transform"]).group(1))


def angle_of(bar):
    return float(re.search(r"rotate\(([-0-9.]+)\)", bar["transform"]).group(1))


@needs_browser
def test_strike_is_one_red_rounded_bar_that_wipes_across_the_words_in_the_registrys_time_and_draws_no_replacement_without_one(tmp_path):
    times = (0.1, 0.25 + 0.07, 0.25 + 0.14, 0.6, 1.0)
    shots = draw(tmp_path, MARK, "mark", {"text": "Slow", "mark": "strike"}, times, MARK_PROBE)
    f = [s[0] for s in shots]
    assert f[0]["bars"] == []                                                                        # the line starts at `delay` (0.25 s), after the text's pop
    for t, facts in zip(times[1:], f[1:]):
        (bar,) = facts["bars"]
        assert bar["fill"] == "#ef4444" and bar["h"] == pytest.approx(0.103448 * facts["fs"], abs=0.02) and bar["rx"] == pytest.approx(bar["h"] / 2, abs=0.02)      # the 6 px bar of a 58 px type, rounded
        assert scale_of(bar) == pytest.approx(power2_out((t - 0.25) / 0.28), abs=0.001)               # wiped left to right in 0.28 s, power2.out
        assert bar["w"] == pytest.approx(facts["ln_w"], abs=1.5) and angle_of(bar) == 0               # as wide as the struck words, level
        assert facts["paths"] == 0 and facts["rp"] is None                                           # only the line: no replacement word
    assert scale_of(f[-1]["bars"][0]) == 1.0
    assert f[0]["weight"] == "900" and f[0]["spacing"] == "-0.04em"                                  # the source's type


@needs_browser
def test_strike_with_a_replacement_draws_the_row_and_the_word_rises_after_the_line(tmp_path):
    times = (0.3, 0.49, 0.64, 0.79, 1.2)
    shots = draw(tmp_path, MARK, "mark", {"text": "Slow", "mark": "strike", "replace": "Fast"}, times, MARK_PROBE)
    f = [s[0] for s in shots]
    assert all(x["rp"]["text"] == "Fast" and x["row"] == "flex" and x["ln"] == "Slow" for x in f)
    assert f[0]["rp"]["opacity"] == 0 and f[1]["rp"]["opacity"] == 0                                  # the word starts 0.24 s after the line starts (0.25 + 0.24 s)
    assert 0 < f[2]["rp"]["opacity"] < 1 and f[3]["rp"]["opacity"] == 1 and f[4]["rp"]["opacity"] == 1
    rise = lambda x: float(re.search(r"translateY\(([-0-9.]+)px\)", x["rp"]["transform"]).group(1))
    assert rise(f[0]) == pytest.approx(0.241379 * f[0]["fs"], abs=0.05) and rise(f[3]) == 0 and 0 < rise(f[2]) < rise(f[0])          # it rises 14 px of a 58 px type
    assert f[4]["bars"][0]["w"] == pytest.approx(f[4]["ln_w"], abs=1.5)                                # the line covers the struck words only


@needs_browser
def test_cross_is_the_same_bar_twice_on_the_diagonals_the_second_after_the_registrys_offset(tmp_path):
    times = (0.2, 0.25 + 0.14, 0.25 + 0.24 + 0.05, 0.25 + 0.24 + 0.28 + 0.1)
    shots = draw(tmp_path, MARK, "mark", {"text": "Pay later", "mark": "cross"}, times, MARK_PROBE)
    f = [s[0] for s in shots]
    assert f[0]["bars"] == []
    assert len(f[1]["bars"]) == 1 and 0 < angle_of(f[1]["bars"][0]) < 90                              # the first bar runs down to the right
    assert len(f[2]["bars"]) == 2 and 90 < angle_of(f[2]["bars"][1]) < 180                            # the second, 0.24 s after the first, from the top right down to the left
    first, second = f[2]["bars"]
    assert scale_of(first) > scale_of(second) > 0 and first["w"] == pytest.approx(second["w"], abs=0.1) and first["fill"] == second["fill"] == "#ef4444"
    assert angle_of(first) + angle_of(second) == pytest.approx(180, abs=0.01) and first["h"] == pytest.approx(0.103448 * f[2]["fs"], abs=0.02)
    assert all(scale_of(b) == 1.0 for b in f[3]["bars"]) and f[3]["rp"] is None


@needs_browser
def test_cross_with_a_replacement_keeps_its_reach_clear_of_the_word_and_a_color_overrides_the_red(tmp_path):
    ((with_word, _),) = draw(tmp_path, MARK, "mark", {"text": "Pay later", "mark": "cross", "replace": "Pay now", "color": "#34C759"}, (1.2,), MARK_PROBE)
    ((alone, _),) = draw(tmp_path / "b", MARK, "mark", {"text": "Pay later", "mark": "cross"}, (1.2,), MARK_PROBE)
    assert with_word["rp"]["text"] == "Pay now" and len(with_word["bars"]) == 2 and with_word["bars"][0]["fill"] == "#34C759"
    assert with_word["bars"][0]["w"] < alone["bars"][0]["w"] * (with_word["fs"] / alone["fs"]) * 1.0001          # its pad is held to half the gap to the replacement, so the bar is shorter at the same size


@needs_browser
@pytest.mark.parametrize("params", [{"text": "Slow", "mark": "underline", "replace": "Fast"}, {"text": "Slow", "mark": "circle", "replace": "Fast"}])
def test_the_replacement_belongs_to_the_two_drawn_marks_only(tmp_path, params):
    ((facts, _),) = draw(tmp_path, MARK, "mark", params, (1.2,), MARK_PROBE)
    assert facts["rp"] is None and facts["weight"] == ""               # the other marks keep their own type and draw no second word


def test_the_replacement_is_capped_like_the_text_and_is_optional():
    spec = VOCAB["presets"]["mark"]["params"]
    assert spec["replace"]["max"] == spec["text"]["max"] == 24 and not spec["replace"].get("required")
    assert _vocab.check_params(VOCAB, "mark", {"text": "Slow", "mark": "strike", "replace": "Fast"})["replace"] == "Fast"
    assert _vocab.check_params(VOCAB, "mark", {"text": "Slow", "mark": "strike"}) == {"text": "Slow", "mark": "strike"}
    assert refused(_vocab.check_params, VOCAB, "mark", {"text": "Slow", "mark": "strike", "replace": "x" * 25}).code == "text_too_long"


# ---------------------------------------------------------------- the sticker's check and cross

STICKER_PROBE = ("(function () { const ck = document.getElementById('ck'), mk = document.getElementById('cks'), cs = getComputedStyle(ck), ms = getComputedStyle(mk);"
                 "const paths = Array.from(mk.querySelectorAll('path')).map(function (p) { return {d: p.getAttribute('d'), dash: p.getAttribute('stroke-dasharray'), offset: p.getAttribute('stroke-dashoffset')}; });"
                 "const ring = mk.querySelector('circle');"
                 "return JSON.stringify({display: cs.display, halo: cs.backgroundColor, w: parseFloat(ck.style.width), ink: ms.color, mark_opacity: mk.style.opacity, filter: mk.style.filter, transform: mk.style.transform,"
                 "paths: paths, ring: ring ? ring.getAttribute('opacity') : null, ring_r: ring ? ring.getAttribute('r') : null, svg_display: getComputedStyle(document.getElementById('st')).display}); })()")


def red(r, g, b):
    return r > 200 and g < 110 and b < 110


def red_grid(shot, cx, cy, half, step=3, test=red):
    """The pixels of the square around (cx, cy), every `step`, as rows of booleans: whether each passes `test`."""
    _, _, rows, bpp = shot
    cx, cy = int(cx), int(cy)
    return [[(lambda px: rows[y][x * bpp + 3] > 250 and test(*px))(rows[y][x * bpp:x * bpp + 3]) for x in range(cx - half, cx + half + 1, step)] for y in range(cy - half, cy + half + 1, step)]


def rotated(grid):
    return [list(row) for row in zip(*grid[::-1])]


def mismatch(a, b):
    total = sum(1 for row in a for v in row if v) + sum(1 for row in b for v in row if v)
    diff = sum(1 for ra, rb in zip(a, b) for x, y in zip(ra, rb) if x != y)
    return diff / max(1, total)


@needs_browser
def test_check_is_the_success_check_design_a_pale_green_halo_a_ring_and_a_tick_that_pops_and_is_drawn(tmp_path):
    times = (0.0, 0.1, 0.2, 0.34, 0.6, 1.0)
    shots = draw(tmp_path, STICKER, "sticker", {"glyph": "check", "side": "left"}, times, STICKER_PROBE, duration=1.5)
    f = [s[0] for s in shots]
    assert all(x["display"] == "grid" and x["svg_display"] == "none" and x["ring"] == "0.28" and x["ring_r"] == "27" for x in f)
    assert f[-1]["halo"] == "rgb(220, 252, 231)" and f[-1]["ink"] == "rgb(22, 163, 74)"                   # #dcfce7 and #16a34a
    assert all(len(x["paths"]) == 1 and x["paths"][0]["d"] == "M20 33.5l8 8L45 23" and x["paths"][0]["dash"] == "36.000" for x in f)
    offsets = [float(x["paths"][0]["offset"]) for x in f]
    assert offsets[0] == 36 and offsets[1] == 36 and offsets[2] < 36 and offsets[-1] == 0 and offsets == sorted(offsets, reverse=True)          # the tick is drawn from 0.12 s over 0.42 s
    # the pop: 0.72 scale, -18 degrees and 7 px of blur at the start, settled at 0.34 s
    pop = lambda x: tuple(float(v) for v in re.search(r"rotate\(([-0-9.]+)deg\) scale\(([-0-9.]+)\)", x["transform"]).groups())
    blur = lambda x: float(re.search(r"blur\(([0-9.]+)px\)", x["filter"]).group(1)) if x["filter"] else 0.0
    assert float(f[0]["mark_opacity"]) == 0 and pop(f[0]) == (-18.0, 0.72) and blur(f[0]) > 0
    assert pop(f[3]) == (0.0, 1.0) and blur(f[3]) == 0 and float(f[3]["mark_opacity"]) == 1


@needs_browser
def test_cross_is_the_same_design_in_red_with_four_arms_that_grow_together_from_the_centre(tmp_path):
    times = (0.0, 0.1, 0.2, 0.34, 0.6, 1.0)
    shots = draw(tmp_path, STICKER, "sticker", {"glyph": "cross"}, times, STICKER_PROBE, duration=1.5)
    f = [s[0] for s in shots]
    assert all(x["display"] == "grid" and x["ring"] == "0.28" and len(x["paths"]) == 4 for x in f)
    assert f[-1]["ink"] == "rgb(255, 59, 48)" and f[-1]["halo"] == "rgb(254, 226, 226)"                  # #FF3B30 on #fee2e2: the source's design with the red pair
    for x in f:
        assert len({p["offset"] for p in x["paths"]}) == 1 and len({p["dash"] for p in x["paths"]}) == 1      # the four arms are always at the same stage: never a tick, never a V
        assert all(p["d"].startswith("M32 32L") for p in x["paths"])                                         # every arm starts at the centre
    ends = sorted(p["d"] for p in f[-1]["paths"])
    assert ends == sorted(["M32 32L%s %s" % (32 + dx * 11.5, 32 + dy * 11.5) for dx in (1, -1) for dy in (1, -1)])
    assert float(f[-1]["paths"][0]["offset"]) == 0 and float(f[0]["paths"][0]["offset"]) > 0


@needs_browser
def test_no_frame_of_the_cross_reads_as_a_check_it_is_turn_symmetric_at_every_stage_and_the_check_is_not(tmp_path):
    times = (0.14, 0.2, 0.26, 0.3, 0.4, 0.5, 0.6, 0.9)
    shots = draw(tmp_path, STICKER, "sticker", {"glyph": "cross"}, times, STICKER_PROBE, duration=1.5)
    drawn = 0
    for t, (_, shot) in zip(times, shots):
        grid = red_grid(decode(shot), 540, 820, 90, step=2, test=lambda r, g, b: r > 230 and g < 100 and b < 100)
        points = sum(1 for row in grid for v in row if v)
        if points < 12:
            continue
        drawn += 1
        assert mismatch(grid, rotated(grid)) < 0.15, t              # an X, grown from the centre, is the same turned by a quarter; a tick or a V is not
    assert drawn >= 6
    ((_, shot),) = draw(tmp_path / "c", STICKER, "sticker", {"glyph": "check", "side": "center"}, (0.8,), STICKER_PROBE, duration=1.5)
    green = lambda r, g, b: g > 130 and r < 60 and b < 110
    grid = red_grid(decode(shot), 540, 110 + 490 / 2, 60, step=2, test=green)
    assert sum(1 for row in grid for v in row if v) > 12 and mismatch(grid, rotated(grid)) > 0.5      # the same test would see the tick: it is not symmetric


@needs_browser
def test_a_color_overrides_the_ink_and_tints_the_halo_and_the_cross_ignores_the_side(tmp_path):
    ((cross, _),) = draw(tmp_path, STICKER, "sticker", {"glyph": "cross", "color": "#2563EB", "side": "left"}, (1.0,), STICKER_PROBE, duration=1.5)
    assert cross["ink"] == "rgb(37, 99, 235)" and cross["halo"] != "rgb(254, 226, 226)" and cross["w"] == 420
    ((check, _),) = draw(tmp_path / "b", STICKER, "sticker", {"glyph": "check", "color": "accent"}, (1.0,), STICKER_PROBE, duration=1.5)
    assert check["ink"] == "rgb(255, 201, 60)"                                                          # the theme's accent, #FFC93C


@needs_browser
def test_the_other_glyphs_are_the_icons_they_were(tmp_path):
    ((bulb, shot),) = draw(tmp_path, STICKER, "sticker", {"glyph": "bulb", "side": "right"}, (1.0,), STICKER_PROBE, duration=1.5)
    assert bulb["display"] == "none" and bulb["svg_display"] == "block"


@needs_browser
@pytest.mark.parametrize("preset,params", [("sticker", {"glyph": "cross"}), ("sticker", {"glyph": "check"}), ("focus_card", {"asset": "a flat picture", "stamp": "x"})])
def test_the_render_loop_hands_the_shared_design_to_the_page(tmp_path, preset, params):
    """Through the render's own frame loop (the storyboard's path): the page draws, so `data.success_check` reached it."""
    from test_renderer_storyboard import draw_frames_of, lists_of
    import _preview
    row = _preview.beat_row(VOCAB, {"preset": preset, "params": params, "line": " ".join(["Go"] * 12)})
    edl, bl = lists_of([row])
    import _edl
    entry = _edl.resolve_timeline(edl, bl, VOCAB, DATA)["beats"][0]
    frame = entry["start_frame"] + 30
    pics = draw_frames_of(tmp_path, preset, edl, bl, [frame])
    assert len(pics[frame]) > 5000
