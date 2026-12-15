"""Tests of the look stills of the caption review (runtime/ops_media_looks.py, package VQ-P10b): the face still drawn through each look and each cutaway's picture
graded by its look, recorded under the face still and the presets, replayed, served by name only when listed, and shown by the view. The engine is a fake that writes a PNG of
bytes that depend on the look; the store of recordings is the real one; nothing is called and every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_media_looks.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
from pathlib import Path

import pytest

from media_kit import (FakeEngine, flag, media, ops_core, ops_step_seams, steps, to_review, work_file, world)  # noqa: F401
import standin_tree as st

looks = st.load("ops_media_looks")
ops_media_edit = st.load("ops_media_edit")
REAL_PRESETS_KEY = looks._presets_key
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
    monkeypatch.setattr(looks, "_wanted", lambda ctx, store, task_id, rid: ([(slot, name, digest, look)], {}))
    monkeypatch.setattr(looks, "_asset_files", lambda ctx, store, task_id, rid, picks, check_bytes=True: ({slot: (name, digest)}, {}))
    return slot, name, digest


def draw(board, channel=None):
    return looks.video_look_stills(board["path"], board["task"], channel)


def record(board):
    return json.loads(work_file(board, "look-stills.json").read_text())


def test_each_look_is_drawn_on_the_face_still_and_the_record_names_them_under_the_face_and_the_presets(board):
    done = draw(board)
    assert done == {"task": board["task"], "drawn": 3, "replayed": 0, "looks": 3, "slots": 0, "skipped": []}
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
    assert draw(board) == {"task": board["task"], "drawn": 0, "replayed": 3, "looks": 3, "slots": 0, "skipped": []} and len(board["painter"].calls) == before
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
    monkeypatch.setattr(looks, "_wanted", lambda ctx, store, task_id, rid: ([], {}))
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
    rows = {"slots": [{"slot": slot, "look": "cool-teal", "pick": "pexels:1"}]}
    assert looks.view_part(ctx, store, board["rid"], state, rows, board["task"])["slots"] == {slot: held["slots"][slot]["name"]}
    assert looks.view_part(ctx, store, board["rid"], state, {"slots": [{"slot": slot, "look": "mono-clean", "pick": "pexels:1"}]}, board["task"])["slots"] == {}
    monkeypatch.setattr(looks, "_asset_files", lambda ctx, store, task_id, rid, picks, check_bytes=True: ({slot: (name, sha(b"another"))}, {}))
    assert looks.view_part(ctx, store, board["rid"], state, rows, board["task"])["slots"] == {}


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


# --- the fix round: the pick, the approval, a partial failure, the image, one press at a time --------------------------------------------------------

def test_the_grade_call_carries_the_hash_of_the_approved_bytes(board, monkeypatch):
    slot, name, digest = make_slot(board, monkeypatch)
    draw(board)
    (call,) = board["painter"].of("grade-picture")
    assert flag(call["args"], "--sha256") == digest


def stock(board, slot, *, pick="pexels:item-1", licence="pexels-license", approved=True, data=b"a picture of Aster Lane", task=None, unverified=None):
    """A fetched set with one picture, its approval and its file in the recording's folder: what `step_media.stock_pick` reads. Returns (the picks, the sha256)."""
    sm = looks.step_media
    digest = sha(data)
    name = f"stock/asset-{digest[:12]}.png"
    folder = Path(media.folder_of(board["data"], board["rid"]))
    (folder / "stock").mkdir(exist_ok=True)
    (folder / name).write_bytes(data)
    owner = board["task"] if task is None else task
    source, item = pick.split(":")
    found = {"version": 1, "phase": "fetched", "task": int(owner), "assets": [{"slot": slot, "source": source, "item": item, "sha256": digest, "licence": licence, "kind": "image"}], "credits": []}
    (folder / "stock" / "set.json").write_text(json.dumps(found))
    if approved:
        (folder / "stock" / "approved.json").write_text(json.dumps({"task": int(owner), "hash": sm.stock_hash(found), "sources": [source], "unverified": unverified or {}}))
    return {slot: pick}, digest


def files_of(board, picks):
    ctx = ops_core.context(board["path"])
    return looks._asset_files(ctx, ops_step_seams.MediaStore(ctx), board["task"], board["rid"], picks)


def test_a_cutaway_is_graded_only_for_the_pick_the_set_and_its_approval_hold(board):
    picks, digest = stock(board, "beat7")
    files, why = files_of(board, picks)
    assert files == {"beat7": (f"stock/asset-{digest[:12]}.png", digest)} and why == {}
    files, why = files_of(board, {"beat7": "pexels:item-2"})      # the pick changed after the fetch
    assert files == {} and "Approve the media set" in why["beat7"]


def test_a_set_that_is_not_approved_a_licence_that_is_not_allowed_and_a_file_changed_on_disk_get_no_still(board):
    picks, digest = stock(board, "beat7", approved=False)
    assert files_of(board, picks)[0] == {}
    picks, digest = stock(board, "beat7", licence="all-rights-reserved")
    assert files_of(board, picks)[0] == {}
    picks, digest = stock(board, "beat7", licence="unverified")      # unverified with no approval of its own
    assert files_of(board, picks)[0] == {}
    picks, digest = stock(board, "beat7")
    (Path(media.folder_of(board["data"], board["rid"])) / f"stock/asset-{digest[:12]}.png").write_bytes(b"changed on disk")
    files, why = files_of(board, picks)
    assert files == {} and why["beat7"]
    picks, digest = stock(board, "beat7", task=int(board["task"]) + 5)      # a set fetched for another task
    assert files_of(board, picks)[0] == {}


def test_a_slot_that_fails_the_checks_draws_no_grade_call(board, monkeypatch):
    picks, digest = stock(board, "beat7", approved=False)
    monkeypatch.setattr(ops_media_edit, "view", lambda ctx, task: {"view": {"slots": [{"slot": "beat7", "look": "cool-teal", "pick": "pexels:item-1"}]}})
    done = draw(board)
    assert board["painter"].of("grade-picture") == [] and done["slots"] == 0 and [k["slot"] for k in done["skipped"]] == ["beat7"] and "Approve the media set" in done["skipped"][0]["message"]


def test_one_of_eleven_failing_keeps_the_ten_and_the_next_press_draws_only_that_one(board, monkeypatch):
    monkeypatch.setattr(ops_media_edit, "_look_ids", lambda root: [f"look-{i}" for i in range(11)])
    class Flaky(Painter):
        def call(self, cls, verb, args, timeout):
            if verb == "still" and flag(args, "--look") == "look-4" and not getattr(self, "healed", False):
                raise ops_step_seams.StepServiceError("engine_failed")
            return super().call(cls, verb, args, timeout)
    engine = Flaky()
    monkeypatch.setattr(looks, "_engine_of", lambda ctx, store: engine)
    with pytest.raises(ops_core.OpsError, match="10 of 11 stills were drawn and kept"):
        draw(board)
    assert len(record(board)["looks"]) == 10 and "look-4" not in record(board)["looks"]
    engine.healed, before = True, len(engine.calls)
    assert draw(board)["drawn"] == 1 and len(engine.calls) == before + 1 and len(record(board)["looks"]) == 11


def test_a_new_renderer_image_voids_the_record(tmp_path):
    """The key of the record holds the presets and the image's definition hash (the manifest's files): a changed file of the image is another key."""
    folder = tmp_path / "providers" / "renderer"
    folder.mkdir(parents=True)
    (folder / "_image.py").write_text((Path(__file__).resolve().parents[2] / "providers" / "renderer" / "_image.py").read_text())
    (folder / "image-manifest.json").write_text(json.dumps({"files": ["code.py"], "folders": []}))
    (folder / "code.py").write_text("one")
    (folder / "renderer-presets.json").write_text(json.dumps({"lut_grades": {"looks": {"cool-teal": {}}}}))
    first = REAL_PRESETS_KEY(str(tmp_path))
    assert REAL_PRESETS_KEY(str(tmp_path)) == first and re.fullmatch(r"[0-9a-f]{12}\.[0-9a-f]{12}", first)
    (folder / "code.py").write_text("two")      # the image changes, the presets do not
    assert REAL_PRESETS_KEY(str(tmp_path)) != first and REAL_PRESETS_KEY(str(tmp_path)).split(".")[0] == first.split(".")[0]
    (folder / "_image.py").unlink()
    assert looks._image_key(str(tmp_path)) == "none"


def test_a_second_press_of_the_same_task_is_refused_while_the_first_draws(board, monkeypatch):
    ctx = ops_core.context(board["path"])
    held = ops_core._try_lock(ctx["cfg"], "look-stills-%s.lock" % int(board["task"]))
    assert held is not None
    try:
        with pytest.raises(ops_core.RunBusy, match="being drawn already"):
            draw(board)
        assert board["painter"].calls == []
    finally:
        os.close(held)
    assert draw(board)["drawn"] == 3      # released: the next press goes through


def test_the_view_hashes_no_file_and_a_press_hashes_each_picked_file_once(board, monkeypatch):
    draw(board)      # the record of the face's looks, so the view has something to name
    picks, digest = stock(board, "beat7")
    hashed = []
    real = ops_step_seams.MediaStore.sha256
    monkeypatch.setattr(ops_step_seams.MediaStore, "sha256", lambda self, rid, name: hashed.append(name) or real(self, rid, name))
    ctx = ops_core.context(board["path"])
    store = ops_step_seams.MediaStore(ctx)
    state = looks.ops_media._video_task(ctx, board["task"])[2]
    rows = {"slots": [{"slot": s, "look": "cool-teal", "pick": p} for s, p in picks.items()]}
    assert looks.view_part(ctx, store, board["rid"], state, rows, board["task"]) is not None
    assert hashed == [], "the review view reads the pick, the approval and the licence, and hashes no file"
    files, why = looks._asset_files(ctx, store, board["task"], board["rid"], picks)
    assert sorted(files) == ["beat7"] and why == {}
    assert hashed == [f"stock/asset-{digest[:12]}.png"], "a press hashes each picked file once"
