"""The operations of the audio library (package VQ-P5-2; runtime/ops_audio.py): `audio-import`, `audio-list`, `audio-remove`. The renderer is the fake of media_kit, the sounds are
synthetic tones made here, and every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_ops_audio.py
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

import standin_tree as st
from audio_kit import add_item, audio_library, ops_audio, refused, tone, use_engine
from media_kit import media, ops_core, ops_step_seams, task_row, to_review, work_file, world  # noqa: F401  (world is a fixture)

operations = st.load("operations")
service = st.load("service")


@pytest.fixture
def audio(world, monkeypatch):
    use_engine(world, monkeypatch)
    return world


def sound(world, name="calm-loop.wav", **more) -> str:
    return tone(Path(world["tmp"]) / name, **more)


def test_the_preview_stores_nothing_and_the_import_stores_the_file(audio):
    path = sound(audio)
    seen = ops_audio.audio_import(audio["path"], path, "music", "my own track")
    assert seen["stored"] is False and seen["preview"]["id"] == "calm-loop" and seen["preview"]["already"] is None and "warning" in seen
    assert audio["engine"].of("audio-normalise") == [] and not Path(audio_library.root_path(audio["data"])).exists()
    done = ops_audio.audio_import(audio["path"], path, "music", "my own track", confirm=True)
    assert done["stored"] is True and done["replayed"] is False
    item = done["item"]
    assert item["id"] == "calm-loop" and item["kind"] == "music" and item["licence"] == "my own track" and item["source"] == "own" and item["seconds"] == 12.5
    [call] = audio["engine"].of("audio-normalise")
    assert call["cls"] == "renderer:video" and call["args"][:2] == ["--in", path]
    assert "path" not in item and "sha256" not in item and "source_sha256" not in item      # no path and no hash of the person's file in a row


def test_the_same_file_again_is_the_same_item_and_the_engine_is_not_asked(audio):
    path = sound(audio)
    first = ops_audio.audio_import(audio["path"], path, "music", "my own track", confirm=True)
    again = ops_audio.audio_import(audio["path"], path, "music", "another words", confirm=True)
    assert again["replayed"] is True and again["item"] == first["item"] and len(audio["engine"].of("audio-normalise")) == 1
    seen = ops_audio.audio_import(audio["path"], path, "music", "my own track")
    assert seen["preview"]["already"] == "calm-loop"
    assert "exists_other_kind" in refused(ops_audio.audio_import, audio["path"], path, "sfx", "my own track")
    assert len(ops_audio.audio_list(audio["path"])["items"]) == 1


def test_the_list_gives_the_items_in_order_with_no_path_and_no_hash(audio):
    add_item(audio, "music", "calm-loop")
    add_item(audio, "sfx", "pop", "a pop I recorded", hertz=880.0)
    listed = ops_audio.audio_list(audio["path"])
    assert [i["id"] for i in listed["items"]] == ["calm-loop", "pop"]
    assert set(listed["items"][0]) == {"id", "kind", "seconds", "licence", "source", "added_at"}
    assert listed["bytes"] > 0 and listed["quota"] == audio_library.LIBRARY_QUOTA_BYTES
    assert ops_audio.audio_list(audio["path"], channel="terminal") == listed


def test_a_bad_kind_licence_id_or_file_is_refused_before_the_engine(audio):
    path = sound(audio)
    for args in (("loop", "licence"), ("music", ""), ("music", "x" * 121), ("music", "tab\there")):
        assert "usage" in refused(ops_audio.audio_import, audio["path"], path, *args, confirm=True)
    assert "usage" in refused(ops_audio.audio_import, audio["path"], path, "music", "licence", item_id="Bad Id", confirm=True)
    assert refused(ops_audio.audio_import, audio["path"], str(Path(audio["tmp"]) / "none.wav"), "music", "licence", confirm=True)
    assert refused(ops_audio.audio_import, audio["path"], path, "music", "licence", confirm="yes")
    assert audio["engine"].of("audio-normalise") == []
    add_item(audio, "music", "taken", seconds=0.2)
    assert "usage" in refused(ops_audio.audio_import, audio["path"], sound(audio, "other.wav", hertz=900.0), "music", "licence", item_id="taken", confirm=True)


def test_the_engines_closed_refusals_reach_the_person_and_store_nothing(audio):
    path = sound(audio)
    audio["engine"].fail["audio-normalise"] = ops_step_seams.StepServiceError("refused", "audio_too_long input")
    assert "audio_too_long" in refused(ops_audio.audio_import, audio["path"], path, "music", "licence", confirm=True)
    audio["engine"].fail["audio-normalise"] = ops_step_seams.StepServiceError("engine_failed")
    assert "engine_failed" in refused(ops_audio.audio_import, audio["path"], path, "music", "licence", confirm=True)
    audio["engine"].fail["audio-normalise"] = ops_step_seams.StepServiceError("not_configured")
    assert "not_configured" in refused(ops_audio.audio_import, audio["path"], path, "music", "licence", confirm=True)
    assert ops_audio.audio_list(audio["path"])["items"] == []
    assert not [p for p in Path(audio_library.root_path(audio["data"])).rglob("*") if p.name.startswith(".scratch")]      # no scratch folder is left


def test_the_library_is_full_at_its_quota(audio, monkeypatch):
    monkeypatch.setattr(audio_library, "LIBRARY_QUOTA_BYTES", 20)
    assert "library_full" in refused(ops_audio.audio_import, audio["path"], sound(audio), "music", "licence", confirm=True)


def test_remove_asks_first_and_then_removes_for_good(audio):
    add_item(audio)
    said = ops_audio.audio_remove(audio["path"], "calm-loop")
    assert said["removed"] is False and said["item"]["id"] == "calm-loop" and "warning" in said and len(ops_audio.audio_list(audio["path"])["items"]) == 1
    assert ops_audio.audio_remove(audio["path"], "calm-loop", confirm=True) == {"id": "calm-loop", "removed": True}
    assert ops_audio.audio_list(audio["path"])["items"] == []
    assert "not_found" in refused(ops_audio.audio_remove, audio["path"], "calm-loop", confirm=True)
    assert "usage" in refused(ops_audio.audio_remove, audio["path"], "Bad Id", confirm=True)


def test_an_item_in_an_unfinished_videos_approval_cannot_be_removed(audio):
    add_item(audio)
    task = to_review(audio)
    rid = audio["rid"]
    media.write_work(audio["data"], rid, "audio-approved.json", json.dumps({"hash": "a" * 64, "at": "2026-12-12T00:00:00Z", "task": task, "items": [{"id": "calm-loop"}]}).encode())
    assert "audio_in_use" in refused(ops_audio.audio_remove, audio["path"], "calm-loop", confirm=True)
    assert "audio_in_use" in refused(ops_audio.audio_remove, audio["path"], "calm-loop")      # the preview says it too
    st.load("ops").cancel(audio["path"], task_row(audio, task)["parent_id"])      # the video is over: its sounds are no longer in use
    assert task_row(audio, task)["state"] == "cancelled"
    assert ops_audio.audio_remove(audio["path"], "calm-loop", confirm=True)["removed"] is True


def test_nothing_of_the_library_is_in_the_projects_git_tree(audio):
    subprocess.run(["git", "init", "-q"], cwd=audio["path"], check=True)
    add_item(audio)
    subprocess.run(["git", "add", "-A"], cwd=audio["path"], check=True)
    tracked = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=audio["path"], capture_output=True, text=True, check=True).stdout
    assert "media-library" not in tracked and "library.json" not in tracked and ".wav" not in tracked
    assert not Path(audio_library.root_path(audio["data"])).resolve().is_relative_to(Path(audio["path"]).resolve())


def test_the_registry_rows_and_the_channels(audio):
    for name in ("audio-import", "audio-list", "audio-remove", "video-audio-approve"):
        row = operations.by_name(name)
        assert row["natural"]["class"] == "G" and row["model"] is False and row["channel_arg"] is True
    assert operations.by_name("audio-import")["channels"] == ("terminal",)
    assert set(operations.LAN_REFUSED_OPS) >= {"audio-import", "audio-remove", "video-audio-approve"} and "audio-list" not in operations.LAN_REFUSED_OPS
    routes = {(r["method"], r["op"]) for r in service.ROUTES if r["op"]}
    assert {("GET", "audio-list"), ("POST", "audio-remove"), ("POST", "video-audio-approve")} <= routes and not any(op == "audio-import" for _, op in routes)
    for channel in ("phone", "page"):      # the import reads a path on this computer: the terminal's alone
        assert "terminal" in refused(ops_audio.audio_import, audio["path"], sound(audio), "music", "licence", channel=channel)
