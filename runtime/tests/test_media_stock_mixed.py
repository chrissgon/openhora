"""A source that serves pictures and sounds (the shape of a keyless source that serves both): its widening group ends in `+audio`, its `means` holds both texts, a picture search is
refused until the item is accepted again, and the sound search lists it for the kinds it serves only. The source is fictional (`mixed`); the sources are the kits' fakes.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_media_stock_mixed.py
"""
from __future__ import annotations

from confirm_kit import sure
import json

import standin_tree as st
from audio_kit import ops_audio, refused, use_engine
from media_kit import ops, ops_core, world  # noqa: F401  (world is a fixture)
from media_stock_kit import FakeSources, accepted, per_item_template, to_found

policy_widening = st.load("policy_widening")


def mixed_data() -> dict:
    return {**per_item_template(), "source": "mixed", "kinds": ["image", "music"]}


def test_a_mixed_source_has_the_audio_group_both_texts_and_is_accepted_again_before_a_picture_search(world, monkeypatch):
    use_engine(world, monkeypatch)
    found = to_found(world, monkeypatch, stock=["mixed"], extra={"mixed": mixed_data()}, accept=True)
    monkeypatch.setattr(ops_audio, "_sources_for", lambda ctx: found["sources"])
    item = policy_widening.stock_items(st.load("project_config").load(world["path"]), "k")[0]
    assert item["group"] == "stock=mixed@%s+audio" % mixed_data()["terms_read_on"]
    assert "are sent to mixed" in item["means"] and "stock sounds from mixed" in item["means"] and "; also " in item["means"]
    ctx = ops_core.context(world["path"])      # the record of a project that accepted a source for pictures before it served sounds: it holds no item of this source
    ctx["store"].cursor_set(ctx["conn"], policy_widening.ACCOUNTS, json.dumps({"v": policy_widening.ACCOUNTS_VERSION, "items": ""}))
    assert "stock_not_accepted" in str(_error(lambda: ops.video_media_find(world["path"], found["task"])))      # not accepted yet: nothing is searched
    assert found["sources"].calls == []
    assert "stock_not_accepted" in refused(ops_audio.audio_find, world["path"], "music", "calm piano")
    accepted(world)      # accepted again: the record holds the item
    rows = sure(ops.video_media_find, world["path"], found["task"], confirm=True)      # accepted: the picture search works
    assert found["sources"].of("search", "mixed")
    seen = ops_audio.audio_find(world["path"], "music", "calm piano")
    assert seen["sources"] == ["mixed"] and rows
    assert "stock_off" in refused(ops_audio.audio_find, world["path"], "sfx", "door slam")      # kinds are image and music: no source serves an effect


def _error(call):
    try:
        call()
    except ops_core.OpsError as e:
        return e
    raise AssertionError("no refusal")


def _means_for(world, monkeypatch, kinds):
    to_found(world, monkeypatch, stock=["kindly"], extra={"kindly": {**per_item_template(), "source": "kindly", "kinds": kinds}}, accept=True)
    return policy_widening.stock_items(st.load("project_config").load(world["path"]), "k")[0]["means"]


def test_a_source_of_pictures_and_music_says_pictures_and_no_clips(world, monkeypatch):
    use_engine(world, monkeypatch)
    means = _means_for(world, monkeypatch, ["image", "music"])
    assert "only pictures under" in means and "clips" not in means and "a picture shows" in means and "a picture or clip" not in means


def test_a_source_of_pictures_and_clips_says_both(world, monkeypatch):
    use_engine(world, monkeypatch)
    means = _means_for(world, monkeypatch, ["image", "clip"])
    assert "only pictures and clips under" in means and "a picture or clip shows" in means


def test_a_source_of_clips_says_clips_and_a_picture_or_clip(world, monkeypatch):
    use_engine(world, monkeypatch)
    means = _means_for(world, monkeypatch, ["clip"])
    assert "only clips under" in means and "pictures" not in means and "a picture or clip shows" in means


def test_a_sounds_only_source_has_no_picture_sentence(world, monkeypatch):
    use_engine(world, monkeypatch)
    means = _means_for(world, monkeypatch, ["sfx", "music"])
    assert "picture" not in means and "stock sounds from kindly" in means
