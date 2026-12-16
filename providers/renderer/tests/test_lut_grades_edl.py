"""VQ-P10a: the looks, the edit-list side. The presets' config and its bounds (`_edl.check_lut_grade_config`), the video's look (`edl.lut_grade`), the spans
(`beats.lut_grades`), the follow switch of a slot (`lut_follow`), how the rows become frames of the output timeline (`_edl.resolve_lut_grades`) and which cutaway
follows which look (`_edl.cutaway_looks`). Offline, synthetic, fictional."""
from __future__ import annotations

import copy

import pytest

import renderer_kit as K
import _edl
from _text import Refusal
from _vocab import load_data, load_vocabulary
import test_renderer_check
from test_transitions_edl import FPS, beats_of, entry, refused, synthetic_edl

DATA = load_data()
VOCAB = load_vocabulary(str(K.VOCABULARY))
INDEX = set(range(28))


def cfg_with(path, value):
    data = copy.deepcopy(DATA)
    node = data["lut_grades"]
    for key in path[:-1]:
        node = node[key]
    if value is KeyError:
        del node[path[-1]]
    else:
        node[path[-1]] = value
    return data


def test_the_committed_presets_pass_and_each_bound_refuses_one_value_outside_and_takes_the_edge():
    _edl.check_lut_grade_config(DATA)
    ranges = {"exposure": (-2, 2)}
    for key in ("exposure", "contrast", "highlights", "shadows", "whites", "blacks", "temperature", "tint", "vibrance", "saturation"):
        lo, hi = ranges.get(key, (-1, 1))
        for edge in (lo, hi):
            _edl.check_lut_grade_config(cfg_with(["looks", "warm-daylight", "adjust", key], edge))
        for out in (lo - 0.001, hi + 0.001, "0", True, None):
            err = refused(_edl.check_lut_grade_config, cfg_with(["looks", "warm-daylight", "adjust", key], out))
            assert (err.code, err.field) == ("bad_lut_grade_config", "lut_grades.looks.warm-daylight.adjust.%s" % key)
    for key in ("amount", "feather", "midpoint"):
        _edl.check_lut_grade_config(cfg_with(["looks", "cool-teal", "vignette", key], 1))
        _edl.check_lut_grade_config(cfg_with(["looks", "cool-teal", "vignette", key], 0))
        assert refused(_edl.check_lut_grade_config, cfg_with(["looks", "cool-teal", "vignette", key], 1.01)).field.endswith("vignette." + key)
    _edl.check_lut_grade_config(cfg_with(["looks", "warm-daylight", "intensity"], 0))
    assert refused(_edl.check_lut_grade_config, cfg_with(["looks", "warm-daylight", "intensity"], 1.1)).field.endswith("intensity")


def test_the_config_refuses_the_wrong_shapes():
    cases = [(["looks", "warm-daylight", "adjust", "exposure"], KeyError), (["looks", "warm-daylight", "x"], 1), (["looks", "cool-teal", "vignette", "x"], 1),
             (["looks", "Bad"], DATA["lut_grades"]["looks"]["warm-daylight"]), (["looks"], {}), (["looks"], []), (["lut_size"], 1), (["lut_size"], 257), (["lut_size"], 33.0),
             (["lut_size"], True), (["picture", "seconds_max"], 0), (["picture", "seconds_max"], 601), (["picture", "bytes_max"], 0), (["picture", "bytes_max"], 1073741825),
             (["picture", "extra"], 1), (["picture", "bytes_max"], KeyError)]
    for path, value in cases:
        data = cfg_with(path, value)
        if path[-1] == "x":      # an extra key: put it in the right place
            data = copy.deepcopy(DATA)
            node = data["lut_grades"]["looks"][path[1]]
            (node["vignette"] if "vignette" in path else node)["x"] = 1
        assert refused(_edl.check_lut_grade_config, data).code == "bad_lut_grade_config", path
    for edge in (2, 256):
        _edl.check_lut_grade_config(cfg_with(["lut_size"], edge))
    _edl.check_lut_grade_config(cfg_with(["picture", "seconds_max"], 600))
    assert refused(_edl.check_lut_grade_config, dict(DATA, lut_grades=[])).field == "lut_grades"
    assert refused(_edl.check_lut_grade_config, {}).code == "bad_lut_grade_config"


def test_check_edl_reads_the_videos_look_and_without_it_its_answer_is_unchanged():
    edl, _ = test_renderer_check.make()
    ALLOW = test_renderer_check.ALLOW
    assert "lut_grade" not in edl and "lut_grade" not in _edl.EDL_REQUIRED and "lut_grade" in _edl.EDL_KEYS
    plain = _edl.check_edl(edl, DATA, VOCAB, ALLOW)
    for look in DATA["lut_grades"]["looks"]:
        assert _edl.check_edl(dict(edl, lut_grade={"look": look}), DATA, VOCAB, ALLOW) == plain
    for bad, code in (({"look": "no-such"}, "bad_lut_grade"), ({"look": 3}, "bad_lut_grade"), ({"look": "cool-teal", "x": 1}, "unknown_key"), ({}, "missing_key")):
        err = refused(_edl.check_edl, dict(edl, lut_grade=bad), DATA, VOCAB, ALLOW)
        assert err.code == code and err.field.startswith("edl.lut_grade")
    err = refused(_edl.check_edl, dict(edl, lut_grade={"look": "cool-teal"}), cfg_with(["looks"], {}), VOCAB, ALLOW)
    assert err.code == "bad_lut_grade_config"


def test_spans_refuse_a_bad_id_a_unknown_look_a_bad_range_and_two_that_share_a_word():
    row = lambda i, a, b, look="cool-teal": {"id": i, "look": look, "word_from": a, "word_to": b}
    _edl.check_lut_grades([row("g1", 3, 5), row("g2", 6, 9)], INDEX)
    _edl.check_lut_grades([], INDEX)
    for bad in ("g0", "g100", "G1", "g01"):
        assert refused(_edl.check_lut_grades, [row(bad, 1, 2)], INDEX).code == "bad_id"
    assert refused(_edl.check_lut_grades, [row("g1", 1, 2), row("g1", 4, 5)], INDEX).code == "bad_id"
    err = refused(_edl.check_lut_grades, [row("g1", 1, 2, "nope")], INDEX)
    assert (err.code, err.field) == ("bad_lut_grade", "beats.lut_grades[0].look")
    err = refused(_edl.check_lut_grades, [row("g1", 3, 6), row("g2", 6, 9)], INDEX)
    assert (err.code, err.field) == ("lut_grade_overlap", "beats.lut_grades[1]")
    assert refused(_edl.check_lut_grades, [row("g1", 5, 3)], INDEX).code == "bad_word_range"
    assert refused(_edl.check_lut_grades, [row("g1", 5, 99)], INDEX).code == "bad_word_range"
    assert refused(_edl.check_lut_grades, {"id": "g1"}, INDEX).code == "not_list"
    assert refused(_edl.check_lut_grades, [dict(row("g1", 1, 2), x=1)], INDEX).code == "unknown_key"
    assert refused(_edl.check_lut_grades, [row("g%d" % i if i < 10 else "g%d" % i, 0, 0) for i in range(1, 3)] * 50, INDEX).code in ("too_many_lut_grades", "bad_id")


def slot_row(**extra):
    return dict({"slot": "pic", "beat": 1, "param": "asset", "type": "image", "description": "a picture"}, **extra)


def cutaway_beats(**extra):
    doc = beats_of(layouts=[entry("a1", "cutaway", {"asset": "pic"}, 4, 9)])
    doc["slots"] = [slot_row(**extra)]
    return doc


def test_lut_follow_is_a_bool_and_absent_is_false():
    edl = synthetic_edl()
    _edl.check_beats(cutaway_beats(), edl, VOCAB)
    for value in (True, False):
        _edl.check_beats(cutaway_beats(lut_follow=value), edl, VOCAB)
    for value in (1, "true", None, 0):
        assert refused(_edl.check_beats, cutaway_beats(lut_follow=value), edl, VOCAB).code == "bad_lut_follow"
    assert _edl.followed_slots(cutaway_beats()) == set() and _edl.followed_slots(cutaway_beats(lut_follow=True)) == {"pic"}
    assert _edl.followed_slots(cutaway_beats(lut_follow=False)) == set()


@pytest.mark.parametrize("preset, params", [("cutaway", {"asset": "pic"}), ("pip", {"asset": "pic"}), ("focus_card", {"asset": "pic"}), ("carousel", {"asset": "pic"}),
                                              ("split", {"asset": "pic"})])
def test_true_passes_on_the_slot_of_each_kind_of_beat_that_has_a_picture(preset, params):
    try:
        e = entry("a1", preset, params, 4, 9)
    except KeyError:
        pytest.skip(preset)
    if preset not in VOCAB["presets"]:
        pytest.skip(preset)
    doc = beats_of(layouts=[e])
    doc["slots"] = [slot_row(lut_follow=True)]
    _edl.check_beats(doc, synthetic_edl(), VOCAB)


def span(i, look, a, b):
    return {"id": i, "look": look, "word_from": a, "word_to": b}


def resolve(spans=(), video=None, edl=None):
    edl = edl or synthetic_edl()
    if video:
        edl["lut_grade"] = {"look": video}
    beats = beats_of()
    beats["lut_grades"] = list(spans)
    return _edl.resolve_lut_grades(edl, beats, DATA)


def shape(rows):
    return [(r["id"], r["look"], r["start_frame"], r["end_frame"]) for r in rows]


def test_a_video_look_alone_is_one_row_and_a_span_inside_it_splits_it_in_three():
    n = synthetic_edl()["out_frames"]
    assert shape(resolve(video="cool-teal")[0]) == [("video", "cool-teal", 0, n)]
    rows, dropped = resolve([span("g1", "mono-clean", 3, 5)], video="cool-teal")
    assert dropped == [] and [r[0] for r in shape(rows)] == ["video", "g1", "video"]
    assert rows[0]["end_frame"] == rows[1]["start_frame"] and rows[1]["end_frame"] == rows[2]["start_frame"] and rows[0]["start_frame"] == 0 and rows[2]["end_frame"] == n
    assert resolve() == ([], []) and len(resolve([span("g1", "mono-clean", 3, 5)])[0]) == 1


def test_a_first_word_that_opens_range_one_starts_the_span_on_the_cut_and_a_start_inside_a_word_moves_forward():
    edl = synthetic_edl()
    rows, _ = resolve([span("g1", "mono-clean", 10, 11)], edl=edl)
    assert rows[0]["start_frame"] == _edl.range_table(edl)[1][0] == 150
    over = synthetic_edl()
    over["words"][2] = dict(over["words"][2], start=0.85, end=1.2)      # word 1 is spoken 0.6 to 0.9: word 2 starts two frames inside it
    natural = _edl._frame_at(0.85, FPS, over["out_frames"])
    rows, _ = resolve([span("g1", "mono-clean", 2, 3)], edl=over)
    assert rows[0]["start_frame"] > natural


def test_spans_never_share_a_frame_and_an_emptied_span_is_dropped_as_lut_grade_overlap():
    rows, dropped = resolve([span("g1", "mono-clean", 3, 6), span("g2", "cool-teal", 5, 8)])
    assert dropped == [] and rows[0]["end_frame"] <= rows[1]["start_frame"] and rows[0]["end_frame"] == rows[1]["start_frame"]
    edl = synthetic_edl()
    edl["words"][4] = dict(edl["words"][4], start=edl["words"][3]["start"], end=edl["words"][3]["end"])      # two spans start on the same frame
    rows, dropped = resolve([span("g1", "mono-clean", 3, 3), span("g2", "cool-teal", 4, 4)], edl=edl)
    assert dropped == [{"id": "g1", "reason": "lut_grade_overlap"}] and [r["id"] for r in rows] == ["g2"]


def tl_beats(entries, rows):
    return {"beats": entries, "lut_grades": rows}


def row(i, look, a, b):
    return {"id": i, "look": look, "start_frame": a, "end_frame": b}


def cut_entry(a, b, eid="a1", **params):
    return {"id": eid, "preset": "cutaway", "params": dict({"asset": "pic"}, **params), "start_frame": a, "end_frame": b}


def test_the_majority_look_wins_a_tie_goes_to_the_earlier_look_and_nothing_follows_unfollowed_or_ungraded():
    rows = [row("g1", "cool-teal", 0, 10), row("g2", "mono-clean", 10, 40)]
    got = _edl.cutaway_looks(tl_beats([cut_entry(5, 30)], rows), {"pic"}, VOCAB)
    assert got == {"pic": {"look": "mono-clean", "entry": "a1", "start_frame": 5, "end_frame": 30}}
    assert _edl.cutaway_looks(tl_beats([cut_entry(5, 15)], rows), {"pic"}, VOCAB)["pic"]["look"] == "cool-teal"      # 5 frames each: the earlier one
    assert _edl.cutaway_looks(tl_beats([cut_entry(5, 30)], rows), set(), VOCAB) == {}
    assert _edl.cutaway_looks(tl_beats([cut_entry(50, 60)], rows), {"pic"}, VOCAB) == {}
    assert _edl.cutaway_looks({"beats": [cut_entry(5, 30)]}, {"pic"}, VOCAB) == {}


def test_every_slot_of_a_carousel_follows_or_not_on_its_own_switch():
    car = {"id": "a2", "preset": "carousel", "params": {"asset": "p1", "asset2": "p2", "asset3": "p3"}, "start_frame": 0, "end_frame": 30}
    got = _edl.cutaway_looks(tl_beats([car], [row("g1", "cool-teal", 0, 30)]), {"p1", "p3"}, VOCAB)
    assert sorted(got) == ["p1", "p3"] and got["p1"]["look"] == "cool-teal"


def test_no_look_changes_nothing_in_the_timeline():
    edl = synthetic_edl()
    plain = _edl.resolve_timeline(edl, beats_of(), VOCAB, DATA)
    with_row = beats_of()
    with_row["slots"] = [slot_row(lut_follow=False)]
    assert "lut_grades" not in plain and _edl.resolve_timeline(edl, with_row, VOCAB, DATA) == plain
    edl["lut_grade"] = {"look": "cool-teal"}
    drawn = _edl.resolve_timeline(edl, beats_of(), VOCAB, DATA)
    assert shape(drawn["lut_grades"]) == [("video", "cool-teal", 0, edl["out_frames"])]
    assert {k: v for k, v in drawn.items() if k != "lut_grades"} == plain
