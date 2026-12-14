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


def setup(tmp_path, proposal, library=False, post=POST):
    paths = {"proposal": tmp_path / "p.json", "transcript": tmp_path / "t.json", "script": tmp_path / "post.md", "library": tmp_path / "lib.json"}
    paths["proposal"].write_text(json.dumps(proposal) if not isinstance(proposal, str) else proposal, encoding="utf-8")
    paths["transcript"].write_text(json.dumps(transcript()), encoding="utf-8")
    paths["script"].write_text(post, encoding="utf-8")
    paths["library"].write_text(json.dumps(LIBRARY), encoding="utf-8")
    cmd = [sys.executable, str(SCRIPT), "--proposal", str(paths["proposal"]), "--vocabulary", str(VOCAB), "--transcript", str(paths["transcript"]), "--script", str(paths["script"])]
    if library:
        cmd += ["--library", str(paths["library"])]
    return cmd


def check(tmp_path, proposal, library=False, post=POST):
    done = subprocess.run(setup(tmp_path, proposal, library, post), capture_output=True, text=True)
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
    assert set(out) == {"ok", "summary", "errors", "warnings", "counts"}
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
                                           {"op": "anchor", "beat": 2, "word_from": 12, "word_to": 15, "why": "x"}))
    assert [e["index"] for e in out["errors"] if e["code"] == "beat_unknown"] == [0, 1]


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
    assert "transition_not_at_insert" in codes(out)      # beat 2 has no preset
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
    assert rc == 0 and "item_unchecked" in codes(out, "warnings")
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


def test_added_animation_beat_can_carry_a_transition(tmp_path):
    rc, out, _ = check(tmp_path, edit_list(NUMBER, {"op": "transition", "kind": "slide", "beat": 1001, "why": "x"}))
    assert rc == 0, out
    rc, out, _ = check(tmp_path, edit_list(NUMBER, {"op": "transition", "kind": "slide", "beat": 1002, "why": "x"}))
    assert "beat_unknown" in codes(out)


def test_dropped_beat_cannot_be_used(tmp_path):
    rc, out, _ = check(tmp_path, edit_list({"op": "overlay", "beat": 1, "dropped": True, "why": "x"}, {"op": "transition", "kind": "glitch", "beat": 1, "why": "x"}))
    assert "beat_unknown" in codes(out)
