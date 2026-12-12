"""The review's sound choices (package VQ-P5-2; runtime/captions.py `audio_*` edits, `view`, `audio_current`, and runtime/ops_media_edit.py): the bed, the effect of each event kind, the
effects left out and the effects added at a word or a beat, each naming an item of the project's audio library of the right kind; the closed refusals; the stored shape; and the approval of
the sounds voided by any change of the choices. No renderer runs; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_captions_audio.py
"""
from __future__ import annotations

import copy
import json

import pytest

import standin_tree as st
from audio_kit import add_item, audio_library, refused, use_engine
from media_kit import media, ops_core, to_review, transcript, work_file, world  # noqa: F401  (world is a fixture)

captions = st.load("captions")
ops_media_edit = st.load("ops_media_edit")

ITEMS = {"calm-loop": "music", "pop": "sfx", "whoosh": "sfx"}


def apply(edits, review=None, items=ITEMS):
    edited = captions.start_edited(transcript())
    review = review or captions.new_review()
    out, new, counts = captions.apply_edits(edited, review, edits, revision=review["revision"], proposals=captions.retake_ranges({"proposals": []}), beats={1, 2}, slots=set(), audio_items=items)
    return out, new


def refusal(edits, review=None, items=ITEMS) -> str:
    with pytest.raises(captions.CaptionError) as e:
        apply(edits, review, items)
    return f"{e.value.code} {e.value.field}".strip()


def test_a_new_review_has_no_sound_and_the_stored_form_is_checked():
    review = captions.new_review()
    assert review["audio"] == {}
    assert captions.check_review(copy.deepcopy(review))["audio"] == {}
    for bad in ({"bed": {"item": "Calm"}}, {"bed": {"item": "calm-loop", "dropouts": "everywhere"}}, {"bed": {"item": "calm-loop", "gain_db": 99}}, {"sfx_by_event": {"cut": None}},
                {"sfx_by_event": {"flash": "pop"}}, {"sfx_off": ["cut-2", "cut-1"]}, {"sfx_off": ["nonsense"]}, {"sfx": [{"id": "s1", "item": "pop"}]},
                {"sfx": [{"id": "s1", "item": "pop", "word": 1, "beat": 1}]}, {"sfx": [{"id": "s2", "item": "pop", "word": 1}, {"id": "s1", "item": "pop", "word": 2}]},
                {"sfx": [{"id": "s1", "item": "pop", "word": -1}]}, {"extra": 1}, []):
        broken = copy.deepcopy(review)
        broken["audio"] = bad
        with pytest.raises(captions.CaptionError) as e:
            captions.check_review(broken)
        assert (e.value.code, e.value.field) == ("review_unreadable", "audio"), bad


def test_the_bed_takes_a_music_item_a_gain_and_the_dropouts_and_null_removes_it():
    _, review = apply([{"op": "audio_bed", "item": "calm-loop", "gain_db": -18.5, "dropouts": "turns"}])
    assert review["audio"] == {"bed": {"item": "calm-loop", "gain_db": -18.5, "dropouts": "turns"}} and review["revision"] == 1
    _, none = apply([{"op": "audio_bed", "item": "calm-loop", "dropouts": "none"}])
    assert none["audio"]["bed"] == {"item": "calm-loop", "dropouts": []}
    _, again = apply([{"op": "audio_bed", "item": "calm-loop", "gain_db": -30}], review=review)
    assert again["audio"]["bed"] == {"item": "calm-loop", "gain_db": -30, "dropouts": "turns"}      # a later edit keeps what it does not name
    _, gone = apply([{"op": "audio_bed", "item": None}], review=review)
    assert gone["audio"] == {}
    assert refusal([{"op": "audio_bed", "item": "pop"}]) == "audio_kind edits[0].item"
    assert refusal([{"op": "audio_bed", "item": "missing"}]) == "audio_item_unknown edits[0].item"
    assert refusal([{"op": "audio_bed", "item": "calm-loop"}], items={}) == "audio_item_unknown edits[0].item"
    assert refusal([{"op": "audio_bed", "item": "calm-loop", "gain_db": 13}]).startswith("bad_gain")
    assert refusal([{"op": "audio_bed", "item": "calm-loop", "gain_db": True}]).startswith("bad_gain")
    assert refusal([{"op": "audio_bed", "item": "calm-loop", "dropouts": [1, 2]}]).startswith("bad_choice")
    assert refusal([{"op": "audio_bed", "item": "Bad Id"}]).startswith("bad_choice")
    assert refusal([{"op": "audio_bed", "item": None, "gain_db": -3}]).startswith("unknown_field")
    assert refusal([{"op": "audio_bed"}]).startswith("bad_edit")


def test_an_event_takes_a_sound_effect_and_null_clears_it():
    _, review = apply([{"op": "audio_event", "event": "cut", "item": "whoosh"}, {"op": "audio_event", "event": "keyword", "item": "pop"}])
    assert review["audio"] == {"sfx_by_event": {"cut": "whoosh", "keyword": "pop"}}
    _, one = apply([{"op": "audio_event", "event": "cut", "item": None}], review=review)
    assert one["audio"] == {"sfx_by_event": {"keyword": "pop"}}
    _, none = apply([{"op": "audio_event", "event": "keyword", "item": None}], review=one)
    assert none["audio"] == {}
    assert refusal([{"op": "audio_event", "event": "cut", "item": "calm-loop"}]) == "audio_kind edits[0].item"
    assert refusal([{"op": "audio_event", "event": "cut", "item": "nope"}]) == "audio_item_unknown edits[0].item"
    assert refusal([{"op": "audio_event", "event": "flash", "item": "pop"}]).startswith("bad_choice")
    assert refusal([{"op": "audio_event", "event": "cut"}]).startswith("bad_choice")


def test_an_effect_is_added_at_a_word_or_a_beat_and_removed():
    _, review = apply([{"op": "audio_sfx_add", "id": "s2", "item": "pop", "word": 3, "gain_db": -6}, {"op": "audio_sfx_add", "id": "s1", "item": "whoosh", "beat": 2}])
    assert review["audio"]["sfx"] == [{"id": "s1", "item": "whoosh", "beat": 2}, {"id": "s2", "item": "pop", "word": 3, "gain_db": -6}]
    assert captions.check_review(copy.deepcopy(review))["audio"] == review["audio"]
    _, fewer = apply([{"op": "audio_sfx_remove", "id": "s1"}], review=review)
    assert fewer["audio"]["sfx"] == [{"id": "s2", "item": "pop", "word": 3, "gain_db": -6}]
    _, none = apply([{"op": "audio_sfx_remove", "id": "s2"}], review=fewer)
    assert none["audio"] == {}
    assert refusal([{"op": "audio_sfx_add", "id": "s1", "item": "pop", "word": 3}], review=review).startswith("bad_choice")      # the id is taken
    assert refusal([{"op": "audio_sfx_add", "id": "x1", "item": "pop", "word": 3}]).startswith("bad_choice")
    assert refusal([{"op": "audio_sfx_add", "id": "s1", "item": "pop"}]).startswith("bad_edit")
    assert refusal([{"op": "audio_sfx_add", "id": "s1", "item": "pop", "word": 3, "beat": 1}]).startswith("bad_edit")
    assert refusal([{"op": "audio_sfx_add", "id": "s1", "item": "pop", "word": 99}]).endswith("edits[0].word")
    assert refusal([{"op": "audio_sfx_add", "id": "s1", "item": "pop", "beat": 9}]) == "unknown_beat edits[0].beat"
    assert refusal([{"op": "audio_sfx_add", "id": "s1", "item": "calm-loop", "word": 1}]) == "audio_kind edits[0].item"
    assert refusal([{"op": "audio_sfx_remove", "id": "s7"}]) == "unknown_sfx edits[0].id"


def test_at_most_99_effects_and_99_rows_left_out():
    rows = [{"id": f"s{n}", "item": "pop", "word": 1} for n in range(1, 100)]
    review = captions.new_review()
    review["audio"] = {"sfx": rows}
    assert refusal([{"op": "audio_sfx_add", "id": "s1", "item": "pop", "word": 2}], review=review).startswith("too_many_sfx")      # the cap is said, not a bad id
    assert refusal([{"op": "audio_sfx_add", "id": "s50", "item": "pop", "word": 2}], review=review).startswith("too_many_sfx")
    review["audio"]["sfx"] = rows[:-1]      # 98 rows: the 99th is the last one that fits, and a taken id is still a bad id
    _, full = apply([{"op": "audio_sfx_add", "id": "s99", "item": "pop", "word": 2}], review=review)
    assert len(full["audio"]["sfx"]) == 99
    assert refusal([{"op": "audio_sfx_add", "id": "s1", "item": "pop", "word": 2}], review=review).startswith("bad_choice")
    review["audio"]["sfx"] = rows
    off = captions.new_review()
    off["audio"] = {"sfx_off": sorted(f"cut-{n}" for n in range(1, 100))}
    assert refusal([{"op": "audio_sfx_off", "id": "cut-100", "off": True}], review=off).startswith("too_many_sfx")


def test_a_row_is_left_out_and_put_back():
    _, review = apply([{"op": "audio_sfx_off", "id": "cut-2", "off": True}, {"op": "audio_sfx_off", "id": "card-b1", "off": True}, {"op": "audio_sfx_off", "id": "cut-2", "off": True}])
    assert review["audio"] == {"sfx_off": ["card-b1", "cut-2"]}
    _, back = apply([{"op": "audio_sfx_off", "id": "cut-2", "off": False}, {"op": "audio_sfx_off", "id": "card-b1", "off": False}], review=review)
    assert back["audio"] == {}
    assert refusal([{"op": "audio_sfx_off", "id": "cut", "off": True}]).startswith("bad_choice")
    assert refusal([{"op": "audio_sfx_off", "id": "cut-1", "off": "yes"}]).startswith("bad_choice")
    assert refusal([{"op": "audio_sfx_off", "id": "cut-1"}]).startswith("bad_choice")


def test_an_unknown_field_or_op_is_refused_and_nothing_is_applied():
    assert refusal([{"op": "audio_bed", "item": "calm-loop", "volume": 3}]).startswith("unknown_field")
    assert refusal([{"op": "audio_mix", "item": "calm-loop"}]).startswith("unknown_edit")
    review = captions.new_review()
    with pytest.raises(captions.CaptionError):
        apply([{"op": "audio_bed", "item": "calm-loop"}, {"op": "audio_event", "event": "cut", "item": "nope"}], review)
    assert review["audio"] == {}


def test_the_view_shows_the_choices_and_the_library_by_kind():
    edited = captions.start_edited(transcript())
    review = captions.new_review()
    review["audio"] = {"bed": {"item": "calm-loop", "gain_db": -20}, "sfx_by_event": {"cut": "whoosh"}, "sfx_off": ["cut-1"], "sfx": [{"id": "s1", "item": "pop", "word": 2}]}
    library = [{"id": "calm-loop", "kind": "music", "seconds": 30.0, "licence": "mine", "source": "own"}, {"id": "pop", "kind": "sfx", "seconds": 0.5, "licence": "mine too", "source": "own"}]
    shown = captions.view(edited, review, {"proposals": []}, {"report": [], "slots": []}, {}, library)["audio"]
    assert shown["bed"] == {"item": "calm-loop", "gain_db": -20, "dropouts": "turns", "missing": False}
    assert shown["events"]["cut"] == {"item": "whoosh", "missing": True} and shown["events"]["card"] is None
    assert shown["off"] == ["cut-1"] and shown["sfx"][0]["word"] == 2 and shown["sfx"][0]["missing"] is False and shown["sfx"][0]["lost"] is False
    assert [i["id"] for i in shown["library"]["music"]] == ["calm-loop"] and [i["id"] for i in shown["library"]["sfx"]] == ["pop"]
    assert set(shown["library"]["sfx"][0]) == {"id", "kind", "seconds", "licence"}
    assert captions.view(edited, captions.new_review(), {"proposals": []}, {"report": [], "slots": []}, {})["audio"]["bed"] is None


def test_the_edit_list_rows_follow_the_words_and_the_beats():
    edited = captions.start_edited(transcript())
    review = captions.new_review()
    review["audio"] = {"sfx": [{"id": "s1", "item": "pop", "word": 3}, {"id": "s2", "item": "whoosh", "beat": 1, "gain_db": -3}, {"id": "s3", "item": "pop", "beat": 5}]}
    rows, lost = captions.audio_current(review, edited, set(range(len(edited["words"]))), {"overlays": [{"id": "o1", "beat": 1}], "layouts": []})
    assert rows == [{"id": "s1", "item": "pop", "word": 3}, {"id": "s2", "item": "whoosh", "beat": "o1", "gain_db": -3}] and lost == ["s3"]
    rows, lost = captions.audio_current(review, edited, {0, 1}, {"overlays": [], "layouts": [{"id": "l1", "beat": 5}, {"id": "l2", "beat": 1}]})
    assert [r["id"] for r in rows] == ["s2", "s3"] and rows[0]["beat"] == "l2" and lost == ["s1"]      # the word is cut: lost; a layout's beat is found too


def test_an_edit_through_the_operation_voids_the_approval_of_the_sounds(world, monkeypatch):
    use_engine(world, monkeypatch)
    add_item(world, "music", "calm-loop")
    add_item(world, "sfx", "pop", hertz=880.0)
    task = to_review(world)
    ctx = ops_core.context(world["path"])
    done = ops_media_edit.edit(ctx, task, 0, [{"op": "audio_bed", "item": "calm-loop"}])
    assert done["applied"] and json.loads(work_file(world, "review.json").read_text())["audio"] == {"bed": {"item": "calm-loop"}}
    media.write_work(world["data"], world["rid"], "audio-approved.json", b'{"hash": "' + b"a" * 64 + b'"}')
    ops_media_edit.edit(ctx, task, 1, [{"op": "audio_event", "event": "cut", "item": "pop"}])
    assert not work_file(world, "audio-approved.json").exists()      # the choices moved: the approval is gone
    media.write_work(world["data"], world["rid"], "audio-approved.json", b'{"hash": "' + b"a" * 64 + b'"}')
    ops_media_edit.edit(ctx, task, 2, [{"op": "audio_sfx_off", "id": "cut-1", "off": True}])
    assert not work_file(world, "audio-approved.json").exists()
    assert "audio_item_unknown" in refused(ops_media_edit.edit, ctx, task, 3, [{"op": "audio_bed", "item": "nope"}])
    assert "audio_kind" in refused(ops_media_edit.edit, ctx, task, 3, [{"op": "audio_event", "event": "cut", "item": "calm-loop"}])
    shown = ops_media_edit.view(ctx, task)["view"]["audio"]
    assert shown["bed"]["item"] == "calm-loop" and [i["id"] for i in shown["library"]["music"]] == ["calm-loop"]
    assert "audio-approved.json" in media.WORK_NAMES


def test_an_effect_cannot_be_added_on_a_scene_the_person_left_out():
    review = captions.new_review()
    review["dropped_beats"] = [2]
    assert refusal([{"op": "audio_sfx_add", "id": "s1", "item": "pop", "beat": 2}], review=review) == "unknown_beat edits[0].beat"
    _, ok = apply([{"op": "audio_sfx_add", "id": "s1", "item": "pop", "beat": 1}], review=review)
    assert ok["audio"]["sfx"] == [{"id": "s1", "item": "pop", "beat": 1}]
