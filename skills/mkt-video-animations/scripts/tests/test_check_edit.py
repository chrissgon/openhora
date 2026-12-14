"""Tests of check_edit.py: a good proposal passes, and every closed code is reached by a planted fault."""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2]
SCRIPT = SKILL / "scripts" / "check_edit.py"
VOCAB = SKILL / "references" / "vocabulary.json"
spec = importlib.util.spec_from_file_location("check_edit_under_test", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

TEXT = ("Eu mudei uma coisa na minha planilha e fiquei tres vezes mais rapido. Tipo antes eu abria dez abas ne e perdia tempo so procurando. "
        "Agora eu fecho a semana em 20 minutos ne. E sobra tempo para tomar cafe sem culpa. Testa essa semana e me conta como foi.").split()
POST = """# Post: x

## Script

```script
hook_type: result
title: x

beat: 1
role: hook
line: Eu mudei uma coisa.
on-screen: 3x mais rapido
preset: keyword

beat: 2
role: setup
line: Tipo antes eu abria dez abas.

beat: 3
role: proof
line: Agora eu fecho a semana em 20 minutos.
preset: number
value: 20
```

## Post

```post
caption 99
```
"""
LIBRARY = {"items": [{"id": "whoosh-soft", "kind": "sfx"}, {"id": "bed-calm", "kind": "music"}]}


def transcript():
    words, t = [], 0.0
    for i, w in enumerate(TEXT):
        words.append({"index": i, "text": w, "start": round(t, 3), "end": round(t + 0.4, 3), "segment": 0})
        t += 0.55
    return {"schema_version": 1, "language": "pt", "duration": round(t, 3), "words": words, "segments": [], "facts": {}}


FONTS = {"fonts": [{"id": "sans-ui", "weight": 500}, {"id": "mono-code", "weight": 400}]}


def setup(tmp_path, proposal, library=False, post=POST, fonts=False, transcript_doc=None):
    paths = {"proposal": tmp_path / "p.json", "transcript": tmp_path / "t.json", "script": tmp_path / "post.md", "library": tmp_path / "lib.json"}
    paths["proposal"].write_text(json.dumps(proposal) if not isinstance(proposal, str) else proposal, encoding="utf-8")
    paths["transcript"].write_text(json.dumps(transcript_doc or transcript()), encoding="utf-8")
    paths["script"].write_text(post, encoding="utf-8")
    paths["library"].write_text(json.dumps(LIBRARY), encoding="utf-8")
    cmd = [sys.executable, str(SCRIPT), "--proposal", str(paths["proposal"]), "--vocabulary", str(VOCAB), "--transcript", str(paths["transcript"]), "--script", str(paths["script"])]
    if library:
        cmd += ["--library", str(paths["library"])]
    if fonts:
        (tmp_path / "fonts.json").write_text(json.dumps(FONTS), encoding="utf-8")
        cmd += ["--fonts", str(tmp_path / "fonts.json")]
    return cmd


def check(tmp_path, proposal, library=False, post=POST, fonts=False, transcript_doc=None):
    done = subprocess.run(setup(tmp_path, proposal, library, post, fonts, transcript_doc), capture_output=True, text=True)
    return done.returncode, (json.loads(done.stdout) if done.stdout else None), done.stderr


def codes(result, key="errors"):
    return sorted({e["code"] for e in result[key]})


def edit_list(*edits):
    return {"version": 1, "edits": list(edits), "gaps": [], "assumptions": []}


NUMBER = {"op": "animation", "block": "oh:number", "params": {"value": "3", "label": "mais rapido"}, "word_from": 9, "word_to": 11, "why": "figure of the hook"}
ZOOM = {"op": "zoom", "mode": "alternate", "why": "framing carries the rhythm"}


def test_a_good_proposal_passes(tmp_path):
    good = edit_list(ZOOM, NUMBER, {"op": "effect", "kind": "punch", "word_from": 22, "word_to": 24, "why": "emphasis on the figure"},
                     {"op": "transition", "kind": "glitch", "word": 9, "why": "into the number card"},
                     {"op": "audio_sfx_add", "id": "s1", "item": "whoosh-soft", "word": 9, "why": "entry of the card"})
    rc, out, _ = check(tmp_path, good, library=True)
    assert rc == 0 and out["ok"] is True and out["errors"] == []


def test_the_output_shape_is_closed(tmp_path):
    rc, out, _ = check(tmp_path, edit_list(ZOOM))
    assert set(out) == {"ok", "summary", "errors", "warnings", "marks", "counts"}
    assert out["summary"].startswith("ok:")


def test_word_ops_are_refused(tmp_path):
    for op in ("edit", "delete", "merge", "split", "retake", "theme", "face_box", "audio_sfx_off"):
        rc, out, _ = check(tmp_path, edit_list({"op": op, "index": 0, "why": "x"}))
        assert rc == 1 and "op_not_allowed" in codes(out), op


def test_keys_outside_the_op_are_refused(tmp_path):
    rc, out, _ = check(tmp_path, edit_list(dict(ZOOM, remove=True), dict(NUMBER, id="a1")))
    assert "key_not_allowed" in codes(out)
    assert {e["field"] for e in out["errors"] if e["code"] == "key_not_allowed"} == {"remove", "id"}


def test_why_is_required_and_bounded(tmp_path):
    bad_none = {k: v for k, v in ZOOM.items() if k != "why"}
    rc, out, _ = check(tmp_path, edit_list(bad_none, dict(ZOOM, why=""), dict(ZOOM, why="x" * 161)))
    assert [e["index"] for e in out["errors"] if e["code"] == "why_missing"] == [0, 1, 2]
    assert not [e for e in out["errors"] if e["code"] == "why_missing" and e["index"] == 3]


def test_unknown_block_and_script_only_block(tmp_path):
    rc, out, _ = check(tmp_path, edit_list(dict(NUMBER, block="oh:spinning-logo"), dict(NUMBER, block="oh:aside", word_from=20, word_to=21, params={})))
    assert codes(out) == ["block_unknown", "block_not_addable"] or set(codes(out)) >= {"block_unknown", "block_not_addable"}


def test_params_faults(tmp_path):
    rc, out, _ = check(tmp_path, edit_list(
        dict(NUMBER, params={"value": "3"}),
        dict(NUMBER, params={"value": "3", "label": "x", "extra": "y"}, word_from=12, word_to=13),
        dict(NUMBER, params={"value": "three", "label": "x"}, word_from=14, word_to=15),
        dict(NUMBER, params={"value": "3", "label": "x" * 41}, word_from=16, word_to=17),
        dict(NUMBER, params="x", word_from=18, word_to=19)))
    assert set(codes(out)) >= {"params_missing", "params_unknown", "params_bad_value", "params_too_long", "params_bad"}


def test_a_typed_picture_is_refused_and_a_layout_wants_show(tmp_path):
    cut = {"op": "animation", "block": "oh:cutaway", "params": {"asset": "photo.png"}, "word_from": 9, "word_to": 10, "show": "the sheet", "why": "show it"}
    rc, out, _ = check(tmp_path, edit_list(cut))
    assert "params_picture" in codes(out)
    cut2 = dict(cut, params={"label": "sheet"})
    del cut2["show"]
    rc, out, _ = check(tmp_path, edit_list(cut2))
    assert rc == 0 and "show_missing" in codes(out, "warnings")
    rc, out, _ = check(tmp_path, edit_list(dict(cut2, show="x", search="the sheet 2", want="image")))
    assert {"show_refused", "search_refused"} <= set(codes(out))


def test_word_range_and_order(tmp_path):
    rc, out, _ = check(tmp_path, edit_list(dict(NUMBER, word_to=999), dict(NUMBER, word_from=12, word_to=11)))
    assert {"word_out_of_range", "word_order"} <= set(codes(out))


def test_beat_unknown(tmp_path):
    rc, out, _ = check(tmp_path, edit_list({"op": "anchor", "beat": 9, "word_from": 0, "word_to": 3, "why": "x"}, {"op": "overlay", "beat": 7, "dropped": True, "why": "x"},
                                           {"op": "anchor", "beat": 3, "word_from": 12, "word_to": 15, "why": "x"}))
    assert [e["index"] for e in out["errors"] if e["code"] == "beat_unknown"] == [0, 1]


def test_a_beat_with_no_preset_is_unknown_for_overlay_anchor_and_sfx(tmp_path):
    """The runtime takes only the beats that have a preset (beat 2 of POST has none): each of these is `unknown_beat` there."""
    for edit in ({"op": "overlay", "beat": 2, "dropped": True, "why": "x"}, {"op": "anchor", "beat": 2, "word_from": 12, "word_to": 15, "why": "x"},
                 {"op": "audio_sfx_add", "id": "s1", "item": "whoosh-soft", "beat": 2, "why": "x"}, {"op": "transition", "kind": "glitch", "beat": 2, "why": "x"}):
        rc, out, _ = check(tmp_path, edit_list(edit), library=True)
        assert rc == 1 and codes(out) == ["beat_unknown"], edit
    rc, out, _ = check(tmp_path, edit_list({"op": "anchor", "beat": 3, "word_from": 12, "word_to": 15, "why": "x"}), library=True)
    assert rc == 0


def test_an_anchor_never_names_an_animations_beat(tmp_path):
    rc, out, _ = check(tmp_path, edit_list(NUMBER, {"op": "anchor", "beat": 1001, "word_from": 12, "word_to": 15, "why": "x"}))
    assert "beat_unknown" in codes(out)


def test_an_animations_beat_is_named_only_after_its_edit(tmp_path):
    """`captions` takes the edits in order: a beat 1000 + k is known only once the k-th `animation` edit has been read."""
    cut = {"op": "animation", "block": "oh:cutaway", "params": {}, "word_from": 12, "word_to": 14, "show": "the sheet", "why": "x"}
    tr = {"op": "transition", "kind": "slide", "beat": 1001, "why": "x"}
    sfx = {"op": "audio_sfx_add", "id": "s1", "item": "whoosh-soft", "beat": 1001, "why": "x"}
    for edit in (tr, sfx):
        rc, out, _ = check(tmp_path, edit_list(edit, cut), library=True)
        assert [e["code"] for e in out["errors"]] == ["beat_unknown"], edit
        rc, out, _ = check(tmp_path, edit_list(cut, edit), library=True)
        assert rc == 0, out


def test_figure_not_spoken(tmp_path):
    rc, out, _ = check(tmp_path, edit_list(dict(NUMBER, params={"value": "2000", "label": "reais por mes"})))
    assert "figure_not_spoken" in codes(out)
    # a figure the speaker says, one the script writes, and a spoken number word all pass
    for params in ({"value": "20", "label": "minutos"}, {"value": "3", "label": "3x mais rapido"}, {"value": "10", "label": "abas"}):
        rc, out, _ = check(tmp_path, edit_list(dict(NUMBER, params=params)))
        assert "figure_not_spoken" not in codes(out), params


def test_overlap(tmp_path):
    rc, out, _ = check(tmp_path, edit_list(NUMBER, dict(NUMBER, word_from=11, word_to=13)))
    assert "overlap" in codes(out)
    rc, out, _ = check(tmp_path, edit_list(NUMBER, dict(NUMBER, word_from=12, word_to=13)))
    assert "overlap" not in codes(out)


def test_transitions(tmp_path):
    rc, out, _ = check(tmp_path, edit_list(NUMBER, {"op": "transition", "kind": "glitch", "word": 30, "why": "x"}))
    assert "transition_not_at_insert" in codes(out)
    rc, out, _ = check(tmp_path, edit_list({"op": "transition", "kind": "slide", "word": 9, "why": "x"}, {"op": "transition", "kind": "nope", "word": 9, "why": "x"}))
    assert {"transition_needs_beat", "transition_unknown"} <= set(codes(out))
    rc, out, _ = check(tmp_path, edit_list({"op": "transition", "kind": "glitch", "beat": 2, "why": "x"}))
    assert "beat_unknown" in codes(out)      # beat 2 has no preset
    rc, out, _ = check(tmp_path, edit_list({"op": "transition", "kind": "glitch", "beat": 1, "why": "x"}, {"op": "transition", "kind": "bloom", "beat": 1, "why": "x"}))
    assert "transition_anchor_taken" in codes(out) and "transition_kinds_mixed" in codes(out, "warnings")
    rc, out, _ = check(tmp_path, edit_list({"op": "transition", "kind": "glitch", "word": 1, "beat": 1, "why": "x"}))
    assert "transition_anchor" in codes(out)


def test_effects(tmp_path):
    rc, out, _ = check(tmp_path, edit_list({"op": "effect", "kind": "sparkle", "word_from": 1, "word_to": 2, "why": "x"},
                                           {"op": "effect", "kind": "flash", "word_from": 5, "word_to": 8, "why": "x"},
                                           {"op": "effect", "kind": "tint", "word_from": 7, "word_to": 9, "why": "x"}))
    assert {"effect_unknown", "effect_overlap"} <= set(codes(out))
    rc, out, _ = check(tmp_path, edit_list({"op": "effect", "kind": "punch", "word_from": 3, "word_to": 3, "why": "x"},
                                           {"op": "effect", "kind": "punch", "word_from": 10, "word_to": 25, "why": "x"}))
    assert {"punch_short", "punch_long"} <= set(codes(out, "warnings"))


def test_caption_zoom_font(tmp_path):
    rc, out, _ = check(tmp_path, edit_list({"op": "caption", "block": "oh:nope", "why": "x"}, {"op": "caption", "position": "top", "why": "x"},
                                           {"op": "zoom", "mode": "spin", "why": "x"}, {"op": "zoom", "factor": 11, "why": "x"},
                                           {"op": "font", "role": "mono", "id": "Bad Id", "why": "x"}, {"op": "font", "role": "text", "id": "sans", "weight": 450, "why": "x"}))
    assert {"caption_block_unknown", "caption_twice", "bad_choice", "bad_zoom", "bad_field", "bad_font_weight"} <= set(codes(out))
    rc, out, _ = check(tmp_path, edit_list({"op": "caption", "block": "oh:caption", "position": "bottom", "why": "x"}, {"op": "zoom", "factor": 1.2, "push_in": 0.02, "why": "x"}))
    assert rc == 0


def test_audio_library(tmp_path):
    sfx = {"op": "audio_sfx_add", "id": "s1", "item": "whoosh-soft", "word": 9, "why": "x"}
    rc, out, _ = check(tmp_path, edit_list(sfx), library=False)
    assert rc == 1 and codes(out) == ["library_missing"]      # no library, no audio edit
    rc, out, _ = check(tmp_path, edit_list({"op": "audio_bed", "item": "bed-calm", "why": "x"}, {"op": "audio_event", "event": "card", "item": "whoosh-soft", "why": "x"}))
    assert [e["code"] for e in out["errors"]] == ["library_missing", "library_missing"]
    rc, out, _ = check(tmp_path, edit_list(dict(sfx, item="made-up"), {"op": "audio_bed", "item": "whoosh-soft", "why": "x"}, dict(sfx, id="s2", item="bed-calm")), library=True)
    assert {"item_not_in_library", "item_kind"} <= set(codes(out))
    assert [e["index"] for e in out["errors"] if e["code"] == "item_not_in_library"] == [0]
    rc, out, _ = check(tmp_path, edit_list(sfx, dict(sfx)), library=True)
    assert "sfx_id_taken" in codes(out)
    rc, out, _ = check(tmp_path, edit_list({"op": "audio_event", "event": "cut", "item": "whoosh-soft", "why": "x"}, {"op": "audio_bed", "item": "bed-calm", "gain_db": 99, "why": "x"}), library=True)
    assert "sfx_on_every_cut" in codes(out, "warnings") and "bad_choice" in codes(out)


def test_slots(tmp_path):
    cut = {"op": "animation", "block": "oh:cutaway", "params": {}, "word_from": 9, "word_to": 10, "show": "the sheet", "why": "x"}
    rc, out, _ = check(tmp_path, edit_list(cut, {"op": "slot_search", "slot": "a1", "search": "spreadsheet closeup", "want": "image", "why": "x"},
                                           {"op": "slot", "slot": "a1", "choice": "stock", "why": "x"}))
    assert rc == 0
    rc, out, _ = check(tmp_path, edit_list({"op": "slot_search", "slot": "a1", "search": "x!", "want": "gif", "why": "x"}, {"op": "slot", "slot": "zz", "choice": "maybe", "why": "x"}))
    assert {"slot_unknown", "bad_choice", "search_refused"} <= set(codes(out))


def test_placeholder_sticker_and_emoji(tmp_path):
    rc, out, _ = check(tmp_path, edit_list(dict(NUMBER, params={"value": "3", "label": "TODO"})))
    assert "placeholder_text" in codes(out)
    st = {"op": "animation", "block": "oh:sticker", "params": {"glyph": "check"}, "word_from": 9, "word_to": 10, "why": "x"}
    rc, out, _ = check(tmp_path, edit_list(st))
    assert "sticker_used" in codes(out, "warnings")
    rc, out, _ = check(tmp_path, edit_list({"op": "animation", "block": "oh:keyword", "params": {"text": "ok \U0001f600"}, "word_from": 9, "word_to": 10, "why": "x"}))
    assert "emoji_text" in codes(out, "warnings")


def test_density_and_length_warnings(tmp_path):
    many = [{"op": "animation", "block": "oh:keyword", "params": {"text": "cafe"}, "word_from": k, "word_to": k, "why": "x"} for k in range(0, 40, 4)]
    rc, out, _ = check(tmp_path, edit_list(*many))
    assert "insert_dense" in codes(out, "warnings")
    rc, out, _ = check(tmp_path, edit_list(dict(NUMBER, word_from=1, word_to=15)))
    assert "insert_length" in codes(out, "warnings")


def test_gaps_and_assumptions(tmp_path):
    p = edit_list(ZOOM)
    p["gaps"] = [{"asked": "a 3D spinning logo", "nearest": "oh:title-card"}]
    p["assumptions"] = ["no identity file"]
    rc, out, _ = check(tmp_path, p)
    assert rc == 0
    p["gaps"] = [{"asked": "x", "nearest": "oh:logo-3d"}, {"asked": "", "nearest": None}, "bad"]
    rc, out, _ = check(tmp_path, p)
    assert {"block_unknown", "gap_bad"} <= set(codes(out))


def test_proposal_shape(tmp_path):
    for bad in ("not json", "[]", json.dumps({"version": 2, "edits": []}), json.dumps({"version": 1, "edits": "x"}),
                json.dumps({"version": 1, "edits": [], "extra": 1})):
        rc, out, _ = check(tmp_path, bad)
        assert rc == 1 and ("proposal_bad" in codes(out) or "key_not_allowed" in codes(out)), bad
    rc, out, _ = check(tmp_path, {"version": 1, "edits": ["x", 3]})
    assert codes(out) == ["op_not_allowed"]


def test_usage_errors_exit_2(tmp_path):
    cmd = setup(tmp_path, edit_list(ZOOM))
    cmd[cmd.index("--vocabulary") + 1] = str(tmp_path / "nope.json")
    assert subprocess.run(cmd, capture_output=True, text=True).returncode == 2
    cmd = setup(tmp_path, edit_list(ZOOM))
    (tmp_path / "t.json").write_text("{}", encoding="utf-8")
    assert subprocess.run(cmd, capture_output=True, text=True).returncode == 2


def test_errors_never_carry_the_refused_text(tmp_path):
    rc, out, _ = check(tmp_path, edit_list(dict(NUMBER, params={"value": "7777", "label": "SECRET-LABEL"})))
    assert "7777" not in json.dumps(out) and "SECRET-LABEL" not in json.dumps(out)
    assert all(set(e) == {"code", "index", "field"} for e in out["errors"] + out["warnings"])


def test_parse_script_reads_the_first_script_block_only():
    beats = mod.parse_script(POST + "\n```script\nbeat: 9\n```\n")
    assert [b["beat"] for b in beats] == [1, 2, 3]
    assert beats[0]["on-screen"] == "3x mais rapido" and beats[2]["value"] == "20"


CUTAWAY = {"op": "animation", "block": "oh:cutaway", "params": {}, "word_from": 9, "word_to": 11, "show": "the sheet", "why": "x"}


def test_added_animation_beat_can_carry_a_transition(tmp_path):
    rc, out, _ = check(tmp_path, edit_list(CUTAWAY, {"op": "transition", "kind": "slide", "beat": 1001, "why": "x"}))
    assert rc == 0, out
    rc, out, _ = check(tmp_path, edit_list(NUMBER, {"op": "transition", "kind": "glitch", "beat": 1001, "why": "x"}))
    assert rc == 0, out
    rc, out, _ = check(tmp_path, edit_list(CUTAWAY, {"op": "transition", "kind": "slide", "beat": 1002, "why": "x"}))
    assert "beat_unknown" in codes(out)


def test_a_page_transition_is_drawn_on_a_cutaway_beat_only(tmp_path):
    """`_edl.check_transitions`: slide and zoom only on an entry whose preset is `cutaway`; the checker reads the preset from the vocabulary."""
    assert json.loads(VOCAB.read_text(encoding="utf-8"))["transitions"]["page_beat_preset"] == "cutaway"
    for kind in ("slide", "zoom"):
        rc, out, _ = check(tmp_path, edit_list(NUMBER, {"op": "transition", "kind": kind, "beat": 1001, "why": "x"}))
        assert [e["code"] for e in out["errors"]] == ["transition_not_drawable"], kind      # an animation of preset number
        rc, out, _ = check(tmp_path, edit_list({"op": "transition", "kind": kind, "beat": 1, "why": "x"}))
        assert [e["code"] for e in out["errors"]] == ["transition_not_drawable"], kind      # a script beat of preset keyword
        rc, out, _ = check(tmp_path, edit_list(CUTAWAY, {"op": "transition", "kind": kind, "beat": 1001, "why": "x"}))
        assert rc == 0, out
    cutaway_post = POST.replace("preset: number", "preset: cutaway")
    rc, out, _ = check(tmp_path, edit_list({"op": "transition", "kind": "slide", "beat": 3, "why": "x"}), post=cutaway_post)
    assert rc == 0, out
    rc, out, _ = check(tmp_path, edit_list({"op": "transition", "kind": "glitch", "beat": 1, "why": "x"}))
    assert rc == 0, out      # the other kinds are drawn on any beat with a preset


def test_fonts_need_the_allow_list(tmp_path):
    font = {"op": "font", "role": "text", "id": "sans-ui", "why": "x"}
    rc, out, _ = check(tmp_path, edit_list(font))
    assert [e["code"] for e in out["errors"]] == ["font_unchecked"]
    rc, out, _ = check(tmp_path, edit_list(font), fonts=True)
    assert rc == 0, out
    rc, out, _ = check(tmp_path, edit_list(dict(font, id="made-up")), fonts=True)
    assert [e["code"] for e in out["errors"]] == ["font_unknown"]
    rc, out, _ = check(tmp_path, edit_list(dict(font, id="Bad Id")), fonts=True)
    assert [e["code"] for e in out["errors"]] == ["bad_field"]


def test_the_fonts_file_may_be_a_list_or_a_mapping(tmp_path):
    font = {"op": "font", "role": "text", "id": "sans-ui", "why": "x"}
    for body in (["sans-ui"], {"sans-ui": 500}, {"fonts": ["sans-ui"]}):
        cmd = setup(tmp_path, edit_list(font))
        (tmp_path / "f2.json").write_text(json.dumps(body), encoding="utf-8")
        done = subprocess.run(cmd + ["--fonts", str(tmp_path / "f2.json")], capture_output=True, text=True)
        assert done.returncode == 0, (body, done.stdout)
    (tmp_path / "f2.json").write_text("3", encoding="utf-8")
    assert subprocess.run(cmd + ["--fonts", str(tmp_path / "f2.json")], capture_output=True, text=True).returncode == 2


def test_show_refuses_what_the_runtime_refuses(tmp_path):
    """`captions.check_show`: a control, format, separator, surrogate, private-use or unassigned character; the categories come from the vocabulary."""
    cats = json.loads(VOCAB.read_text(encoding="utf-8"))["limits"]["refused_categories"]
    assert {"Cc", "Cf", "Zl", "Zp", "Cs", "Co", "Cn"} == set(cats)
    for bad in ("the \u202esheet", "the\u200bsheet", "the\x07sheet", "the\u2028sheet", "the \ue000 sheet", "the\u0378sheet"):
        rc, out, _ = check(tmp_path, edit_list(dict(CUTAWAY, show=bad)))
        assert "show_refused" in codes(out), repr(bad)
    rc, out, _ = check(tmp_path, edit_list(dict(CUTAWAY, show="the sheet, tidy")))
    assert rc == 0, out


def test_a_contained_picture_warns(tmp_path):
    for block in ("oh:cutaway", "oh:screenshot", "oh:split"):
        rc, out, _ = check(tmp_path, edit_list(dict(CUTAWAY, block=block, params={"fit": "contain"})))
        assert rc == 0 and "picture_contained" in codes(out, "warnings"), block
    rc, out, _ = check(tmp_path, edit_list(dict(CUTAWAY, params={"fit": "cover"})))
    assert "picture_contained" not in codes(out, "warnings")


def test_dropped_beat_cannot_be_used(tmp_path):
    rc, out, _ = check(tmp_path, edit_list({"op": "overlay", "beat": 1, "dropped": True, "why": "x"}, {"op": "transition", "kind": "glitch", "beat": 1, "why": "x"}))
    assert "beat_unknown" in codes(out)


# ---- figures: number words, separators, splits, origins ----------------------------------------------------------------------------------------------------

def said(text):
    return mod.text_figures(text, loose=True)


def test_number_words_compose_in_three_languages():
    cases = {"vinte": "20", "cem": "100", "mil": "1000", "dois mil": "2000", "vinte e cinco": "25", "mil e quinhentos": "1500", "cento e vinte e tres": "123",
             "duzentos e trinta e quatro mil quinhentos e sessenta e sete": "234567", "novecentos e noventa e nove mil novecentos e noventa e nove": "999999",
             "twenty-five": "25", "two thousand": "2000", "one hundred and five": "105", "one hundred twenty five thousand": "125000", "fifteen": "15",
             "veintidos": "22", "ciento veinte mil": "120000", "dos mil quinientos": "2500", "treinta y uno": "31", "zero": "0", "dezesseis": "16",
             "três mil e um": "3001", "quatro": "4"}
    for text, figure in cases.items():
        assert said(text) == {figure}, (text, said(text))


def test_a_word_that_cannot_continue_a_number_starts_the_next():
    assert said("dois tres") == {"2", "3"}
    assert said("dez e vinte") == {"10", "20"}
    assert said("mil mil") == {"1000"}
    assert said("vinte e cinco reais e dez centavos") == {"25", "10"}


def test_digit_separators_keep_their_meaning():
    assert said("2.000") == {"2000"} and said("2,000") == {"2000"} and said("1.500.000") == {"1500000"} and said("2 000") == {"2000"}
    assert said("1,5") == {"1.5"} and said("1,5") != said("15") and said("0,500") == {"0.5"} and said("1.234,56") == {"1234.56"}
    assert said("2 mil") == {"2000"} and said("1,5 mil") == {"1500"}
    assert said("3x") == {"3"} and said("R$ 20") == {"20"} and said("20%") == {"20"}


def test_an_ambiguous_word_alone_is_not_a_figure_on_a_card():
    assert mod.text_figures("um dia") == set() and mod.text_figures("one thing") == set() and mod.text_figures("os dos clientes") == set()
    assert said("um dia") == {"1"}      # in the speech it counts as said
    assert mod.text_figures("vinte e um") == {"21"} and mod.text_figures("one hundred") == {"100"}


def tdoc(words):
    return {"schema_version": 1, "language": "pt", "duration": 9.0, "words": [{"index": i, "text": w, "start": i * 0.5, "end": i * 0.5 + 0.4, "segment": 0} for i, w in enumerate(words)],
            "segments": [], "facts": {}}


def card(value, label="x", frm=0, to=1):
    return {"op": "animation", "block": "oh:number", "params": {"value": value, "label": label}, "word_from": frm, "word_to": to, "why": "x"}


def test_figures_the_speaker_says_in_words_admit_the_digits(tmp_path):
    for words, value in ((["vinte"], "20"), (["dois", "mil"], "2000"), (["dois", "mil"], "2.000"), (["vinte", "e", "cinco"], "25"), (["mil", "e", "quinhentos"], "1500"),
                         (["twenty-five"], "25"), (["two", "thousand"], "2000"), (["2", "000"], "2.000"), (["2", "000"], "2000"), (["tres"], "3")):
        rc, out, _ = check(tmp_path, edit_list(card(value)), transcript_doc=tdoc(words + ["fim"]))
        assert "figure_not_spoken" not in codes(out), (words, value)


def test_figures_nobody_said_are_refused(tmp_path):
    for words, value, label in ((["quinze", "fim"], "1,5", "x"), (["1,5", "fim"], "15", "x"), (["dois", "mil", "fim"], "30", "x"), (["vinte", "fim"], "2000", "x"),
                                (["dois", "mil", "fim"], "3", "quinhentos reais"), (["cafe", "fim"], "2000", "x")):
        rc, out, _ = check(tmp_path, edit_list(card(value, label)), transcript_doc=tdoc(words))
        assert "figure_not_spoken" in codes(out), (words, value, label)
    # a figure written in words on a card is checked too
    rc, out, _ = check(tmp_path, edit_list({"op": "animation", "block": "oh:keyword", "params": {"text": "dois mil reais"}, "word_from": 0, "word_to": 1, "why": "x"}),
                       transcript_doc=tdoc(["cafe", "fim"]))
    assert "figure_not_spoken" in codes(out)
    rc, out, _ = check(tmp_path, edit_list({"op": "animation", "block": "oh:keyword", "params": {"text": "dois mil reais"}, "word_from": 0, "word_to": 2, "why": "x"}),
                       transcript_doc=tdoc(["dois", "mil", "reais", "fim"]))
    assert rc == 0, out


def test_the_usual_card_figures_still_pass(tmp_path):
    for params in ({"value": "3", "label": "mais rapido"}, {"value": "3", "label": "3x mais rapido"}, {"value": "20", "label": "minutos"}, {"value": "10", "label": "abas"}):
        rc, out, _ = check(tmp_path, edit_list(dict(NUMBER, params=params)))
        assert "figure_not_spoken" not in codes(out), params
    for text in ("3x", "R$ 20", "20%"):
        rc, out, _ = check(tmp_path, edit_list({"op": "animation", "block": "oh:keyword", "params": {"text": text}, "word_from": 9, "word_to": 10, "why": "x"}))
        assert "figure_not_spoken" not in codes(out), text


def test_marks_say_where_each_cards_text_comes_from(tmp_path):
    post = POST.replace("on-screen: 3x mais rapido", "on-screen: so 5 abas")      # a figure only the script writes
    spoken = dict(NUMBER, params={"value": "3", "label": "mais rapido"})      # "tres" is spoken; "mais rapido" is a span of the speech
    own = {"op": "animation", "block": "oh:keyword", "params": {"text": "so 5 abas"}, "word_from": 20, "word_to": 21, "why": "x"}      # the beat's on-screen text
    new = {"op": "animation", "block": "oh:keyword", "params": {"text": "feliz sem culpa"}, "word_from": 30, "word_to": 31, "why": "x"}      # nobody wrote it
    rc, out, _ = check(tmp_path, edit_list(ZOOM, spoken, own, new), post=post)
    assert rc == 0, out
    assert out["marks"] == [{"index": 1, "origin": "spoken"}, {"index": 2, "origin": "own"}, {"index": 3, "origin": "new"}], out["marks"]
    rc, out, _ = check(tmp_path, edit_list(card("3", "tres")), transcript_doc=tdoc(["tres", "tres", "fim"]))
    assert out["marks"] == [{"index": 0, "origin": "spoken"}]
    rc, out, _ = check(tmp_path, edit_list(card("2000", "fim")), transcript_doc=tdoc(["tres", "fim"]))
    assert out["marks"] == [{"index": 0, "origin": "new"}] and "figure_not_spoken" in codes(out)      # a `new` text with a figure is an error
    rc, out, _ = check(tmp_path, edit_list(ZOOM))
    assert out["marks"] == []      # an edit with no card text carries no mark


def test_the_slot_limit_holds_for_searches_given_on_an_animation(tmp_path):
    """At most 6 pictures of a video are searched (`captions.STOCK_SLOTS_MAX`): the 7th `animation` that carries `search` and `want` is `too_many_slots`, as the 7th `slot_search` is."""
    def searched(k):
        return dict(CUTAWAY, word_from=2 * k, word_to=2 * k, search="the sheet", want="image")
    rc, out, _ = check(tmp_path, edit_list(*[searched(k) for k in range(6)]))
    assert "too_many_slots" not in codes(out), out
    rc, out, _ = check(tmp_path, edit_list(*[searched(k) for k in range(7)]))
    assert [(e["code"], e["index"]) for e in out["errors"] if e["code"] == "too_many_slots"] == [("too_many_slots", 6)]
    # the count is shared with the `slot_search` edit, and an animation with no search does not count
    rc, out, _ = check(tmp_path, edit_list(*[searched(k) for k in range(6)], dict(CUTAWAY, word_from=20, word_to=20), {"op": "slot_search", "slot": "a7", "search": "a sheet", "want": "image", "why": "x"}))
    assert "too_many_slots" in codes(out)


def test_figures_of_a_million_or_more():
    cases = {"3 milhoes": "3000000", "tres milhoes": "3000000", "um milhao": "1000000", "one million": "1000000", "two billion": "2000000000", "dois bilhoes": "2000000000",
             "tres millones": "3000000", "mil millones": "1000000000", "1,5 milhao": "1500000", "1.5 million": "1500000", "R$ 3 mi": "3000000", "3k": "3000", "3 K": "3000",
             "3M": "3000000", "2B": "2000000000", "4 bi": "4000000000", "2 mil": "2000", "tres e meio": "3.5", "three and a half": "3.5", "tres y medio": "3.5",
             "3 milhoes e meio": "3500000", "1,500": "1500", "1,5": "1.5"}
    for text, figure in cases.items():
        assert said(text) == {figure}, (text, said(text))
    assert said("3 milhoes") != {"3"} and "3" not in said("3 milhoes")      # a multiplier makes another figure, never the bare one
    assert said("3 m de altura") == {"3"} and said("a b") == set()      # `m` and `b` in lower case are not multipliers


def test_a_card_of_a_million_is_checked_against_the_speech(tmp_path):
    for words, text in ((["tres", "dicas", "fim"], "3 milhoes"), (["cafe", "fim"], "um milhao"), (["cafe", "fim"], "one million"), (["tres", "dicas"], "R$ 3 mi"),
                        (["tres", "dicas"], "3k"), (["um", "milhao", "fim"], "dois milhoes")):
        rc, out, _ = check(tmp_path, edit_list({"op": "animation", "block": "oh:keyword", "params": {"text": text}, "word_from": 0, "word_to": 1, "why": "x"}), transcript_doc=tdoc(words))
        assert "figure_not_spoken" in codes(out), (words, text)
    for words, value in ((["um", "milhao", "fim"], "1000000"), (["um", "milhao", "fim"], "1.000.000"), (["tres", "milhoes"], "3000000"), (["1,5", "milhao"], "1500000")):
        rc, out, _ = check(tmp_path, edit_list(card(value)), transcript_doc=tdoc(words + ["fim"]))
        assert "figure_not_spoken" not in codes(out), (words, value)
    rc, out, _ = check(tmp_path, edit_list({"op": "animation", "block": "oh:keyword", "params": {"text": "3 milhoes"}, "word_from": 0, "word_to": 1, "why": "x"}),
                       transcript_doc=tdoc(["tres", "milhoes", "fim"]))
    assert rc == 0 and out["marks"] == [{"index": 0, "origin": "spoken"}]


def test_a_text_parameter_refuses_control_and_format_characters(tmp_path):
    """The renderer's `clean_text`: any control or format character in a text parameter is `forbidden_character`, a zero-width space, a tab and a newline included."""
    for bad in ("mais\u200b rapido", "mais\trapido", "mais\nrapido", "mais\u202erapido", "mais\u2028rapido"):
        rc, out, _ = check(tmp_path, edit_list(dict(NUMBER, params={"value": "3", "label": bad})))
        assert [e["code"] for e in out["errors"]] == ["forbidden_character"] and out["errors"][0]["field"] == "params.label", repr(bad)
    rc, out, _ = check(tmp_path, edit_list({"op": "animation", "block": "oh:keyword", "params": {"text": "ok\tok"}, "word_from": 9, "word_to": 10, "why": "x"}))
    assert [e["code"] for e in out["errors"]] == ["forbidden_character"]
    rc, out, _ = check(tmp_path, edit_list({"op": "animation", "block": "oh:list", "params": {"items": "a\u200b | b"}, "word_from": 9, "word_to": 10, "why": "x"}))
    assert "forbidden_character" in codes(out)
    rc, out, _ = check(tmp_path, edit_list(dict(NUMBER, params={"value": "3", "label": "mais rapido"})))
    assert rc == 0


def test_a_list_parameter_refuses_an_empty_or_padded_item(tmp_path):
    for items in ("a |  | b", "a |  b", "a  | b"):
        rc, out, _ = check(tmp_path, edit_list({"op": "animation", "block": "oh:list", "params": {"items": items}, "word_from": 9, "word_to": 10, "why": "x"}))
        assert "params_bad_value" in codes(out), items


def test_help_says_the_marks_are_for_display_and_the_refusal_is_per_text():
    done = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    text = " ".join(done.stdout.split())
    assert done.returncode == 0 and "for display only" in text and "`figure_not_spoken`, which works per text" in text
