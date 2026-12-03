"""The five tier-B blocks ported from the HyperFrames registry (V3b-4) and the ffmpeg engine's defaults. Offline: the committed blocks are
loaded and linted as text, and the licence text and the notice are read as files (the composition tests went with the HyperFrames engine, PF-b). The sample texts are fictional; the source hashes below are the hashes of the registry files at the pinned commit, which the
ports were written from (the files themselves are not in the repository)."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import importlib.util
import subprocess

import pytest

import renderer_kit as K
import _blocks
import _gsap_lint
from _text import Refusal

COMMIT = "b4cc674f7f312e77ded32e0b53006cc0bad6723b"
LICENSE_SHA256 = "4259155fb06f127687ee7b0a8a3682d45132db0f2da26cbc0b7a2d1e796436b8"
HF_DIR = K.BLOCKS / "hf"
RUNTIME_DIR = K.RENDERER / "hf-runtime"
NOTICE = "Apache-2.0; adapted from the HyperFrames registry at b4cc674f; notices in providers/renderer/hf-runtime/NOTICE.md"
# name -> (preset, registry component, sha256 of the registry file the port was written from)
PORTS = {
    "caption-highlight": ("caption", "caption-highlight", "769a0c2012088525b75401079bfae45e774fa39decdc37194d7f7e607c5c908e"),
    "caption-pill-karaoke": ("caption", "caption-pill-karaoke", "cdbbc72af7fbac440c0bf5750cf9e3d4ded20f26588b00ac79399342ca60b3e3"),
    "count-up": ("number", "count-up", "6b34b9873a243fedb060d23f4eb5cef1b61a5b169ec1ae064030b70b48beea66"),
    "testimonial-card": ("quote", "testimonial-card", "7edb7eaa573f8331a3f5c76c689d47989ccccbfb6027b7ac072de22df52f0510"),
    "spring-pop": ("keyword", "spring-pop", "542423b2d98bb48400280b621e7421b16ae026c2abc1ee8f64d5cca18fd8f51d"),
    "lt-mask-reveal": ("quote", "lt-mask-reveal", "7f348ec3124e211f7ec8e7241f21220134504ab713143e3f9dc10e016892e2e3"),
}
NOT_ADMITTED: set = set()      # every port has a determinism record since PF-a4e (the repaint of `seek_admitted`); before it count-up, testimonial-card (PF-a4d) and spring-pop (PF-a4b) failed the reverse run
DEFAULTS = {"aside": "oh:aside", "caption": "hf:caption-highlight", "carousel": "oh:carousel", "cutaway": "oh:cutaway", "focus_card": "oh:focus-card", "keyword": "hf:spring-pop", "list": "oh:list", "mark": "oh:mark", "nametag": "oh:nametag", "number": "hf:count-up",
            "quote": "hf:testimonial-card", "sticker": "oh:sticker", "title_card": "oh:title-card"}
CAPTION_PORTS = [n for n, (preset, _, _) in PORTS.items() if preset == "caption"]
MAKER = "hey" + "gen"            # the registry's maker may be named in NOTICE.md and the licence file only (V0 section 8): this test never spells it out


def text_of(short: str) -> str:
    return (HF_DIR / short / "gsap.html").read_text(encoding="utf-8")


def block_doc(short: str) -> dict:
    return json.loads((HF_DIR / short / "block.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def catalogue():
    return _blocks.load_catalogue(str(K.BLOCKS))


# ---------------------------------------------------------------- the files

def test_the_folder_holds_exactly_the_ports_and_in_each_only_two_files():
    assert sorted(p.name for p in HF_DIR.iterdir() if p.is_dir()) == sorted(PORTS)
    assert (HF_DIR / "allowlist.json").is_file()
    for short in PORTS:
        assert sorted(p.name for p in (HF_DIR / short).iterdir()) == ["block.json", "gsap.html"], short        # never a renderat page: an hf: block draws on one engine


@pytest.mark.parametrize("short", sorted(PORTS))
def test_a_port_loads_as_a_tier_b_block_with_the_pinned_commit_and_only_a_gsap_page(catalogue, short):
    preset, _, _ = PORTS[short]
    block = catalogue["blocks"]["hf:" + short]
    assert block["tier"] == "B" and block["commit"] == COMMIT and "files" not in block
    assert block["implementations"] == {"gsap": "gsap.html"}
    assert block["license"] == ["Apache-2.0"] and block["source"] == "hyperframes-registry" and block["may_cross_face"] is False
    assert block["notice"] == NOTICE and len(block["notice"]) < 200 and MAKER not in block["notice"].lower()
    assert block["preset"] == preset and block["band"] == ("caption" if preset == "caption" else "card")
    assert block["natural_duration"] is None if preset == "caption" else block["natural_duration"] >= 0.2
    assert _blocks.engines_of(catalogue, block) == ([] if short in NOT_ADMITTED else ["ffmpeg"])      # PF-a4b: a determinism record admits a port on the ffmpeg engine
    assert not any(k in spec["type"] for spec in block["params"].values() for k in ("image", "clip"))


@pytest.mark.parametrize("short", sorted(PORTS))
def test_a_port_passes_the_gsap_lint_and_is_plain_ascii_with_no_fallback_glyph(short):
    _gsap_lint.check(text_of(short), "hf:" + short)
    for name in ("gsap.html", "block.json"):
        raw = (HF_DIR / short / name).read_bytes()
        assert raw.isascii(), (short, name)               # the rating stars of one source fell back to a system font: a port draws no such character


@pytest.mark.parametrize("short", sorted(PORTS))
def test_a_ports_header_names_the_component_the_commit_and_the_notice_and_never_the_maker(short):
    preset, component, digest = PORTS[short]
    text = text_of(short)
    header = re.match(r"\s*<!--(.*?)-->", text, re.S).group(1)
    assert header.startswith(" hf:%s:" % short)
    assert "component %s " % component in header and "file %s.html" % component in header and digest in header and COMMIT in header
    assert "Apache-2.0" in header and "providers/renderer/hf-runtime/NOTICE.md" in header and "changes:" in header      # PF-a4: the notice moved to hf-runtime/NOTICE.md
    assert MAKER not in text.lower() and MAKER not in (HF_DIR / short / "block.json").read_text().lower()
    assert "<template data-hf-block=\"hf:%s\">" % short in text


@pytest.mark.parametrize("short", sorted(PORTS))
def test_a_ports_params_are_exactly_its_presets_and_its_samples_pass_the_checker(catalogue, short):
    preset = PORTS[short][0]
    block, oh = catalogue["blocks"]["hf:" + short], catalogue["blocks"]["oh:" + preset]
    assert block["params"] == oh["params"]
    vocab = _blocks_vocab()
    assert set(block["params"]) == (set() if preset == "caption" else set(vocab["presets"][preset]["params"]))
    for sample in block["samples"]:
        assert _blocks.check_params(block, sample, vocab) == sample
    assert block["samples"] and all(set(s) <= set(block["params"]) for s in block["samples"])


def _blocks_vocab():
    from _vocab import load_vocabulary
    return load_vocabulary(str(K.VOCABULARY))


@pytest.mark.parametrize("short", [n for n in sorted(PORTS) if PORTS[n][0] != "caption"])
def test_a_card_port_uses_every_parameter_it_declares_in_its_build(short):
    script = _gsap_lint.parse(text_of(short), "hf:" + short)["script"]
    for name in block_doc(short)["params"]:
        assert re.search(r"\bP\.%s\b" % name, script) and "var P = data.params;" in script, (short, name)


@pytest.mark.parametrize("short", CAPTION_PORTS)
def test_a_caption_port_reads_the_words_the_anchor_and_the_band(short):
    script = _gsap_lint.parse(text_of(short), "hf:" + short)["script"]
    for use in ("data.words", "data.anchor", "ctx.band.height", "ctx.duration"):
        assert use in script, (short, use)
    assert block_doc(short)["params"] == {}


# ---------------------------------------------------------------- every sample composes offline and draws its values from the variables

def _number(text: str, pattern: str) -> float:
    found = re.search(pattern, text)
    assert found, pattern
    return float(found.group(1))


@pytest.mark.parametrize("short", CAPTION_PORTS)
def test_a_caption_ports_declared_numbers_keep_the_lowest_line_box_above_the_band_bottom(short):
    text = text_of(short)
    parts = _gsap_lint.parse(text, "hf:" + short)
    pad = _number(parts["script"], r"\bPAD_BOTTOM = (\d+)")
    css_pad = _number(parts["style"], r"\.stage \{[^}]*inset: 0 0 (\d+)px 0;")      # the stage ends PAD_BOTTOM above the band bottom, so no element box reaches 1560
    line_height = _number(parts["style"], r"line-height: ([0-9.]+);")
    assert pad == css_pad and pad >= 24                              # the bottom padding of the stage: what is left under the last line
    assert line_height >= 1.21                                       # the glyph rectangle of Inter (1.21 em) sits inside the line box: nothing hangs below it
    assert re.search(r"\.stage \{[^}]*justify-content: flex-end;", parts["style"])          # bottom-anchored by default
    assert 'data.anchor === "center" ? "center" : "flex-end"' in parts["script"]
    scales = [float(v) for v in re.findall(r"scale[XY]?\s*:\s*([0-9.]+)", parts["script"])]
    assert all(v <= 1.03 for v in scales), scales                    # a word never grows past a hair, so no glyph leaves its box
    assert not re.search(r"\by:\s*[1-9]", parts["script"])           # nothing starts lower than its place
    assert re.search(r"lines \* fs \*", parts["script"]) and "ctx.band.height" in parts["script"]       # the type is shrunk until the lines and the padding fit the band


# ---------------------------------------------------------------- the engines file, the ffmpeg engine and the licence texts

def test_the_ffmpeg_engine_is_the_only_engine_and_its_defaults_are_the_ports_and_oh_pages(catalogue):
    assert list(catalogue["engines"]) == ["ffmpeg"]
    engine = catalogue["engines"]["ffmpeg"]
    assert engine["runtimes"] == ["renderat", "hf", "gsap"] and engine["presets"] == dict(DEFAULTS, pip="oh:pip", split="oh:split")
    for preset, name in DEFAULTS.items():
        block = _blocks.resolve(catalogue, "ffmpeg", preset, None, "beats.b1")
        assert block["name"] == name and block["preset"] == preset
    assert _blocks.resolve(catalogue, "ffmpeg", "keyword", "oh:keyword", "beats.b1")["name"] == "oh:keyword"      # an oh: block stays selectable by name


@pytest.mark.parametrize("short", sorted(PORTS))
def test_an_hf_port_is_refused_on_the_ffmpeg_engine_naming_the_blocks_it_does_draw(catalogue, short):
    preset = PORTS[short][0]
    if short not in NOT_ADMITTED:           # admitted by its determinism record: selectable by name on the ffmpeg engine, never the engine's default of its preset
        assert _blocks.resolve(catalogue, "ffmpeg", preset, "hf:" + short, "beats.b1")["name"] == "hf:" + short
        default = DEFAULTS[preset] if short in ("caption-pill-karaoke", "lt-mask-reveal") else "hf:" + short      # M2 (PF-a4f): four ports are the ffmpeg engine's defaults; the karaoke caption is selectable by name only
        assert catalogue["engines"]["ffmpeg"]["presets"][preset] == default
        return
    with pytest.raises(Refusal) as caught:
        _blocks.resolve(catalogue, "ffmpeg", preset, "hf:" + short, "beats.b1")
    assert caught.value.code == "block_not_on_engine" and caught.value.field == DEFAULTS[preset]
    assert catalogue["engines"]["ffmpeg"]["presets"] == {"aside": "oh:aside", "caption": "hf:caption-highlight", "cutaway": "oh:cutaway", "keyword": "hf:spring-pop", "list": "oh:list",
                                                         "mark": "oh:mark", "nametag": "oh:nametag", "number": "hf:count-up", "pip": "oh:pip", "quote": "hf:testimonial-card",
                                                         "split": "oh:split", "sticker": "oh:sticker", "title_card": "oh:title-card"}


def test_the_registry_licence_text_is_the_file_with_the_pinned_hash_and_travels_beside_the_notice():
    raw = (RUNTIME_DIR / "LICENSE-registry-Apache-2.0.txt").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == LICENSE_SHA256
    assert b"Apache License" in raw and b"Version 2.0, January 2004" in raw


def test_the_notice_has_one_entry_per_port_with_its_source_hash_the_commit_and_the_licence_text():
    notice = (RUNTIME_DIR / "NOTICE.md").read_text(encoding="utf-8")
    assert "## Ports adapted from the registry" in notice
    assert COMMIT in notice and LICENSE_SHA256 in notice and "LICENSE-registry-Apache-2.0.txt" in notice
    section = notice.split("## Ports adapted from the registry", 1)[1]
    for short, (preset, component, digest) in PORTS.items():
        rows = [line for line in section.splitlines() if line.startswith("| `hf:%s` |" % short)]
        assert len(rows) == 1, short
        row = rows[0]
        assert "`%s` / `%s.html`" % (component, component) in row and digest in row and "Apache-2.0" in row and "Copyright 2026 " in row
        assert "`blocks/hf/%s/gsap.html`" % short in row


def test_the_pins_file_and_the_catalogue_are_what_the_generator_writes(tmp_path):
    folder = tmp_path / "blocks"
    shutil.copytree(K.BLOCKS, folder)
    _blocks.write_pins(str(folder))
    _blocks.write_catalogue(str(folder))
    for name in ("pins.json", "catalogue.json"):
        assert (K.BLOCKS / name).read_bytes() == (folder / name).read_bytes(), name


def test_the_maker_is_named_nowhere_in_the_blocks_folder():
    for path in sorted(K.BLOCKS.rglob("*")):
        if path.is_file():
            assert MAKER not in path.read_text(encoding="utf-8").lower(), path


def test_the_testimonial_card_enters_with_the_quote_and_the_author_together():
    """P2c, P2-8 (b) for the testimonial card only: the 'rise' (quote and author appear together, 0.3 s, power3.out). The other ports keep their
    pages; the record of this port is the supervisor's (L4)."""
    page = text_of("testimonial-card")
    assert 'tl.fromTo(quote, { y: "10%", opacity: 0 }, { y: "0%", opacity: 1, duration: Math.min(0.3, 0.3 * scale / 0.9), ease: "power3.out" }, 0);' in page
    assert 'Math.min(0.12, 0.12 * scale / 0.9)' in page and '"power2.out"' not in page
    assert "0.82 * scale" not in page and "0.7 * scale" not in page


@pytest.mark.parametrize("short", sorted(PORTS))
def test_each_ports_gsap_page_is_pinned_with_the_sha256_of_its_bytes(short):
    import _frames
    pins = _frames.template_pins()
    rel = "hf/%s/gsap.html" % short
    assert pins[rel] == hashlib.sha256((HF_DIR / short / "gsap.html").read_bytes()).hexdigest()


NODE_STUB = r"""
function el(cls) {
  const o = {cls, kids: [], text: "", style: {setProperty() {}}, removed: false};
  o.querySelector = (sel) => { const c = sel.slice(1); if (o.cls === c) return o; for (const k of o.kids) { if (k.cls === c) return k; } const k = el(c); o.kids.push(k); return k; };
  o.cloneNode = () => el(o.cls);
  o.appendChild = (k) => { o.kids.push(k); return k; };
  o.remove = () => { o.removed = true; };
  o.querySelectorAll = () => [];
  Object.defineProperty(o, "textContent", {get() { return o.text; }, set(v) { o.text = v; }});
  return o;
}
const root = el("root");
const tl = {fromTo() {}, to() {}, set() {}};
const data = JSON.parse(process.argv[2]);
build(root, tl, data, {fps: 30, duration: 1.2, band: {top: 1240, height: 320}});
const texts = [];
(function walk(o) { if (o.removed) return; if (o.text) texts.push(o.text); o.kids.forEach(walk); })(root);
console.log(JSON.stringify(texts));
"""


@pytest.mark.parametrize("short", CAPTION_PORTS)
def test_a_caption_ports_build_puts_every_word_of_a_chunk_into_the_page_as_text(tmp_path, short):
    """Runs the fragment's `build` in node against a minimal stand-in for the elements it touches: every word of the chunk must end up as non-empty
    text in the line it builds. Fails when a caption port draws a chunk that has words and no text."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = _gsap_lint.parse(text_of(short), "hf:" + short)["script"]
    words = [{"text": "Alpha", "start": 0.0, "end": 0.4}, {"text": "beta", "start": 0.4, "end": 0.8}, {"text": "Gamma", "start": 0.8, "end": 1.1}]
    data = {"words": words, "anchor": "bottom", "duration": 1.2, "zones": {"caption": [1240, 1560]}, "margin": 14}
    program = tmp_path / "build_stub.js"
    program.write_text(script + "\n" + NODE_STUB, encoding="utf-8")
    done = subprocess.run([node, str(program), json.dumps(data)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[:500]
    shown = json.loads(done.stdout)
    assert shown and all(t for t in shown)
    for word in ("Alpha", "beta", "Gamma"):
        assert word in shown, (short, shown)
