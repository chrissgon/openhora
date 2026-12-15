"""Tests of the look stills of the caption review (runtime/ops_media_looks.py, package VQ-P10b): the face still drawn through each look and each cutaway's picture
graded by its look, recorded under the face still and the presets, replayed, served by name only when listed, and shown by the view. The engine is a fake that writes a PNG of
bytes that depend on the look; the store of recordings is the real one; nothing is called and every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_media_looks.py
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
from pathlib import Path

import pytest

from media_kit import (FakeEngine, flag, media, ops_core, ops_step_seams, steps, to_review, work_file, world)  # noqa: F401
import standin_tree as st

looks = st.load("ops_media_looks")
ops_media_edit = st.load("ops_media_edit")
IDS = ["cool-teal", "warm-daylight", "mono-clean"]
PNG = b"\x89PNG\r\n\x1a\n"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Painter(FakeEngine):
    """Writes a PNG whose bytes name the verb, the look and the input, and answers as the renderer's `still --look` and `grade-picture` do."""

    def __init__(self):
        super().__init__()
        self.live, self.peak, self.lock = 0, 0, threading.Lock()

    def call(self, cls, verb, args, timeout):
        with self.lock:
            self.live += 1
            self.peak = max(self.peak, self.live)
        try:
            if verb not in ("still", "grade-picture"):
                return super().call(cls, verb, args, timeout)
            self.calls.append({"cls": cls, "verb": verb, "args": list(args), "timeout": timeout})
            if verb in self.fail:
                raise self.fail[verb]
            look = flag(args, "--look")
            data = PNG + verb.encode() + look.encode() + os.path.basename(flag(args, "--in")).encode()
            name = f"still-{sha(data)[:12]}.png"
            self._write(os.path.join(flag(args, "--out"), name), data)
            return {"ok": True, "look": look, "name": name, "sha256": sha(data)}
        finally:
            with self.lock:
                self.live -= 1


@pytest.fixture
def board(world, monkeypatch):
    engine = Painter()
    monkeypatch.setattr(looks, "_engine_of", lambda ctx, store: engine)
    monkeypatch.setattr(ops_media_edit, "_look_ids", lambda root: list(IDS))
    monkeypatch.setattr(looks, "_presets_key", lambda root: "p" * 12)
    task = to_review(world)
    return {**world, "painter": engine, "task": task}


def make_slot(board, monkeypatch, slot="beat7", sha256=None, look="cool-teal"):
    """One approved picture in the stock folder and a cutaway row over words of `look`."""
    digest = sha256 or sha(b"a picture of Aster Lane")
    name = f"stock/asset-{digest[:12]}.png"
    folder = Path(media.folder_of(board["data"], board["rid"]))
    (folder / "stock").mkdir(exist_ok=True)
    (folder / name).write_bytes(PNG + b"picture")
    monkeypatch.setattr(looks, "_wanted", lambda ctx, task_id, rid: [(slot, name, digest, look)])
    monkeypatch.setattr(looks, "_asset_files", lambda data_dir, rid: {slot: (name, digest)})
    return slot, name, digest


def draw(board, channel=None):
    return looks.video_look_stills(board["path"], board["task"], channel)


def record(board):
    return json.loads(work_file(board, "look-stills.json").read_text())


def test_each_look_is_drawn_on_the_face_still_and_the_record_names_them_under_the_face_and_the_presets(board):
    done = draw(board)
    assert done == {"task": board["task"], "drawn": 3, "replayed": 0, "looks": 3, "slots": 0}
    calls = board["painter"].of("still")
    assert len(calls) == 3 and sorted(flag(c["args"], "--look") for c in calls) == sorted(IDS)
    assert all(flag(c["args"], "--at-ms") == "1500" and flag(c["args"], "--out") == media.folder_of(board["data"], board["rid"]) and c["cls"] == "renderer:video" for c in calls)
    held = record(board)
    ctx = ops_core.context(board["path"])
    face = ops_media_edit._still_name(looks.ops_media._video_task(ctx, board["task"])[2])
    assert set(held) == {"version", "face", "presets", "looks", "slots"} and held["face"] == face and held["presets"] == "p" * 12 and held["slots"] == {}
    assert sorted(held["looks"]) == sorted(IDS) and all(media.STILL.fullmatch(n) for n in held["looks"].values())
    assert all((Path(media.folder_of(board["data"], board["rid"])) / n).is_file() for n in held["looks"].values())


def test_a_second_call_replays_and_draws_nothing_and_a_missing_file_is_drawn_again(board):
    draw(board)
    before = len(board["painter"].calls)
    assert draw(board) == {"task": board["task"], "drawn": 0, "replayed": 3, "looks": 3, "slots": 0} and len(board["painter"].calls) == before
    gone = record(board)["looks"]["mono-clean"]
    os.remove(Path(media.folder_of(board["data"], board["rid"])) / gone)
    assert draw(board)["drawn"] == 1 and board["painter"].of("still")[-1]["args"].count("mono-clean") == 1


def test_a_new_face_still_or_changed_presets_void_the_record_and_everything_is_drawn_again(board, monkeypatch):
    draw(board)
    monkeypatch.setattr(looks, "_presets_key", lambda root: "q" * 12)
    assert draw(board)["drawn"] == 3
    assert record(board)["presets"] == "q" * 12
    step = looks.step_media
    assert step.LOOK_STILLS in step.CLEANUP["still"] and step.LOOK_STILLS in media.WORK_NAMES      # a new face still removes the record with the stills


def test_the_calls_run_at_most_four_at_a_time(board, monkeypatch):
    monkeypatch.setattr(ops_media_edit, "_look_ids", lambda root: [f"look-{i}" for i in range(11)])
    done = draw(board)
    assert done["drawn"] == 11 and 1 <= board["painter"].peak <= looks.PARALLEL


def test_a_cutaway_whose_picture_and_look_are_known_is_graded_and_drawn_again_only_when_either_changes(board, monkeypatch):
    slot, name, digest = make_slot(board, monkeypatch)
    done = draw(board)
    assert done["slots"] == 1 and done["drawn"] == 4
    (call,) = board["painter"].of("grade-picture")
    assert flag(call["args"], "--look") == "cool-teal" and flag(call["args"], "--in").endswith(name.split("/")[-1]) and flag(call["args"], "--out") == media.folder_of(board["data"], board["rid"])
    row = record(board)["slots"][slot]
    assert set(row) == {"asset", "look", "name"} and row["asset"] == digest[:12] and row["look"] == "cool-teal" and media.STILL.fullmatch(row["name"])
    assert draw(board)["drawn"] == 0
    make_slot(board, monkeypatch, look="warm-daylight")
    assert draw(board)["drawn"] == 1 and record(board)["slots"][slot]["look"] == "warm-daylight"
    make_slot(board, monkeypatch, sha256=sha(b"another picture"), look="warm-daylight")
    assert draw(board)["drawn"] == 1


def test_a_slot_that_no_longer_has_a_look_or_a_picture_leaves_the_record(board, monkeypatch):
    make_slot(board, monkeypatch)
    draw(board)
    monkeypatch.setattr(looks, "_wanted", lambda ctx, task_id, rid: [])
    draw(board)
    assert record(board)["slots"] == {}


def test_the_file_route_serves_only_names_the_record_lists_under_the_current_key(board, monkeypatch):
    slot, name, digest = make_slot(board, monkeypatch)
    draw(board)
    held = record(board)
    one = held["looks"]["cool-teal"]
    out = looks.video_look_still_file(board["path"], board["task"], one, "page")
    assert out["media_type"] == "image/png" and out["data"].startswith(PNG)
    assert looks.video_look_still_file(board["path"], board["task"], held["slots"][slot]["name"])["data"].startswith(PNG)
    for bad in ("raw.mp4", "review.json", "still-" + "0" * 12 + ".png", "../x.png", "stock/asset-aaaaaaaaaaaa.png", None, 7):
        with pytest.raises(ops_core.OpsError, match="not a look still of this video"):
            looks.video_look_still_file(board["path"], board["task"], bad)
    face = looks.ops_media_edit._still_name(looks.ops_media._video_task(ops_core.context(board["path"]), board["task"])[2])
    with pytest.raises(ops_core.OpsError, match="not a look still"):
        looks.video_look_still_file(board["path"], board["task"], face)      # the face still itself is not a look still
    monkeypatch.setattr(looks, "_presets_key", lambda root: "z" * 12)
    with pytest.raises(ops_core.OpsError, match="not a look still"):
        looks.video_look_still_file(board["path"], board["task"], one)      # another key: the record is absent


def test_a_file_that_is_not_a_png_is_refused(board):
    draw(board)
    held = record(board)
    path = Path(media.folder_of(board["data"], board["rid"])) / held["looks"]["cool-teal"]
    os.chmod(path, 0o600)
    path.write_bytes(b"not a picture")
    with pytest.raises(ops_core.OpsError, match="not a PNG"):
        looks.video_look_still_file(board["path"], board["task"], held["looks"]["cool-teal"])


def test_a_record_that_is_not_what_the_module_writes_is_absent(board):
    draw(board)
    held = record(board)
    for broken in ({**held, "extra": 1}, {**held, "version": 2}, {**held, "looks": {"cool-teal": "raw.mp4"}}, {**held, "looks": {"no-such-look": held["looks"]["cool-teal"]}},
                   {**held, "slots": {"s": {"asset": "a" * 12, "look": "cool-teal"}}}, {**held, "slots": {"../x": {"asset": "a", "look": "cool-teal", "name": held["looks"]["cool-teal"]}}}, [], "x"):
        media.write_work(board["data"], board["rid"], "look-stills.json", json.dumps(broken).encode())
        assert looks._record(board["data"], board["rid"], held["face"], "p" * 12, IDS) is None, broken
    media.write_work(board["data"], board["rid"], "look-stills.json", b"{not json")
    assert looks._record(board["data"], board["rid"], held["face"], "p" * 12, IDS) is None


def test_the_view_names_the_stills_once_they_are_drawn_and_a_slot_only_while_its_picture_and_look_stand(board, monkeypatch):
    ctx = ops_core.context(board["path"])
    assert ops_media_edit.view(ctx, board["task"])["view"]["looks"]["stills"] is None
    slot, name, digest = make_slot(board, monkeypatch)
    draw(board)
    shown = ops_media_edit.view(ctx, board["task"])["view"]["looks"]
    held = record(board)
    assert shown["stills"] == {"face": held["face"], "looks": held["looks"], "slots": {}}      # no slot row of the view has this look: the slot is not shown
    store = ops_step_seams.MediaStore(ctx)
    state = looks.ops_media._video_task(ctx, board["task"])[2]
    rows = {"slots": [{"slot": slot, "look": "cool-teal"}]}
    assert looks.view_part(ctx, store, board["rid"], state, rows)["slots"] == {slot: held["slots"][slot]["name"]}
    assert looks.view_part(ctx, store, board["rid"], state, {"slots": [{"slot": slot, "look": "mono-clean"}]})["slots"] == {}
    monkeypatch.setattr(looks, "_asset_files", lambda data_dir, rid: {slot: (name, sha(b"another"))})
    assert looks.view_part(ctx, store, board["rid"], state, rows)["slots"] == {}


def test_nothing_is_drawn_for_a_task_that_is_not_a_video_has_no_still_or_has_lost_its_recording(board, monkeypatch):
    with pytest.raises(ops_core.OpsError):
        looks.video_look_stills(board["path"], 9999)
    ctx = ops_core.context(board["path"])
    real = looks.ops_media_edit._still_name
    monkeypatch.setattr(looks.ops_media_edit, "_still_name", lambda s: None)
    with pytest.raises(ops_core.OpsError, match="no still was made"):
        draw(board)
    monkeypatch.setattr(looks.ops_media_edit, "_still_name", real)
    monkeypatch.setattr(ops_step_seams.MediaStore, "raw", lambda self, rid: (_ for _ in ()).throw(ops_step_seams.StepServiceError("stale")))
    with pytest.raises(ops_core.OpsError, match="recording was removed after 7 days"):
        draw(board)
    assert board["painter"].calls == [] and not work_file(board, "look-stills.json").exists()


def test_a_refusal_or_failure_of_the_renderer_is_a_closed_message_and_no_record_is_written(board):
    board["painter"].fail["still"] = ops_step_seams.StepServiceError("refused")
    with pytest.raises(ops_core.OpsError, match="refused to draw the looks"):
        draw(board)
    board["painter"].fail["still"] = ops_step_seams.StepServiceError("not_configured")
    with pytest.raises(ops_core.OpsError):
        draw(board)
    board["painter"].fail["still"] = ops_step_seams.StepServiceError("engine_failed")
    with pytest.raises(ops_core.OpsError, match="could not draw the looks"):
        draw(board)
    assert not work_file(board, "look-stills.json").exists()


def test_an_answer_that_is_not_what_was_asked_for_is_refused(board):
    original = board["painter"]._write
    for bad in ({"look": "mono-clean"}, {"name": "raw.mp4"}):
        class Off(Painter):
            def call(self, cls, verb, args, timeout):
                done = super().call(cls, verb, args, timeout)
                return {**done, **bad} if verb == "still" else done
        looks._engine_of = lambda ctx, store, e=Off(): e
        with pytest.raises(ops_core.OpsError, match="not what was asked for"):
            draw(board)


def test_the_operations_are_wired_for_the_terminal_and_the_page_and_refused_on_the_lan_socket():
    operations = st.load("operations")
    rows = {r["name"]: r for r in operations.OPERATIONS}
    assert rows["video-look-stills"]["channels"] == ("terminal", "page") and rows["video-look-stills"]["job"] is True and rows["video-look-stills"]["natural"]["order"] == 215
    assert rows["video-look-still-file"]["channels"] == ("page",) and rows["video-look-still-file"]["natural"]["order"] == 216
    assert {"video-look-stills", "video-look-still-file"} <= set(operations.LAN_REFUSED_OPS) and {"video-look-stills", "video-look-still-file"} <= set(operations.GROUPS["media"]["operations"])
