"""Parity of the director's offline checker with the runtime it promises for.

A proposal that passes `skills/mkt-video-animations/scripts/check_edit.py` must be accepted by `runtime/captions.py` (`apply_edits`, called as
`runtime/ops_media_edit.py` calls it) and, for the transitions, by the renderer's `_edl.check_transitions`. Every crafted refusal of the checker must also be refused
by the side that draws or applies it. Offline: no model, no container, no network. The test sits outside the skill's content hash on purpose: it reads the runtime."""
import copy
import importlib.util
import json
import sys
import unicodedata
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "mkt-video-animations"
FILES = SKILL / "evals" / "files"
VOCAB = json.loads((SKILL / "references" / "vocabulary.json").read_text(encoding="utf-8"))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


check_edit = load("director_check_edit_under_parity", SKILL / "scripts" / "check_edit.py")
captions = load("director_captions_under_parity", ROOT / "runtime" / "captions.py")


RENDERER = ROOT / "providers" / "renderer"
_RENDERER = {}


def renderer():
    """The renderer's own modules, loaded by path: `_edl` (the transitions), `_blocks` (the parameters of a block) and `_vocab` (the presets they are checked against)."""
    if not _RENDERER:
        sys.path.insert(0, str(RENDERER))
        try:
            for name in ("_edl", "_blocks", "_vocab"):
                _RENDERER[name] = load(name, RENDERER / f"{name}.py")
            _RENDERER["catalogue"] = _RENDERER["_blocks"].load_catalogue()
            _RENDERER["vocab"] = _RENDERER["_vocab"].load_vocabulary(str(ROOT / "shared" / "references" / "video-presets.json"))
        finally:
            sys.path.remove(str(RENDERER))
    return _RENDERER


@pytest.fixture(scope="module")
def edl():
    return renderer()["_edl"]


POST = """# Post: parity

## Script

```script
hook_type: result
title: parity

beat: 1
role: hook
line: one
on-screen: 3x mais rapido
preset: keyword

beat: 2
role: setup
line: two

beat: 3
role: proof
line: three
preset: cutaway

beat: 4
role: proof
line: four
preset: number
value: 20
```
"""
LIBRARY = {"whoosh-soft": "sfx", "bed-calm": "music"}
FONTS = {"sans-ui": 500, "mono-code": 400}


def recording(name):
    return json.loads((FILES / name / ".workbench-local/video/recording/transcript.json").read_text(encoding="utf-8")), \
        json.loads((FILES / name / ".workbench-local/video/recording/prosody.json").read_text(encoding="utf-8"))


def stub_animate(block, params, where):
    """`runtime/media_animation.py`'s checker with the renderer's own `_blocks.check_params` (the `block-params` verb) behind it: the catalogue's declaration of the block,
    the presets of `shared/references/video-presets.json`, a picture parameter never typed and shown to the renderer as a slot id, a text brought to NFC and stripped, and a value
    the renderer would clean refused. A refusal of the renderer is a CaptionError with its code."""
    r = renderer()
    entry = r["catalogue"]["blocks"].get(block)
    if entry is None or block not in VOCAB["addable"]:
        raise captions.CaptionError("unknown_block", f"{where}.block")
    pictures = [n for n, spec in entry["params"].items() if spec["type"] in ("image", "clip") or (isinstance(spec["type"], list) and set(spec["type"]) <= {"image", "clip"})]
    if not isinstance(params, dict) or any(n in params for n in pictures):
        raise captions.CaptionError("bad_params", f"{where}.params")
    cleaned = {k: (unicodedata.normalize("NFC", v).strip() if isinstance(v, str) and (entry["params"].get(k) or {}).get("type") == "text" else v) for k, v in params.items()}
    shown = dict(cleaned, **{n: "a1" for n in pictures})
    try:
        clean = r["_blocks"].check_params(entry, shown, r["vocab"], "params")
    except Exception as e:      # the renderer's Refusal: its code is what the runtime would report
        raise captions.CaptionError(getattr(e, "code", "block_check_failed"), f"{where}.params") from None
    if clean != shown:
        raise captions.CaptionError("text_not_clean", f"{where}.params")
    found = {"block": block, "preset": entry["preset"], "params": cleaned}
    if pictures:
        found["asset_param"], found["pic_kind"] = pictures[0], entry["kind"]
        if pictures[1:]:
            found["more_params"] = list(pictures[1:])
    return found


def checker_says(proposal, transcript, post=POST, library=True, fonts=True):
    check = check_edit.Check(VOCAB, transcript, check_edit.parse_script(post), dict(LIBRARY) if library else None, set(FONTS) if fonts else None)
    check.run(copy.deepcopy(proposal))
    return not check.errors, sorted({e["code"] for e in check.errors})


def runtime_says(proposal, transcript, edl_module, post=POST, library=True, fonts=True):
    """(True, None) when `captions.apply_edits` takes the edits and the renderer's check takes the transitions they leave, else (False, the refusal's code)."""
    beats = check_edit.parse_script(post)
    edits = [{k: v for k, v in e.items() if k != "why"} for e in proposal["edits"]]
    review = captions.new_review()
    try:
        _, out, _ = captions.apply_edits(
            captions.start_edited(transcript), review, edits, revision=review["revision"], proposals={}, beats={b["beat"] for b in beats if b["preset"]}, slots=set(),
            animate=stub_animate, caption_blocks=set(VOCAB["caption_blocks"]), zoom_defaults={"factor": VOCAB["zoom"]["factor"], "push_in": VOCAB["zoom"]["push_in"]},
            font_ids=dict(FONTS) if fonts else None, audio_items=dict(LIBRARY) if library else None, looks=set(VOCAB["looks"]["ids"]))
    except captions.CaptionError as e:
        return False, e.code
    ids = {b["beat"]: f"b{b['beat']}" for b in beats if b["preset"]}
    presets = {f"b{b['beat']}": b["preset"] for b in beats if b["preset"]}
    for a in out["animations"]:
        ids[captions.ANIMATION_BEAT_BASE + int(a["id"][1:])] = a["id"]
        presets[a["id"]] = a["preset"]
    rows = [dict({"id": t["id"], "kind": t["kind"]}, **({"word": t["word"]} if "word" in t else {"beat": ids[t["beat"]]})) for t in out["transitions"]]
    try:
        edl_module.check_transitions(rows, set(range(len(transcript["words"]))), presets)
    except Exception as e:      # the renderer's own refusal: its code is the message's first word
        return False, getattr(e, "code", type(e).__name__)
    return True, None


def edit_list(*edits):
    return {"version": 1, "edits": list(edits), "gaps": [], "assumptions": []}


def zoom(): return {"op": "zoom", "mode": "alternate", "why": "x"}
def caption(): return {"op": "caption", "block": "oh:caption", "position": "bottom", "why": "x"}
def keyword(frm, to, text="x"): return {"op": "animation", "block": "oh:keyword", "params": {"text": text}, "word_from": frm, "word_to": to, "why": "x"}
def cutaway(frm, to): return {"op": "animation", "block": "oh:cutaway", "params": {}, "word_from": frm, "word_to": to, "show": "the sheet", "why": "x"}
def number(frm, to): return {"op": "animation", "block": "oh:number", "params": {"value": "3", "label": "mais rapido"}, "word_from": frm, "word_to": to, "why": "x"}


def good_from(name):
    """A proposal for a case recording: a caption and a zoom, a card on the first emphasised word, a transition into it, a punch-in, a sound on the card, a look on the whole video and another on the card's words."""
    transcript, prosody = recording(name)
    emphasised = [r["i"] for r in prosody["words"] if r["emphasis"]]
    k = emphasised[0]
    word = transcript["words"][k]["text"].strip(".,!?;:")
    return transcript, edit_list(zoom(), caption(), keyword(k, k + 1, word), {"op": "transition", "kind": "glitch", "word": k, "why": "x"},
                                 {"op": "effect", "kind": "punch", "word_from": emphasised[-1], "word_to": min(emphasised[-1] + 3, len(transcript["words"]) - 1), "why": "x"},
                                 {"op": "audio_sfx_add", "id": "s1", "item": "whoosh-soft", "word": k, "why": "x"},
                                 {"op": "audio_bed", "item": "bed-calm", "gain_db": -18, "why": "x"},
                                 {"op": "grade", "look": "warm-daylight", "why": "x"}, {"op": "grade", "look": "cool-teal", "word_from": k, "word_to": k + 1, "why": "x"})


@pytest.mark.parametrize("name", ["rec-planilha", "rec-pendentes", "rec-mentor"])
def test_a_proposal_for_each_case_recording_passes_both_sides(name, edl):
    transcript, proposal = good_from(name)
    ok, codes = checker_says(proposal, transcript)
    assert ok, codes
    assert runtime_says(proposal, transcript, edl) == (True, None)


def test_the_case_fixtures_draft_is_refused_by_the_checker():
    """The draft of case 6 puts a glitch between two takes: the runtime would take it, the checker (stricter by design) refuses it."""
    transcript, _ = recording("rec-planilha")
    draft = json.loads((FILES / "draft-planilha/.workbench-local/video/edit-proposal.json").read_text(encoding="utf-8"))
    post = (FILES / "post-planilha-fast/docs/marketing/content/2028-03-06-planilha.md").read_text(encoding="utf-8")
    ok, codes = checker_says(draft, transcript, post)
    assert not ok and "transition_not_at_insert" in codes


def crafted():
    """(label, edits, kwargs, the side that must refuse): `captions` (apply_edits) or `renderer` (check_transitions)."""
    return [
        ("a: overlay on a beat with no preset", edit_list({"op": "overlay", "beat": 2, "dropped": True, "why": "x"}), {}, "captions"),
        ("a: anchor on a beat with no preset", edit_list({"op": "anchor", "beat": 2, "word_from": 3, "word_to": 5, "why": "x"}), {}, "captions"),
        ("a: sound on a beat with no preset", edit_list({"op": "audio_sfx_add", "id": "s1", "item": "whoosh-soft", "beat": 2, "why": "x"}), {}, "captions"),
        ("a: transition on a beat with no preset", edit_list({"op": "transition", "kind": "glitch", "beat": 2, "why": "x"}), {}, "captions"),
        ("a: anchor on an animation's beat", edit_list(keyword(3, 4), {"op": "anchor", "beat": 1001, "word_from": 3, "word_to": 5, "why": "x"}), {}, "captions"),
        ("b: transition before its animation", edit_list({"op": "transition", "kind": "glitch", "beat": 1001, "why": "x"}, keyword(3, 4)), {}, "captions"),
        ("b: sound before its animation", edit_list({"op": "audio_sfx_add", "id": "s1", "item": "whoosh-soft", "beat": 1001, "why": "x"}, keyword(3, 4)), {}, "captions"),
        ("b: the second animation's beat before it", edit_list(keyword(3, 4), {"op": "transition", "kind": "dip", "beat": 1002, "why": "x"}, keyword(8, 9)), {}, "captions"),
        ("c: a font with no allow-list", edit_list({"op": "font", "role": "text", "id": "sans-ui", "why": "x"}), {"fonts": False}, "captions"),
        ("c: a font not on the allow-list", edit_list({"op": "font", "role": "text", "id": "made-up", "why": "x"}), {}, "captions"),
        ("d: slide on a script beat that is not a cutaway", edit_list({"op": "transition", "kind": "slide", "beat": 1, "why": "x"}), {}, "renderer"),
        ("d: zoom on a number card", edit_list(number(3, 5), {"op": "transition", "kind": "zoom", "beat": 1001, "why": "x"}), {}, "renderer"),
        ("d: slide on a word", edit_list(keyword(3, 4), {"op": "transition", "kind": "slide", "word": 3, "why": "x"}), {}, "captions"),
        ("e: show with a format character", edit_list(dict(cutaway(3, 5), show="the\u200bsheet")), {}, "captions"),
        ("e: show with a control character", edit_list(dict(cutaway(3, 5), show="the\x07sheet")), {}, "captions"),
        ("e: show with a line separator", edit_list(dict(cutaway(3, 5), show="the\u2028sheet")), {}, "captions"),
        ("g: a zero-width space in a label", edit_list(dict(number(3, 5), params={"value": "3", "label": "mais\u200b rapido"})), {}, "captions"),
        ("g: a tab in a text", edit_list(dict(keyword(3, 4), params={"text": "a\tb"})), {}, "captions"),
        ("g: a newline in a label", edit_list(dict(number(3, 5), params={"value": "3", "label": "mais\nrapido"})), {}, "captions"),
        ("g: a bidi control in a text", edit_list(dict(keyword(3, 4), params={"text": "ab\u202ecd"})), {}, "captions"),
        ("h: a look the vocabulary lacks", edit_list({"op": "grade", "look": "made-up", "why": "x"}), {}, "captions"),
        ("h: a look that is not a text", edit_list({"op": "grade", "look": 7, "why": "x"}), {}, "captions"),
        ("h: two looks on words that overlap", edit_list({"op": "grade", "look": "cool-teal", "word_from": 3, "word_to": 6, "why": "x"},
                                                       {"op": "grade", "look": "mono-clean", "word_from": 6, "word_to": 8, "why": "x"}), {}, "captions"),
        ("h: a span with one end", edit_list({"op": "grade", "look": "cool-teal", "word_from": 3, "why": "x"}), {}, "captions"),
        ("h: a span past the last word", edit_list({"op": "grade", "look": "cool-teal", "word_from": 3, "word_to": 99999, "why": "x"}), {}, "captions"),
        ("h: a span that runs backwards", edit_list({"op": "grade", "look": "cool-teal", "word_from": 6, "word_to": 3, "why": "x"}), {}, "captions"),
        ("h: a cutaway follows the look of an unknown slot", edit_list({"op": "slot_grade", "slot": "a1", "follow": True, "why": "x"}), {}, "captions"),
        ("h: a follow that is not a bool", edit_list(cutaway(3, 5), {"op": "slot_grade", "slot": "a1", "follow": "yes", "why": "x"}), {}, "captions"),
        ("f: a bed with no library", edit_list({"op": "audio_bed", "item": "bed-calm", "why": "x"}), {"library": False}, "captions"),
        ("f: a sound with no library", edit_list({"op": "audio_sfx_add", "id": "s1", "item": "whoosh-soft", "word": 3, "why": "x"}), {"library": False}, "captions"),
        ("f: an event with no library", edit_list({"op": "audio_event", "event": "card", "item": "whoosh-soft", "why": "x"}), {"library": False}, "captions"),
    ]


@pytest.mark.parametrize("label,proposal,kwargs,side", crafted(), ids=[c[0] for c in crafted()])
def test_every_crafted_refusal_is_refused_by_both_sides(label, proposal, kwargs, side, edl):
    transcript, _ = recording("rec-planilha")
    ok, codes = checker_says(proposal, transcript, **kwargs)
    assert not ok, f"the checker accepted: {label}"
    accepted, code = runtime_says(proposal, transcript, edl, **kwargs)
    assert not accepted, f"the runtime accepted: {label}"
    if side == "renderer":
        assert code == "transition_not_drawable", code
    else:
        assert code is not None


def test_two_looks_for_the_whole_video_are_refused_by_the_checker_and_the_second_replaces_the_first_in_the_runtime(edl):
    """Checker-only, as case 6's draft is: the review takes a second whole-video look as a replacement (the person may change their mind), a proposal that adds two is a mistake."""
    transcript, _ = recording("rec-planilha")
    proposal = edit_list({"op": "grade", "look": "warm-daylight", "why": "x"}, {"op": "grade", "look": "cool-teal", "why": "x"})
    ok, codes = checker_says(proposal, transcript)
    assert not ok and "grade_twice" in codes
    assert runtime_says(proposal, transcript, edl) == (True, None)


def test_a_gap_may_name_a_look_as_its_nearest_and_still_refuses_what_is_neither_a_block_nor_a_look():
    transcript, _ = recording("rec-planilha")
    for nearest, ok in (("cool-teal", True), ("oh:keyword", True), ("made-up", False), (None, True)):
        proposal = dict(edit_list(), gaps=[{"asked": "that filter from a photo app", "nearest": nearest}])
        assert checker_says(proposal, transcript)[0] is ok, nearest


def test_the_words_for_a_look_come_from_its_numbers_and_the_keys_are_the_renderers():
    """The vocabulary's looks are the presets', in order, with the rule of STOP-3 and the same key order as `_lut_grade.KEYS`."""
    sys.path.insert(0, str(RENDERER))
    try:
        keys = load("_lut_grade_under_parity", RENDERER / "_lut_grade.py").KEYS
    finally:
        sys.path.remove(str(RENDERER))
    gen = load("gen_vocabulary_under_parity", SKILL / "scripts" / "gen_vocabulary.py")
    assert tuple(keys) == gen.LOOK_KEYS
    presets = json.loads((RENDERER / "renderer-presets.json").read_text(encoding="utf-8"))["lut_grades"]["looks"]
    assert VOCAB["looks"]["ids"] == list(presets) and len(presets) == 11 and VOCAB["looks"]["max_spans"] == captions.LUT_GRADES_MAX
    assert VOCAB["looks"]["about"] == {k: gen.look_words(v) for k, v in presets.items()}
    assert gen.look_words({"adjust": {"saturation": -1}}) == "black and white" and gen.look_words({"adjust": {"exposure": 0.09}}) == "a light touch"
    assert gen.look_words({"adjust": {"exposure": -0.1, "temperature": 0.1}, "vignette": {"amount": 0.2}}) == "darker, warmer, with a vignette (darker corners)"
    assert gen.look_words({"adjust": {"saturation": -0.5}}) == "less colour"


def test_the_rows_an_accepted_proposal_leaves_pass_the_renderers_check_of_the_looks(edl):
    """`captions.lut_grades_current` over what `apply_edits` made of a proposal that the checker accepted, every look and the whole video, is what `_edl.check_lut_grades` takes."""
    transcript, proposal = good_from("rec-planilha")
    assert checker_says(proposal, transcript)[0]
    edits = [{k: v for k, v in e.items() if k != "why"} for e in proposal["edits"] if e["op"] in ("grade",)]
    for look in VOCAB["looks"]["ids"]:
        edits = [dict(e, look=look) if "word_from" in e else e for e in edits]
        review = captions.new_review()
        edited, review, _ = captions.apply_edits(captions.start_edited(transcript), review, edits, revision=review["revision"], proposals={}, beats=set(), slots=set(),
                                                 animate=stub_animate, caption_blocks=set(), zoom_defaults={}, looks=set(VOCAB["looks"]["ids"]))
        live = set(range(len(edited["words"])))
        rows, lost = captions.lut_grades_current(review, edited, live)
        assert rows and not lost and review["lut_grade"] == "warm-daylight"
        edl.check_lut_grades(rows, live)


def single_edits():
    """Many single edits and small pairs, valid and not, over the beats of POST: the sweep that finds a rule the checker lacks."""
    out = [edit_list(zoom()), edit_list(caption()), edit_list(keyword(3, 4)), edit_list(cutaway(3, 5)), edit_list(number(3, 5))]
    for look in VOCAB["looks"]["ids"]:
        out.append(edit_list({"op": "grade", "look": look, "why": "x"}))
        out.append(edit_list({"op": "grade", "look": look, "word_from": 3, "word_to": 5, "why": "x"}))
        out.append(edit_list(cutaway(3, 5), {"op": "grade", "look": look, "word_from": 3, "word_to": 5, "why": "x"}, {"op": "slot_grade", "slot": "a1", "follow": True, "why": "x"}))
    out += [edit_list({"op": "grade", "look": "cool-teal", "word_from": 3, "word_to": 99999, "why": "x"}), edit_list({"op": "grade", "look": "cool-teal", "word_from": 6, "word_to": 3, "why": "x"}),
            edit_list({"op": "grade", "look": "cool-teal", "word_from": 3, "word_to": 5, "why": "x"}, {"op": "grade", "look": "mono-clean", "word_from": 6, "word_to": 8, "why": "x"}),
            edit_list(cutaway(3, 5), {"op": "slot_grade", "slot": "a1", "follow": False, "why": "x"}), edit_list(cutaway(3, 5), {"op": "slot_grade", "slot": "a2", "follow": True, "why": "x"})]
    for kind in VOCAB["transitions"]["kinds"]:
        for beat in (1, 2, 3, 4, 5, 1001, 1002):
            out.append(edit_list(cutaway(3, 5), {"op": "transition", "kind": kind, "beat": beat, "why": "x"}))
            out.append(edit_list(number(3, 5), {"op": "transition", "kind": kind, "beat": beat, "why": "x"}))
        out.append(edit_list(keyword(3, 4), {"op": "transition", "kind": kind, "word": 3, "why": "x"}))
        out.append(edit_list(keyword(3, 4), {"op": "transition", "kind": kind, "word": 9, "why": "x"}))
    for beat in (1, 2, 3, 4, 5, 1001, 1002):
        out.append(edit_list(cutaway(3, 5), {"op": "overlay", "beat": beat, "dropped": True, "why": "x"}))
        out.append(edit_list(cutaway(3, 5), {"op": "anchor", "beat": beat, "word_from": 8, "word_to": 10, "why": "x"}))
        out.append(edit_list(cutaway(3, 5), {"op": "audio_sfx_add", "id": "s1", "item": "whoosh-soft", "beat": beat, "why": "x"}))
        out.append(edit_list({"op": "overlay", "beat": beat, "dropped": True, "why": "x"}, {"op": "audio_sfx_add", "id": "s1", "item": "whoosh-soft", "beat": beat, "why": "x"}))
    for role in ("display", "text", "mono", "other"):
        for ident in ("sans-ui", "mono-code", "made-up", "Bad Id"):
            for weight in (None, 400, 450):
                out.append(edit_list(dict({"op": "font", "role": role, "id": ident, "why": "x"}, **({} if weight is None else {"weight": weight}))))
    for show in ("the sheet", "ab", "x" * 81, " the sheet", "the sheet ", "a\u200db sheet", "ab\ue000c", "the \u0378 sheet", "ok\u00a0sheet"):
        out.append(edit_list(dict(cutaway(3, 5), show=show)))
    for item, kind in (("whoosh-soft", "sfx"), ("bed-calm", "music"), ("nope", "sfx")):
        out += [edit_list({"op": "audio_bed", "item": item, "why": "x"}), edit_list({"op": "audio_event", "event": "card", "item": item, "why": "x"}),
                edit_list({"op": "audio_sfx_add", "id": "s1", "item": item, "word": 3, "why": "x"})]
    def block(name, params, frm=3, to=4):
        return edit_list({"op": "animation", "block": name, "params": params, "word_from": frm, "word_to": to, "why": "x"})
    for label in ("mais rapido", "a\ue000b", "a\u200bb", "a\tb", "a\nb", "a\u00a0b", "", " ", "x" * 40, "x" * 41, "caf\u00e9"):
        out.append(block("oh:number", {"value": "3", "label": label}))
    for value in ("3", "abc", "3x", "1.5", "1,5", "", "1234567890", "12345678901", "\u0663"):
        out.append(block("oh:number", {"value": value, "label": "x"}))
    for items in ("a | b", "a | b | c | d", "a | b | c | d | e", "a |  | b", "x" * 30, "x" * 31, "a | " + "y" * 31):
        out.append(block("oh:list", {"items": items}))
    for color in ("bg", "accent", "chartreuse", "#ff0000", ""):
        out.append(block("oh:keyword", {"text": "ok", "color": color}))
    for icon in ("check", "star", "made-up", ""):
        out.append(block("oh:keyword", {"text": "ok", "icon": icon}))
    out += [block("oh:keyword", {}), block("oh:keyword", {"text": "ok", "extra": "x"}), block("oh:keyword", {"text": 3}), block("oh:keyword", {"text": "x" * 25}),
            block("oh:sticker", {"glyph": "check"}), block("oh:sticker", {"glyph": "nope"}), block("oh:sticker", {"glyph": "check", "side": "up"}), block("oh:title-card", {"text": "ok", "style": "slam"}),
            block("oh:title-card", {"text": "ok", "style": "wild"}), block("oh:nametag", {"name": "Ana", "role": "x" * 41}), block("oh:quote", {"text": "ok", "author": "a\u2028b"}),
            block("oh:mark", {"text": "ok", "mark": "circle"}), block("oh:mark", {"text": "ok", "mark": "sparkle"}), block("hf:count-up", {"value": "3", "label": "ok"}),
            edit_list(dict(cutaway(3, 5), params={"fit": "contain"})), edit_list(dict(cutaway(3, 5), params={"fit": "stretch"})), edit_list(dict(cutaway(3, 5), params={"label": "a\u200bb"})),
            edit_list(dict(cutaway(3, 5), params={"asset": "x.png"}))]
    out += [edit_list(zoom(), dict(zoom(), mode="none")), edit_list(caption(), caption()), edit_list({"op": "zoom", "factor": 9, "push_in": 0.5, "why": "x"}),
            edit_list({"op": "effect", "kind": "punch", "word_from": 3, "word_to": 6, "why": "x"}), edit_list({"op": "effect", "kind": "flash", "word_from": 3, "word_to": 6, "why": "x"},
                                                                                                               {"op": "effect", "kind": "tint", "word_from": 5, "word_to": 8, "why": "x"}),
            edit_list(keyword(3, 6), keyword(5, 8)), edit_list(cutaway(3, 5), {"op": "slot", "slot": "a1", "choice": "none", "why": "x"}),
            edit_list(cutaway(3, 5), {"op": "slot_search", "slot": "a1", "search": "a sheet", "want": "image", "why": "x"}),
            edit_list({"op": "slot", "slot": "a1", "choice": "none", "why": "x"})]
    return out


@pytest.mark.parametrize("which", range(len(single_edits())))
def test_what_the_checker_accepts_the_runtime_applies(which, edl):
    transcript, _ = recording("rec-planilha")
    proposal = single_edits()[which]
    ok, codes = checker_says(proposal, transcript)
    if ok:
        assert runtime_says(proposal, transcript, edl) == (True, None), json.dumps(proposal["edits"], ensure_ascii=False)


def test_the_renderer_side_of_the_page_rule(edl):
    """`_edl.check_transitions` itself: slide and zoom only on an entry of the cutaway preset; the vocabulary carries the same rule."""
    pages = VOCAB["transitions"]["page_kinds"]
    cut = VOCAB["transitions"]["page_beat_preset"]
    assert sorted(pages) == sorted(edl.PAGE_TRANSITIONS)
    for kind in pages:
        edl.check_transitions([{"id": "t1", "kind": kind, "beat": "a1"}], set(range(10)), {"a1": cut})
        with pytest.raises(Exception) as caught:
            edl.check_transitions([{"id": "t1", "kind": kind, "beat": "a1"}], set(range(10)), {"a1": "number"})
        assert getattr(caught.value, "code", "") == "transition_not_drawable"
        with pytest.raises(Exception) as caught:
            edl.check_transitions([{"id": "t1", "kind": kind, "word": 3}], set(range(10)), {})
        assert getattr(caught.value, "code", "") == "transition_not_drawable"
    edl.check_transitions([{"id": "t1", "kind": "glitch", "beat": "a1"}], set(range(10)), {"a1": "number"})
