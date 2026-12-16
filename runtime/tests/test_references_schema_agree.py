"""The store's hand-written check of the facts (runtime/references.py `check_facts`) must accept what the facts schema of the provider accepts, field by field
(the enums and the lengths are probed), so the two cannot drift again; and it must accept the facts the way `providers/fetcher/_measure.py` writes them. Nothing is
fetched; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_references_schema_agree.py
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

import standin_tree as st
from reference_kit import good_facts, references  # noqa: F401

REPO = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((REPO / "providers" / "fetcher" / "facts.schema.json").read_text(encoding="utf-8"))
RID = "0123456789abcdef"
PLATFORM = "clipsite"


def walk(node, path=()):
    """Every (path, subschema) of the schema that is an enum or has a maxLength, under `properties` only."""
    if "enum" in node and path:
        yield path, node
    elif "maxLength" in node and path and "pattern" not in node or (isinstance(node.get("type"), list) and "maxLength" in node):
        yield path, node
    for key, sub in node.get("properties", {}).items():
        yield from walk(sub, path + (key,))


def probes():
    return [(p, n) for p, n in walk(SCHEMA)]


def put(facts, path, value):
    node = facts
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value


def accepted(facts) -> bool:
    try:
        references.check_facts(copy.deepcopy(facts), RID, PLATFORM)
    except references.RefError:
        return False
    return True


def base(frames=True):
    return good_facts(RID, PLATFORM, frames=frames)


# The fields whose value is the reference's own (`reference`, `platform`, `external_text.note`) are compared to what the store holds, not to a free enum or a length.
SKIP = {("platform",), ("external_text", "note"), ("external_text", "title"), ("external_text", "description")}


@pytest.mark.parametrize("path, node", [(p, n) for p, n in probes() if p not in SKIP and p[:2] != ("external_text", "cues")], ids=lambda x: ".".join(x) if isinstance(x, tuple) else "")
def test_every_enum_value_and_length_bound_of_the_schema_is_accepted_and_one_past_it_is_not(path, node):
    if "enum" in node:
        for value in node["enum"]:
            facts = base()
            put(facts, path, value)
            assert accepted(facts), f"{'.'.join(path)}={value!r} is in the schema's enum but the check refuses it"
        facts = base()
        put(facts, path, "not-in-the-enum")
        assert not accepted(facts), f"{'.'.join(path)}: a value outside the enum is accepted"
    else:
        limit = node["maxLength"]
        facts = base()
        put(facts, path, "x" * limit)
        assert accepted(facts), f"{'.'.join(path)}: {limit} characters are within the schema but the check refuses them"
        put(facts, path, "x" * (limit + 1))
        assert not accepted(facts), f"{'.'.join(path)}: {limit + 1} characters are over the schema's bound but the check accepts them"


def test_the_external_text_bounds_of_the_schema_agree_with_the_check():
    external = SCHEMA["properties"]["external_text"]["properties"]
    for key in ("title", "description"):
        facts = base()
        facts["external_text"][key] = "x" * external[key]["maxLength"]
        assert accepted(facts)
        facts["external_text"][key] += "x"
        assert not accepted(facts)
    cue = external["cues"]["items"]["properties"]["text"]["maxLength"]
    facts = base()
    facts["external_text"]["cues"][0]["text"] = "x" * cue
    assert accepted(facts)
    facts["external_text"]["cues"][0]["text"] += "x"
    assert not accepted(facts)
    for key, node in SCHEMA["properties"].items():
        if "maxItems" in node:
            raise AssertionError(key)


def test_the_array_bounds_of_the_schema_agree_with_the_check():
    def arrays(node, path=()):
        if node.get("type") == "array" and "maxItems" in node:
            yield path, node
        for key, sub in node.get("properties", {}).items():
            yield from arrays(sub, path + (key,))
    found = list(arrays(SCHEMA))
    assert found, "the schema has arrays with a bound"
    for path, node in found:
        item = node["items"]
        sample = "#aabbcc" if item.get("type") == "string" else {"start_s": 0, "end_s": 1, "text": "x"} if "properties" in item and "text" in item["properties"] else \
            {"at_s": 0, "length_s": 1} if "properties" in item and "at_s" in item["properties"] else \
            {"start_s": 0, "end_s": 1, "words": 1} if "properties" in item else 1.0
        facts = base()
        put(facts, path, [sample] * node["maxItems"])
        assert accepted(facts), f"{'.'.join(path)}: {node['maxItems']} items are within the schema but the check refuses them"
        put(facts, path, [sample] * (node["maxItems"] + 1))
        assert not accepted(facts), f"{'.'.join(path)}: over the schema's bound but accepted"


def test_the_upload_date_pattern_and_the_palette_pattern_agree():
    facts = base()
    facts["source"]["upload_date"] = "20261101"
    assert accepted(facts)
    for bad in ("2026-11-01", "2026110", "202611011"):
        facts["source"]["upload_date"] = bad
        assert not accepted(facts)
    for bad in ["#AABBCC", "aabbcc", "#aabbc"]:
        facts = base()
        facts["colour"]["palette"] = [bad]
        assert not accepted(facts)


def test_the_audio_block_may_be_absent_in_a_file_measured_before_it_existed_and_only_then():
    facts = base()
    del facts["audio"]
    assert accepted(facts) and "audio" not in SCHEMA["required"], "the version stays 1: an older file is still read"
    facts["audio"] = None
    assert not accepted(facts)
    facts = base()
    facts["audio"]["ducking_db"] = "6"
    assert not accepted(facts)
    facts = base()
    facts["audio"]["extra"] = 1
    assert not accepted(facts)
    assert set(SCHEMA["properties"]["audio"]["required"]) == set(base()["audio"])


# The facts the way `_measure.py` writes them.


def measure_module():
    folder = str(REPO / "providers" / "fetcher")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import _measure
    return _measure


INFO = {"id": "x", "duration": 42.0, "width": 1080, "height": 1920, "fps": 30, "upload_date": "20261101", "title": "Aster Lane opens at nine",
        "description": "Bram Hollow explains the shop.", "view_count": 1200, "like_count": 80, "comment_count": 4, "subtitles": "manual"}
FFMPEG = "ffmpeg version 5.1.9-0+deb12u1 Copyright (c) 2000-2026 the FFmpeg developers"


def test_the_meta_stage_facts_with_not_fetched_blocks_and_a_76_character_ffmpeg_text_are_accepted(tmp_path):
    assert len(FFMPEG) == 76
    (tmp_path / "info.json").write_text(json.dumps(INFO))
    (tmp_path / "subs.por.vtt").write_text("WEBVTT\n\n00:00.400 --> 00:02.400\nAster Lane opens at nine\n")
    facts = measure_module().build_facts(str(tmp_path), RID, PLATFORM, {"ffmpeg": FFMPEG, "yt_dlp": "2026.10.26"}, now=1.8e9)
    assert facts["zoom"]["method"] == "not_fetched" and facts["captions_on_screen"]["method"] == "not_fetched" and facts["source"]["frames_measured"] is False
    assert accepted(facts)


def test_the_meta_stage_facts_with_no_subtitles_and_no_details_are_accepted(tmp_path):
    facts = measure_module().build_facts(str(tmp_path), RID, PLATFORM, {"ffmpeg": FFMPEG, "yt_dlp": None})
    assert facts["source"]["duration_s"] is None and facts["speech"]["method"] == "unknown"
    assert accepted(facts)


def test_a_meta_stage_dict_written_by_hand_in_the_same_shape_is_accepted():
    facts = base(frames=False)
    facts["tool"]["ffmpeg"] = FFMPEG
    facts["zoom"] = {"method": "not_fetched", "events": None, "scale_max": None}
    facts["captions_on_screen"] = {"method": "not_fetched", "bands": [], "likely_band": None, "size": None, "case": None, "words": None}
    facts["source"].update(duration_s=None, views=None, likes=None, comments=None, frames_measured=False)
    assert accepted(facts)


def test_a_fetched_video_dict_is_accepted():
    facts = base(frames=True)
    facts["tool"]["ffmpeg"] = FFMPEG
    facts["zoom"] = {"method": "unknown", "events": None, "scale_max": None}
    assert accepted(facts)
