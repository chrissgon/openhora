"""V9a-1: the three review-only presets (`mark`, `sticker`, `nametag`): merged into the vocabulary the renderer reads, never nameable by a script,
drawn by one `oh:` page each on both engines. Offline: the pages are linted and their pure geometry runs in node (skipped where node is not
installed); no browser. All texts are fictional."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys

import pytest

import renderer_kit as K
import _align
import _blocks
import _lint
import _vocab
from _text import Refusal
from _vocab import load_data, load_vocabulary, review_only

NAMES = ("mark", "nametag", "sticker")
VOCAB = load_vocabulary(str(K.VOCABULARY))
DATA = load_data()
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(not NODE, reason="node is not installed")
GLYPHS = ["check", "star", "bolt", "arrow-up", "heart", "flag", "clock", "coin", "bulb", "question", "exclaim", "eye", "cross"]      # `cross` (P4c) is drawn by its own function, not by the icon table


@pytest.fixture(scope="module")
def catalogue():
    return _blocks.load_catalogue(str(K.BLOCKS))


def refused(fn, *a, **k) -> Refusal:
    with pytest.raises(Refusal) as e:
        fn(*a, **k)
    return e.value


def page_of(name: str) -> str:
    return (K.BLOCKS / "oh" / name / "renderat.html").read_text(encoding="utf-8")


def test_the_vocabulary_merges_the_three_review_presets_marked():
    for name in NAMES:
        assert name in VOCAB["presets"] and VOCAB["presets"][name]["review_only"] is True and review_only(VOCAB, name)
        assert VOCAB["presets"][name]["kind"] == "overlay" and VOCAB["presets"][name]["main"] in VOCAB["presets"][name]["params"]
    for name in ("keyword", "list", "number", "quote", "cutaway", "pip", "split"):
        assert not review_only(VOCAB, name) and "review_only" not in VOCAB["presets"][name], name
    assert not review_only(VOCAB, "explode") and not review_only(VOCAB, None)
    shared = json.loads(K.VOCABULARY.read_text(encoding="utf-8"))
    assert not (set(NAMES) | {"focus_card", "title_card", "carousel"}) & set(shared["presets"])             # the shared vocabulary file, and so the skill's checker, never holds them
    assert set(DATA["review_presets"]) == set(NAMES) | {"focus_card", "title_card", "carousel"} and set(DATA["review_presets"]) <= set(DATA["presets"])      # each has its timing beside the others


def test_a_clash_with_a_vocabulary_preset_is_refused(monkeypatch):
    clashing = dict(DATA, review_presets=dict(DATA["review_presets"], keyword=DATA["review_presets"]["mark"]))
    monkeypatch.setattr(_vocab, "load_data", lambda name="renderer-presets.json": clashing)
    err = refused(load_vocabulary, str(K.VOCABULARY))
    assert err.code == "vocabulary_clash" and err.field == "keyword"


def test_a_malformed_review_preset_is_refused(monkeypatch):
    bad = dict(DATA, review_presets={"mark": {"kind": "overlay", "summary": "x", "main": "nothing", "params": {}}})
    monkeypatch.setattr(_vocab, "load_data", lambda name="renderer-presets.json": bad)
    assert refused(load_vocabulary, str(K.VOCABULARY)).code == "not_a_vocabulary"


def test_a_vocabulary_written_back_out_loads_again(tmp_path):
    path = tmp_path / "v.json"
    path.write_text(json.dumps(VOCAB), encoding="utf-8")
    again = load_vocabulary(str(path))
    assert all(review_only(again, n) for n in NAMES)


SCRIPT_TEMPLATE = "# Post\n\n```script\nbeat: 1\nline: Here is the first rule of money.\non-screen: %s\npreset: %s\n%s\n\nbeat: 2\nline: Follow for more.\n```\n"


@pytest.mark.parametrize("preset,main,extra", [("mark", "Name every dollar", "mark: circle"), ("sticker", "bulb", "side: left"), ("nametag", "Aster Lane", "color: accent")])
def test_a_script_naming_a_review_preset_is_refused(preset, main, extra):
    err = refused(_align.read_script, SCRIPT_TEMPLATE % (main, preset, extra), VOCAB)
    assert err.code == "preset_review_only" and err.field == "beat1"
    _align.read_script(SCRIPT_TEMPLATE % ("Name every dollar", "keyword", "icon: coin"), VOCAB)       # a script preset still reads


@pytest.mark.parametrize("name", NAMES)
def test_each_new_block_is_card_band_and_never_crosses_the_face(catalogue, name):
    block = catalogue["blocks"]["oh:" + name]
    assert block["kind"] == "overlay" and block["band"] == "card" and block["may_cross_face"] is False
    assert block["license"] == ["MIT"] and block["source"] == "openhora" and block["preset"] == name
    assert "dataset.zone = 'card'" in page_of(name) or "dataset.zone = 'card';" in page_of(name)
    assert list(block["implementations"]) == ["renderat"]
    assert _lint.lint(page_of(name)) == []
    assert block["natural_duration"] == {"mark": 1.2, "sticker": 0.8, "nametag": 2.5}[name]


@pytest.mark.parametrize("name", NAMES)
def test_each_new_block_params_equal_its_review_preset(catalogue, name):
    block = catalogue["blocks"]["oh:" + name]
    assert block["params"] == DATA["review_presets"][name]["params"] == VOCAB["presets"][name]["params"]
    html = page_of(name)
    assert set(filter(None, re.search(r'<meta name="pv-params" content="([^"]*)">', html).group(1).split(","))) == set(block["params"])
    assert re.search(r'<meta name="pv-preset" content="([^"]*)">', html).group(1) == name
    assert set(re.findall(r"\bP\.([a-z0-9_]+)", html)) <= set(block["params"])
    assert set(re.findall(r"\bP\.([a-z0-9_]+)", html)) == set(block["params"])           # the page reads every parameter it declares
    assert "innerHTML" not in html and DATA["presets"][name]["looks"] == {}


@pytest.mark.parametrize("name", NAMES)
def test_each_sample_passes_the_checker(catalogue, name):
    block = catalogue["blocks"]["oh:" + name]
    assert 1 <= len(block["samples"]) <= 5          # the block checker's own bound
    for sample in block["samples"]:
        assert _blocks.check_params(block, sample, VOCAB) == sample
        assert _vocab.check_params(VOCAB, name, sample) == sample


def test_the_sticker_glyphs_are_the_twelve_icons_and_the_cross(catalogue):
    values = catalogue["blocks"]["oh:sticker"]["params"]["glyph"]["values"]
    assert values == GLYPHS and values[:8] == VOCAB["icons"] and values[-1] == "cross"
    table = re.search(r"const ICONS = \{(.*?)\n\};", page_of("sticker"), re.S).group(1)
    assert re.findall(r"^  '([a-z-]+)':", table, re.M) == [g for g in GLYPHS if g not in ("check", "cross")]          # `check` and `cross` are the success-check design (P4c), drawn by their own function
    assert refused(_vocab.check_params, VOCAB, "sticker", {"glyph": "skull"}).code == "bad_choice"
    assert refused(_vocab.check_params, VOCAB, "sticker", {}).code == "missing_param"
    assert refused(_vocab.check_params, VOCAB, "mark", {"text": "x" * 25}).code == "text_too_long"
    assert refused(_vocab.check_params, VOCAB, "mark", {"text": "ok", "mark": "wave"}).code == "bad_choice"
    assert refused(_vocab.check_params, VOCAB, "nametag", {"name": "x" * 33}).code == "text_too_long"


def test_the_engine_maps_the_three(catalogue):
    presets = catalogue["engines"]["ffmpeg"]["presets"]
    for name in NAMES:
        assert presets[name] == "oh:" + name
        assert _blocks.resolve(catalogue, "ffmpeg", name, None, "beats.b1")["name"] == "oh:" + name
    assert list(presets) == sorted(presets)                 # alphabetical, as the files are
    path = K.BLOCKS / "engines" / "ffmpeg.json"
    assert json.loads(path.read_text(encoding="utf-8"))["presets"].keys() >= set(NAMES)
    assert set(catalogue["engines"]["ffmpeg"]["presets"]) == set(VOCAB["presets"]) | {"caption"}


def test_the_skill_checker_does_not_know_them(tmp_path):
    post = tmp_path / "post.md"
    post.write_text(SCRIPT_TEMPLATE % ("Name every dollar", "mark", "mark: circle"), encoding="utf-8")
    done = subprocess.run([sys.executable, str(K.CHECKER), "--content", str(post), "--presets", str(K.VOCABULARY)], capture_output=True, text=True)
    report = json.loads(done.stdout)
    assert report["ok"] is False
    assert {"beat": 1, "field": "preset", "code": "unknown_preset"} in report["problems"]


# ---------------------------------------------------------------- the geometry of the pages, in node

def page_script(name: str) -> str:
    return re.search(r"<script>(.*?)</script>", page_of(name), re.S).group(1)


def run_node(program: str, tmp_path, payload=None):
    path = tmp_path / "p.js"
    path.write_text(program, encoding="utf-8")
    done = subprocess.run([NODE, str(path), json.dumps(payload)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[:800]
    return json.loads(done.stdout)


def mark_pure(tmp_path, body: str, payload):
    """The page's pure functions (everything before `window.renderAt`), then `body`, which reads `input`."""
    pure = page_script("mark").split("window.renderAt")[0]
    return run_node(pure + "\nconst input = JSON.parse(process.argv[2]);\n" + body, tmp_path, payload)


@needs_node
def test_the_mark_page_sizes_its_text_by_the_keyword_rule(tmp_path):
    out = mark_pure(tmp_path, "console.log(JSON.stringify(input.map(function (c) { return fit(c[0], c[1], c[2]); })));",
                    [["Name every dollar", 492, 950], ["Save money", 492, 950], ["Go", 492, 950], ["Name every dollar", 492, 820]])
    assert out[0]["lines"] == ["Name every", "dollar"] and round(out[0]["size"], 1) == 110.5
    assert out[1]["lines"] == ["Save money"] and round(out[1]["size"], 1) == 110.5
    assert out[2]["size"] == 140                                              # FS_MAX of the mark page
    assert round(out[3]["size"], 1) == round(820 / 8.6, 1) == 95.3          # the arrow's 130 px come off the width, so the same text is smaller


@needs_node
def test_the_mark_paths_are_fixed_finite_and_hold_the_room_they_declare(tmp_path):
    body = """
const out = {};
['underline', 'circle', 'arrow', 'none'].forEach(function (m) { out[m] = [markPath(m, 620, 240), markPath(m, 620, 240), extent(m, 620, 240, 118)]; });
out.strike = [markPath('strike', 620, 240), markPath('strike', 620, 240), extent('strike', 620, 240, 118)];
out.cross = [[extent('cross', 620, 240, 118), extent('cross', 620, 240, 118)], [extent('cross', 620, 240, 118), extent('cross', 620, 240, 118)], extent('cross', 620, 240, 118)];
out.cross_replace = extent('cross', 620, 240, 118, 'Pay now');
out.sizes = [stroke(118), padX(118, undefined), padX(118, 'Pay now')];
console.log(JSON.stringify(out));
"""
    out = mark_pure(tmp_path, body, None)
    for mark in ("underline", "circle", "arrow", "none", "strike", "cross"):
        first, again, room = out[mark]
        assert first == again, mark                                            # no randomness: the same text every time
        assert not re.search(r"NaN|Infinity|undefined", json.dumps(first)), mark
    assert out["none"][0] == "" and out["none"][2] == {"l": 0, "r": 0, "t": 0, "b": 0}
    assert out["underline"][0] == "M 0 254 C 186.0 244, 434.0 264, 620 252"
    assert out["arrow"][0].startswith("M -120 330 Q -110 110.0, -16 120.0 M -36 102.0 L -16 120.0 L -38 134.0") and out["arrow"][2]["l"] == 130
    assert out["strike"][0] == "" and out["strike"][2] == {"l": 0, "r": 0, "t": 0, "b": 0}          # the strike is a bar inside the text box (the registry's line): no path and no room
    import math
    th = 118 * 0.103448
    assert out["sizes"][0] == pytest.approx(th) and out["sizes"][1] == pytest.approx(0.34 * 118) and out["sizes"][2] == pytest.approx(0.310345 / 2 * 118)      # no more than half the gap to a replacement
    ex, ey = math.ceil(0.34 * 118 + th / 2) + 2, math.ceil(0.64 * 118 + th / 2) + 2
    assert out["cross"][2] == {"l": ex, "r": ex, "t": ey, "b": ey}
    assert out["cross_replace"]["l"] == math.ceil(0.310345 / 2 * 118 + th / 2) + 2 < ex and out["cross_replace"]["t"] == ey
    circle = out["circle"][0]
    assert circle.startswith("M ") and circle.count(" C ") == 4
    assert out["circle"][2]["l"] == out["circle"][2]["r"] and out["circle"][2]["t"] == out["circle"][2]["b"] > 28


# ---------------------------------------------------------------- the pages keep to their bands (renderAt run in node on a small stand-in for the DOM)

DOM_STUB = r"""
global.window = {};
const els = {};
function mk(id) {
  const o = {id: id, style: {}, dataset: {}, attrs: {}, children: [], _t: ''};
  o.setAttribute = function (k, v) { o.attrs[k] = v; };
  o.replaceChildren = function () { o.children = []; };
  o.appendChild = function (c) { o.children.push(c); return c; };
  Object.defineProperty(o, 'textContent', {get() { return o._t; }, set(v) { o._t = v; }});
  return o;
}
function get(id) { return els[id] || (els[id] = mk(id)); }
global.document = {getElementById: get, createElement: function () { return mk('span'); }, createElementNS: function () { return mk('ns'); }};
const px = function (v) { return parseFloat(v); };
const lines = function (o) { return o.children.map(function (c) { return c.textContent; }); };
"""

BANDS = (80, 100, 120, 152, 198, 320, 492)


def run_page(tmp_path, name: str, setup: str, cases):
    program = DOM_STUB + page_script(name) + "\nconst input = JSON.parse(process.argv[2]);\n" + setup
    return run_node(program, tmp_path, cases)


@needs_node
def test_the_sticker_stays_inside_the_band_at_every_band_height_and_side(tmp_path):
    setup = """
console.log(JSON.stringify(input.map(function (c) {
  const data = {success_check: {}, params: {glyph: 'bulb', side: c[1]}, zones: {card: [110, 110 + c[0]]}, duration: 2};
  const out = [];
  [0, 0.05, 0.2, 0.3, 1, 1.9].forEach(function (t) {
    window.renderAt(t, data);
    const s = get('st');
    out.push({size: px(s.attrs.width), top: px(s.style.top), left: px(s.style.left), scale: px(/scale\\(([0-9.]+)\\)/.exec(s.style.transform)[1])});
  });
  return out;
})));
"""
    cases = [[b, side] for b in BANDS for side in ("left", "center", "right")]
    for (band, side), frames in zip(cases, run_page(tmp_path, "sticker", setup, cases)):
        for f in frames:
            assert f["size"] <= 220 + 1e-6 and f["top"] >= 110 - 1e-6 and f["top"] + f["size"] <= 110 + band + 1e-6, (band, side, f)      # at rest and at the tilt's box
            assert f["size"] * f["scale"] * 1.14 <= band + 1e-6 or f["scale"] <= 1.0, (band, side, f)      # a square tilted 8 degrees is 1.14 times its side: the pop's overshoot stays in the band


@needs_node
def test_the_nametag_stays_inside_the_band_at_every_band_height(tmp_path):
    setup = """
console.log(JSON.stringify(input.map(function (c) {
  const data = {params: c[1] ? {name: c[2], role: c[1]} : {name: c[2]}, zones: {card: [110, 110 + c[0]]}, duration: 3};
  window.renderAt(1.5, data);
  const p = get('plate');
  return {top: px(p.style.top), height: p.offsetHeight, nm: get('nm').offsetWidth, rl: get('rl').offsetWidth};
})));
"""
    stand_in = """
['plate', 'nm', 'rl'].forEach(get);
const wide = function (o) { return o._t.length * 0.62 * px(o.style.fontSize || '0'); };
Object.defineProperty(get('nm'), 'offsetWidth', {get() { return wide(get('nm')); }});
Object.defineProperty(get('rl'), 'offsetWidth', {get() { return wide(get('rl')); }});
Object.defineProperty(get('plate'), 'offsetHeight', {get() { return 30 + px(get('nm').style.fontSize) * 1.1 + (get('rl').style.display === 'none' ? 0 : px(get('rl').style.fontSize) * 1.15); }});
"""
    cases = [[b, role, name] for b in BANDS for role in ("", "Founder, Quill & Moss") for name in ("Aster Lane", "A very long name indeed, Bram Hollow-Quill")]
    for (band, role, name), got in zip(cases, run_page(tmp_path, "nametag", stand_in + setup, cases)):
        assert got["top"] >= 110 - 1e-6 and got["top"] + got["height"] <= 110 + band + 1e-6, (band, role, name, got)
        assert got["nm"] <= 900 + 1e-6 and got["rl"] <= 900 + 1e-6, (band, role, name, got)


@needs_node
def test_the_mark_keeps_text_and_room_inside_the_band_or_refuses(tmp_path):
    setup = """
console.log(JSON.stringify(input.map(function (c) {
  const data = {params: {text: c[1], mark: c[2]}, zones: {card: [110, 110 + c[0]]}, duration: 2};
  try { window.renderAt(1.0, data); } catch (e) { return {error: String(e.message)}; }
  const w = get('wrap'), t = get('txt');
  const pad = w.style.padding.split(' ').map(px);
  const size = px(t.style.fontSize);
  const ls = lines(t);
  return {pad: pad, size: size, lines: ls, width: Math.max.apply(null, ls.map(function (l) { return l.length; })) * 0.62 * size, height: ls.length * 1.1 * size};
})));
"""
    stand_in = """
const t = get('txt');
t.getBoundingClientRect = function () {
  const fs = px(t.style.fontSize);
  const ls = lines(t);
  return {width: Math.max.apply(null, ls.map(function (l) { return l.length; })) * 0.62 * fs, height: ls.length * 1.1 * fs};
};
"""
    cases = [[b, text, mark] for b in BANDS for text in ("Go", "Name every dollar", "Review every single week") for mark in ("underline", "circle", "arrow", "cross", "strike", "none")]
    for (band, text, mark), got in zip(cases, run_page(tmp_path, "mark", stand_in + setup, cases)):
        if "error" in got:
            assert got["error"] == "mark_does_not_fit", (band, text, mark, got)      # a refusal with a clear code, never a drawing across the band
            continue
        top, right, bottom, left = got["pad"]
        assert got["height"] + top + bottom <= band * 0.86 + 1e-6, (band, text, mark, got)
        assert got["width"] + left + right <= 950 + 1e-6, (band, text, mark, got)
    assert refused_never(run_page, tmp_path, stand_in + setup, cases)


def refused_never(run, tmp_path, program_setup, cases) -> bool:
    """No band from the Add-an-animation minimum (80 px) up is refused for any of the texts: the fallbacks always find a fit there."""
    got = run(tmp_path, "mark", program_setup, cases)
    return not any("error" in g for g in got)


def test_the_sticker_and_nametag_pages_state_their_numbers():
    sticker, nametag = page_script("sticker"), page_script("nametag")
    assert "left: { x: 150, tilt: -8 }" in sticker and "center: { x: 540, tilt: 0 }" in sticker and "right: { x: 930, tilt: 8 }" in sticker
    assert "easeOutBack(clamp(t / 0.3), 1.7)" in sticker and "0.4 + 0.6 *" in sticker and "const SIZE = 220" in sticker
    assert "NAME_PX = 52, ROLE_PX = 34, MAX_TEXT = 900" in nametag and "BOTTOM_GAP = 24" in nametag and "left:60px" in page_of("nametag")
    assert "clamp(t / 0.3)" in nametag and "clamp((data.duration - t) / 0.25)" in nametag and "-40 *" in nametag
    assert "var(--c-bg)" in page_of("nametag") and "font-weight:var(--weight-display)" in page_of("nametag")


def test_a_review_entry_already_in_the_vocabulary_must_equal_the_merged_one(tmp_path):
    merged = json.loads(json.dumps(VOCAB))
    path = tmp_path / "v.json"
    path.write_text(json.dumps(merged), encoding="utf-8")
    assert load_vocabulary(str(path))["presets"]["mark"] == VOCAB["presets"]["mark"]            # equal: read again
    changed = json.loads(json.dumps(VOCAB))
    changed["presets"]["mark"]["summary"] = "something else"
    path.write_text(json.dumps(changed), encoding="utf-8")
    assert refused(load_vocabulary, str(path)).code == "vocabulary_clash"                       # marked review_only but not equal
    unmarked = json.loads(json.dumps(VOCAB))
    del unmarked["presets"]["sticker"]["review_only"]
    path.write_text(json.dumps(unmarked), encoding="utf-8")
    assert refused(load_vocabulary, str(path)).code == "vocabulary_clash"                       # the vocabulary's own preset of that name


# ---------------------------------------------------------------- focus_card (video P4b): a review-only layout, drawn in the frame band

def test_focus_card_is_merged_review_only_a_layout_with_a_picture_slot_and_the_choices_of_the_pick(catalogue):
    spec = VOCAB["presets"]["focus_card"]
    assert spec["review_only"] is True and review_only(VOCAB, "focus_card") and spec["kind"] == "layout" and spec["main"] == "label"
    assert _vocab.slot_params(VOCAB, "focus_card") == ["asset"] and spec["params"]["asset"] == {"type": "image", "required": True}
    assert spec["params"]["stamp"] == {"type": "choice", "values": ["none", "x", "check"], "default": "none"}
    assert "backdrop" not in spec["params"]          # the card draws over the sharp shot (2026-11-28)
    shared = json.loads(K.VOCABULARY.read_text(encoding="utf-8"))
    assert "focus_card" not in shared["presets"]
    block = catalogue["blocks"]["oh:focus-card"]
    assert block["kind"] == "layout" and block["band"] == "frame" and block["may_cross_face"] is True and block["preset"] == "focus_card"
    assert block["params"] == DATA["review_presets"]["focus_card"]["params"] == spec["params"]
    assert catalogue["engines"]["ffmpeg"]["presets"]["focus_card"] == "oh:focus-card"
    assert _blocks.resolve(catalogue, "ffmpeg", "focus_card", None, "beats.b1")["name"] == "oh:focus-card"


def test_a_script_naming_focus_card_is_refused_and_the_skills_checker_does_not_know_it():
    err = refused(_align.read_script, SCRIPT_TEMPLATE % ("Name every dollar", "focus_card", "stamp: x"), VOCAB)
    assert err.code == "preset_review_only" and err.field == "beat1"
    shared = load_vocabulary(str(K.VOCABULARY))
    assert shared["presets"]["focus_card"]["review_only"] is True           # merged here; the shared file itself, which the skill's checker reads, has no such name
    assert "focus_card" not in json.loads(K.VOCABULARY.read_text(encoding="utf-8"))["presets"]


def test_the_focus_cards_choices_are_checked_by_the_vocabulary():
    assert _vocab.check_params(VOCAB, "focus_card", {"asset": "a1", "stamp": "check", "label": "Before"})["stamp"] == "check"
    assert refused(_vocab.check_params, VOCAB, "focus_card", {"asset": "a1", "stamp": "cross"}).code == "bad_choice"
    assert refused(_vocab.check_params, VOCAB, "focus_card", {"asset": "a1", "backdrop": "glass"}).code == "undeclared_param"
    assert refused(_vocab.check_params, VOCAB, "focus_card", {"stamp": "x"}).code == "missing_param"


# ---------------------------------------------------------------- P4c: `cross` and `strike` on the mark, `cross` on the sticker

def test_the_mark_values_and_the_pages_hold_the_registrys_constants():
    assert VOCAB["presets"]["mark"]["params"]["mark"]["values"] == ["underline", "circle", "arrow", "cross", "strike", "none"]
    assert VOCAB["presets"]["mark"]["params"]["replace"] == {"type": "text", "max": 24} == {"type": "text", "max": VOCAB["presets"]["mark"]["params"]["text"]["max"]}          # the replacement is capped like `text`
    # strikethrough-replace at its 58 px type: a 6 px bar (0.103448 em), 18 px between the words (0.310345 em), the replacement rising 14 px (0.241379 em), #ef4444, weight 900, -0.04 em
    assert ("const STRIKE = { size: 118, pop: 0.22, back: 1.6, delay: 0.25, wipe: 0.28, replace_at: 0.24, replace_in: 0.3, stroke_em: 0.103448, rise_em: 0.241379, gap_em: 0.310345, "
            "weight: 900, spacing_em: -0.04, color: '#ef4444', padx_em: 0.34, pady_em: 0.64 };") in page_of("mark")
    assert round(6 / 58, 6) == 0.103448 and round(18 / 58, 6) == 0.310345 and round(14 / 58, 6) == 0.241379


def test_the_sticker_check_and_cross_hold_the_registrys_constants():
    page = page_of("sticker")
    # success-check: an 82 px box and 64-unit mark, ring 0.28, stroke 5, dash 36, pop 0.34 s back.out(1.8) from 0.72 scale, -18 degrees and 7 px of blur, the tick drawn over 0.42 s from 0.12 s;
    # one source for the sticker and the picture card's stamp: `success_check` of renderer-presets.json, read from the page data
    sc = DATA["success_check"]
    assert {k: sc[k] for k in ("box", "mark", "ring", "stroke", "dash", "pop", "back", "pop_from", "spin", "blur", "draw_at", "draw", "arm")} == {
        "box": 82, "mark": 64, "ring": 0.28, "stroke": 5, "dash": 36, "pop": 0.34, "back": 1.8, "pop_from": 0.72, "spin": -18, "blur": 7, "draw_at": 0.12, "draw": 0.42, "arm": 11.5}
    assert sc["green"] == {"halo": "#dcfce7", "ink": "#16a34a"} and sc["red"] == {"halo": "#fee2e2", "ink": "#FF3B30"}
    assert "const PLACE = { size: 220, cross_size: 420, cross_cx: 540, cross_cy: 820, exit: 0.22, shrink: 0.65 };" in page and "data.success_check" in page
    assert "M20 33.5l8 8L45 23" in page and "#16a34a" not in page
    assert _vocab.check_params(VOCAB, "sticker", {"glyph": "cross"}) == {"glyph": "cross"} and _vocab.check_params(VOCAB, "sticker", {"glyph": "check"}) == {"glyph": "check"}
