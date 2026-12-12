"""The sounds in the delivery document (package VQ-P5-2; runtime/deliver_document.py `audio`, `audio_drawn`): the document's rows (id, kind, hash, source, licence), the body and the messaging
card with counts and the loudness and never an id, a hash or a licence, the closed check of both keys, and a video with no sound that has the document, the body and the card it always had.
The render is the fake of media_kit; every sound is a synthetic tone; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_deliver_document_audio.py
"""
from __future__ import annotations

import copy
import json

import pytest

import standin_tree as st
from audio_kit import audio_library
from media_kit import ops_core, ops_step_seams, open_items, to_gate, world  # noqa: F401  (world is a fixture)
from test_step_media_audio import approve, go_on, video

dd = st.load("deliver_document")
phrases = st.load("phrases")
DIGEST = "d" * 64
SHA = "a" * 64
LICENCE = "my own track, bought in 2024"
ROWS = [{"id": "calm-loop", "kind": "music", "sha256": SHA, "source": "own", "licence": LICENCE},
        {"id": "pop", "kind": "sfx", "sha256": "b" * 64, "source": "own", "licence": "recorded by me"}]
DRAWN = {"sfx": 3, "dropouts": 2, "loudness": {"integrated_lufs": -14, "true_peak_db": -1.5}}


def doc(**more):
    return dd.build(task=7, recording="a1" * 8, platform="reels", post="docs/marketing/content/p.md", video={"name": "render-dddddddddddd.mp4", "sha256": DIGEST, "size": 10, "duration_ms": 8000},
                    cover=None, verify_platform="reels", **more)


def test_a_video_with_no_sound_has_no_audio_key_and_the_same_hash():
    plain = doc()
    assert "audio" not in plain and "audio_drawn" not in plain and dd.audio_lines(plain) == [] and dd.audio_sentences(plain) == []
    assert doc(audio=(), audio_drawn=None) == plain and "audio" not in dd.summary(plain)


def test_the_document_holds_the_rows_and_the_body_and_card_hold_counts_and_the_loudness_only():
    d = doc(audio=ROWS, audio_drawn=DRAWN)
    assert dd.check(copy.deepcopy(d)) and d["audio"] == ROWS and d["audio_drawn"] == DRAWN
    assert dd.audio_lines(d) == [["CARD_VIDEO_AUDIO_COUNTS", {"music": "1", "effects": "3"}], ["CARD_VIDEO_AUDIO_LOUDNESS", {"lufs": "-14.0", "peak": "-1.5"}]]
    assert dd.audio_sentences(d) == ["Sound: 1 music, 3 effects", "Loudness: -14.0 LUFS integrated, -1.5 dBTP true peak"]
    card, body = dd.card_lines(d, DIGEST), dd.body(d, DIGEST)
    assert phrases.card_valid(card) and phrases.card_text(card) == body
    for text in (body, json.dumps(card)):
        for secret in (LICENCE, "recorded by me", "calm-loop", "pop", SHA, "b" * 64):
            assert secret not in text, secret
    assert "Sound: 1 music, 3 effects" in body
    assert dd.summary(d)["audio"] == 2
    portuguese = phrases.card_text(card, {"language": "pt-BR"})
    assert "Som: 1 música, 3 efeitos" in portuguese and LICENCE not in portuguese


def test_without_what_the_renderer_drew_the_counts_are_the_items_and_there_is_no_loudness_line():
    d = doc(audio=ROWS)
    assert dd.check(copy.deepcopy(d)) and "audio_drawn" not in d
    assert dd.audio_lines(d) == [["CARD_VIDEO_AUDIO_COUNTS", {"music": "1", "effects": "1"}]]


@pytest.mark.parametrize("mutate", [
    lambda d: d.update(audio=[]),
    lambda d: d.update(audio=[dict(ROWS[0], extra=1)]),
    lambda d: d.update(audio=[ROWS[1], ROWS[0]]),      # not sorted by id
    lambda d: d.update(audio=[ROWS[0], ROWS[0]]),
    lambda d: d.update(audio=[dict(ROWS[0], kind="voice")]),
    lambda d: d.update(audio=[dict(ROWS[0], sha256="xyz")]),
    lambda d: d.update(audio=[dict(ROWS[0], source="Own Source")]),
    lambda d: d.update(audio=[dict(ROWS[0], licence="")]),
    lambda d: d.update(audio=[dict(ROWS[0], licence="x" * 121)]),
    lambda d: d.update(audio=[dict(ROWS[0], licence=" padded ")]),
    lambda d: d.update(audio=[dict(ROWS[0], id="Bad Id")]),
    lambda d: d.update(audio="loud"),
    lambda d: d.update(audio=ROWS * 60),
    lambda d: d.update(audio_drawn=dict(DRAWN, sfx=-1)),
    lambda d: d.update(audio_drawn=dict(DRAWN, sfx=True)),
    lambda d: d.update(audio_drawn=dict(DRAWN, extra=1)),
    lambda d: d.update(audio_drawn=dict(DRAWN, loudness={"integrated_lufs": -14})),
    lambda d: d.update(audio_drawn=dict(DRAWN, loudness={"integrated_lufs": float("nan"), "true_peak_db": -1})),
    lambda d: d.pop("audio"),      # audio_drawn with no audio
])
def test_the_closed_check_refuses_a_malformed_key(mutate):
    d = doc(audio=ROWS, audio_drawn=DRAWN)
    mutate(d)
    with pytest.raises(ValueError):
        dd.check(d)


def test_the_delivery_of_a_video_with_sounds_carries_the_rows_the_counts_and_no_licence_text_on_the_card(world, monkeypatch):
    world["engine"].audio_drawn = {"sfx": [{"id": "s1", "event": "word", "item": "pop", "frame": 30}], "dropouts": [[1, 2]], "loudness": {"integrated_lufs": -14, "true_peak_db": -1}}
    v = video(world, monkeypatch)
    approve(world, v["task"])
    out = go_on(world, v["task"])
    assert out["ok"] is True and out["stopped"] == "deliver"
    [gate] = open_items(world, v["task"])
    ctx = ops_core.context(world["path"])
    document = ops_step_seams.EffectFiles(ctx["cfg"]).read(v["task"], 0, gate["payload_sha256"])
    assert [r["id"] for r in document["audio"]] == ["calm-loop", "pop"]      # the bed and the effect drawn; the cut effect was not drawn
    assert document["audio"][0]["licence"] == "my own track" and document["audio"][0]["sha256"] == audio_library.sha256_of(world["data"], audio_library.get(world["data"], "calm-loop"))
    assert document["audio_drawn"] == {"sfx": 1, "dropouts": 1, "loudness": {"integrated_lufs": -14, "true_peak_db": -1}}
    card = gate["payload"]["card"]
    assert ["CARD_VIDEO_AUDIO_COUNTS", {"music": "1", "effects": "1"}] in card
    assert phrases.card_text(card).strip() == gate["body"].strip()
    blob = json.dumps(gate)
    for secret in ("my own track", "calm-loop", "whoosh", "recorded", document["audio"][0]["sha256"]):
        assert secret not in blob, secret
    assert gate["payload"]["effect"].get("audio") == 2


@pytest.mark.parametrize("mode,line", [("linear", "Recording loudness: -23.4 LUFS, -6.1 dBTP, brought to the target by a gain"),
                                       ("limited", "Recording loudness: -23.4 LUFS, -6.1 dBTP, brought to the target and held by the limiter"),
                                       ("silent", "Recording loudness: the recording's sound was silent, no gain was applied")])
def test_the_measured_loudness_is_said_with_its_mode_in_the_body_and_the_card(mode, line):
    d = doc(audio=ROWS, audio_drawn=dict(DRAWN, measured={"input_i": -23.4, "input_tp": -6.1, "mode": mode}))
    assert dd.check(copy.deepcopy(d))
    assert line in dd.audio_sentences(d)
    card, body = dd.card_lines(d, DIGEST), dd.body(d, DIGEST)
    assert phrases.card_valid(card) and phrases.card_text(card) == body and line in body
    assert ("-23.4" in body) == (mode != "silent")


@pytest.mark.parametrize("measured", [{"input_i": -23, "input_tp": -6}, {"input_i": -23, "input_tp": -6, "mode": "loud"}, {"input_i": float("nan"), "input_tp": -6, "mode": "linear"},
                                      {"input_i": -23, "input_tp": -6, "mode": "linear", "extra": 1}, "linear"])
def test_a_malformed_measured_loudness_is_refused_by_the_check(measured):
    with pytest.raises(ValueError):
        doc(audio=ROWS, audio_drawn=dict(DRAWN, measured=measured))
