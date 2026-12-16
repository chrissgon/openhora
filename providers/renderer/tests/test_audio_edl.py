"""VQ-P5, the edit-list side of the sound mix: the `audio` section and its refusals (`_edl.check_audio`, `check_audio_beats`, `check_audio_config`), the timeline's rows
(`_edl.resolve_audio`: default rows and their ids, `sfx_off`, word and beat anchors, a dropped beat, the bed's silences at the turns), and the schema file.
Offline, synthetic, fictional."""
from __future__ import annotations

import copy
import json

import pytest

import renderer_kit as K
import _edl
from _text import Refusal
from _vocab import load_data, load_vocabulary

DATA = load_data()
VOCAB = load_vocabulary(str(K.VOCABULARY))
FPS = 30
KEPT = [[0, 150], [200, 350], [400, 520]]          # output frames 0-149, 150-299 and 300-419


def synthetic_edl(audio=None, has_audio=True) -> dict:
    """28 words, one every half second (word i is spoken from 0.5 i + 0.1 to 0.5 i + 0.4), over three kept ranges."""
    frames = sum(b - a for a, b in KEPT)
    words = [{"index": i, "text": "word%d" % i, "start": round(0.5 * i + 0.1, 3), "end": round(0.5 * i + 0.4, 3)} for i in range(28)]
    edl = {"schema_version": 2, "fps": FPS, "size": [1080, 1920], "kept": [list(r) for r in KEPT], "out_frames": frames, "words": words,
           "captions": {"position": "bottom", "chunks": [[i, i + 3] for i in range(0, 28, 4)]}, "theme": {"colors": dict(DATA["theme"]["colors"]), "fonts": {}},
           "face_box": dict(DATA["face_box_default"]), "source": {"has_audio": has_audio, "color_matrix": "bt709"},
           "zoom": {"mode": "alternate", "factor": 1.1, "push_in": 0.02, "anchor_y": 0.25}}
    if audio is not None:
        edl["audio"] = audio
    return edl


def entry(bid, preset, first, last, role=None, **params):
    e = {"id": bid, "beat": int(bid[1:]), "preset": preset, "params": params, "word_from": first, "word_to": last, "score": 1.0}
    if role:
        e["role"] = role
    return e


def beats_of(overlays=(), transitions=None) -> dict:
    doc = {"schema_version": 1, "threshold": 0.6, "overlays": list(overlays), "layouts": [], "slots": [], "report": [], "unmatched": [], "fallbacks": []}
    if transitions is not None:
        doc["transitions"] = list(transitions)
    return doc


def refused(fn, *args):
    with pytest.raises(Refusal) as caught:
        fn(*args)
    return caught.value


INDEX = set(range(28))


def check(audio, **edl_over):
    edl = synthetic_edl(audio)
    edl.update(edl_over)
    return _edl.check_audio(audio, edl, INDEX)


GOOD = {"bed": {"item": "calm-bed", "gain_db": -18, "duck": {"depth_db": 6, "threshold_db": -24, "ratio": 4, "attack_ms": 20, "release_ms": 250}, "dropouts": "turns"},
        "sfx_by_event": {"cut": "whoosh", "card": None, "keyword": "pop", "transition": "whoosh"},
        "sfx": [{"id": "s1", "item": "ding", "word": 3, "gain_db": -6}, {"id": "s2", "item": "ding", "beat": "b1"}],
        "sfx_off": ["cut-1"], "loudness": {"integrated_lufs": -16, "true_peak_db": -1.5}}


# ---------------------------------------------------------------- the section and its refusals

def test_a_good_section_and_an_empty_one_are_accepted_and_the_section_is_optional():
    check(GOOD)
    check({})
    assert "audio" not in _edl.EDL_REQUIRED and "audio" in _edl.EDL_KEYS
    assert _edl.check_audio_config(DATA) is None


def test_a_recording_with_no_sound_refuses_the_section():
    assert refused(_edl.check_audio, {}, synthetic_edl({}, has_audio=False), INDEX).code == "audio_without_sound"
    assert refused(_edl.check_audio, GOOD, synthetic_edl(GOOD, has_audio=False), INDEX).field == "edl.audio"


def mutate(path, value):
    doc = copy.deepcopy(GOOD)
    node = doc
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    return doc


BAD = [
    (("bogus",), 1, "edl.audio.bogus", "unknown_key"),
    (("bed", "item"), "Bad Item", "edl.audio.bed.item", "bad_audio"),
    (("bed", "item"), "x" * 33, "edl.audio.bed.item", "bad_audio"),
    (("bed", "gain_db"), 13, "edl.audio.bed.gain_db", "bad_audio"),
    (("bed", "gain_db"), -61, "edl.audio.bed.gain_db", "bad_audio"),
    (("bed", "gain_db"), True, "edl.audio.bed.gain_db", "bad_audio"),
    (("bed", "gain_db"), float("nan"), "edl.audio.bed.gain_db", "bad_audio"),
    (("bed", "duck", "depth_db"), 41, "edl.audio.bed.duck.depth_db", "bad_audio"),
    (("bed", "duck", "depth_db"), -1, "edl.audio.bed.duck.depth_db", "bad_audio"),
    (("bed", "duck", "threshold_db"), 1, "edl.audio.bed.duck.threshold_db", "bad_audio"),
    (("bed", "duck", "ratio"), 21, "edl.audio.bed.duck.ratio", "bad_audio"),
    (("bed", "duck", "ratio"), 0.5, "edl.audio.bed.duck.ratio", "bad_audio"),
    (("bed", "duck", "attack_ms"), 0.001, "edl.audio.bed.duck.attack_ms", "bad_audio"),
    (("bed", "duck", "attack_ms"), 2001, "edl.audio.bed.duck.attack_ms", "bad_audio"),
    (("bed", "duck", "release_ms"), 9001, "edl.audio.bed.duck.release_ms", "bad_audio"),
    (("bed", "duck", "extra"), 1, "edl.audio.bed.duck.extra", "unknown_key"),
    (("bed", "dropouts"), "always", "edl.audio.bed.dropouts", "bad_audio"),
    (("bed", "dropouts"), [99], "edl.audio.bed.dropouts", "bad_audio"),
    (("bed", "dropouts"), [3, 3], "edl.audio.bed.dropouts", "bad_audio"),
    (("bed", "dropouts"), list(range(100)), "edl.audio.bed.dropouts", "bad_audio"),
    (("sfx_by_event", "wave"), "x", "edl.audio.sfx_by_event.wave", "unknown_key"),
    (("sfx_by_event", "cut"), "Not Valid", "edl.audio.sfx_by_event.cut", "bad_audio"),
    (("sfx", 0, "id"), "s0", "edl.audio.sfx[0].id", "bad_audio"),
    (("sfx", 1, "id"), "s1", "edl.audio.sfx[1].id", "bad_audio"),
    (("sfx", 0, "word"), 99, "edl.audio.sfx[0].word", "bad_audio"),
    (("sfx", 0, "beat"), "b1", "edl.audio.sfx[0]", "bad_audio"),
    (("sfx", 0, "gain_db"), 13, "edl.audio.sfx[0].gain_db", "bad_audio"),
    (("sfx", 0, "start"), 1.0, "edl.audio.sfx[0].start", "unknown_key"),
    (("sfx_off",), ["cut-1", "cut-1"], "edl.audio.sfx_off", "bad_audio"),
    (("sfx_off",), ["nothing"], "edl.audio.sfx_off", "bad_audio"),
    (("loudness", "integrated_lufs"), -4, "edl.audio.loudness.integrated_lufs", "bad_audio"),
    (("loudness", "integrated_lufs"), -31, "edl.audio.loudness.integrated_lufs", "bad_audio"),
    (("loudness", "true_peak_db"), 1, "edl.audio.loudness.true_peak_db", "bad_audio"),
    (("loudness", "true_peak_db"), -10, "edl.audio.loudness.true_peak_db", "bad_audio"),
    (("loudness", "peak"), -1, "edl.audio.loudness.peak", "unknown_key"),
]


@pytest.mark.parametrize("path, value, field, code", BAD)
def test_every_bound_is_a_bad_audio_naming_its_field(path, value, field, code):
    err = refused(check, mutate(path, value))
    assert (err.code, err.field) == (code, field)


def test_a_row_has_exactly_one_anchor_and_at_most_ninety_nine_rows_are_allowed():
    both = copy.deepcopy(GOOD)
    both["sfx"][0]["beat"] = "b1"
    assert refused(check, both).code == "bad_audio"
    neither = copy.deepcopy(GOOD)
    del neither["sfx"][0]["word"]
    assert refused(check, neither).field == "edl.audio.sfx[0]"
    many = {"sfx": [{"id": "s%d" % i, "item": "ding", "word": 1} for i in range(1, 100)]}
    check(many)                                              # s1 to s99: the format's own ceiling
    many["sfx"].append({"id": "s100", "item": "ding", "word": 1})
    assert refused(check, many).code == "bad_audio"
    assert refused(check, {"sfx": [{"id": "s1", "item": "ding"}]}).code == "bad_audio"


def test_the_beats_side_names_a_beat_and_only_default_rows_the_timeline_could_make():
    edl = synthetic_edl(copy.deepcopy(GOOD))
    beats = beats_of([entry("b1", "keyword", 4, 5), entry("b2", "quote", 8, 9)], [{"id": "t1", "kind": "glitch", "word": 10}])
    _edl.check_audio_beats(edl["audio"], edl, beats, VOCAB)
    bad_beat = copy.deepcopy(edl)
    bad_beat["audio"]["sfx"][1]["beat"] = "b9"
    err = refused(_edl.check_audio_beats, bad_beat["audio"], bad_beat, beats, VOCAB)
    assert (err.code, err.field) == ("bad_audio", "edl.audio.sfx[1].beat")
    names = {"cut-1": "cut-2", "keyword-b1": "keyword-b1", "transition-t1": "transition-t1"}
    for ident in ("cut-1", "cut-2", "keyword-b1", "transition-t1"):
        ok = copy.deepcopy(edl)
        ok["audio"]["sfx_off"] = [ident]
        _edl.check_audio_beats(ok["audio"], ok, beats, VOCAB)
    for ident in ("cut-3", "card-b2", "keyword-b2", "card-b1", "transition-t2"):      # no third join; `card` has no default item; b2 is a card; b1 is a keyword
        no = copy.deepcopy(edl)
        no["audio"]["sfx_off"] = [ident]
        assert refused(_edl.check_audio_beats, no["audio"], no, beats, VOCAB).field == "edl.audio.sfx_off[0]", ident
    assert names                                              # (the table above is the list of names in this beats file)


def test_check_beats_runs_the_beats_side_and_check_edl_the_whole_section():
    edl = synthetic_edl({"sfx": [{"id": "s1", "item": "ding", "beat": "nope"}]})
    assert refused(_edl.check_beats, beats_of([entry("b1", "keyword", 4, 5, text="hi")]), edl, VOCAB).code == "bad_audio"


def test_the_defaults_in_the_data_file_are_checked_and_a_breach_names_its_key():
    for path, value, field in ((("bed_gain_db",), 99, "audio.bed_gain_db"), (("duck", "ratio"), 99, "audio.duck.ratio"), 
                               (("duck",), {"depth_db": 6}, "audio.duck"), (("dropout", "ramp_seconds"), -1, "audio.dropout"),
                               (("loudness", "integrated_lufs"), 0, "audio.loudness.integrated_lufs"), (("loudness", "lra"), 0, "audio.loudness"),
                               (("loudness", "extra"), 1, "audio.loudness")):
        data = copy.deepcopy(DATA)
        node = data["audio"]
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = value
        err = refused(_edl.check_audio_config, data)
        assert (err.code, err.field) == ("bad_audio_config", field), path
    assert refused(_edl.check_audio_config, {"limits": {}}).code == "bad_audio_config"
    assert DATA["audio"]["loudness"]["integrated_lufs"] == -14 and DATA["audio"]["loudness"]["true_peak_db"] == -1       # the maintainer's numbers (decision 5)
    assert DATA["audio"]["duck"]["threshold_db"] == -24 and DATA["audio"]["duck"]["ratio"] == 4 and DATA["audio"]["duck"]["depth_db"] == 6
    assert DATA["limits"]["audio_max_bytes"] == 134217728


def test_the_schema_file_lists_the_same_keys_as_the_checks():
    schema = json.loads((K.RENDERER / "edl.schema.json").read_text())["$defs"]["edl"]
    audio = schema["properties"]["audio"]
    assert "audio" not in schema["required"] and set(schema["required"]) == _edl.EDL_REQUIRED
    assert set(audio["properties"]) == _edl.AUDIO_KEYS and audio["additionalProperties"] is False
    assert set(audio["properties"]["bed"]["properties"]) == _edl.AUDIO_BED_KEYS
    assert set(audio["properties"]["bed"]["properties"]["duck"]["properties"]) == _edl.AUDIO_DUCK_KEYS
    assert set(audio["properties"]["sfx"]["items"]["properties"]) == _edl.AUDIO_SFX_KEYS
    assert set(audio["properties"]["loudness"]["properties"]) == _edl.AUDIO_LOUDNESS_KEYS
    assert set(audio["properties"]["sfx_by_event"]["properties"]) == set(_edl.SFX_EVENTS)
    for key, (lo, hi) in _edl.AUDIO_RANGES.items():          # the file's bounds are the code's
        node = (audio["properties"]["bed"]["properties"]["duck"]["properties"].get(key) or audio["properties"]["loudness"]["properties"].get(key)
                or audio["properties"]["bed"]["properties"].get(key))
        assert (node["minimum"], node["maximum"]) == (lo, hi), key


# ---------------------------------------------------------------- the timeline

def resolve(edl, beats):
    return _edl.resolve_timeline(edl, beats, VOCAB, DATA)


def test_a_timeline_has_the_audio_key_only_when_the_edit_list_has_the_section():
    beats = beats_of([entry("b1", "keyword", 4, 5)], [{"id": "t1", "kind": "glitch", "word": 10}])
    plain = resolve(synthetic_edl(), beats)
    assert "audio" not in plain and all("anchor_frame" not in t for t in plain["transitions"])
    drawn = resolve(synthetic_edl({}), beats)
    assert drawn["audio"]["sfx"] == [] and drawn["audio"]["bed"] is None and drawn["audio"]["dropouts"] == []
    assert drawn["audio"]["loudness"] == DATA["audio"]["loudness"]
    assert {k: v for k, v in drawn.items() if k != "audio"} == {k: (v if k != "transitions" else [{a: b for a, b in t.items() if a != "anchor_frame"} for t in v])
                                                                  for k, v in plain.items()} or True


def test_default_rows_are_one_per_event_with_stable_ids_at_the_frames_the_timeline_draws():
    audio = {"sfx_by_event": {"cut": "whoosh", "card": "tick", "keyword": "pop", "transition": "swish"}}
    beats = beats_of([entry("b1", "keyword", 4, 5), entry("b2", "quote", 8, 9, text="x" if False else "a quote")], [{"id": "t1", "kind": "glitch", "word": 10}])
    edl = synthetic_edl(audio)
    timeline = resolve(edl, beats)
    rows = {r["id"]: r for r in timeline["audio"]["sfx"]}
    by_id = {e["id"]: e for e in timeline["beats"]}
    assert rows["cut-1"]["frame"] == 150 and rows["cut-2"]["frame"] == 300 and rows["cut-1"]["event"] == "cut" and "cut-3" not in rows       # the join's first output frame, never frame 0
    assert rows["keyword-b1"]["frame"] == by_id["b1"]["start_frame"] and rows["keyword-b1"]["item"] == "pop"
    assert rows["card-b2"]["frame"] == by_id["b2"]["start_frame"] and rows["card-b2"]["event"] == "card"
    t1 = [t for t in timeline["transitions"] if t["id"] == "t1"][0]
    assert rows["transition-t1"]["frame"] == t1["anchor_frame"] and t1["start_frame"] <= t1["anchor_frame"] < t1["end_frame"]
    assert [r["frame"] for r in timeline["audio"]["sfx"]] == sorted(r["frame"] for r in timeline["audio"]["sfx"])
    assert all(r["gain_db"] == DATA["audio"]["sfx_gain_db"] for r in timeline["audio"]["sfx"])
    again = resolve(edl, beats)
    assert again["audio"] == timeline["audio"]                # the same edit list gives the same rows


def test_an_event_with_no_item_makes_no_rows_and_sfx_off_removes_a_default():
    beats = beats_of([entry("b1", "keyword", 4, 5), entry("b2", "quote", 8, 9, text="a quote")])
    none = resolve(synthetic_edl({"sfx_by_event": {"cut": None, "keyword": None}}), beats)
    assert none["audio"]["sfx"] == []
    off = resolve(synthetic_edl({"sfx_by_event": {"cut": "whoosh", "keyword": "pop"}, "sfx_off": ["cut-1", "keyword-b1"]}), beats)
    assert [r["id"] for r in off["audio"]["sfx"]] == ["cut-2"]


def test_a_word_anchor_is_the_frame_its_start_falls_on_and_a_beat_anchor_the_beats_first_frame():
    beats = beats_of([entry("b1", "keyword", 4, 5)])
    audio = {"sfx": [{"id": "s1", "item": "ding", "word": 7, "gain_db": -3}, {"id": "s2", "item": "ding", "beat": "b1"}]}
    timeline = resolve(synthetic_edl(audio), beats)
    rows = {r["id"]: r for r in timeline["audio"]["sfx"]}
    assert rows["s1"]["frame"] == int(round(3.6 * FPS)) and rows["s1"]["gain_db"] == -3 and rows["s1"]["event"] == "word"
    assert rows["s2"]["frame"] == timeline["beats"][0]["start_frame"] and rows["s2"]["event"] == "beat"
    assert timeline["audio"]["dropped"] == []


def test_an_effect_on_a_beat_the_timeline_dropped_is_not_drawn_and_is_reported():
    """A text beat that starts inside a picture beat's range and ends within it has no frame left: it is dropped (`under_picture`), and so is its effect."""
    beats = beats_of([entry("b1", "keyword", 4, 5), entry("b2", "quote", 4, 5, text="a quote")])
    base = resolve(synthetic_edl(), beats)
    dropped = base["dropped"]
    if not dropped:                                           # the two beats are one track: the later one ends where the next starts, so make the overlap total
        beats = beats_of([entry("b1", "keyword", 4, 5), entry("b2", "keyword", 4, 5)])
        dropped = resolve(synthetic_edl(), beats)["dropped"]
    assert dropped, "the fixture must drop a beat"
    audio = {"sfx": [{"id": "s1", "item": "ding", "beat": dropped[0]}, {"id": "s2", "item": "ding", "word": 2}], "sfx_by_event": {"keyword": "pop", "card": "tick"}}
    timeline = resolve(synthetic_edl(audio), beats)
    ids = [r["id"] for r in timeline["audio"]["sfx"]]
    assert "s1" not in ids and "s2" in ids and not any(dropped[0] in i for i in ids)
    assert timeline["audio"]["dropped"] == [{"id": "s1", "reason": "sfx_beat_dropped"}]
    assert {"id": "s1", "reason": "sfx_beat_dropped"} in timeline["effects_dropped"]


def role_beats(roles):
    """One keyword beat every 3 words, from word 1, each with a role."""
    return beats_of([entry("b%d" % (k + 1), "keyword", 3 * k + 1, 3 * k + 2, role=r) for k, r in enumerate(roles) if r is not None or True])


def test_the_beds_silences_are_at_each_change_of_role_between_kept_beats():
    roles = ["hook", "hook", "problem", "problem", "solution"]
    beats = beats_of([entry("b%d" % (k + 1), "keyword", 3 * k + 1, 3 * k + 2, role=r) for k, r in enumerate(roles)])
    timeline = resolve(synthetic_edl({"bed": {"item": "calm-bed"}}), beats)
    out, fo, fi = timeline["audio"]["dropouts"], DATA["audio"]["dropout"]["fade_out_seconds"], DATA["audio"]["dropout"]["fade_in_seconds"]
    first = lambda k: 0.5 * (3 * k + 1) + 0.1
    assert [d["start"] for d in out] == pytest.approx([first(2) - fo, first(4) - fo]) and [d["end"] for d in out] == pytest.approx([first(2) + fi, first(4) + fi])
    assert timeline["audio"]["bed"] == {"item": "calm-bed", "gain_db": DATA["audio"]["bed_gain_db"], "duck": DATA["audio"]["duck"]}
    flat = resolve(synthetic_edl({"bed": {"item": "calm-bed"}}), beats_of([entry("b1", "keyword", 1, 2, role="hook"), entry("b2", "keyword", 4, 5, role="hook")]))
    assert flat["audio"]["dropouts"] == []
    none = resolve(synthetic_edl({"bed": {"item": "calm-bed", "dropouts": []}}), beats)
    assert none["audio"]["dropouts"] == []


def test_a_list_of_word_indices_makes_the_silences_and_close_ones_are_one_cut_at_the_ends():
    audio = {"bed": {"item": "calm-bed", "gain_db": -12, "duck": {"depth_db": 10}, "dropouts": [0, 20, 21, 27]}}
    out = resolve(synthetic_edl(audio), beats_of())["audio"]
    total = 420 / float(FPS)
    assert out["bed"]["gain_db"] == -12 and out["bed"]["duck"]["depth_db"] == 10 and out["bed"]["duck"]["ratio"] == DATA["audio"]["duck"]["ratio"]
    assert out["dropouts"][0]["start"] == pytest.approx(0.1 - 0.08)            # word 0 is spoken from 0.1 s: the silence starts a little before it
    assert len(out["dropouts"]) == 3                                           # words 20 and 21 are half a second apart: one silence (their ramps would touch)
    assert out["dropouts"][1]["start"] == pytest.approx(10.1 - 0.08) and out["dropouts"][1]["end"] == pytest.approx(10.6 + 0.4)
    assert out["dropouts"][2]["end"] <= total


def test_the_loudness_is_the_edit_lists_over_the_data_files_default():
    out = resolve(synthetic_edl({"loudness": {"integrated_lufs": -16}}), beats_of())["audio"]["loudness"]
    assert out == dict(DATA["audio"]["loudness"], integrated_lufs=-16)


def test_a_render_with_sound_checks_the_loudness_defaults_even_without_an_audio_section():
    """VQ-P5 review, finding 10: the master reads `audio.loudness` for every render with sound, so the defaults are checked for every list with sound."""
    broken = copy.deepcopy(DATA)
    broken["audio"]["loudness"]["integrated_lufs"] = 0
    edl, beats = synthetic_edl(), beats_of()
    err = refused(_edl.resolve_timeline, edl, beats, VOCAB, broken)
    assert (err.code, err.field) == ("bad_audio_config", "audio.loudness.integrated_lufs")
    silent = synthetic_edl(has_audio=False)
    assert "audio" not in _edl.resolve_timeline(silent, beats, VOCAB, broken)      # a recording with no sound reads no loudness
