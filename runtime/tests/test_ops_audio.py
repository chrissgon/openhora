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
    done = ops_audio.audio_import(audio["path"], path, "music", "my own track", confirm=True, channel="terminal")
    assert done["stored"] is True and done["replayed"] is False
    item = done["item"]
    assert item["id"] == "calm-loop" and item["kind"] == "music" and item["licence"] == "my own track" and item["source"] == "own" and item["seconds"] == 12.5
    [call] = audio["engine"].of("audio-normalise")
    assert call["cls"] == "renderer:video" and call["args"][:2] == ["--in", path]
    assert "path" not in item and "sha256" not in item and "source_sha256" not in item      # no path and no hash of the person's file in a row


def test_the_same_file_again_is_the_same_item_and_the_engine_is_not_asked(audio):
    path = sound(audio)
    first = ops_audio.audio_import(audio["path"], path, "music", "my own track", confirm=True, channel="terminal")
    again = ops_audio.audio_import(audio["path"], path, "music", "another words", confirm=True, channel="terminal")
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
    assert set(listed["items"][0]) == {"id", "kind", "seconds", "licence", "source", "added_at", "description", "role"}
    assert listed["bytes"] > 0 and listed["quota"] == audio_library.LIBRARY_QUOTA_BYTES
    assert ops_audio.audio_list(audio["path"], channel="terminal") == listed


def test_a_bad_kind_licence_id_or_file_is_refused_before_the_engine(audio):
    path = sound(audio)
    for args in (("loop", "licence"), ("music", ""), ("music", "x" * 121), ("music", "tab\there")):
        assert "usage" in refused(ops_audio.audio_import, audio["path"], path, *args, confirm=True, channel="terminal")
    assert "usage" in refused(ops_audio.audio_import, audio["path"], path, "music", "licence", item_id="Bad Id", confirm=True, channel="terminal")
    assert refused(ops_audio.audio_import, audio["path"], str(Path(audio["tmp"]) / "none.wav"), "music", "licence", confirm=True, channel="terminal")
    assert refused(ops_audio.audio_import, audio["path"], path, "music", "licence", confirm="yes", channel="terminal")
    assert audio["engine"].of("audio-normalise") == []
    add_item(audio, "music", "taken", seconds=0.2)
    assert "usage" in refused(ops_audio.audio_import, audio["path"], sound(audio, "other.wav", hertz=900.0), "music", "licence", item_id="taken", confirm=True, channel="terminal")


def test_the_engines_closed_refusals_reach_the_person_and_store_nothing(audio):
    path = sound(audio)
    audio["engine"].fail["audio-normalise"] = ops_step_seams.StepServiceError("refused", "audio_too_long input")
    assert "audio_too_long" in refused(ops_audio.audio_import, audio["path"], path, "music", "licence", confirm=True, channel="terminal")
    audio["engine"].fail["audio-normalise"] = ops_step_seams.StepServiceError("engine_failed")
    assert "engine_failed" in refused(ops_audio.audio_import, audio["path"], path, "music", "licence", confirm=True, channel="terminal")
    audio["engine"].fail["audio-normalise"] = ops_step_seams.StepServiceError("not_configured")
    assert "not_configured" in refused(ops_audio.audio_import, audio["path"], path, "music", "licence", confirm=True, channel="terminal")
    assert ops_audio.audio_list(audio["path"])["items"] == []
    assert not [p for p in Path(audio_library.root_path(audio["data"])).rglob("*") if p.name.startswith(".scratch")]      # no scratch folder is left


def test_the_library_is_full_at_its_quota(audio, monkeypatch):
    monkeypatch.setattr(audio_library, "LIBRARY_QUOTA_BYTES", 20)
    assert "library_full" in refused(ops_audio.audio_import, audio["path"], sound(audio), "music", "licence", confirm=True, channel="terminal")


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


def test_the_approval_reads_the_items_and_writes_its_record_under_the_librarys_lock_and_the_removal_checks_under_the_same_lock(audio, monkeypatch):
    from test_step_media_audio import approve, video
    v = video(audio, monkeypatch)
    held = []
    real = audio_library.locked

    @__import__("contextlib").contextmanager
    def watched(data_dir):
        with real(data_dir):
            held.append("in")
            yield
            held.append("out")
    monkeypatch.setattr(audio_library, "locked", watched)
    approve(audio, v["task"])
    assert held == ["in", "out", "in", "out"]      # the read and the approval: two calls of the operation
    calls = []
    real_remove = audio_library.remove
    monkeypatch.setattr(audio_library, "remove", lambda *a, **k: calls.append(k.get("guard")) or real_remove(*a, **k))
    assert "audio_in_use" in refused(ops_audio.audio_remove, audio["path"], "pop", confirm=True)      # refused before the library is reached (the first check)
    plain = sound(audio, "other.wav", hertz=330.0)
    ops_audio.audio_import(audio["path"], plain, "sfx", "my own", confirm=True, channel="terminal")
    assert ops_audio.audio_remove(audio["path"], "other", confirm=True)["removed"] is True
    assert len(calls) == 1 and callable(calls[0]), "the removal reaches the library with a guard, asked under its lock"


def test_video_credits_gives_the_sounds_a_video_drew_with_their_licences_and_keeps_them_as_long_as_the_credits(audio, monkeypatch):
    from test_step_media_audio import approve, go_on, video
    v = video(audio, monkeypatch)
    approve(audio, v["task"])
    assert go_on(audio, v["task"])["ok"] is True
    media_stock = st.load("media_stock")
    record = media_stock.read_credits(audio["data"], v["task"], media_stock.SOUNDS_FOLDER)
    assert [r["id"] for r in record["sounds"]] == ["calm-loop", "pop", "whoosh"] and record["task"] == v["task"] and record["delivered_at"] is None
    assert record["sounds"][0] == {"id": "calm-loop", "kind": "music", "sha256": record["sounds"][0]["sha256"], "source": "own", "licence": "my own track"}
    assert media_stock.read_credits(audio["data"], v["task"]) is None, "no picture credits for this video"
    shown = st.load("ops_media_stock").video_credits(audio["path"], v["task"])
    assert shown["credits"] == [] and shown["task"] == v["task"]
    assert shown["sounds"][0].startswith("Music: calm-loop, own, licence: my own track, check code ") and shown["sounds"][1].startswith("Sound effect: pop")
    assert shown["sounds_sha256"] == st.load("audio_set").rows_hash(record["sounds"])
    # the delivery's own line names the same hash and says nothing of the licence
    [gate] = open_items_of(audio, v["task"])
    assert f"3 sounds; their licences are on the platform's page, but not yet on one opened on a phone (check code {shown['sounds_sha256']})" in gate["body"] and "my own track" not in gate["body"]
    # kept a year, not a month: past the render record's 30 days it is still there; past a year it goes
    media_stock.purge_credits(audio["data"], now=__import__("time").time() + 100 * 86400)
    assert media_stock.read_credits(audio["data"], v["task"], media_stock.SOUNDS_FOLDER) is not None
    assert media_stock.purge_credits(audio["data"], now=__import__("time").time() + 400 * 86400) == 1
    assert media_stock.read_credits(audio["data"], v["task"], media_stock.SOUNDS_FOLDER) is None
    assert "no_credits" in refused(st.load("ops_media_stock").video_credits, audio["path"], v["task"])
    assert "video-credits" in operations.LAN_REFUSED_OPS      # this computer's page only: never over the local network, never on a card


def open_items_of(world, task):
    from media_kit import open_items
    return open_items(world, task)


def test_the_captions_answer_carries_the_terminals_real_import_command_with_the_project_and_the_real_flags(audio, monkeypatch):
    from test_step_media_audio import video
    v = video(audio, monkeypatch, choices=False)
    got = st.load("ops_media_edit").view(ops_core.context(audio["path"]), v["task"])
    command = got["audio_import"]
    assert command.startswith("python3 ") and "runtime/cli.py audio-import --project " in command and audio["path"] in command
    for flag in ("--file <path of the sound file>", "--sound-kind <music or sfx>", "--licence <your own words>", "--confirm"):
        assert flag in command, flag
    row = operations.by_name("audio-import")
    assert {"--" + operations.flag_of(a) for a in row["args"] if a["name"] not in ("item_id", "description", "role")} <= set(command.replace("<", " <").split()), "every required flag is a real flag of the row"


def test_a_missing_or_a_linked_library_at_the_approval_is_a_refusal_with_the_librarys_code_not_a_traceback(audio, monkeypatch):
    from test_step_media_audio import video
    v = video(audio, monkeypatch)
    root = Path(audio_library.root_path(audio["data"]))
    import shutil
    moved = Path(audio["tmp"]) / "moved-library"
    shutil.move(str(root), str(moved))
    out = refused(ops_audio.video_audio_approve, audio["path"], v["task"])
    assert "not_found" in out or "no audio library" in out, out      # the library's own code, as an OpsError
    root.symlink_to(moved)
    out = refused(ops_audio.video_audio_approve, audio["path"], v["task"])
    assert "refused" in out or "not a real folder" in out, out
    assert root.is_symlink() and sorted(p.name for p in moved.iterdir()), "nothing was changed through the link"


def test_a_read_or_a_refusal_changes_nothing_of_a_video_stopped_at_the_render_and_only_a_passed_write_starts_it_over(audio, monkeypatch):
    from test_step_media_audio import approve, at_render_after, edit, go_on, video
    v = video(audio, monkeypatch)
    approve(audio, v["task"])
    at_render_after(audio, monkeypatch, lambda: __import__("os").unlink(work_file(audio, "audio-approved.json")))
    assert go_on(audio, v["task"])["failed"] == "render"
    monkeypatch.setattr(st.load("step_media"), "_audio_items", audio["audio_real"])
    before = (json.dumps(task_row(audio, v["task"])["step_state"], sort_keys=True), sorted(p.name for p in work_file(audio, "x").parent.iterdir()))
    shown = ops_audio.video_audio_approve(audio["path"], v["task"])      # a read without a hash
    assert shown["approved"] is False
    assert refused(ops_audio.video_audio_approve, audio["path"], v["task"], hash="0" * 64, channel="terminal")      # a stale hash
    revision = json.loads(work_file(audio, "review.json").read_text())["revision"]
    assert "unknown_sfx" in refused(lambda p, t: st.load("ops_media_edit").edit(ops_core.context(p), t, revision, [{"op": "audio_sfx_remove", "id": "s9"}]), audio["path"], v["task"])
    after = (json.dumps(task_row(audio, v["task"])["step_state"], sort_keys=True), sorted(p.name for p in work_file(audio, "x").parent.iterdir()))
    assert after == before and task_row(audio, v["task"])["step_state"]["failure"]["step"] == "render"
    ops_audio.video_audio_approve(audio["path"], v["task"], hash=shown["sha256"], channel="terminal")      # a write that passed
    assert task_row(audio, v["task"])["step_state"]["failure"]["step"] == "remap"
