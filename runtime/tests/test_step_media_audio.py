"""The sounds of a video in the step kind `media` (package VQ-P5-2; runtime/step_media.py, runtime/ops_audio.py `video_audio_approve`, runtime/audio_set.py): the approval by hash, the refusals at
Continue and at render (`audio_not_approved`, `audio_changed`, `audio_without_sound`), the edit list's `audio` section, the `--audio` flags of the render, the render record, the project's
loudness, and a video with no sound choice that is exactly what it was. The renderer is the fake of media_kit; every sound is a synthetic tone; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_step_media_audio.py
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

import standin_tree as st
from audio_kit import add_item, audio_library, audio_set, ops_audio, refused, use_engine
from media_kit import (flag, media, ops, ops_core, ops_step_seams, ops_steps, open_items, run_task, step_media, steps, task_row, to_review,
                       work_file, world)  # noqa: F401  (world is a fixture)

ops_media_edit = st.load("ops_media_edit")
captions = st.load("captions")
project_config = st.load("project_config")


def edit(world, task, edits):
    ctx = ops_core.context(world["path"])
    revision = json.loads(work_file(world, "review.json").read_text())["revision"] if work_file(world, "review.json").exists() else 0
    return ops_media_edit.edit(ctx, task, revision, edits)


def go_on(world, task):
    [review] = open_items(world, task)
    ops.answer(world["path"], review["id"], "continue")
    return run_task(world, task)


def edl(world) -> dict:
    return json.loads(work_file(world, "edl.json").read_text())


def video(world, monkeypatch, choices=True, loudness=None):
    """A video at the caption review with a music item and two effects in the library and, when `choices`, a bed, the cut effect, an added effect at a word and one left out."""
    use_engine(world, monkeypatch)
    if loudness is not None:
        path = Path(world["path"]) / "docs" / "workbench" / "runtime.json"
        raw = json.loads(path.read_text()) if path.exists() else {}
        raw["media"] = {"loudness": loudness}
        path.write_text(json.dumps(raw))
        ops.accept_config(world["path"], ops.project_config.load(world["path"])["sha256"], widen=ops.config(world["path"])["widening_sha256"])
    items = {"calm-loop": add_item(world, "music", "calm-loop"), "pop": add_item(world, "sfx", "pop", hertz=880.0), "whoosh": add_item(world, "sfx", "whoosh", hertz=220.0)}
    task = to_review(world)
    if choices:
        edit(world, task, [{"op": "audio_bed", "item": "calm-loop", "gain_db": -20}, {"op": "audio_event", "event": "cut", "item": "whoosh"},
                           {"op": "audio_sfx_add", "id": "s1", "item": "pop", "word": 3}, {"op": "audio_sfx_off", "id": "cut-2", "off": True}])
    return {"task": task, "items": items}


def approve(world, task):
    shown = ops_audio.video_audio_approve(world["path"], task)
    return shown, ops_audio.video_audio_approve(world["path"], task, hash=shown["sha256"])


def test_the_approval_shows_the_set_and_the_licences_and_binds_the_hash(world, monkeypatch):
    v = video(world, monkeypatch)
    shown = ops_audio.video_audio_approve(world["path"], v["task"])
    assert shown["needed"] is True and shown["approved"] is False and len(shown["sha256"]) == 64
    assert [i["id"] for i in shown["set"]["items"]] == ["calm-loop", "pop", "whoosh"] and shown["set"]["task"] == v["task"]
    first = shown["set"]["items"][0]
    assert first == {"id": "calm-loop", "kind": "music", "sha256": audio_library.sha256_of(world["data"], audio_library.get(world["data"], "calm-loop")), "licence": "my own track", "source": "own"}
    assert shown["licences"][0] == {"id": "calm-loop", "kind": "music", "licence": "my own track", "source": "own"}
    assert "Music: calm-loop, own, licence: my own track, sha256 " in shown["lines"][0] and shown["lines"][1].startswith("Sound effect: pop")
    assert not work_file(world, "audio-approved.json").exists()
    assert "stale_hash" in refused(ops_audio.video_audio_approve, world["path"], v["task"], hash="0" * 64)
    assert refused(ops_audio.video_audio_approve, world["path"], v["task"], hash="nothex")
    done = ops_audio.video_audio_approve(world["path"], v["task"], hash=shown["sha256"])
    assert done["approved"] is True and done["sha256"] == shown["sha256"]
    record = json.loads(work_file(world, "audio-approved.json").read_text())
    assert record["hash"] == shown["sha256"] and record["task"] == v["task"] and record["items"] == shown["set"]["items"] and record["at"]
    assert ops_audio.video_audio_approve(world["path"], v["task"])["approved"] is True
    assert audio_set.set_hash(shown["set"]) == shown["sha256"]


def test_an_edit_or_a_changed_licence_voids_the_approval_and_a_review_with_no_sound_needs_none(world, monkeypatch):
    v = video(world, monkeypatch)
    shown, _ = approve(world, v["task"])
    edit(world, v["task"], [{"op": "audio_bed", "item": "calm-loop", "gain_db": -22}])
    assert not work_file(world, "audio-approved.json").exists() and ops_audio.video_audio_approve(world["path"], v["task"])["sha256"] != shown["sha256"]
    edit(world, v["task"], [{"op": "audio_bed", "item": None}, {"op": "audio_event", "event": "cut", "item": None}, {"op": "audio_sfx_remove", "id": "s1"}])
    none = ops_audio.video_audio_approve(world["path"], v["task"])
    assert none["needed"] is False and none["approved"] is False and none["set"]["items"] == []
    assert "no_audio" in refused(ops_audio.video_audio_approve, world["path"], v["task"], hash=none["sha256"])


def test_the_approval_needs_a_video_at_the_caption_review_and_a_library_item_of_the_right_kind(world, monkeypatch):
    use_engine(world, monkeypatch)
    assert refused(ops_audio.video_audio_approve, world["path"], 999)
    v = video(world, monkeypatch, choices=False)
    review = json.loads(work_file(world, "review.json").read_text()) if work_file(world, "review.json").exists() else captions.new_review()
    review["audio"] = {"bed": {"item": "pop"}}
    media.write_work(world["data"], world["rid"], "review.json", json.dumps(review).encode())
    assert "audio_kind" in refused(ops_audio.video_audio_approve, world["path"], v["task"])
    review["audio"] = {"bed": {"item": "ghost"}}
    media.write_work(world["data"], world["rid"], "review.json", json.dumps(review).encode())
    assert "audio_item_unknown" in refused(ops_audio.video_audio_approve, world["path"], v["task"])


def test_continue_is_refused_until_the_sounds_are_approved(world, monkeypatch):
    v = video(world, monkeypatch)
    out = go_on(world, v["task"])
    assert out["ok"] is False and out["code"] == "audio_not_approved" and out["failed"] == "remap"
    assert out["next"] == "Approve the sounds, or clear them, before you continue." and not world["engine"].of("render")
    approve(world, v["task"])
    out = run_task(world, v["task"])
    assert out["ok"] is True and out["stopped"] == "deliver"
    assert "audio_not_approved" in ops_media_edit.STOCK_REPAIR and "audio_changed" in ops_media_edit.STOCK_REPAIR and "audio_without_sound" in ops_media_edit.STOCK_REPAIR


def test_a_library_file_changed_after_the_approval_is_refused_before_the_renderer(world, monkeypatch):
    v = video(world, monkeypatch)
    approve(world, v["task"])
    item = audio_library.get(world["data"], "pop")
    path = audio_library.path_of(world["data"], item)
    os.chmod(path, 0o600)
    Path(path).write_bytes(b"swapped under the same name")
    out = go_on(world, v["task"])
    assert out["ok"] is False and out["code"] == "audio_changed" and not world["engine"].of("render")


def test_an_item_removed_after_the_approval_is_refused_as_changed(world, monkeypatch):
    v = video(world, monkeypatch)
    approve(world, v["task"])
    audio_library.remove(world["data"], "whoosh")
    out = go_on(world, v["task"])
    assert out["ok"] is False and out["code"] in ("audio_changed", "audio_not_approved") and not world["engine"].of("render")


def test_sounds_on_a_recording_with_no_sound_are_refused(world, monkeypatch):
    world["engine"].has_audio = False
    v = video(world, monkeypatch)
    approve(world, v["task"])
    out = go_on(world, v["task"])
    assert out["ok"] is False and out["code"] == "audio_without_sound" and not world["engine"].of("render")
    assert "start a new video" in out["next"]


def test_the_edit_list_holds_exactly_the_choices_and_the_loudness_of_the_project(world, monkeypatch):
    v = video(world, monkeypatch, loudness={"integrated_lufs": -16, "true_peak_db": -2})
    approve(world, v["task"])
    out = go_on(world, v["task"])
    assert out["ok"] is True and out["stopped"] == "deliver", out
    audio = edl(world)["audio"]
    assert audio == {"bed": {"item": "calm-loop", "gain_db": -20}, "sfx_by_event": {"cut": "whoosh"}, "sfx_off": ["cut-2"],
                     "sfx": [{"id": "s1", "item": "pop", "word": 3}], "loudness": {"integrated_lufs": -16, "true_peak_db": -2}}
    state = task_row(world, v["task"])["step_state"]
    assert state["steps"]["align"]["result"]["audio"] == {"bed": True, "events": 1, "sfx": 1, "loudness": True}


def test_the_render_gets_each_approved_file_by_id_with_its_hash_and_the_record_keeps_what_was_drawn(world, monkeypatch):
    v = video(world, monkeypatch)
    world["engine"].audio_drawn = {"sfx": [{"id": "s1", "event": "word", "item": "pop", "frame": 30}, {"id": "cut-1", "event": "cut", "item": "whoosh", "frame": 60}],
                                   "dropouts": [[10, 20]], "loudness": {"integrated_lufs": -14, "true_peak_db": -1}}
    approve(world, v["task"])
    assert go_on(world, v["task"])["ok"] is True
    args = world["engine"].of("render")[-1]["args"]
    names = [args[i + 1].split("=")[0] for i, a in enumerate(args) if a == "--audio"]
    assert names == ["calm-loop", "pop", "whoosh"] == [args[i + 1].split("=")[0] for i, a in enumerate(args) if a == "--audio-sha256"]
    for i, a in enumerate(args):
        if a == "--audio":
            name, path = args[i + 1].split("=", 1)
            held = audio_library.get(world["data"], name)
            assert path == audio_library.path_of(world["data"], held) and args[args.index("--audio-sha256", i) + 1] == name + "=" + audio_library.sha256_of(world["data"], held)
    assert args.index("--audio") > max(i for i, a in enumerate(args) if a in ("--vocabulary", "--platform-file"))
    record = json.loads(work_file(world, "render.json").read_text())
    assert [r["id"] for r in record["audio"]] == ["calm-loop", "pop", "whoosh"]
    assert record["audio"][0] == {"id": "calm-loop", "kind": "music", "sha256": record["audio"][0]["sha256"], "source": "own", "licence": "my own track"}
    assert record["audio_drawn"] == {"sfx": 2, "dropouts": 1, "loudness": {"integrated_lufs": -14, "true_peak_db": -1}}
    assert task_row(world, v["task"])["step_state"]["steps"]["render"]["result"]["sounds"] == 3


def test_a_render_that_does_not_say_what_it_drew_lists_everything_handed_over(world, monkeypatch):
    v = video(world, monkeypatch)
    approve(world, v["task"])
    assert go_on(world, v["task"])["ok"] is True
    record = json.loads(work_file(world, "render.json").read_text())
    assert [r["id"] for r in record["audio"]] == ["calm-loop", "pop", "whoosh"] and "audio_drawn" not in record


@pytest.mark.parametrize("bad", [
    {"sfx": [], "dropouts": [], "loudness": {"integrated_lufs": -14, "true_peak_db": -1}, "extra": 1},
    {"sfx": [{"id": "s1", "event": "word", "item": "not-handed", "frame": 3}], "dropouts": [], "loudness": {"integrated_lufs": -14, "true_peak_db": -1}},
    {"sfx": [{"id": "s1", "event": "word", "item": "pop", "frame": 1.5}], "dropouts": [], "loudness": {"integrated_lufs": -14, "true_peak_db": -1}},
    {"sfx": [{"id": "s1", "event": "bang", "item": "pop", "frame": 1}], "dropouts": [], "loudness": {"integrated_lufs": -14, "true_peak_db": -1}},
    {"sfx": [], "dropouts": [[5, 1]], "loudness": {"integrated_lufs": -14, "true_peak_db": -1}},
    {"sfx": [], "dropouts": [], "loudness": {"integrated_lufs": float("nan"), "true_peak_db": -1}},
    {"sfx": [], "dropouts": [], "loudness": {"integrated_lufs": -14}},
    "sounds"])
def test_a_malformed_audio_drawn_is_provider_output_invalid(world, monkeypatch, bad):
    v = video(world, monkeypatch)
    world["engine"].audio_drawn = bad
    approve(world, v["task"])
    out = go_on(world, v["task"])
    assert out["ok"] is False and out["code"] == "provider_output_invalid" and out["failed"] == "render"


def test_a_review_with_no_sound_gives_the_edit_list_and_the_arguments_it_always_had(world, monkeypatch):
    v = video(world, monkeypatch, choices=False)
    assert ops_audio.video_audio_approve(world["path"], v["task"])["needed"] is False
    assert go_on(world, v["task"])["ok"] is True
    assert "audio" not in edl(world) and "--audio" not in world["engine"].of("render")[-1]["args"] and "--audio-sha256" not in world["engine"].of("render")[-1]["args"]
    record = json.loads(work_file(world, "render.json").read_text())
    assert "audio" not in record and "audio_drawn" not in record
    state = task_row(world, v["task"])["step_state"]["steps"]
    assert "audio" not in state["align"]["result"] and "sounds" not in state["render"]["result"]


def test_the_projects_loudness_alone_adds_a_section_only_when_the_recording_has_sound(world, monkeypatch):
    v = video(world, monkeypatch, choices=False, loudness={"integrated_lufs": -18})
    assert go_on(world, v["task"])["ok"] is True
    assert edl(world)["audio"] == {"loudness": {"integrated_lufs": -18}} and "--audio" not in world["engine"].of("render")[-1]["args"]


def test_the_loudness_setting_is_checked(world, monkeypatch):
    path = Path(world["path"]) / "docs" / "workbench" / "runtime.json"
    for good in ({"integrated_lufs": -30}, {"true_peak_db": 0}, {"integrated_lufs": -5.5, "true_peak_db": -9}):
        raw = json.loads(path.read_text()) if path.exists() else {}
        raw["media"] = {"loudness": good}
        path.write_text(json.dumps(raw))
        assert project_config.load(world["path"])["media"]["loudness"] == good
    for bad in ({}, {"integrated_lufs": -31}, {"integrated_lufs": -4}, {"true_peak_db": 1}, {"true_peak_db": -10}, {"integrated_lufs": "loud"}, {"integrated_lufs": True}, {"other": 1}, [], "x"):
        raw = json.loads(path.read_text())
        raw["media"] = {"loudness": bad}
        path.write_text(json.dumps(raw))
        with pytest.raises(project_config.ConfigError):
            project_config.load(world["path"])


def test_the_align_proposal_cleanup_removes_the_approval():
    assert "audio-approved.json" in step_media.CLEANUP["align-proposal"] and "audio-approved.json" in media.WORK_NAMES


def test_an_added_effect_on_a_dropped_beat_reaches_the_person_as_a_left_out_row():
    got = step_media._effects_dropped({"effects_dropped": [{"id": "s1", "reason": "sfx_beat_dropped"}, {"id": "s99", "reason": "sfx_beat_dropped"}, {"id": "s100", "reason": "sfx_beat_dropped"},
                                                          {"id": "s2", "reason": "because"}, {"id": "x1", "reason": "sfx_beat_dropped"}]})
    assert got == [{"id": "s1", "reason": "sfx_beat_dropped"}, {"id": "s99", "reason": "sfx_beat_dropped"}]
    left = step_media._left_out({}, {}, {}, got)
    assert [(r["id"], r["kind"], r["reason"]) for r in left] == [("s1", "effect", "sfx_beat_dropped"), ("s99", "effect", "sfx_beat_dropped")]
    dd = st.load("deliver_document")
    assert "sfx_beat_dropped" in dd.left_out_reasons("effect") and dd.left_out_key(left[0]) == "CARD_VIDEO_LEFT_OUT_EFFECT_SFX_BEAT_DROPPED"
    phrases = st.load("phrases")
    assert phrases.text("CARD_VIDEO_LEFT_OUT_EFFECT_SFX_BEAT_DROPPED", None, id="s1") == "Left out of the video: s1, effect, " + dd.left_out_reasons("effect")["sfx_beat_dropped"]


@pytest.mark.parametrize("mode", ["linear", "limited", "silent"])
def test_the_measured_loudness_and_its_mode_are_kept_with_the_render(world, monkeypatch, mode):
    v = video(world, monkeypatch)
    world["engine"].audio_drawn = {"sfx": [], "dropouts": [], "loudness": {"integrated_lufs": -14, "true_peak_db": -1}}
    base = world["engine"]._render
    world["engine"]._render = lambda a: {**base(a), "loudness_measured": {"input_i": -23.4, "input_tp": -6.1, "mode": mode}}
    approve(world, v["task"])
    assert go_on(world, v["task"])["ok"] is True
    assert json.loads(work_file(world, "render.json").read_text())["audio_drawn"]["measured"] == {"input_i": -23.4, "input_tp": -6.1, "mode": mode}


@pytest.mark.parametrize("bad", [{"input_i": -23, "input_tp": -6}, {"input_i": -23, "input_tp": -6, "mode": "loud"}, {"input_i": float("nan"), "input_tp": -6, "mode": "linear"},
                                 {"input_i": "x", "input_tp": -6, "mode": "linear"}, {"input_i": -23, "input_tp": -6, "mode": "linear", "extra": 1}, "linear"])
def test_a_malformed_measured_loudness_is_provider_output_invalid(world, monkeypatch, bad):
    v = video(world, monkeypatch)
    world["engine"].audio_drawn = {"sfx": [], "dropouts": [], "loudness": {"integrated_lufs": -14, "true_peak_db": -1}}
    base = world["engine"]._render
    world["engine"]._render = lambda a: {**base(a), "loudness_measured": bad}
    approve(world, v["task"])
    out = go_on(world, v["task"])
    assert out["ok"] is False and out["code"] == "provider_output_invalid"
