"""The credits and the warning of sounds found online, in the delivery (package VQ-P5-3b; runtime/deliver_document.py `audio_credits` and `audio_warnings`, runtime/step_media.py,
runtime/ops_media_stock.py `video_credits`): a sound under a licence that asks for credit puts its credit line in `video-credits` and a count and a hash on the card, a source's warning
is said once per source, and a video whose sounds are the person's own or CC0 has the delivery document, body and card it had before this package, byte for byte (the digest below is
the one the code of the commit before this package gave for the same call). Every sound is a synthetic tone; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_deliver_document_audio_credits.py
"""
from __future__ import annotations

from confirm_kit import sure
import copy
import hashlib
import json

import pytest

import standin_tree as st
from audio_kit import audio_library, ops_audio
from media_kit import ops, ops_core, ops_step_seams, open_items, to_review, work_file, world  # noqa: F401  (world is a fixture)
from test_deliver_document_audio import DIGEST
from test_ops_audio_found import WARNING, fid, found  # noqa: F401  (found is a fixture)
from test_step_media_audio import approve, edit, go_on

dd = st.load("deliver_document")
phrases = st.load("phrases")
media_stock = st.load("media_stock")
ops_media_stock = st.load("ops_media_stock")
ops_media = st.load("ops_media")
audio_set = st.load("audio_set")

SHA = "a" * 64
OWN_CC0 = [{"id": "calm-loop", "kind": "music", "sha256": SHA, "source": "own", "licence": "my own track, bought in 2024"},
           {"id": "pop", "kind": "sfx", "sha256": "b" * 64, "source": "tune", "licence": "cc0-1.0, tune item pop-1"}]
DRAWN = {"sfx": 3, "dropouts": 2, "loudness": {"integrated_lufs": -14, "true_peak_db": -1.5}}
CREDITS = ['"Soft rain" by Ione Marsh, CC BY 4.0, https://tune.example/s/rain-1']
GOLDEN = "69bd7c34bf2f2a2ad4f94286efe567c8eec986b86d2e11a5c4f0013f54473dc7"      # sha256 of [document, body, card] for OWN_CC0 and DRAWN, made by the code of the commit before this package, and again when the words of the body changed (SENTENCES)


def doc(rows, **more):
    return dd.build(task=7, recording="a1" * 8, platform="reels", post="docs/marketing/content/p.md", video={"name": "render-dddddddddddd.mp4", "sha256": DIGEST, "size": 10, "duration_ms": 8000},
                    cover=None, verify_platform="reels", audio=rows, audio_sha256=audio_set.rows_hash(rows), **more)


def credits_of(lines) -> dict:
    return {"count": len(lines), "sha256": hashlib.sha256(json.dumps(lines, ensure_ascii=False).encode("utf-8")).hexdigest()}


def test_a_video_whose_sounds_are_own_or_cc0_has_the_document_the_body_and_the_card_it_had_before_this_package_byte_for_byte():
    d = doc(OWN_CC0, audio_drawn=DRAWN)
    assert "audio_credits" not in d and "audio_warnings" not in d
    blob = json.dumps([d, dd.body(d, DIGEST), dd.card_lines(d, DIGEST)], sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert hashlib.sha256(blob.encode("utf-8")).hexdigest() == GOLDEN
    assert doc(OWN_CC0, audio_drawn=DRAWN, audio_credits=None, audio_warnings=()) == d


def test_a_credit_and_a_warning_add_counts_and_the_warning_text_to_the_card_and_never_the_credit_text():
    rows = OWN_CC0 + [{"id": "rain", "kind": "sfx", "sha256": "c" * 64, "source": "tune", "licence": "cc-by-4.0, tune item rain-1"}]
    rows.sort(key=lambda r: r["id"])
    d = doc(rows, audio_credits=credits_of(CREDITS), audio_warnings=[{"source": "tune", "text": WARNING}])
    assert dd.check(copy.deepcopy(d)) and d["audio_credits"]["count"] == 1 and d["audio_warnings"] == [{"source": "tune", "text": WARNING}]
    lines = dd.audio_lines(d)
    assert ["CARD_VIDEO_AUDIO_CREDITS", {"count": "1", "sha": d["audio_credits"]["sha256"]}] in lines
    assert [l for l in lines if l[0] == "CARD_VIDEO_AUDIO_WARNING"] == [["CARD_VIDEO_AUDIO_WARNING", {"text": WARNING}]], "once per source, though two sounds came from it"
    card, body = dd.card_lines(d, DIGEST), dd.body(d, DIGEST)
    assert phrases.card_valid(card) and phrases.card_text(card) == body and body.count(WARNING) == 1
    for text in (body, json.dumps(card)):
        assert "Ione Marsh" not in text and CREDITS[0] not in text
    portuguese = phrases.card_text(card, {"language": "pt-BR"})
    assert WARNING in portuguese and "precisam de crédito" in portuguese.lower() or "crédito" in portuguese.lower()


@pytest.mark.parametrize("mutate", [
    lambda d: d.update(audio_credits={"count": 0, "sha256": "a" * 64}),
    lambda d: d.update(audio_credits={"count": 9, "sha256": "a" * 64}),
    lambda d: d.update(audio_credits={"count": 1}),
    lambda d: d.update(audio_credits={"count": 1, "sha256": "xyz"}),
    lambda d: d.update(audio_credits={"count": True, "sha256": "a" * 64}),
    lambda d: d.update(audio_warnings=[]),
    lambda d: d.update(audio_warnings=[{"source": "elsewhere", "text": "x"}]),
    lambda d: d.update(audio_warnings=[{"source": "tune", "text": ""}]),
    lambda d: d.update(audio_warnings=[{"source": "tune", "text": " padded "}]),
    lambda d: d.update(audio_warnings=[{"source": "tune", "text": "x" * (dd.AUDIO_WARNING_MAX + 1)}]),
    lambda d: d.update(audio_warnings=[{"source": "tune", "text": "ok", "extra": 1}]),
    lambda d: d.update(audio_warnings=[{"source": "tune", "text": "a"}, {"source": "tune", "text": "b"}]),
    lambda d: (d.pop("audio"), d.pop("audio_sha256")),
])
def test_the_closed_check_refuses_a_malformed_credit_or_warning_key(mutate):
    d = doc(OWN_CC0, audio_credits=credits_of(CREDITS), audio_warnings=[{"source": "tune", "text": WARNING}])
    mutate(d)
    with pytest.raises(ValueError):
        dd.check(d)


def test_the_caps_and_the_words_of_the_credit_and_warning_lines_are_the_ones_the_phrase_table_holds():
    assert dd.AUDIO_WARNING_MAX == media_stock.WARNING_MAX
    for key in ("CARD_VIDEO_AUDIO_CREDITS", "CARD_VIDEO_AUDIO_WARNING"):
        assert phrases.text(key, {"language": "pt-BR"}, count="1", sha="a" * 64, text="x") and phrases.text(key, {"language": "en"}, count="1", sha="a" * 64, text="x")
    assert set(dd.AUDIO_WORDS) >= {"counts", "loudness", "licences", "credits", "warning"}


def kept(found, handle, **more):
    sure(ops_audio.audio_fetch, found["path"], fid(found), handle, confirm=True)
    return ops_audio.audio_keep(found["path"], fid(found), handle, confirm=True, channel="terminal", **more)


def test_a_cc_by_sound_kept_from_a_search_reaches_the_credits_the_card_and_the_delivery(found):
    sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    plain, credited = kept(found, "c1", item_id="calm-plain"), kept(found, "c2", item_id="calm-credit")
    assert plain["credit"] is None and "Ione Marsh" in credited["credit"]
    task = to_review(found)
    edit(found, task, [{"op": "audio_bed", "item": "calm-credit", "gain_db": -20}])
    approve(found, task)
    out = go_on(found, task)
    assert out["ok"] is True and out["stopped"] == "deliver"
    [gate] = open_items(found, task)
    document = ops_step_seams.EffectFiles(ops_core.context(found["path"])["cfg"]).read(task, 0, gate["payload_sha256"])
    assert document["audio_credits"]["count"] == 1 and document["audio_warnings"] == [{"source": "tune", "text": WARNING}]
    assert all(set(r) == {"id", "kind", "sha256", "source", "licence"} for r in document["audio"]), "the rows are what they were: the credit is a count and a hash"
    card = gate["payload"]["card"]
    assert phrases.card_text(card).strip() == gate["body"].strip() and gate["body"].count(WARNING) == 1 and "Ione Marsh" not in json.dumps(gate)
    answer = ops_media_stock.video_credits(found["path"], task)
    assert credited["credit"] in answer["credits"] and answer["sound_warnings"] == [{"source": "tune", "warning": WARNING}]


def test_a_video_whose_only_sound_is_cc0_has_no_credit_key_and_a_source_without_a_warning_has_no_warning_key(found, monkeypatch):
    sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    kept(found, "c1", item_id="calm-plain")
    monkeypatch.setattr(ops_audio.media_stock, "warning_of", lambda root, name: None)
    monkeypatch.setattr(st.load("ops_step_seams").media_stock, "warning_of", lambda root, name: None)
    task = to_review(found)
    edit(found, task, [{"op": "audio_bed", "item": "calm-plain", "gain_db": -20}])
    approve(found, task)
    go_on(found, task)
    [gate] = open_items(found, task)
    document = ops_step_seams.EffectFiles(ops_core.context(found["path"])["cfg"]).read(task, 0, gate["payload_sha256"])
    assert "audio_credits" not in document and "audio_warnings" not in document
    assert "sound_warnings" not in ops_media_stock.video_credits(found["path"], task)


def approved_and_delivered(found, item):
    task = to_review(found)
    edit(found, task, [{"op": "audio_bed", "item": item, "gain_db": -20}])
    approve(found, task)
    go_on(found, task)
    [gate] = open_items(found, task)
    ops.approve(found["path"], gate["id"], sha256=gate["payload_sha256"], channel="terminal")
    return task


def test_the_caption_lines_of_the_download_carry_the_credit_of_a_cc_by_sound_and_a_cc0_video_gives_none(found, tmp_path):
    sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    plain, credited = kept(found, "c1", item_id="calm-plain"), kept(found, "c2", item_id="calm-credit")
    task = approved_and_delivered(found, "calm-credit")
    got = ops_media.video_download(found["path"], task, out=str(tmp_path / "out.mp4"), channel="terminal")
    assert got["credits"] == [credited["credit"]], "a video with no pictures: the caption lines are the sound's credit"
    assert ops_media_stock.video_credits(found["path"], task)["credits"] == got["credits"], "the download joins them as video-credits does"
    assert plain["credit"] is None


def test_the_download_of_a_video_whose_only_sound_is_cc0_has_no_credit_lines(found, tmp_path):
    sure(ops_audio.audio_find, found["path"], "music", "calm piano", confirm=True)
    kept(found, "c1", item_id="calm-plain")
    task = approved_and_delivered(found, "calm-plain")
    assert "credits" not in ops_media.video_download(found["path"], task, out=str(tmp_path / "out.mp4"), channel="terminal")
