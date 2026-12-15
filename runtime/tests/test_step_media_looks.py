"""The looks of the caption review reach beats.json and the edit list (runtime/step_media.py `_align`, package VQ-P10b): the spans (`lut_grades`), the follow of a cutaway
(`slots[].lut_follow`), the video's look (`lut_grade` of the edit list), the result counts, the step that stops on a look with no live word, and a video with no look that keeps
its files byte for byte. The engine is the kit's fake one; the words are the fictional ones of media_kit.py.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_step_media_looks.py
"""
from __future__ import annotations

import json
from pathlib import Path

import standin_tree as st
from media_kit import flag, open_items, ops, run_task, to_review, work_file, world  # noqa: F401  (world is a fixture)

cap = st.load("captions")
SLOTS = [{"slot": "s1", "beat": 1, "param": "src", "type": "image", "description": "a chart"}, {"slot": "s2", "beat": 2, "param": "src", "type": "image", "description": "a map"}]


def with_slots(world):
    """The fake engine's final `align` also writes two slot rows, as the engine does for a script with pictures; the bytes it wrote are kept in `world["written"]`."""
    engine = world["engine"]
    plain = engine._align

    def align(args):
        done = plain(args)
        if str(flag(args, "--out")).endswith("/beats.json"):
            path = Path(flag(args, "--out"))
            doc = json.loads(path.read_text())
            doc["slots"] = [dict(s) for s in SLOTS]
            path.write_text(json.dumps(doc))
            world["written"] = path.read_bytes()
        return done

    engine._align = align


def go(world, review):
    task = to_review(world)
    work_file(world, "review.json").write_text(json.dumps(review))
    [item] = open_items(world, task)
    ops.answer(world["path"], item["id"], "continue")
    return task, run_task(world, task)


def test_looks_reach_beats_json_and_the_edit_list(world):
    with_slots(world)
    review = cap.new_review()
    review["lut_grade"] = "warm-daylight"
    review["lut_grades"] = [{"id": "g1", "look": "mono-clean", "from": 4, "to": 5}, {"id": "g2", "look": "cool-teal", "from": 1, "to": 2}]
    review["slot_follow"] = {"s2": True}
    _, out = go(world, review)
    assert out["ok"] is True and out.get("stopped") == "deliver", out
    beats = json.loads(work_file(world, "beats.json").read_text())
    assert beats["lut_grades"] == [{"id": "g2", "look": "cool-teal", "word_from": 1, "word_to": 2}, {"id": "g1", "look": "mono-clean", "word_from": 4, "word_to": 5}]
    assert beats["slots"][0] == SLOTS[0] and "lut_follow" not in beats["slots"][0]            # never `lut_follow: false`: absent is false
    assert beats["slots"][1] == dict(SLOTS[1], lut_follow=True)
    edl = json.loads(work_file(world, "edl.json").read_text())
    assert edl["lut_grade"] == {"look": "warm-daylight"}


def test_the_result_counts_hold_the_looks_only_when_there_is_one(world):
    with_slots(world)
    review = cap.new_review()
    review["lut_grade"] = "mono-clean"
    review["lut_grades"] = [{"id": "g1", "look": "cool-teal", "from": 1, "to": 2}]
    review["slot_follow"] = {"s1": True, "s2": True}
    task, out = go(world, review)
    ctx = st.load("ops_core").context(world["path"])
    state = ctx["store"].task_get(ctx["conn"], task)["step_state"]
    result = state["steps"]["align"]["result"]
    assert result["looks"] == {"video": True, "spans": 1, "followed": 2}


def test_a_video_with_no_look_keeps_its_files_byte_for_byte(world):
    with_slots(world)
    review = cap.new_review()
    for key in ("lut_grade", "lut_grades", "slot_follow"):
        review.pop(key)                                                                   # a review stored before the looks existed
    task, out = go(world, review)
    assert out["ok"] is True and out.get("stopped") == "deliver", out
    assert work_file(world, "beats.json").read_bytes() == world["written"]               # the bytes the engine wrote, not rewritten
    edl = json.loads(work_file(world, "edl.json").read_text())
    assert "lut_grade" not in edl
    beats = json.loads(work_file(world, "beats.json").read_text())
    assert "lut_grades" not in beats and all("lut_follow" not in s for s in beats["slots"])
    assert "looks" not in json.dumps(out)


def test_a_look_with_no_live_word_stops_the_align_step_with_lut_grade_lost(world):
    review = cap.new_review()
    review["lut_grades"] = [{"id": "g1", "look": "cool-teal", "from": 40, "to": 41}]
    _, out = go(world, review)
    assert out["ok"] is False and "lut_grade_lost" in json.dumps(out) and "g1" in json.dumps(out)
