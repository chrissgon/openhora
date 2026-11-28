"""The title card (video P4c): `oh:title-card`, a first-contract layout page that draws one keyword large on a full-screen card, over the speaker's own sharp shot. Two styles,
both taken whole from the HyperFrames registry: `calm` (`titlecard-calm`, the default) and `slam` (`headline-slam`); they replace the three styles of the first draft (2026-11-28). The
card takes no `backdrop`. The page is a pure renderAt(t, data), passes the determinism lint, and keeps its headline inside the frame. Drawing tests skip without the kit's Chromium.
All texts are fictional."""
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
from test_cutaway_look import COLORS, decode
from test_transitions_edl import beats_of, entry, synthetic_edl

DATA = load_data()
VOCAB = load_vocabulary(str(K.VOCABULARY))
LOOKS = DATA["presets"]["title_card"]["looks"]
CALM, SLAM = LOOKS["styles"]["calm"], LOOKS["styles"]["slam"]
BLOCKS = Path(K.BLOCKS)
PAGE = BLOCKS / "oh" / "title-card" / "renderat.html"
REL = "oh/title-card/renderat.html"
needs_browser = pytest.mark.skipif(not K.BROWSER, reason=K.SKIP_BROWSER)
DURATION = 3.0
FORTY = "Stop splitting every single purchase now"
ACCENTED = "Promo\u00e7\u00e3o s\u00f3 hoje, j\u00e1!"
# The registry's container units as the registry's own clips draw them in our 1080 x 1920 frame (measured on hf_titulo_titlecard-calm.mp4 and hf_titulo_headline-slam.mp4, 2026-11-28):
# the lockup is 78cqw = 736 px wide (cqw 9.44) and the kicker and headline sizes give a cqmin of 4.7 px, so the clips' text is about 40 percent of what a 1080 x 1920 container would draw.
CQH, CQW = 4.7, 9.44


def block() -> dict:
    return json.loads((PAGE.parent / "block.json").read_text(encoding="utf-8"))


def refused(fn, *args) -> Refusal:
    with pytest.raises(Refusal) as caught:
        fn(*args)
    return caught.value


def test_the_page_passes_the_determinism_lint_and_names_its_preset_parameters_and_looks():
    html = PAGE.read_text(encoding="utf-8")
    assert lint(html) == [] and "innerHTML" not in html and "window.renderAt" in html
    assert re.search(r'<meta name="pv-preset" content="([^"]*)">', html).group(1) == "title_card"
    assert set(re.search(r'<meta name="pv-params" content="([^"]*)">', html).group(1).split(",")) == {"text", "note", "style", "color"}
    assert set(re.search(r'<meta name="pv-looks" content="([^"]*)">', html).group(1).split(",")) == set(LOOKS)
    assert set(re.findall(r"\bP\.([a-z0-9_]+)", html)) == {"text", "note", "style", "color"}          # no `backdrop`: the page is always transparent over the sharp shot
    assert set(re.findall(r"\bL\.([a-z0-9_]+)", html)) == set(LOOKS)
    script = html.split("<script>", 1)[1]
    assert "backdrop" not in script and "gsap" not in script.lower()
    for style, keys in (("C", CALM), ("M", SLAM)):
        assert set(re.findall(r"\b%s\.([a-z0-9_]+)" % style, html)) == set(keys), style          # every number of a style is read from the looks, and none is left unused


def test_the_page_header_names_both_sources_the_commit_and_the_licence():
    head = PAGE.read_text(encoding="utf-8").split("<html>", 1)[0]
    assert "registry/components/titlecard-calm/titlecard-calm.html" in head and "registry/components/headline-slam/headline-slam.html" in head
    assert "b4cc674f" in head and "Apache-2.0" in head and "hf-runtime/NOTICE.md" in head


def test_check_block_accepts_the_block_and_it_is_the_review_preset_as_a_frame_band_layout():
    doc = block()
    _blocks.check_block(doc, "oh/title-card/block.json", "oh", "title-card", _blocks.read_pins()[1])
    assert (doc["name"], doc["kind"], doc["preset"], doc["band"], doc["may_cross_face"]) == ("oh:title-card", "layout", "title_card", "frame", True)
    assert doc["license"] == ["MIT"] and doc["source"] == "openhora" and doc["implementations"] == {"renderat": "renderat.html"}
    assert doc["params"] == DATA["review_presets"]["title_card"]["params"] == VOCAB["presets"]["title_card"]["params"]
    assert VOCAB["presets"]["title_card"]["review_only"] is True and VOCAB["presets"]["title_card"]["main"] == "text"
    assert doc["params"]["text"] == {"type": "text", "max": 40, "required": True} and doc["params"]["note"] == {"type": "text", "max": 60}
    assert doc["params"]["style"] == {"type": "choice", "values": ["calm", "slam"], "default": "calm"}
    assert set(doc["params"]) == {"text", "note", "style", "color"}
    texts = [s["text"] for s in doc["samples"]]
    assert len(texts) >= 3 and len(min(texts, key=len).split()) == 1 and FORTY in texts and any(re.search(r"[^\x00-\x7f]", t) for t in texts)
    assert {s.get("style", "calm") for s in doc["samples"]} == {"calm", "slam"}
    for sample in doc["samples"]:
        assert _blocks.check_params(doc, sample, VOCAB) == sample


def test_the_pages_default_style_is_calm_the_mapped_earlier_default():
    html = PAGE.read_text(encoding="utf-8")
    assert re.search(r"P\.style === undefined \? '([a-z]+)'", html).group(1) == DATA["review_presets"]["title_card"]["params"]["style"]["default"] == "calm"


@pytest.mark.parametrize("old", ["a", "b", "c", "A", "solid"])
def test_a_request_for_one_of_the_three_earlier_styles_is_refused_with_the_closed_value_code(old):
    err = refused(_vocab.check_params, VOCAB, "title_card", {"text": "Interest", "style": old})
    assert err.code == "bad_choice" and err.field == "params.style"
    err = refused(_edl.check_beats, beats_of(layouts=[entry("a1", "title_card", {"text": "Interest", "style": old}, 4, 9)]), synthetic_edl(), VOCAB)
    assert err.code == "bad_choice" and err.field.endswith(".params.style")
    for good in ("calm", "slam"):
        assert _vocab.check_params(VOCAB, "title_card", {"text": "Interest", "style": good})["style"] == good


def test_a_request_that_sets_a_backdrop_is_refused_because_the_card_takes_none():
    for value in ("blur", "none", "solid"):
        err = refused(_edl.check_beats, beats_of(layouts=[entry("a1", "title_card", {"text": "Interest", "backdrop": value}, 4, 9)]), synthetic_edl(), VOCAB)
        assert err.code == "undeclared_param" and err.field.endswith(".params.backdrop"), value
    assert refused(_vocab.check_params, VOCAB, "title_card", {"text": "Interest", "backdrop": "none"}).code == "undeclared_param"


def test_the_look_holds_the_registrys_numbers_converted_to_the_frame():
    assert LOOKS["max_h"] == 1100 and set(LOOKS) == {"max_h", "styles"}
    # titlecard-calm: 78cqw wide, a 3.2cqmin kicker; the headline is 93 px, measured on the clip (width 664 px for "Gastar com calma", cap height about 65 px), 24 px between, the rises in cqh
    assert CALM["lockup_w"] == pytest.approx(78 * CQW, abs=0.5) and CALM["gap_px"] == 24
    assert CALM["kicker_px"] == pytest.approx(3.2 * CQH, abs=0.01) and CALM["headline_px"] == 93
    assert (CALM["kicker_weight"], CALM["kicker_spacing_em"], CALM["kicker_color"]) == (600, 0.18, "#b8c0cc")
    assert (CALM["headline_weight"], CALM["headline_line"], CALM["headline_spacing_em"], CALM["fg"]) == (600, 0.94, -0.055, "#f7f7f2")
    assert (CALM["in"], CALM["out"], CALM["kicker_in"], CALM["headline_at"], CALM["headline_in"]) == (1.2, 0.55, 0.5, 0.28, 0.72)
    assert CALM["kicker_rise_px"] == pytest.approx(2.2 * CQH, abs=0.01) and CALM["headline_rise_px"] == pytest.approx(3.2 * CQH, abs=0.01)
    assert CALM["hold_drift_px"] == pytest.approx(-0.65 * CQH, abs=0.01) and CALM["out_rise_px"] == pytest.approx(-2.1 * CQH, abs=0.01)
    assert CALM["shadow"] == "0 5.64px 21.15px rgba(0, 0, 0, 0.52)"          # slam's source shadow (1.2cqh 4.5cqh at 0.52 black), added to calm by us: no flat background behind a title
    # headline-slam, enlarged for the portrait frame and then reduced (the maintainer, 2026-11-28): up to 160 px, at most 3 lines, 820 px wide; the source's other numbers are in em of the type (its base is 10.5cqw = 99.12 px)
    base = 10.5 * CQW
    assert (SLAM["max_px"], SLAM["max_lines"], SLAM["wrap_px"]) == (160, 3, 820)
    assert SLAM["spacing_em"] == pytest.approx(-0.5 * CQW / base, abs=1e-3) and SLAM["gap_em"] == pytest.approx(2 * CQW / base, abs=1e-3) and SLAM["min_height_em"] == pytest.approx(22 * CQH / base, abs=1e-3)
    assert (SLAM["weight"], SLAM["line"], SLAM["fg"], SLAM["accent"], SLAM["accent_word"]) == (900, 0.88, "#f8fafc", "accent", 1)
    assert SLAM["shadow"] == "0 0.0569em 0.2134em rgba(0, 0, 0, 0.52)"
    assert (SLAM["in"], SLAM["out"], SLAM["land"], SLAM["from_scale"]) == (0.72, 0.46, 0.58, 1.6) and SLAM["shake_frame"] == pytest.approx(1 / 30, abs=1e-6)
    assert SLAM["shake_em"] == [[pytest.approx(0.55 * CQW / base, abs=1e-3), pytest.approx(-0.3 * CQH / base, abs=1e-3)], [pytest.approx(-0.38 * CQW / base, abs=1e-3), pytest.approx(0.2 * CQH / base, abs=1e-3)]]
    assert SLAM["hold_drift_em"] == pytest.approx(-0.55 * CQH / base, abs=1e-3) and SLAM["out_rise_px"] == -2304          # the whip leaves our 1920 px frame
    cfg = DATA["presets"]["title_card"]
    assert (cfg["anchor"], cfg["min_duration"], cfg["max_duration"], cfg["tail"], cfg["settled"], cfg["page_images"]) == ("window", 1.75, None, 0.55, 1.0, False)


def test_the_block_is_pinned_catalogued_and_mapped_by_the_ffmpeg_engine():
    cat = _blocks.load_catalogue()
    row = cat["blocks"]["oh:title-card"]
    assert row["preset"] == "title_card" and "ffmpeg" in _blocks.engines_of(cat, row)
    assert cat["engines"]["ffmpeg"]["presets"]["title_card"] == "oh:title-card"
    assert _blocks.resolve(cat, "ffmpeg", "title_card", None, "beats.a1")["name"] == "oh:title-card"
    assert {"oh/title-card/block.json", "oh/title-card/renderat.html"} <= set(_blocks.read_pins()[1])


def test_the_title_card_is_a_review_only_text_layout_a_script_cannot_name():
    shared = json.loads(K.VOCABULARY.read_text(encoding="utf-8"))
    assert "title_card" not in shared["presets"] and "title_card" in VOCAB["presets"]
    assert _edl.BACKDROPS == ("blur", "none")                    # the choice stays for the carousel (P4d); the title card does not take it


@pytest.mark.parametrize("params", [{"text": "Interest"}, {"text": "Interest", "style": "slam"}, {"text": "Interest", "note": "What nobody tells you", "style": "calm"}])
def test_a_title_card_has_no_blur_row_and_the_timeline_has_no_blurs_key(params):
    tl = _edl.resolve_timeline(synthetic_edl(), beats_of(layouts=[entry("a1", "title_card", params, 4, 9)]), VOCAB, DATA)
    assert len(tl["beats"]) == 1 and "blurs" not in tl


# ---------------------------------------------------------------- drawing

PROBE = ("(function () { const k = document.getElementById('kw'), n = document.getElementById('note'), h = document.getElementById('hs'), l = document.getElementById('lockup'),"
         "calm = document.getElementById('calm'), slam = document.getElementById('slam'), a = k.getBoundingClientRect(), b = n.getBoundingClientRect(), c = h.getBoundingClientRect(),"
         "w = Array.from(h.children).map(function (s) { return [s.textContent, getComputedStyle(s).color, Math.round(s.getBoundingClientRect().top)]; });"
         "return JSON.stringify({calm: calm.style.display, slam: slam.style.display, kw: [a.left, a.top, a.width, a.height], kw_size: parseFloat(k.style.fontSize), kw_color: getComputedStyle(k).color,"
         "kw_text: k.textContent, kw_opacity: k.style.opacity, kw_scroll: k.scrollWidth, kw_client: k.clientWidth,"
         "note: n.style.display === 'none' ? null : n.textContent, note_size: parseFloat(n.style.fontSize || '0'), note_color: getComputedStyle(n).color, note_caps: getComputedStyle(n).textTransform,"
         "note_opacity: n.style.opacity, note_top: b.top, lockup_opacity: l.style.opacity,"
         "hs: [c.left, c.top, c.width, c.height], hs_size: parseFloat(h.style.fontSize), hs_opacity: h.style.opacity, hs_transform: h.style.transform, words: w, slam_transform: slam.style.transform,"
         "words_box: h.children.length ? [h.children[0].getBoundingClientRect().left, h.children[h.children.length - 1].getBoundingClientRect().right] : null}); })()")


def draw(tmp_path, params, times=(1.5,), duration=DURATION):
    """Open the page and draw it at each time. Returns a list of (facts about the page, screenshot bytes) per time."""
    serve, _ = _frames.load_templates([REL])
    out = []
    with _cdp.Chrome(K.BROWSER, serve, str(tmp_path / "chrome"), time_limit=120) as chrome:
        chrome.start()
        page = chrome.new_page(1080, 1920)
        page.open("/t/" + REL, {"colors": COLORS, "fonts": {}, "images": {}})
        payload = {"params": params, "look": json.loads(json.dumps(LOOKS)), "zones": {}, "duration": duration}
        for t in times:
            page.frame(t, payload)
            out.append((json.loads(page.evaluate(PROBE)), page.screenshot()))
    return out


def alpha(shot, x, y):
    _, _, rows, bpp = shot
    assert bpp == 4
    return rows[y][x * bpp + 3]


def count(shot, test):
    _, _, rows, bpp = shot
    return sum(1 for y in range(0, 1920, 6) for x in range(0, 1080, 6) if rows[y][x * bpp + 3] > 250 and test(*rows[y][x * bpp:x * bpp + 3]))


def greenish(r, g, b):          # the slam accent: the theme's #FFC93C (the clip's yellow), not the source's green
    return r > 235 and 170 < g < 230 and b < 110


@needs_browser
@pytest.mark.parametrize("style", ["calm", "slam"])
def test_the_same_time_drawn_twice_gives_the_same_picture_and_the_entry_moves(tmp_path, style):
    shots = draw(tmp_path, {"text": "Interest", "note": "What nobody tells you", "style": style}, times=(1.5, 0.0, 1.5, 1.5))
    assert shots[0][1] == shots[2][1] == shots[3][1]          # pure in (t, data): the frames in between change nothing
    assert shots[1][1] != shots[0][1]


@needs_browser
@pytest.mark.parametrize("params", [{"text": "Interest"}, {"text": "Interest", "style": "slam"}, {"text": "Interest", "style": "calm", "note": "A small line"}])
def test_every_corner_is_transparent_the_page_never_paints_a_backdrop(tmp_path, params):
    ((_, shot),) = draw(tmp_path, params)
    decoded = decode(shot)
    for x, y in ((3, 3), (1076, 3), (3, 1916), (1076, 1916), (540, 100)):
        assert alpha(decoded, x, y) == 0


@needs_browser
@pytest.mark.parametrize("text", ["Interest", FORTY, ACCENTED, "Go", "Name every dollar today before the month ends", "Responsabilidade"])
def test_calm_keeps_the_headline_inside_the_lockup_and_the_frame_and_never_breaks_a_word(tmp_path, text):
    ((facts, _),) = draw(tmp_path, {"text": text, "note": "A short line above it"})
    x, y, w, h = facts["kw"]
    left = (1080 - CALM["lockup_w"]) / 2
    assert facts["calm"] == "flex" and facts["slam"] == "none"
    assert abs(x - left) < 1 and w <= CALM["lockup_w"] + 1 and h <= LOOKS["max_h"] + 1 and 0 <= y and y + h <= 1920
    assert facts["kw_scroll"] <= facts["kw_client"] + 1           # no word overflows its line: the loop shrinks the type instead of breaking a word
    assert facts["kw_size"] <= CALM["headline_px"] and facts["kw_text"] == text


@needs_browser
def test_calm_draws_a_short_word_at_the_registrys_size_and_a_phrase_smaller_only_when_it_must(tmp_path):
    ((word, _), (long, _)) = draw(tmp_path, {"text": "Go"}) + draw(tmp_path / "b", {"text": "Responsabilidade"})
    assert word["kw_size"] == pytest.approx(CALM["headline_px"])
    assert long["kw_size"] < CALM["headline_px"] or long["kw_scroll"] <= long["kw_client"] + 1


@needs_browser
def test_calm_kicker_is_the_note_in_the_registrys_mono_capitals_and_is_left_out_with_no_note(tmp_path):
    ((with_note, _), (without, _)) = draw(tmp_path, {"text": "Interest", "note": "design principle"}) + draw(tmp_path / "b", {"text": "Interest"})
    assert with_note["note"] == "design principle" and with_note["note_caps"] == "uppercase"
    assert with_note["note_size"] == pytest.approx(CALM["kicker_px"]) and with_note["note_color"] == "rgb(184, 192, 204)"          # #b8c0cc
    assert with_note["kw_color"] == "rgb(247, 247, 242)"                                                                           # #f7f7f2
    assert without["note"] is None and without["kw_text"] == "Interest"
    assert with_note["note_top"] < with_note["kw"][1]                                                                              # the kicker lies above the headline


@needs_browser
def test_calm_color_overrides_the_headline_colour(tmp_path):
    ((facts, _),) = draw(tmp_path, {"text": "Interest", "color": "#FF3B30"})
    assert facts["kw_color"] == "rgb(255, 59, 48)"


@needs_browser
def test_calm_enters_kicker_first_then_headline_and_leaves_with_the_lockup(tmp_path):
    shots = draw(tmp_path, {"text": "Interest", "note": "What nobody tells you"}, times=(0.0, 0.2, 0.4, 1.0, 1.5, 2.8, 3.0), duration=3.0)
    f = [s[0] for s in shots]
    assert float(f[0]["note_opacity"]) == 0 and float(f[0]["kw_opacity"]) == 0
    assert float(f[1]["note_opacity"]) > 0.5 and float(f[1]["kw_opacity"]) == 0                    # the kicker is in by 0.5 s, the headline starts at 0.28 s
    assert 0 < float(f[2]["kw_opacity"]) < 1 and float(f[3]["kw_opacity"]) == 1 and float(f[3]["note_opacity"]) == 1
    assert float(f[4]["lockup_opacity"]) == 1 and float(f[5]["lockup_opacity"]) < 1 and float(f[6]["lockup_opacity"]) == 0          # the out is the last 0.55 s


@needs_browser
@pytest.mark.parametrize("text", ["Ship it today", "Interest", "Pare de gastar \u00e0 toa", "Pare de parcelar toda compra", FORTY, ACCENTED])
def test_slam_fills_the_width_wrapping_at_the_spaces_in_at_most_three_lines(tmp_path, text):
    ((facts, _),) = draw(tmp_path, {"text": text, "style": "slam"}, times=(1.5,))
    assert facts["slam"] == "flex" and facts["calm"] == "none"
    assert facts["hs"][2] <= SLAM["wrap_px"] + 1 and facts["hs"][3] <= LOOKS["max_h"] + 1
    assert [w[0] for w in facts["words"]] == text.split()                                           # no word is broken
    assert len({w[2] for w in facts["words"]}) <= SLAM["max_lines"]
    assert facts["hs_size"] <= SLAM["max_px"]


@needs_browser
def test_slam_draws_20_characters_large_28_on_two_or_three_lines_and_a_word_at_the_cap(tmp_path):
    ((twenty, _),) = draw(tmp_path, {"text": "Pare de gastar \u00e0 toa", "style": "slam"}, times=(1.5,))
    assert twenty["hs_size"] >= 130                                                                   # was 42.6 px, the registry clip's own size
    ((long, _),) = draw(tmp_path / "b", {"text": "Pare de parcelar toda compra", "style": "slam"}, times=(1.5,))
    assert 2 <= len({w[2] for w in long["words"]}) <= 3 and long["hs"][2] <= 820 + 1 and long["hs_size"] >= 90
    left, right = long["words_box"]
    assert right - left >= 0.6 * 820                                                                   # the widest line fills most of the 820 px
    ((word, _),) = draw(tmp_path / "c", {"text": "Dinheiro", "style": "slam"}, times=(1.5,))
    assert len({w[2] for w in word["words"]}) == 1 and 100 <= word["hs_size"] <= 160 and word["hs"][2] <= 820 + 1
    ((huge, _),) = draw(tmp_path / "d", {"text": "Pneumoultramicroscopicossilicovulcanoconiotico", "style": "slam"}, times=(1.5,))
    assert huge["hs"][2] <= 820 + 1 and huge["hs_size"] < word["hs_size"]                              # only a word too wide for the line shrinks below the cap


@needs_browser
def test_slam_shadow_gap_and_shake_scale_with_the_type(tmp_path):
    big = draw(tmp_path, {"text": "Dinheiro", "style": "slam"}, times=(0.6,))[0][0]
    small = draw(tmp_path / "b", {"text": "Pneumoultramicroscopicossilicovulcanoconiotico", "style": "slam"}, times=(0.6,))[0][0]
    shake = lambda f: float(re.search(r"translate\(([-0-9.]+)px", f["slam_transform"]).group(1))
    assert shake(big) / big["hs_size"] == pytest.approx(shake(small) / small["hs_size"], rel=0.1) and shake(big) != 0


@needs_browser
def test_slam_colours_the_second_word_green_and_a_single_word_has_no_accent(tmp_path):
    ((two, shot_two),) = draw(tmp_path, {"text": "Ship it today", "style": "slam"})
    assert [w[1] for w in two["words"]] == ["rgb(248, 250, 252)", "rgb(255, 201, 60)", "rgb(248, 250, 252)"]
    assert count(decode(shot_two), greenish) > 5
    ((one, shot_one),) = draw(tmp_path / "b", {"text": "Interest", "style": "slam"})
    assert [w[1] for w in one["words"]] == ["rgb(248, 250, 252)"] and count(decode(shot_one), greenish) == 0


@needs_browser
def test_slam_has_no_kicker_so_a_note_is_omitted_and_a_calm_card_with_no_note_draws_none(tmp_path):
    ((slam, shot_slam), (calm, _)) = draw(tmp_path, {"text": "Ship it today", "note": "A line the source has no place for", "style": "slam"}) + draw(tmp_path / "b", {"text": "Ship it today"})
    ((slam_plain, shot_plain),) = draw(tmp_path / "c", {"text": "Ship it today", "style": "slam"})
    assert slam["calm"] == "none"                                       # the calm layout, which holds the note, is hidden altogether
    assert shot_slam == shot_plain                                      # and a note changes no pixel of the slam
    assert calm["note"] is None


@needs_browser
def test_slam_lands_from_1_6_with_a_three_frame_shake_holds_and_whips_up(tmp_path):
    times = (0.0, 0.3, 0.58, 0.6, 0.62, 0.7, 1.5, 2.45, 2.6)
    shots = draw(tmp_path, {"text": "Ship it today", "style": "slam"}, times=times, duration=2.6)
    f = {t: s[0] for t, s in zip(times, shots)}
    scale = lambda t: float(re.search(r"scale\(([-0-9.]+)\)", f[t]["hs_transform"]).group(1))
    assert float(f[0.0]["hs_opacity"]) == 0 and scale(0.0) == pytest.approx(1.6)
    assert 1 < scale(0.3) < 1.6 and scale(0.7) == pytest.approx(1.0) and float(f[0.7]["hs_opacity"]) == 1
    assert f[0.0]["slam_transform"] == "translate(0px, 0px)" and f[0.7]["slam_transform"] == "translate(0px, 0px)"      # the stage is at rest before the landing and after the third frame
    shaken = [f[t]["slam_transform"] for t in (0.6, 0.62)]
    assert all(s != "translate(0px, 0px)" for s in shaken) and shaken[0] != shaken[1]
    ty = lambda t: float(re.search(r"translateY\(([-0-9.]+)px\)", f[t]["hs_transform"]).group(1))
    assert 0.03 * 160 >= -ty(1.5) >= 0 and ty(2.6) < -1000                          # a quiet drift in the hold, the whip up at the end
