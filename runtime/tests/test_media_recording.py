"""Tests of the shared recording binding (package VQ-P8b, decision VD17 as amended by VQ-P8): `ops_media_recording.bind` and `unbind`, the `recording` argument of `workcopy.entering`, the upkeep's net
for a crash, the retention of `prosody.json`, and the layout row. Real store, real operations layer, the engine of media_kit; no model and no container, every name invented. Each test names the limit it holds.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_media_recording.py
"""
from __future__ import annotations

import json
import os
import stat
import time
from pathlib import Path

import pytest

import standin_tree as st
from media_kit import ops_core, world  # noqa: F401  (world is a fixture)
from test_media_consent import ctx_of, set_consent
from test_upkeep import DAY, age, fake_ctx

media = st.load("media")
lab = st.load("lab")
workcopy = st.load("workcopy")
upkeep = st.load("upkeep")
path_rule = st.load("path_rule")
ops_media_recording = st.load("ops_media_recording")
ops_media_consent = st.load("ops_media_consent")
RECORDING = ".workbench-local/video/recording"
TRANSCRIPT, PROSODY = f"{RECORDING}/transcript.json", f"{RECORDING}/prosody.json"
WORDS = {"words": [{"w": "hello", "t0": 0.0, "t1": 0.4}]}
EDITED = {"words": [{"w": "hello", "t0": 0.0, "t1": 0.4}, {"w": "there", "t0": 0.5, "t1": 0.9}]}
TONE = {"schema": 1, "emphasis": [{"t0": 0.0, "t1": 0.4, "word": "up"}]}


def dump(value) -> bytes:
    return json.dumps(value).encode("utf-8")


def store(world, **files):
    """Write work files into the recording's folder of the world (name -> JSON value); the world's data folder is the configuration's."""
    assert ctx_of(world)["cfg"]["data_dir"] == world["data"]
    for name, value in files.items():
        media.write_work(world["data"], world["rid"], name.replace("_", "."), dump(value) if not isinstance(value, bytes) else value)


def listing(folder) -> list:
    return sorted(str(p.relative_to(folder)) for p in Path(folder).rglob("*") if p.is_file())


def consent(world, words=("transcript", "intonation")):
    set_consent(world, list(words))


@pytest.fixture
def prepared(tmp_path):
    return tmp_path / "prepared"


# 1. the consent call comes first


def test_without_the_consent_words_nothing_is_read_or_written(world, prepared, monkeypatch):
    store(world, **{"transcript_json": WORDS, "prosody_json": TONE})
    reads = []
    real = media.read_work
    monkeypatch.setattr(media, "read_work", lambda *a, **k: reads.append(a) or real(*a, **k))
    for words in (None, [], ["transcript"], ["intonation"]):
        set_consent(world, words)
        with pytest.raises(ops_core.OpsError) as refused:
            ops_media_recording.bind(ctx_of(world), world["rid"], str(prepared))
        assert "media_consent_missing" in str(refused.value)
        assert reads == [] and not prepared.exists(), words


def test_a_consent_that_was_listed_and_not_accepted_refuses_too(world, prepared):
    """The word is in runtime.json but the person did not accept its terms (no `--widen`): the configuration is not the accepted one, so the run is refused before anything is read."""
    store(world, **{"transcript_json": WORDS, "prosody_json": TONE})
    set_consent(world, ["transcript", "intonation"], accept=False)
    with pytest.raises(Exception) as refused:
        ops_media_recording.bind(ctx_of(world), world["rid"], str(prepared))
    assert "media_consent_missing" in str(refused.value) or "accept" in str(refused.value)
    assert not prepared.exists()


def test_the_first_statement_of_bind_is_the_consent_call_with_both_words():
    import ast
    tree = ast.parse((st.RUNTIME / "ops_media_recording.py").read_text(encoding="utf-8"))
    [bind] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "bind"]
    body = [n for n in bind.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]      # past the docstring
    call = body[0].value
    assert isinstance(call, ast.Call) and ast.unparse(call.func) == "ops_media_consent.require"
    assert ast.literal_eval(call.args[1]) == ["transcript", "intonation"]
    assert ("ops_media_recording", "bind", "transcript") in ops_media_consent.SENDERS


# 2. what is copied, and only that


def test_bind_copies_the_two_files_and_never_a_sound_or_a_picture(world, prepared):
    consent(world)
    store(world, **{"transcript_json": WORDS, "prosody_json": TONE})
    folder = Path(media.folder_of(world["data"], world["rid"]))
    assert (folder / "raw.mp4").exists() or any(p.name.startswith("raw.") for p in folder.iterdir())
    (folder / "still-0123456789ab.png").write_bytes(b"\x89PNG still")
    (folder / "render-0123456789ab.mp4").write_bytes(b"render")
    (folder / "audio.wav").write_bytes(b"sound")
    (folder / "analysis.json").write_bytes(b"{}")
    pairs = ops_media_recording.bind(ctx_of(world), world["rid"], str(prepared))
    assert [rel for _s, rel in pairs] == [TRANSCRIPT, PROSODY] == list(path_rule.RECORDING_PATHS)
    assert listing(prepared) == [PROSODY, TRANSCRIPT]
    for source, rel in pairs:
        assert source == str(prepared / rel) and stat.S_IMODE(os.stat(source).st_mode) == 0o600
    assert json.loads((prepared / TRANSCRIPT).read_text()) == WORDS and json.loads((prepared / PROSODY).read_text()) == TONE
    blob = b"".join(p.read_bytes() for p in prepared.rglob("*") if p.is_file())
    assert b"PNG" not in blob and b"render" not in blob and b"sound" not in blob


def test_the_edited_transcript_is_the_one_handed_over_when_there_is_one(world, prepared):
    consent(world)
    store(world, **{"transcript_json": WORDS, "transcript_edited_json": EDITED, "prosody_json": TONE})
    ops_media_recording.bind(ctx_of(world), world["rid"], str(prepared))
    assert json.loads((prepared / TRANSCRIPT).read_text()) == EDITED


def test_the_names_the_binding_reads_are_a_closed_tuple_of_the_stores_names():
    assert ops_media_recording.TRANSCRIPT_NAMES == ("transcript.edited.json", "transcript.json") and ops_media_recording.PROSODY_NAME == "prosody.json"
    assert {*ops_media_recording.TRANSCRIPT_NAMES, ops_media_recording.PROSODY_NAME} <= media.WORK_NAMES
    assert path_rule.RECORDING_PATHS == (TRANSCRIPT, PROSODY)


@pytest.mark.parametrize("have,code", [({"prosody_json": TONE}, "recording_transcript_missing"), ({"transcript_json": WORDS}, "recording_prosody_missing"), ({}, "recording_transcript_missing")])
def test_a_missing_file_is_a_closed_code_and_nothing_is_copied(world, prepared, have, code):
    consent(world)
    store(world, **have)
    with pytest.raises(ops_core.OpsError) as refused:
        ops_media_recording.bind(ctx_of(world), world["rid"], str(prepared))
    assert str(refused.value).startswith(code + ":") and not prepared.exists()


def test_a_link_in_the_stores_place_of_a_file_is_refused_and_nothing_is_copied(world, prepared, tmp_path):
    consent(world)
    store(world, **{"transcript_json": WORDS, "prosody_json": TONE})
    secret = tmp_path / "elsewhere.json"
    secret.write_bytes(dump({"words": "outside"}))
    target = Path(media.folder_of(world["data"], world["rid"])) / "prosody.json"
    target.unlink()
    target.symlink_to(secret)
    with pytest.raises(ops_core.OpsError) as refused:
        ops_media_recording.bind(ctx_of(world), world["rid"], str(prepared))
    assert str(refused.value).startswith("recording_unreadable:") and not prepared.exists()


def test_a_link_in_prepared_dir_is_never_written_through(world, prepared, tmp_path):
    consent(world)
    store(world, **{"transcript_json": WORDS, "prosody_json": TONE})
    outside = tmp_path / "outside"
    outside.mkdir()
    (prepared / ".workbench-local").mkdir(parents=True)
    (prepared / ".workbench-local" / "video").symlink_to(outside)
    with pytest.raises(ops_core.OpsError) as refused:
        ops_media_recording.bind(ctx_of(world), world["rid"], str(prepared))
    assert str(refused.value).startswith("recording_not_written:") and list(outside.rglob("*")) == []


def test_a_bad_recording_id_is_refused_with_nothing_copied(world, prepared):
    consent(world)
    for bad in ("../x", "nope", ""):
        with pytest.raises(ops_core.OpsError):
            ops_media_recording.bind(ctx_of(world), bad, str(prepared))
    assert not prepared.exists()


# 3. unbind, and the caller's pattern


def test_unbind_removes_the_copy_in_every_place_a_run_leaves_it_and_is_safe_twice(tmp_path):
    run = tmp_path / "run"
    for where in ("", "cwd", "failed-1", "failed-1/cwd", "early-end-2/cwd", "paused-3", "outputs"):
        folder = run / where / RECORDING
        folder.mkdir(parents=True)
        (folder / "transcript.json").write_text("{}")
    (run / "prompt.md").write_text("keep")
    assert ops_media_recording.unbind(str(run)) is True
    left = listing(run)
    assert left == [f"outputs/{RECORDING}/transcript.json", "prompt.md"], "only the run's own names are swept; `outputs` is not one of them"
    assert ops_media_recording.unbind(str(run)) is True and ops_media_recording.unbind(str(tmp_path / "none")) is True
    empty = tmp_path / "empty"
    empty.mkdir()
    assert ops_media_recording.unbind(str(empty)) is True


def test_unbind_does_not_follow_a_link_and_unlinks_a_link_in_the_place_of_the_folder(tmp_path):
    run, outside = tmp_path / "run", tmp_path / "outside"
    (run / "cwd" / ".workbench-local" / "video").mkdir(parents=True)
    outside.mkdir()
    (outside / "keep.txt").write_text("x")
    (run / "cwd" / ".workbench-local" / "video" / "recording").symlink_to(outside)
    assert ops_media_recording.unbind(str(run)) is True
    assert (outside / "keep.txt").exists() and not (run / "cwd" / RECORDING).is_symlink()
    (run / "cwd" / ".workbench-local" / "video").rename(run / "cwd" / ".workbench-local" / "moved")
    (run / "cwd" / ".workbench-local" / "video").symlink_to(outside)      # a link at a middle level: not entered
    assert ops_media_recording.unbind(str(run)) is True and (outside / "keep.txt").exists()


def test_the_callers_pattern_leaves_neither_the_prepared_folder_nor_the_copy_even_when_the_run_fails(world, prepared, tmp_path):
    """The pattern P8e follows: bind, run, and in a `finally` remove prepared_dir and call unbind(dest)."""
    import shutil
    consent(world)
    store(world, **{"transcript_json": WORDS, "prosody_json": TONE})
    dest = tmp_path / "dest"
    try:
        pairs = ops_media_recording.bind(ctx_of(world), world["rid"], str(prepared))
        (dest / "cwd" / RECORDING).mkdir(parents=True)
        for source, rel in pairs:
            shutil.copy(source, dest / "cwd" / rel)      # what the lab does with the files of the copy
        raise RuntimeError("the run failed")
    except RuntimeError:
        pass
    finally:
        shutil.rmtree(prepared, ignore_errors=True)
        ops_media_recording.unbind(str(dest))
    assert not prepared.exists() and listing(dest) == []


# 4. the work copy


def meta(inputs, area="marketing") -> dict:
    return {"inputs": list(inputs), "outputs": [], "updates": [], "area": area, "web": False}


def entering(world, prepared, pairs, inputs):
    cfg = ctx_of(world)["cfg"]
    return workcopy.entering(cfg["project"], meta(inputs), web=True, cfg=cfg, settings_names=lab.settings_names(), prepared_dir=str(prepared), recording=pairs)


def bound(world, prepared):
    consent(world)
    store(world, **{"transcript_json": WORDS, "prosody_json": TONE})
    return ops_media_recording.bind(ctx_of(world), world["rid"], str(prepared))


def test_a_skill_that_declares_both_paths_receives_both_files_and_their_hashes(world, prepared):
    pairs = bound(world, prepared)
    entered = entering(world, prepared, pairs, [TRANSCRIPT, PROSODY])
    assert [rel for _s, rel in entered["files"] if rel.startswith(RECORDING)] == [PROSODY, TRANSCRIPT] or \
        sorted(rel for _s, rel in entered["files"] if rel.startswith(RECORDING)) == [PROSODY, TRANSCRIPT]
    assert entered["base"][TRANSCRIPT] == __import__("hashlib").sha256(dump(WORDS)).hexdigest()


def test_a_skill_that_declares_one_gets_that_one_and_a_skill_that_declares_neither_gets_nothing(world, prepared):
    pairs = bound(world, prepared)
    only = entering(world, prepared, pairs, [PROSODY])
    assert [rel for _s, rel in only["files"] if rel.startswith(RECORDING)] == [PROSODY]
    none = entering(world, prepared, pairs, ["docs/brand/video-identity.json"])
    assert not [rel for _s, rel in none["files"] if rel.startswith(RECORDING)] and not any(r.startswith(RECORDING) for r in none["base"])
    assert (prepared / TRANSCRIPT).exists(), "left in prepared_dir for its owner to remove; it never entered the copy"


def test_a_path_outside_the_two_is_refused_even_when_the_skill_declares_it(world, prepared):
    pairs = bound(world, prepared)
    for rel in (f"{RECORDING}/other.json", "docs/workbench/state.md", f"{RECORDING}/../transcript.json", ".workbench-local/sources/x/file.md"):
        extra = prepared / rel.replace("..", "x")
        extra.parent.mkdir(parents=True, exist_ok=True)
        extra.write_text("{}")
        with pytest.raises(workcopy.CopyError):
            entering(world, prepared, pairs + [(str(extra), rel)], [rel, TRANSCRIPT])


def test_a_link_in_place_of_a_copy_is_refused(world, prepared, tmp_path):
    pairs = bound(world, prepared)
    outside = tmp_path / "outside.json"
    outside.write_text("{}")
    (prepared / PROSODY).unlink()
    (prepared / PROSODY).symlink_to(outside)
    with pytest.raises(workcopy.CopyError):
        entering(world, prepared, pairs, [TRANSCRIPT, PROSODY])


def test_a_copy_that_fails_the_credential_scan_stops_the_run_and_is_not_named(world, prepared):
    pairs = bound(world, prepared)
    key = "AKIA" + "Q" * 16      # a text in a credential's format, built at run time
    (prepared / TRANSCRIPT).write_bytes(dump({"words": [{"w": key}]}))
    with pytest.raises(workcopy.CopyError) as refused:
        entering(world, prepared, pairs, [TRANSCRIPT])
    assert key not in str(refused.value)
    entering(world, prepared, pairs, ["docs/other.md"])      # undeclared: not read, so not scanned, and nothing entered


def test_a_file_of_the_project_at_the_recording_paths_never_enters_a_run(world, prepared):
    project = Path(ctx_of(world)["cfg"]["project"])
    (project / RECORDING).mkdir(parents=True)
    (project / TRANSCRIPT).write_text('{"words": ["planted"]}')
    entered = entering(world, prepared, [], [TRANSCRIPT, PROSODY])
    assert not any(rel.startswith(RECORDING) for _s, rel in entered["files"])


def test_execute_passes_the_pairs_to_the_copy(world, prepared, monkeypatch):
    """ops_contained.execute hands `recording` to workcopy.entering and nothing else of it."""
    ops_contained = st.load("ops_contained")
    seen = {}

    def fake(project, meta_, **kw):
        seen.update(kw)
        raise workcopy.CopyError("stop here")
    monkeypatch.setattr(workcopy, "entering", fake)
    with pytest.raises(ops_core.OpsError):
        ops_contained.execute(ctx_of(world), "x", meta([]), {}, {"model": "m"}, "p", dest=str(prepared / "d"), prepared_dir=str(prepared), max_cost=None, recording=[("a", "b")])
    assert seen["recording"] == [("a", "b")] and seen["sourced"] == ()


# 5. the net for a crash


def old_run(base: Path, name: str, days: float, now: float) -> Path:
    folder = base / name
    (folder / "cwd" / RECORDING).mkdir(parents=True)
    (folder / "cwd" / RECORDING / "transcript.json").write_text("{}")
    (folder / "cwd" / "docs").mkdir()
    (folder / "cwd" / "docs" / "note.md").write_text("n")
    (folder / "outputs").mkdir()
    (folder / "outputs" / "stream.jsonl").write_text("{}")
    for p in [*folder.rglob("*"), folder]:
        os.utime(p, (now - days * DAY, now - days * DAY), follow_symlinks=False)
    return folder


def test_the_upkeep_removes_the_copy_from_a_contained_run_older_than_a_day_and_keeps_the_run_folder(tmp_path):
    now = time.time()
    ctx = fake_ctx(tmp_path)
    base = Path(ctx["cfg"]["data_dir"]) / "contained-runs"
    stale, fresh, newest = old_run(base, "1", 2, now), old_run(base, "2", 0.2, now), old_run(base, "3", 2, now)
    assert upkeep.RECORDING_COPY_DAYS == 1
    result = upkeep.sweep_runs(ctx, now=now, days=30)
    assert sorted(Path(p).name for p in result["recording_copies"]) == ["1", "3"]
    for folder in (stale, newest):
        assert not (folder / "cwd" / RECORDING).exists() and (folder / "cwd" / "docs" / "note.md").exists() and (folder / "outputs" / "stream.jsonl").exists()
    assert (fresh / "cwd" / RECORDING / "transcript.json").exists()
    assert result["removed"] == [] and not any("recording_copies" in k for k in result["kept"])
    again = upkeep.sweep_runs(ctx, now=now, days=30)
    assert "recording_copies" not in again


def test_the_net_goes_before_the_runs_own_retention_and_a_dry_run_removes_nothing(tmp_path):
    now = time.time()
    ctx = fake_ctx(tmp_path)
    base = Path(ctx["cfg"]["data_dir"]) / "contained-runs"
    run = old_run(base, "1", 2, now)
    keep_number = old_run(base, "2", 2, now)
    result = upkeep.sweep_runs(ctx, now=now, days=30, dry_run=True)
    assert len(result["recording_copies"]) == 2 and (run / "cwd" / RECORDING).exists()
    result = upkeep.sweep_runs(ctx, now=now, days=1)      # a retention of a day: the older run goes whole, after its copy
    assert not run.exists() and keep_number.exists() and not (keep_number / "cwd" / RECORDING).exists()


def test_the_net_does_not_touch_the_task_runs_folder_and_never_follows_a_link(tmp_path):
    now = time.time()
    ctx = fake_ctx(tmp_path)
    data = Path(ctx["cfg"]["data_dir"])
    outside = tmp_path / "outside"
    (outside / RECORDING).mkdir(parents=True)
    (outside / RECORDING / "transcript.json").write_text("x")
    base = data / "contained-runs"
    base.mkdir()
    (base / "7").symlink_to(outside)      # a link in place of a run folder
    run = old_run(base, "8", 2, now)
    (run / "cwd" / ".workbench-local" / "video" / "recording").rename(run / "cwd" / ".workbench-local" / "video" / "moved")
    (run / "cwd" / ".workbench-local" / "video" / "recording").symlink_to(outside / RECORDING)
    upkeep.sweep_runs(ctx, now=now, days=30)
    assert (outside / RECORDING / "transcript.json").exists()
    assert not (run / "cwd" / RECORDING).exists() and (run / "cwd" / ".workbench-local" / "video" / "moved" / "transcript.json").exists()


# 6. the store's retention


def test_prosody_json_is_a_work_name_and_goes_with_the_raw_files_at_the_retention(world):
    store(world, **{"transcript_json": WORDS, "prosody_json": TONE})
    assert "prosody.json" in media.WORK_NAMES and "prosody.json" not in media.KEPT_AFTER_RAW
    assert media._purge_raw(world["data"], world["rid"], time.time()) is True
    folder = Path(media.folder_of(world["data"], world["rid"]))
    assert not (folder / "prosody.json").exists() and not (folder / "transcript.json").exists() and (folder / "record.json").exists()


# 7. the layout row


def test_the_layout_names_the_two_paths_as_provided_by_the_runtime():
    text = (st.REPO / "contracts" / "project-layout.md").read_text(encoding="utf-8")
    for rel in path_rule.RECORDING_PATHS:
        assert f"| `{rel}` | runtime |" in text
    assert "never into the project" in text
