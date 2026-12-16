"""The looks of the caption review (runtime/captions.py, package VQ-P10b): the video's look, a look over words (`grade`), the cutaway that follows the look (`slot_grade`),
what the view and the `*_current` functions make of them. Pure: no file, no engine. The words are the fictional ones of media_kit.py.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_captions_lut_grades.py
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

import standin_tree as st
from media_kit import transcript

cap = st.load("captions")
REPO = Path(__file__).resolve().parents[2]
LOOKS = {"warm-daylight", "mono-clean", "cool-teal"}


def fresh():
    return cap.start_edited(transcript()), cap.new_review()


def apply(edited, review, edits, *, looks=LOOKS, slots=("s1", "s2"), animate=None, beats=(1, 2, 3)):
    return cap.apply_edits(edited, review, edits, revision=review["revision"], proposals={}, beats=set(beats), slots=set(slots), looks=looks, animate=animate)


def refusal(edited, review, edits, **kw):
    with pytest.raises(cap.CaptionError) as caught:
        apply(edited, review, edits, **kw)
    return caught.value


def span(look, first, last):
    return {"op": "grade", "look": look, "word_from": first, "word_to": last}


def test_the_video_look_is_set_replaced_and_cleared():
    edited, review = fresh()
    _, one, counts = apply(edited, review, [{"op": "grade", "look": "warm-daylight"}])
    assert one["lut_grade"] == "warm-daylight" and one["revision"] == review["revision"] + 1
    assert counts == {"edited": 0, "split": 0, "merged": 0, "deleted": 0}
    _, two, _ = apply(edited, one, [{"op": "grade", "look": "mono-clean"}])
    assert two["lut_grade"] == "mono-clean"
    _, none, _ = apply(edited, two, [{"op": "grade", "clear": True}])
    assert none["lut_grade"] is None
    assert refusal(edited, review, [{"op": "grade", "look": "sepia"}]).code == "unknown_look"
    assert refusal(edited, review, [{"op": "grade", "look": "sepia"}]).field == "edits[0].look"
    assert refusal(edited, review, [{"op": "grade", "look": 3}]).code == "unknown_look"
    assert refusal(edited, review, [{"op": "grade", "look": "warm-daylight"}], looks=None).code == "look_unavailable"
    assert refusal(edited, review, [span("warm-daylight", 1, 2)], looks=None).code == "look_unavailable"
    assert refusal(edited, review, [{"op": "grade", "clear": False}]).code == "bad_edit"
    assert refusal(edited, review, [{"op": "grade", "clear": "yes"}]).code == "bad_edit"


def test_any_other_key_set_is_a_bad_edit():
    edited, review = fresh()
    for bad in ({"op": "grade"}, {"op": "grade", "look": "warm-daylight", "clear": True}, {"op": "grade", "look": "warm-daylight", "word_from": 1},
                {"op": "grade", "look": "warm-daylight", "word_to": 1}, {"op": "grade", "id": "g1"}, {"op": "grade", "id": "g1", "look": "mono-clean", "clear": True},
                {"op": "grade", "look": "warm-daylight", "word_from": 1, "word_to": 2, "id": "g1"}, {"op": "grade", "word_from": 1, "word_to": 2}):
        err = refusal(edited, review, [bad])
        assert err.code == "bad_edit" and err.field == "edits[0]", bad
    assert refusal(edited, review, [{"op": "grade", "look": "warm-daylight", "colour": 1}]).code == "unknown_field"
    assert refusal(edited, review, [{"op": "grade", "look": "warm-daylight", "start": 1.0}]).code == "time_not_accepted"


def test_a_span_is_stored_in_origin_numbering_and_removed_by_its_id():
    edited, review = fresh()
    _, one, _ = apply(edited, review, [span("mono-clean", 4, 6), span("warm-daylight", 1, 2)])
    assert one["lut_grades"] == [{"id": "g1", "look": "mono-clean", "from": 4, "to": 6}, {"id": "g2", "look": "warm-daylight", "from": 1, "to": 2}]
    _, gone, _ = apply(edited, one, [{"op": "grade", "id": "g1", "clear": True}])
    assert [r["id"] for r in gone["lut_grades"]] == ["g2"]
    _, again, _ = apply(edited, gone, [span("cool-teal", 4, 4)])
    assert [r["id"] for r in again["lut_grades"]] == ["g1", "g2"]                      # the smallest free number, sorted by it
    err = refusal(edited, one, [{"op": "grade", "id": "g9", "clear": True}])
    assert err.code == "unknown_lut_grade" and err.field == "edits[0].id"
    assert refusal(edited, one, [{"op": "grade", "id": "g1", "clear": False}]).code == "bad_edit"
    split, split_review, _ = apply(edited, review, [{"op": "split", "index": 0, "parts": ["a", "b"]}])
    _, over_split, _ = apply(split, split_review, [span("mono-clean", 2, 3)])
    assert over_split["lut_grades"][0]["from"] == 1 and over_split["lut_grades"][0]["to"] == 2      # the numbering of transcript.json, not the edited words'


def test_a_span_refusals_in_order():
    edited, review = fresh()
    n = len(edited["words"])
    for bad in (span("mono-clean", 3, 2), span("mono-clean", -1, 2), span("mono-clean", 1, n), span("mono-clean", "1", 2), span("mono-clean", True, 2)):
        err = refusal(edited, review, [bad])
        assert err.code == "lut_grade_words" and err.field == "edits[0]"
    assert refusal(edited, review, [span("sepia", 3, 2)]).code == "unknown_look"                         # the look is checked before the words
    _, one, _ = apply(edited, review, [span("mono-clean", 2, 4)])
    for touching in (span("cool-teal", 4, 5), span("cool-teal", 0, 2), span("cool-teal", 3, 3), span("cool-teal", 0, n - 1)):
        err = refusal(edited, one, [touching])
        assert err.code == "lut_grade_overlap" and err.field == "edits[0]", touching
    assert len(apply(edited, one, [span("cool-teal", 5, 6), span("cool-teal", 0, 1)])[1]["lut_grades"]) == 3
    assert refusal(edited, review, [span("mono-clean", 1, 2), span("cool-teal", 2, 3)]).code == "lut_grade_overlap"      # two in one request


def test_the_ninety_nine_row_bound():
    edited, review = fresh()
    stored = dict(review, lut_grades=[{"id": f"g{k}", "look": "mono-clean", "from": 1000 + 2 * k, "to": 1000 + 2 * k} for k in range(1, 100)])
    assert len(cap.check_review(stored)["lut_grades"]) == 99
    err = refusal(edited, stored, [span("mono-clean", 0, 0)])
    assert err.code == "too_many_lut_grades" and err.field == "edits[0]"
    assert cap.LUT_GRADES_MAX == 99


def test_a_merge_that_joins_two_spans_is_refused_and_changes_nothing():
    edited, review = fresh()
    _, two, _ = apply(edited, review, [span("mono-clean", 2, 2), span("cool-teal", 3, 3)])
    before = repr(two)
    err = refusal(edited, two, [{"op": "merge", "from": 2, "to": 3}])
    assert err.code == "lut_grade_overlap" and err.field == "edits" and repr(two) == before
    _, fine, _ = apply(edited, two, [{"op": "merge", "from": 0, "to": 1}])                            # a merge elsewhere is fine
    assert len(fine["lut_grades"]) == 2
    _, kept, _ = apply(edited, two, [{"op": "split", "index": 2, "parts": ["a", "b"]}])                 # a split keeps both spans apart
    assert [r["from"] for r in kept["lut_grades"]] == [2, 3]


def test_a_delete_of_every_word_of_a_span_leaves_the_row_and_the_view_marks_it_lost():
    edited, review = fresh()
    _, one, _ = apply(edited, review, [span("mono-clean", 6, 7), {"op": "grade", "look": "warm-daylight"}])
    cut, kept, counts = apply(edited, one, [{"op": "delete", "index": 6}, {"op": "delete", "index": 7}])
    assert counts["deleted"] == 2 and kept["lut_grades"] == one["lut_grades"]
    looks = cap.view(cut, kept, {}, {}, {})["looks"]
    assert looks["video"] == "warm-daylight"
    assert looks["spans"] == [{"id": "g1", "look": "mono-clean", "word_from": None, "word_to": None, "lost": True}]
    part, kept2, _ = apply(edited, one, [{"op": "delete", "index": 6}])
    only = cap.view(part, kept2, {}, {}, {})["looks"]["spans"][0]
    assert only["lost"] is False and only["word_from"] == 6 and only["word_to"] == 6
    rows, lost = cap.lut_grades_current(kept, cut, set(range(len(cut["words"]))))
    assert rows == [] and lost == ["g1"]


def test_slot_grade_on_a_script_slot_and_an_added_layout_slot():
    edited, review = fresh()
    _, on, _ = apply(edited, review, [{"op": "slot_grade", "slot": "s1", "follow": True}])
    assert on["slot_follow"] == {"s1": True}
    _, off, _ = apply(edited, on, [{"op": "slot_grade", "slot": "s1", "follow": False}])
    assert off["slot_follow"] == {}
    _, off_again, _ = apply(edited, off, [{"op": "slot_grade", "slot": "s2", "follow": False}])      # off for a slot that is not on: nothing to remove
    assert off_again["slot_follow"] == {}
    err = refusal(edited, review, [{"op": "slot_grade", "slot": "nope", "follow": True}])
    assert err.code == "unknown_slot" and err.field == "edits[0].slot"
    for bad in ("yes", 1, None, 0):
        err = refusal(edited, review, [{"op": "slot_grade", "slot": "s1", "follow": bad}])
        assert err.code == "bad_follow" and err.field == "edits[0].follow", bad
    for bad in ({"op": "slot_grade", "slot": "s1"}, {"op": "slot_grade", "follow": True}, {"op": "slot_grade", "slot": "s1", "follow": True, "look": "x"}):
        assert refusal(edited, review, [bad]).code in ("bad_edit", "unknown_field")

    def animate(block, params, where):
        return {"block": block, "preset": "picture", "params": params, "asset_param": "src"}
    add = {"op": "animation", "block": "oh:picture-card", "params": {}, "word_from": 1, "word_to": 2}
    _, layout, _ = apply(edited, review, [add], animate=animate)
    _, layout_on, _ = apply(edited, layout, [{"op": "slot_grade", "slot": "a1", "follow": True}], animate=animate)
    assert layout_on["slot_follow"] == {"a1": True}
    _, removed, _ = apply(edited, layout_on, [{"op": "animation", "id": "a1", "remove": True}], animate=animate)
    assert removed["slot_follow"] == {} and removed["animations"] == []                               # the removed layout takes its follow with it


def test_check_review_refuses_every_breach_and_loads_a_review_without_the_keys():
    _, review = fresh()
    old = {k: v for k, v in review.items() if k not in ("lut_grade", "lut_grades", "slot_follow")}
    loaded = cap.check_review(old)
    assert loaded["lut_grade"] is None and loaded["lut_grades"] == [] and loaded["slot_follow"] == {}
    row = {"id": "g1", "look": "mono-clean", "from": 1, "to": 2}
    bad = [("lut_grade", 3), ("lut_grade", "Warm"), ("lut_grade", ""), ("lut_grade", "a" * 33), ("lut_grade", "-x"),
           ("lut_grades", "x"), ("lut_grades", [row] * 2), ("lut_grades", [dict(row, id="x1")]), ("lut_grades", [dict(row, id="g0")]), ("lut_grades", [dict(row, id="g100")]),
           ("lut_grades", [dict(row, look="Bad")]), ("lut_grades", [dict(row, **{"from": 3})]), ("lut_grades", [dict(row, **{"from": -1})]), ("lut_grades", [dict(row, **{"from": True})]),
           ("lut_grades", [dict(row, extra=1)]), ("lut_grades", [{"id": "g1", "look": "mono-clean", "from": 1}]), ("lut_grades", ["g1"]),
           ("lut_grades", [dict(row, id="g2"), dict(row, id="g1", **{"from": 5, "to": 6})]),                 # not sorted by the number
           ("lut_grades", [dict(row, id=f"g{k}", **{"from": 3 * k, "to": 3 * k}) for k in range(1, 101)]),
           ("slot_follow", []), ("slot_follow", {"s1": False}), ("slot_follow", {"s1": 1}), ("slot_follow", {"A b": True}), ("slot_follow", {1: True}),
           ("slot_follow", {f"s{k}": True for k in range(cap.STOCK_SLOTS_MAX + cap.ANIMATIONS_MAX + 1)})]
    for key, value in bad:
        with pytest.raises(cap.CaptionError) as caught:
            cap.check_review(dict(review, **{key: value}))
        assert caught.value.code == "review_unreadable" and caught.value.field == key, (key, value)
    assert cap.check_review(dict(review, lut_grade="warm-daylight", lut_grades=[row], slot_follow={"s1": True}))["lut_grades"] == [row]


def test_lut_grades_current_moves_a_row_to_the_live_words():
    edited, review = fresh()
    _, one, _ = apply(edited, review, [span("mono-clean", 4, 6), span("cool-teal", 1, 2)])
    live = set(range(len(edited["words"])))
    rows, lost = cap.lut_grades_current(one, edited, live)
    assert lost == [] and rows == [{"id": "g2", "look": "cool-teal", "word_from": 1, "word_to": 2}, {"id": "g1", "look": "mono-clean", "word_from": 4, "word_to": 6}]
    rows, lost = cap.lut_grades_current(one, edited, live - {4, 6})                                      # shrunk to the live words
    assert [r for r in rows if r["id"] == "g1"] == [{"id": "g1", "look": "mono-clean", "word_from": 5, "word_to": 5}]
    rows, lost = cap.lut_grades_current(one, edited, live - {4, 5, 6})
    assert lost == ["g1"] and [r["id"] for r in rows] == ["g2"]


def test_slot_look_by_weight_with_a_tie_and_no_look():
    edited, review = fresh()
    words = edited["words"]
    assert cap.slot_look(review, words, 0, 5) is None                                                    # no look anywhere
    video = dict(review, lut_grade="warm-daylight")
    assert cap.slot_look(video, words, 0, 5) == "warm-daylight"
    _, spans, _ = apply(edited, video, [span("mono-clean", 2, 4)])                                       # a span inside the video's look: 3 words against 3
    assert cap.slot_look(spans, words, 0, 5) == "warm-daylight"                                         # a tie: the one whose first word is earlier
    assert cap.slot_look(spans, words, 2, 7) == "mono-clean"                                             # 3 words of the span, 3 of the video; the span's first word is earlier
    assert cap.slot_look(spans, words, 2, 6) == "mono-clean"
    assert cap.slot_look(spans, words, 4, 7) == "warm-daylight"                                          # 1 word of the span against 3
    only = apply(edited, review, [span("cool-teal", 3, 3)])[1]
    assert cap.slot_look(only, words, 0, 5) == "cool-teal" and cap.slot_look(only, words, 0, 2) is None
    longer = [dict(w) for w in words]
    longer[3] = dict(longer[3], end=longer[3]["start"] + 5.0)                                            # a long word weighs more than a short one
    two = apply(edited, dict(review, lut_grade="warm-daylight"), [span("cool-teal", 3, 3)])[1]
    assert cap.slot_look(two, longer, 0, 5) == "cool-teal"


def test_the_view_gives_the_follow_and_the_predicted_look_of_each_slot():
    edited, review = fresh()
    _, one, _ = apply(edited, review, [{"op": "grade", "look": "mono-clean"}, {"op": "slot_grade", "slot": "s1", "follow": True}])
    beats = {"report": [{"beat": 1, "preset": "p", "matched": True, "word_from": 1, "word_to": 3, "score": 1.0}],
             "slots": [{"slot": "s1", "beat": 1, "param": "src", "type": "image", "description": "x"}, {"slot": "s2", "beat": 2, "param": "src", "type": "image", "description": "y"}]}
    rows = {r["slot"]: r for r in cap.view(edited, one, {}, beats, {})["slots"]}
    assert rows["s1"]["follow"] is True and rows["s1"]["look"] == "mono-clean"
    assert rows["s2"]["follow"] is False and rows["s2"]["look"] is None                                  # a beat with no row in the view has no words


def test_the_limits_and_the_look_name_equal_the_renderers():
    text = (REPO / "providers/renderer/_edl.py").read_text()
    assert int(re.search(r"^LUT_GRADES_MAX = (\d+)", text, re.M).group(1)) == cap.LUT_GRADES_MAX
    assert re.search(r'^LUT_GRADE_ID = re\.compile\(r"([^"]+)"\)', text, re.M).group(1) == cap.LUT_GRADE_ID.pattern
    grade = (REPO / "providers/renderer/_lut_grade.py").read_text()
    assert re.search(r'^NAME = re\.compile\(r"([^"]+)"\)', grade, re.M).group(1) == cap.LOOK_NAME.pattern
