"""Tests of `captions.prosody_current` (package VQ-P8e): the intonation rows of the EDITED transcript, numbered like its words, rebuilt from the provider's rows of the raw transcript. Pure; every
word and number is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_captions_prosody.py
"""
from __future__ import annotations

import copy

import pytest

import standin_tree as st
from media_kit import transcript

captions = st.load("captions")
LOUD = [-30.0, -10.0, -25.0, -25.0, -40.0, -12.0, -20.0, -22.0, -18.0]


def tone():
    rows = [{"i": i, "pitch": "mid" if i % 2 else "none", "pitch_st": 0.5, "loud": "mid", "loud_db": LOUD[i], "rate": "mid", "pause_after_ms": 100, "emphasis": i in (1, 5)} for i in range(9)]
    return {"schema": 1, "words": rows, "facts": {"words": 9, "voiced_words": 4, "unvoiced_words": 5, "emphasis_words": 2, "note": "kept"}}


def edited(*edits):
    base = captions.start_edited(transcript())
    if not edits:
        return base
    done, _review, _counts = captions.apply_edits(base, captions.new_review(), list(edits), revision=0, proposals=[], beats=set(), slots=set())
    return done


def test_with_no_edit_each_row_is_the_providers_row_and_the_pauses_are_computed_from_the_times():
    rows = captions.prosody_current(tone(), edited())
    assert [r["i"] for r in rows["words"]] == list(range(9)) and [r["loud_db"] for r in rows["words"]] == LOUD
    assert [r["pause_after_ms"] for r in rows["words"]] == [100] * 8 + [0], "the transcript's gaps are 0.1 s and the last word has none"
    assert rows["facts"]["words"] == 9 and rows["facts"]["note"] == "kept" and rows["schema"] == 1


def test_a_merged_word_takes_its_loudest_origin_row_and_emphasis_when_any_origin_word_had_it():
    rows = captions.prosody_current(tone(), edited({"op": "merge", "from": 0, "to": 2, "text": "WelcomeToAster"}))
    assert len(rows["words"]) == 7 and [r["i"] for r in rows["words"]] == list(range(7))
    merged = rows["words"][0]
    assert merged["loud_db"] == -10.0 and merged["emphasis"] is True, "word 1 is the loudest and carried the emphasis"
    assert rows["words"][1]["loud_db"] == -25.0, "the old word 3 is the new word 1"
    assert rows["facts"]["words"] == 7 and rows["facts"]["emphasis_words"] == 2


def test_the_parts_of_a_split_word_share_the_row_of_their_origin_word():
    rows = captions.prosody_current(tone(), edited({"op": "split", "index": 1, "parts": ["a", "b"]}))
    assert len(rows["words"]) == 10 and rows["words"][1]["loud_db"] == rows["words"][2]["loud_db"] == -10.0 and rows["words"][3]["loud_db"] == -25.0


def test_a_deleted_word_leaves_the_rows_of_the_others_in_their_new_numbers():
    rows = captions.prosody_current(tone(), edited({"op": "delete", "index": 4}))
    assert [r["loud_db"] for r in rows["words"]] == [v for k, v in enumerate(LOUD) if k != 4] and [r["i"] for r in rows["words"]] == list(range(8))
    assert rows["words"][3]["pause_after_ms"] == 500, "the pause across the deleted word is the gap between its neighbours' times"


@pytest.mark.parametrize("damage", [lambda t: t["words"].pop(), lambda t: t.pop("facts"), lambda t: t["words"][0].pop("loud_db"), lambda t: t.update(words="x")])
def test_a_row_that_is_missing_or_a_document_that_is_not_the_providers_is_prosody_unreadable(damage):
    broken = copy.deepcopy(tone())
    damage(broken)
    with pytest.raises(captions.CaptionError) as caught:
        captions.prosody_current(broken, edited())
    assert caught.value.code == "prosody_unreadable"
