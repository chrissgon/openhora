"""The picture card (video P4b, ported from the registry's focus-swap in P4c): `oh:focus-card`, a first-contract layout page that shows a picture whole as a card of the registry's look
in the middle of the frame, with an optional X or check stamp, over the speaker's own sharp shot (the card takes no `backdrop`). The page is a pure renderAt(t, data), passes the
determinism lint and keeps its card inside the side margins and the look's tallest height. Pictures are flat colours the tests write; drawing tests skip without the kit's Chromium."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import renderer_kit as K
import _blocks
import _cdp
import _edl
import _frames
import _vocab
from _lint import lint
from _text import Refusal
from _vocab import load_data, load_vocabulary
from test_cutaway_look import COLORS, THEME_RGB, at, decode, png
from test_transitions_edl import beats_of, entry, synthetic_edl

DATA = load_data()
VOCAB = load_vocabulary(str(K.VOCABULARY))
LOOKS = DATA["presets"]["focus_card"]["looks"]
BLOCKS = Path(K.BLOCKS)
PAGE = BLOCKS / "oh" / "focus-card" / "renderat.html"
REL = "oh/focus-card/renderat.html"
needs_browser = pytest.mark.skipif(not K.BROWSER, reason=K.SKIP_BROWSER)
GREY = (120, 120, 120)
SIDE = 65
DURATION = 3.0


def refused(fn, *args) -> Refusal:
    with pytest.raises(Refusal) as caught:
        fn(*args)
    return caught.value


def block() -> dict:
    return json.loads((PAGE.parent / "block.json").read_text(encoding="utf-8"))


def grey(w, h):
    return png(w, h, lambda x, y: GREY)


def test_the_page_passes_the_determinism_lint_and_names_its_preset_parameters_and_looks():
    html = PAGE.read_text(encoding="utf-8")
    assert lint(html) == [] and "innerHTML" not in html and "window.renderAt" in html
    assert re.search(r'<meta name="pv-preset" content="([^"]*)">', html).group(1) == "focus_card"
    assert set(re.search(r'<meta name="pv-params" content="([^"]*)">', html).group(1).split(",")) == {"asset", "label", "stamp"}
    assert "'solid'" not in html and "P.backdrop" not in html and "backdrop" not in html.split("<script>", 1)[1]          # the page is always transparent over the sharp shot (2026-11-28)
    assert set(re.search(r'<meta name="pv-looks" content="([^"]*)">', html).group(1).split(",")) == set(LOOKS)
    assert set(re.findall(r"\bP\.([a-z0-9_]+)", html)) == {"asset", "label", "stamp"}
    assert set(re.findall(r"\bL\.([a-z0-9_]+)", html)) == set(LOOKS)


def test_check_block_accepts_the_block_and_it_is_the_review_preset_as_a_frame_band_layout():
    doc = block()
    _blocks.check_block(doc, "oh/focus-card/block.json", "oh", "focus-card", _blocks.read_pins()[1])
    assert (doc["name"], doc["kind"], doc["preset"], doc["band"], doc["may_cross_face"], doc["natural_duration"]) == ("oh:focus-card", "layout", "focus_card", "frame", True, 1.5)
    assert doc["license"] == ["MIT"] and doc["source"] == "openhora" and doc["implementations"] == {"renderat": "renderat.html"}
    assert doc["params"] == DATA["review_presets"]["focus_card"]["params"] == VOCAB["presets"]["focus_card"]["params"]
    assert doc["params"]["asset"] == {"type": "image", "required": True}          # a clip is drawn only by oh:cutaway
    assert set(doc["params"]) == {"asset", "label", "stamp"}
    assert len(doc["samples"]) >= 3 and {s.get("stamp") for s in doc["samples"]} >= {"x", "check"} and not any("backdrop" in s for s in doc["samples"])
    for sample in doc["samples"]:
        assert _blocks.check_params(doc, sample, VOCAB) == sample


def test_the_pages_defaults_equal_the_review_presets():
    html = PAGE.read_text(encoding="utf-8")
    params = DATA["review_presets"]["focus_card"]["params"]
    assert "backdrop" not in params
    assert re.search(r"P\.stamp === undefined \? '([a-z]+)'", html).group(1) == params["stamp"]["default"] == "none"


def test_the_look_holds_the_registrys_card_and_swap_numbers_and_the_picked_stamp():
    assert (LOOKS["width_frac"], LOOKS["max_height"], LOOKS["enter_seconds"], LOOKS["exit_seconds"]) == (0.6, 1300, 0.22, 0.18)
    # focus-swap: the swap starts 0.2 s in and lasts 0.7 s; the receding card is 0.92 scale, 6 px of blur, half opacity; the card's corner 22 px, border 0.16cqw, bar 0.75cqh, shadow 2.2cqh / 5cqh
    assert (LOOKS["swap_start"], LOOKS["swap_seconds"], LOOKS["defocus_blur_px"], LOOKS["defocus_dim"], LOOKS["defocus_scale"]) == (0.2, 0.7, 6, 0.5, 0.92)
    assert (LOOKS["radius_px"], LOOKS["border_px"], LOOKS["bar_px"]) == (22, pytest.approx(0.16 * 10.8), pytest.approx(0.75 * 19.2))
    assert (LOOKS["shadow_y_px"], LOOKS["shadow_blur_px"], LOOKS["shadow_color"]) == (pytest.approx(2.2 * 19.2), pytest.approx(5 * 19.2), "rgba(7, 10, 18, 0.72)")
    assert (LOOKS["border_color"], LOOKS["surface"], LOOKS["bar_color"]) == ("#34405a", "#151c2c", "#b8bcc2")
    assert "push" not in LOOKS and "enter_from" not in LOOKS                        # the registry holds still after the swap; its card has no slow push
    assert (LOOKS["stamp_delay"], LOOKS["stamp_width_frac"], LOOKS["stamp_height_frac"]) == (0.55, 0.5, 0.8)          # the halo is half the card's width, and inside a short card
    assert not [k for k in LOOKS if k.startswith("stamp_") and k not in ("stamp_delay", "stamp_width_frac", "stamp_height_frac")]          # the stamp's design is `success_check`, one source with the sticker


def test_the_page_header_names_the_source_the_commit_and_the_licence():
    head = PAGE.read_text(encoding="utf-8").split("<html>", 1)[0]
    assert "registry/components/focus-swap/focus-swap.html" in head and "b4cc674f" in head and "Apache-2.0" in head and "hf-runtime/NOTICE.md" in head


def test_a_request_that_sets_a_backdrop_is_refused_because_the_card_takes_none():
    for value in ("blur", "none", "solid"):
        err = refused(_edl.check_beats, beats_of(layouts=[entry("a1", "focus_card", {"asset": "a1", "backdrop": value}, 4, 9)]), synthetic_edl(), VOCAB)
        assert err.code == "undeclared_param" and err.field.endswith(".params.backdrop"), value
    assert refused(_vocab.check_params, VOCAB, "focus_card", {"asset": "a1", "backdrop": "none"}).code == "undeclared_param"


def test_a_focus_card_has_no_blur_row_and_the_timeline_has_no_blurs_key():
    tl = _edl.resolve_timeline(synthetic_edl(), beats_of(layouts=[entry("a1", "focus_card", {"asset": "a1", "stamp": "x"}, 4, 9)]), VOCAB, DATA)
    assert len(tl["beats"]) == 1 and "blurs" not in tl


def test_the_block_is_pinned_catalogued_and_mapped_by_the_ffmpeg_engine():
    cat = _blocks.load_catalogue()
    row = cat["blocks"]["oh:focus-card"]
    assert row["preset"] == "focus_card" and "ffmpeg" in _blocks.engines_of(cat, row)
    assert cat["engines"]["ffmpeg"]["presets"]["focus_card"] == "oh:focus-card"
    assert _blocks.resolve(cat, "ffmpeg", "focus_card", None, "beats.a1")["name"] == "oh:focus-card"
    assert {"oh/focus-card/block.json", "oh/focus-card/renderat.html"} <= set(_blocks.read_pins()[1])


# ---------------------------------------------------------------- drawing

def draw(tmp_path, image, params=None, times=(1.2,), duration=DURATION):
    """Open the page on a served image and draw it at each time. Returns a list of (box, screenshot bytes) per time."""
    serve, _ = _frames.load_templates([REL])
    serve["/assets/pic.png"] = (image, "image/png")
    out = []
    with _cdp.Chrome(K.BROWSER, serve, str(tmp_path / "chrome"), time_limit=120) as chrome:
        chrome.start()
        page = chrome.new_page(1080, 1920)
        page.open("/t/" + REL, {"colors": COLORS, "fonts": {}, "images": {"pic": _cdp.ORIGIN + "/assets/pic.png"}})
        payload = {"params": {"asset": "pic", **(params or {})}, "look": dict(LOOKS), "zones": {}, "duration": duration, "success_check": DATA["success_check"]}
        for t in times:
            page.frame(t, payload)
            out.append((json.loads(page.evaluate("JSON.stringify(window.__box)")), page.screenshot()))
    return out


def card_style(tmp_path, times, duration=DURATION):
    """The card's own style (opacity, scale, blur) at each time."""
    serve, _ = _frames.load_templates([REL])
    serve["/assets/pic.png"] = (grey(800, 1000), "image/png")
    out = []
    with _cdp.Chrome(K.BROWSER, serve, str(tmp_path / "chrome"), time_limit=120) as chrome:
        chrome.start()
        page = chrome.new_page(1080, 1920)
        page.open("/t/" + REL, {"colors": COLORS, "fonts": {}, "images": {"pic": _cdp.ORIGIN + "/assets/pic.png"}})
        for t in times:
            page.frame(t, {"params": {"asset": "pic"}, "look": dict(LOOKS), "zones": {}, "duration": duration, "success_check": DATA["success_check"]})
            raw = page.evaluate("JSON.stringify({o: document.getElementById('card').style.opacity, t: document.getElementById('card').style.transform, f: document.getElementById('card').style.filter})")
            facts = json.loads(raw)
            out.append((float(facts["o"]), float(re.search(r"scale\(([0-9.]+)\)", facts["t"]).group(1)), float(re.search(r"blur\(([0-9.]+)px\)", facts["f"]).group(1))))
    return out


def alpha(shot, x, y):
    _, _, rows, bpp = shot
    assert bpp == 4
    return rows[y][x * bpp + 3]


def count(shot, test, box):
    """How many pixels of a 6-pixel grid inside the box pass `test(r, g, b)`."""
    _, _, rows, bpp = shot
    return sum(1 for y in range(int(box["y"]), int(box["y"] + box["h"]), 6) for x in range(int(box["x"]), int(box["x"] + box["w"]), 6) if test(*rows[y][x * bpp:x * bpp + 3]))


def reddish(r, g, b):
    return r > 200 and g < 110 and b < 110


def greenish(r, g, b):
    return g > 130 and r < 60 and b < 110          # the success-check green, #16a34a


@needs_browser
def test_the_same_time_drawn_twice_gives_the_same_picture_and_the_entry_moves(tmp_path):
    shots = draw(tmp_path, grey(800, 1000), {"stamp": "x", "label": "Aster Lane"}, times=(1.2, 0.0, 1.2, 1.2))
    assert shots[0][1] == shots[2][1] == shots[3][1]          # pure in (t, data): the frames in between change nothing
    assert shots[1][1] != shots[0][1]


@needs_browser
def test_a_corner_is_transparent_the_page_never_paints_a_backdrop(tmp_path):
    ((_, shot),) = draw(tmp_path, grey(800, 1000))
    decoded = decode(shot)
    for x, y in ((3, 3), (1076, 3), (3, 1916), (1076, 1916)):
        assert alpha(decoded, x, y) == 0


@needs_browser
def test_the_card_starts_receded_comes_into_focus_in_the_swap_and_recedes_again_at_the_end(tmp_path):
    times = (0.0, 0.2, 0.4, 0.9, 1.5, 2.9, 3.0)
    (o0, s0, b0), (o1, s1, b1), (o2, s2, b2), (o3, s3, b3), (o4, s4, b4), (o5, s5, b5), (o6, s6, b6) = card_style(tmp_path, times)
    assert o0 == 0                                                                  # it fades in over 0.22 s: no cut
    assert o1 == pytest.approx(0.5, abs=0.02) and s1 == pytest.approx(0.92, abs=0.002) and b1 == pytest.approx(6, abs=0.05)          # receded when the entry is over: the swap starts at 0.2 s
    assert 0.92 < s2 < 1 and 0 < b2 < 6 and 0.5 < o2 < 1                           # in the middle of the swap
    assert (o3, s3, b3) == (1.0, 1.0, 0.0) and (o4, s4, b4) == (1.0, 1.0, 0.0)       # in focus from 0.9 s (0.2 + 0.7), and still
    assert o5 < 1 and s5 < 1 and b5 > 0                                             # receding over the last 0.18 s
    assert o6 == 0 and s6 == pytest.approx(0.92) and b6 == pytest.approx(6)


@needs_browser
@pytest.mark.parametrize("w,h,expect", [(800, 1000, (648, 810)), (1200, 800, (648, 432)), (64, 64, (128, 128)), (400, 3000, (None, 1300))])      # the picture's size; the card adds the border and the bar
def test_the_card_stays_inside_the_side_margins_and_the_looks_tallest_height_and_is_centred(tmp_path, w, h, expect):
    ((box, shot),) = draw(tmp_path, grey(w, h))
    assert SIDE <= box["x"] and box["x"] + box["w"] <= 1080 - SIDE and box["h"] <= LOOKS["max_height"] + 1
    extra_w, extra_h = 2 * LOOKS["border_px"], LOOKS["bar_px"] + 2 * LOOKS["border_px"]
    if expect[0] is not None:
        assert (box["w"], box["h"]) == pytest.approx((expect[0] + extra_w, expect[1] + extra_h))
    else:
        assert box["h"] == pytest.approx(1300, abs=1)
    assert abs(box["x"] + box["w"] / 2 - 540) <= 1 and abs(box["y"] + box["h"] / 2 - 960) <= 1
    decoded = decode(shot)
    assert at(decoded, 540, 960) != THEME_RGB and alpha(decoded, 540, 960) == 255                 # the picture is there
    assert alpha(decoded, 3, 960) == 0 and alpha(decoded, 1076, 960) == 0                         # and the card's own shadow is all that is painted beside it


@needs_browser
def test_the_stamp_is_drawn_only_when_asked_in_the_picked_colours_and_only_after_its_time(tmp_path):
    none, x, check = (draw(tmp_path, grey(800, 1000), {"stamp": s}, times=(0.3, 1.2)) for s in ("none", "x", "check"))
    box = none[0][0]
    assert none[0][1] == x[0][1] == check[0][1]                  # before `stamp_delay` (0.55 s): the three are one picture
    assert x[1][1] != none[1][1] and check[1][1] != none[1][1] and x[1][1] != check[1][1]
    assert count(decode(none[1][1]), reddish, box) == 0 and count(decode(none[1][1]), greenish, box) == 0
    assert count(decode(x[1][1]), reddish, box) > 20 and count(decode(x[1][1]), greenish, box) == 0
    assert count(decode(check[1][1]), greenish, box) > 20 and count(decode(check[1][1]), reddish, box) == 0
    assert alpha(decode(x[1][1]), 3, 3) == 0                     # the stamp stays on the card: the rest of the page is still transparent


@needs_browser
def test_a_frame_before_and_after_the_stamp_time_differ_and_the_x_grows_from_the_centre(tmp_path):
    shots = draw(tmp_path, grey(800, 1000), {"stamp": "x"}, times=(0.5, 0.7, 0.8, 1.5))
    box = shots[0][0]
    reds = [count(decode(s), reddish, box) for _, s in shots]
    assert reds[0] == 0 and 0 < reds[1] < reds[3] and reds[1] <= reds[2] <= reds[3]          # the arms grow together


@needs_browser
def test_the_label_is_drawn_and_a_missing_label_draws_no_chip(tmp_path):
    ((_, with_label),) = draw(tmp_path, grey(800, 1000), {"label": "Aster Lane"})
    ((_, without),) = draw(tmp_path, grey(800, 1000))
    assert with_label != without


@needs_browser
def test_the_stamp_is_the_stickers_success_check_design_from_the_same_constants_and_sits_inside_the_card(tmp_path):
    ((box, shot),) = draw(tmp_path, grey(800, 1000), {"stamp": "x"}, times=(1.5,))
    decoded = decode(shot)
    cx, cy = int(box["x"] + box["w"] / 2), int(box["y"] + box["h"] / 2)
    halo = lambda r, g, b: (r, g, b) == (254, 226, 226)                          # #fee2e2, the red pair's halo
    span = [x for x in range(int(box["x"]), int(box["x"] + box["w"])) if halo(*decoded[2][cy][x * 4:x * 4 + 3])]
    assert span and abs((max(span) - min(span) + 1) / box["w"] - LOOKS["stamp_width_frac"]) < 0.02          # the halo is half the card's width, and centred
    assert min(span) > box["x"] and max(span) < box["x"] + box["w"]
    assert DATA["success_check"]["used_by"] == ["sticker", "focus_card"] and set(DATA["success_check"]["red"]) == {"halo", "ink"}
    html = PAGE.read_text(encoding="utf-8")
    assert "data.success_check" in html and "#FF3B30" not in html and "#fee2e2" not in html            # the colours are read, not copied
    for preset, params in (("focus_card", {"asset": "a1"}), ("sticker", {"glyph": "cross"}), ("keyword", {"text": "x"})):
        got = _frames.with_shared_design(DATA, {"preset": preset}, {"params": params})
        assert ("success_check" in got) is (preset != "keyword")
