"""Tests of the shared recording binding (package VQ-P8b, decision VD17 as amended by VQ-P8): `ops_media_recording.bind` and `unbind`, the `recording` argument of `workcopy.entering`, the upkeep's net
for a crash, the retention of `prosody.json`, and the layout row. Real store, real operations layer, the engine of media_kit; no model and no container, every name invented. Each test names the limit it holds.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_media_recording.py
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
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
def _row(i, loud=-20.0, emphasis=False):
    return {"i": i, "pitch": "mid", "pitch_st": 0.0, "loud": "mid", "loud_db": loud, "rate": "mid", "pause_after_ms": 0, "emphasis": emphasis}


def _word(index, text, start, end, origin):
    return {"index": index, "text": text, "start": start, "end": end, "origin": origin, "edited": False}


EDITED = {"schema_version": 1, "words": [_word(0, "hello", 0.0, 0.4, [0, 0]), _word(1, "there", 0.5, 0.9, [1, 1])], "segments": []}
TONE = {"schema": 1, "words": [_row(0), _row(1)], "facts": {"words": 2, "voiced_words": 2, "unvoiced_words": 0, "emphasis_words": 0}}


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
def prepared(world):
    """The one place `bind` writes: `<data_dir>/prepared/contained-<n>`."""
    return Path(world["data"]) / "prepared" / "contained-1"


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


def test_a_consent_that_was_listed_and_not_accepted_refuses_too(world, prepared, monkeypatch):
    """The word is in runtime.json but the person did not accept the configuration (and so its terms): the refusal is `NotAccepted`, before anything is read or copied."""
    store(world, **{"transcript_json": WORDS, "prosody_json": TONE})
    reads = []
    real = media.read_work
    monkeypatch.setattr(media, "read_work", lambda *a, **k: reads.append(a) or real(*a, **k))
    set_consent(world, ["transcript", "intonation"], accept=False)
    with pytest.raises(ops_core.NotAccepted):
        ops_media_recording.bind(ctx_of(world), world["rid"], str(prepared))
    assert reads == [] and not prepared.exists()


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
    handed = json.loads((prepared / PROSODY).read_text())      # VQ-P8e: the intonation is numbered like the edited words
    assert [r["i"] for r in handed["words"]] == [0, 1] and handed["words"][0]["pause_after_ms"] == 100


def test_a_merged_edited_word_gets_its_loudest_origin_row_and_the_pause_is_computed_again(world, prepared):
    consent(world)
    merged = {"schema_version": 1, "segments": [], "words": [_word(0, "helloGood", 0.0, 0.9, [0, 1]), _word(1, "end", 1.0, 1.2, [2, 2])]}
    tone = {"schema": 1, "words": [_row(0, -30.0), _row(1, -10.0, True), _row(2, -25.0)], "facts": {"words": 3}}
    store(world, **{"transcript_json": WORDS, "transcript_edited_json": merged, "prosody_json": tone})
    ops_media_recording.bind(ctx_of(world), world["rid"], str(prepared))
    rows = json.loads((prepared / PROSODY).read_text())["words"]
    assert [r["i"] for r in rows] == [0, 1] and rows[0]["loud_db"] == -10.0 and rows[0]["emphasis"] is True and rows[0]["pause_after_ms"] == 100 and rows[1]["pause_after_ms"] == 0


def test_an_edited_transcript_the_intonation_cannot_match_is_refused_and_nothing_is_copied(world, prepared):
    consent(world)
    store(world, **{"transcript_json": WORDS, "transcript_edited_json": EDITED, "prosody_json": {"schema": 1, "words": [_row(0)], "facts": {}}})
    with pytest.raises(ops_core.OpsError) as refused:
        ops_media_recording.bind(ctx_of(world), world["rid"], str(prepared))
    assert str(refused.value).startswith("recording_unreadable:") and not prepared.exists()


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


def test_bind_writes_only_into_a_prepared_contained_folder_of_the_data_folder(world, tmp_path):
    """The net covers `<data_dir>/prepared/contained-*`; every other place is refused with nothing read or written."""
    consent(world)
    store(world, **{"transcript_json": WORDS, "prosody_json": TONE})
    data = Path(world["data"])
    link_target = tmp_path / "elsewhere"
    link_target.mkdir()
    (data / "prepared").mkdir(exist_ok=True)
    (data / "prepared" / "contained-7").symlink_to(link_target)      # a link to a place outside: its real path is outside
    for bad in (data / "prepared" / "17", data / "prepared" / "contained-1" / "deeper", tmp_path / "elsewhere-prepared" / "contained-1", data / "contained-1", data / "prepared", data / "prepared" / "contained-7",
                tmp_path / "prepared" / "contained-1"):
        with pytest.raises(ops_core.OpsError) as refused:
            ops_media_recording.bind(ctx_of(world), world["rid"], str(bad))
        assert str(refused.value).startswith("recording_not_written:"), bad
        assert not bad.exists() or [x for x in bad.rglob("*") if x.is_file()] == [], bad
    assert list(link_target.rglob("*")) == []


def test_a_bad_recording_id_is_refused_with_nothing_copied(world, prepared):
    consent(world)
    for bad in ("../x", "nope", ""):
        with pytest.raises(ops_core.OpsError):
            ops_media_recording.bind(ctx_of(world), bad, str(prepared))
    assert not prepared.exists()


# 3. unbind, and the caller's pattern


PLANTED_WORD = "ZEBRA-QUARTZ-WORD"
GIT_ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.test", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}


def git(folder, *args) -> str:
    done = subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "gc.auto=0", "-c", "maintenance.auto=false", *args], cwd=folder, env=GIT_ENV, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout


def make_case(case: Path, words=PLANTED_WORD) -> None:
    """A run's case folder as the lab leaves it: the files of the copy, and the repository `lab.isolate_git` made (git init, add -A, commit) so that the files are in its objects."""
    (case / RECORDING).mkdir(parents=True)
    (case / TRANSCRIPT).write_text(json.dumps({"words": [{"w": words}]}))
    (case / PROSODY).write_text(json.dumps(TONE))
    (case / "docs").mkdir()
    (case / "docs" / "note.md").write_text("note")
    git(case, "init", "-q")
    git(case, "add", "-A")
    git(case, "commit", "-q", "--allow-empty", "-m", "fixture")
    (case / "copy-of-the-words.txt").write_text(words)      # what a model may do: copy them elsewhere in cwd


def make_bound_run(base: Path, name: str, days: float = 0, now=None, marked=True, attempts=("failed-1", "early-end-2", "paused-3", "before-resume-4")) -> Path:
    """A run folder as `return_run` leaves it: cwd (with .git), outputs and prompt, and a folder per attempt set aside, each with the same; the marker when `marked`."""
    folder = base / name
    for where in ("", *attempts):
        part = folder / where if where else folder
        make_case(part / "cwd")
        (part / "outputs").mkdir(exist_ok=True)
        (part / "outputs" / "response.md").write_text("answer")
        (part / "prompt.md").write_text("prompt")
    (folder / "outputs" / "stream.jsonl").write_text("{}")
    if marked:
        (folder / path_rule.RECORDING_MARKER).write_text("")
    if days:
        reage(folder, days, now)
    return folder


def reage(folder: Path, days: float, now=None) -> None:
    """Make the folder and what is in it `days` old again, after a test changed it (a change makes a folder recent: the upkeep reads modification times)."""
    stamp = (now or time.time()) - days * DAY
    for item in [*folder.rglob("*"), folder]:
        try:
            os.utime(item, (stamp, stamp), follow_symlinks=False)
        except FileNotFoundError:      # an entry listed a moment ago and gone now (a repository's own housekeeping may remove one): there is nothing left to age
            continue


def leaks(folder: Path) -> list:
    """What of the run still holds the words outside `outputs/`: a file whose bytes name them, a `.git` folder (its objects are compressed, so any repository is a leak), or a path that still has the recording's folder."""
    found = []
    for item in sorted(Path(folder).rglob("*")):
        rel = item.relative_to(folder)
        if rel.parts and rel.parts[0] == "outputs" or (len(rel.parts) > 1 and rel.parts[1] == "outputs"):
            continue
        if item.name == ".git" or RECORDING in str(rel).replace(os.sep, "/") or (item.is_file() and not item.is_symlink() and PLANTED_WORD.encode() in item.read_bytes()):
            found.append(str(rel))
    return found


def test_the_fixture_shows_the_leak_it_is_about_the_words_are_in_the_runs_git_objects(tmp_path):
    run = make_bound_run(tmp_path, "1", attempts=())
    assert PLANTED_WORD in git(run / "cwd", "show", f"HEAD:{TRANSCRIPT}"), "the premise: after the files are deleted the repository still prints them"
    (run / "cwd" / TRANSCRIPT).unlink()
    assert PLANTED_WORD in git(run / "cwd", "show", f"HEAD:{TRANSCRIPT}")
    assert leaks(run)


def test_unbind_removes_the_whole_cwd_of_the_run_and_of_every_attempt_git_objects_included_and_keeps_the_outputs(tmp_path):
    run = make_bound_run(tmp_path, "1")
    assert leaks(run)
    assert ops_media_recording.unbind(str(run)) is True
    assert leaks(run) == [], "no `.git`, no file with the words, outside outputs/"
    assert not (run / "cwd").exists() and not any((run / a / "cwd").exists() for a in ("failed-1", "early-end-2", "paused-3", "before-resume-4"))
    assert (run / "outputs" / "stream.jsonl").exists() and (run / "outputs" / "response.md").exists() and (run / "prompt.md").exists() and (run / path_rule.RECORDING_MARKER).exists()
    assert (run / "failed-1" / "outputs" / "response.md").exists()
    assert ops_media_recording.unbind(str(run)) is True and ops_media_recording.unbind(str(tmp_path / "none")) is True      # twice, and a folder that is not there
    empty = tmp_path / "empty"
    empty.mkdir()
    assert ops_media_recording.unbind(str(empty)) is True


def test_unbind_also_clears_a_recording_folder_that_is_in_the_run_folder_itself(tmp_path):
    run = tmp_path / "run"
    (run / RECORDING).mkdir(parents=True)
    (run / TRANSCRIPT).write_text(PLANTED_WORD)
    assert ops_media_recording.unbind(str(run)) is True and not (run / RECORDING).exists()


def test_unbind_does_not_follow_a_link_whether_at_cwd_or_at_the_recording_folder(tmp_path):
    run, outside = tmp_path / "run", tmp_path / "outside"
    run.mkdir()
    (outside / "cwd-target").mkdir(parents=True)
    (outside / "cwd-target" / "keep.txt").write_text("x")
    (run / "cwd").symlink_to(outside / "cwd-target")
    (run / ".workbench-local" / "video").mkdir(parents=True)
    (run / ".workbench-local" / "video" / "recording").symlink_to(outside / "cwd-target")
    (run / "failed-1").mkdir()
    (run / "failed-1" / "cwd").symlink_to(outside / "cwd-target")
    assert ops_media_recording.unbind(str(run)) is True
    assert (outside / "cwd-target" / "keep.txt").exists(), "a link is unlinked, never entered"
    assert not (run / "cwd").exists() and not (run / "failed-1" / "cwd").exists() and not (run / ".workbench-local" / "video" / "recording").exists()
    moved = run / ".workbench-local"
    (moved / "video").rename(moved / "kept")
    (moved / "video").symlink_to(outside / "cwd-target")      # a link at a middle level: not entered
    assert ops_media_recording.unbind(str(run)) is True and (outside / "cwd-target" / "keep.txt").exists()


def test_a_folder_that_cannot_be_opened_is_not_reported_clean(tmp_path):
    """S3: only a missing level, a level that is not a folder and a link mean "nothing of ours"; a level that cannot be opened is a failure, and unbind says so."""
    run = tmp_path / "run"
    (run / ".workbench-local" / "video").mkdir(parents=True)
    os.chmod(run / ".workbench-local", 0o000)
    try:
        assert ops_media_recording.unbind(str(run)) is False
        assert upkeep.remove_recording_copies(str(run)) == (0, False)
    finally:
        os.chmod(run / ".workbench-local", 0o700)
    assert ops_media_recording.unbind(str(run)) is True
    (run / ".workbench-local").rename(run / "old")
    (run / ".workbench-local").write_text("a file, not a folder")      # ENOTDIR: nothing of ours
    assert ops_media_recording.unbind(str(run)) is True


def test_the_net_reports_a_folder_it_could_not_clear(tmp_path):
    now = time.time()
    ctx = fake_ctx(tmp_path)
    base = Path(ctx["cfg"]["data_dir"]) / "contained-runs"
    run = make_bound_run(base, "1", 2, now, attempts=())
    make_bound_run(base, "2", 2, now, attempts=())      # the highest number stays whatever its age
    (run / ".workbench-local").mkdir()
    reage(run, 2, now)
    os.chmod(run / ".workbench-local", 0o000)
    try:
        result = upkeep.sweep_runs(ctx, now=now, days=30)
    finally:
        os.chmod(run / ".workbench-local", 0o700)
    assert [Path(p).name for p in result["recording_problems"]] == ["1"]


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


def test_a_pair_whose_source_is_not_the_file_bind_wrote_is_refused(world, prepared, tmp_path):
    """S1: the pair is tied to the prepared folder: a source elsewhere, a link to a file elsewhere and a file with a second link are all refused, even when the skill declares the path."""
    pairs = bound(world, prepared)
    elsewhere = tmp_path / "elsewhere.json"
    elsewhere.write_bytes(dump(WORDS))
    with pytest.raises(workcopy.CopyError):
        entering(world, prepared, [(str(elsewhere), TRANSCRIPT)], [TRANSCRIPT])
    other = tmp_path / "other-prepared"
    shutil.copytree(prepared, other)
    with pytest.raises(workcopy.CopyError):
        entering(world, prepared, [(str(other / TRANSCRIPT), TRANSCRIPT)], [TRANSCRIPT])
    os.link(prepared / PROSODY, tmp_path / "second-name")
    with pytest.raises(workcopy.CopyError) as refused:
        entering(world, prepared, pairs, [TRANSCRIPT, PROSODY])
    assert "one link" in str(refused.value)


def test_a_skill_that_declares_a_folder_or_a_glob_gets_nothing_only_the_exact_path_counts(world, prepared):
    pairs = bound(world, prepared)
    for declared in ([".workbench-local/"], [".workbench-local/video/"], [RECORDING], [f"{RECORDING}/*.json"], [".workbench-local/**"]):
        entered = entering(world, prepared, pairs, declared)
        assert not [rel for _s, rel in entered["files"] if rel.startswith(RECORDING)], declared


def test_a_file_of_the_project_at_the_recording_paths_is_listed_as_left_out_with_a_reason(world, prepared):
    project = Path(ctx_of(world)["cfg"]["project"])
    (project / RECORDING).mkdir(parents=True)
    (project / TRANSCRIPT).write_text('{"words": ["planted"]}')
    entered = entering(world, prepared, [], [TRANSCRIPT, PROSODY])
    [item] = [i for i in entered["left_out"] if i["path"] == TRANSCRIPT]
    assert "runtime" in item["reason"] and "never from the project" in item["reason"]


def test_what_a_run_writes_at_the_recording_paths_never_comes_back_to_the_project(world, tmp_path):
    cfg = ctx_of(world)["cfg"]
    project = Path(cfg["project"])
    changes = {"created": [TRANSCRIPT, PROSODY, "docs/business/out.md"], "modified": [], "deleted": [], "unchanged": []}
    cwd = tmp_path / "cwd"
    for rel in (TRANSCRIPT, PROSODY, "docs/business/out.md"):
        (cwd / rel).parent.mkdir(parents=True, exist_ok=True)
        (cwd / rel).write_text("x")
    result = {"cwd": str(cwd), "changes": changes, "staged": []}
    returned, kept, _ = workcopy.returning(str(project), result, {}, None, "x", cfg=cfg)
    assert TRANSCRIPT not in [r["path"] for r in returned] and PROSODY not in [r["path"] for r in returned]
    assert not (project / TRANSCRIPT).exists() and not (project / PROSODY).exists()


def test_every_recording_argument_passed_in_the_runtime_comes_from_bind(world):
    """S1, static: a call with `recording=<name>` is allowed only when the name is assigned from `ops_media_recording.bind(...)` in the same function, or is the parameter of the one function that passes it on
    (`ops_contained.execute` to `workcopy.entering`); the check is run on the real modules, and on planted sources that must fail."""
    import ast

    def bad(text: str, module: str) -> list:
        found = []
        for fn in ast.walk(ast.parse(text)):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            params = {a.arg for a in fn.args.args + fn.args.kwonlyargs}
            binds = {t.id for node in ast.walk(fn) if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and ast.unparse(node.value.func) == "ops_media_recording.bind"
                     for t in node.targets if isinstance(t, ast.Name)}
            for node in ast.walk(fn):
                if isinstance(node, ast.Call) and ast.unparse(node.func).rsplit(".", 1)[-1] in ("entering", "execute"):      # the two callees that take a recording's pairs
                    for kw in node.keywords:
                        if kw.arg == "recording" and not (isinstance(kw.value, ast.Tuple) and not kw.value.elts) and not (isinstance(kw.value, ast.Name) and (kw.value.id in binds or (kw.value.id in params and (module, fn.name) in PASS_ON))):
                            found.append((module, fn.name, ast.unparse(kw.value)))
        return found
    PASS_ON = {("ops_contained", "execute")}
    for path in sorted(st.RUNTIME.glob("*.py")):
        assert bad(path.read_text(encoding="utf-8"), path.stem) == [], path.name
    assert bad("def f(ctx):\n    pairs = [('a', 'b')]\n    workcopy.entering(recording=pairs)\n", "m") == [("m", "f", "pairs")], "a list made by hand is not from bind"
    assert bad("def f(ctx):\n    pairs = other.bind(ctx)\n    workcopy.entering(recording=pairs)\n", "m") != []
    assert bad("def f(ctx):\n    pairs = ops_media_recording.bind(ctx, 'r', 'p')\n    workcopy.entering(recording=pairs)\n", "m") == []
    assert bad("def f(recording):\n    workcopy.entering(recording=recording)\n", "m") != [], "a parameter is allowed only in the one function that passes it on"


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


def test_the_upkeep_clears_the_cwd_of_every_attempt_of_a_marked_run_older_than_a_day_and_keeps_outputs_and_the_marker(tmp_path):
    now = time.time()
    ctx = fake_ctx(tmp_path)
    base = Path(ctx["cfg"]["data_dir"]) / "contained-runs"
    stale, fresh, newest = make_bound_run(base, "1", 2, now), make_bound_run(base, "2", 0.2, now), make_bound_run(base, "3", 2, now)
    assert upkeep.RECORDING_COPY_DAYS == 1 and leaks(stale)
    result = upkeep.sweep_runs(ctx, now=now, days=30)
    assert sorted(Path(p).name for p in result["recording_copies"]) == ["1", "3"]
    for run in (stale, newest):
        assert leaks(run) == [], "after the net no blob and no file of the run holds the words, outside outputs/"
        assert (run / "outputs" / "stream.jsonl").exists() and (run / "failed-1" / "outputs" / "response.md").exists() and (run / path_rule.RECORDING_MARKER).exists()
    assert leaks(fresh) and (fresh / "cwd" / ".git").exists()
    assert result["removed"] == [] and "recording_problems" not in result
    assert "recording_copies" not in upkeep.sweep_runs(ctx, now=now, days=30)


def test_the_net_clears_only_a_marked_run(tmp_path):
    now = time.time()
    ctx = fake_ctx(tmp_path)
    base = Path(ctx["cfg"]["data_dir"]) / "contained-runs"
    plain, last = make_bound_run(base, "1", 2, now, marked=False), make_bound_run(base, "2", 2, now, marked=False)
    result = upkeep.sweep_runs(ctx, now=now, days=30)
    assert "recording_copies" not in result and (plain / "cwd" / ".git").exists() and (last / "cwd" / ".git").exists()


def test_the_net_goes_before_the_runs_own_retention_and_a_dry_run_removes_nothing(tmp_path):
    now = time.time()
    ctx = fake_ctx(tmp_path)
    base = Path(ctx["cfg"]["data_dir"]) / "contained-runs"
    run = make_bound_run(base, "1", 2, now, attempts=("failed-1",))
    keep_number = make_bound_run(base, "2", 2, now, attempts=())
    result = upkeep.sweep_runs(ctx, now=now, days=30, dry_run=True)
    assert len(result["recording_copies"]) == 2 and (run / "cwd" / ".git").exists() and (run / "failed-1" / "cwd").exists()
    upkeep.sweep_runs(ctx, now=now, days=1)      # a retention of a day: the older run goes whole, after its copy
    assert not run.exists() and keep_number.exists() and leaks(keep_number) == []


def test_the_net_never_follows_a_link_in_place_of_a_run_folder_or_of_a_cwd(tmp_path):
    now = time.time()
    ctx = fake_ctx(tmp_path)
    outside = tmp_path / "outside"
    (outside / "cwd").mkdir(parents=True)
    (outside / "cwd" / "keep.txt").write_text("x")
    base = Path(ctx["cfg"]["data_dir"]) / "contained-runs"
    base.mkdir()
    (base / "7").symlink_to(outside)      # a link in place of a run folder
    run = make_bound_run(base, "8", 2, now, attempts=("failed-1",))
    shutil.rmtree(run / "failed-1" / "cwd")
    (run / "failed-1" / "cwd").symlink_to(outside / "cwd")
    reage(run, 2, now)
    upkeep.sweep_runs(ctx, now=now, days=30)
    assert (outside / "cwd" / "keep.txt").exists() and not (run / "cwd").exists() and not (run / "failed-1" / "cwd").exists()


# 5b. ops_contained.execute: the marker, and the bytes that were scanned


def fake_lab(monkeypatch, ran, swap=None, fail_after=None):
    """A stand-in for the lab session and run, that does what the lab does to the run folder: copies the files into a case folder (after `swap`, if any, changed a source), makes the repository
    `isolate_git` makes (a real `git init`, add, commit), calls `prepare` as the lab's `after_base` does, and, whatever happens next, leaves the case with its `.git` in `<dest>/cwd` as `return_run` does,
    before it raises (`fail_after` is the LabError a container failure raises after the copy-in)."""
    import contextlib
    ops_contained = st.load("ops_contained")
    ops_runs = st.load("ops_runs")
    monkeypatch.setattr(ops_contained.lab, "session", contextlib.nullcontext)
    monkeypatch.setattr(ops_runs, "_key_in_environment", lambda routing, keys: contextlib.nullcontext())

    def run_skill(skill, prompt, files, dest, *, prepare=None, **kw):
        if swap:
            swap()
        case = Path(dest) / "cwd"
        for source, rel in files:
            (case / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, case / rel)
        case.mkdir(parents=True, exist_ok=True)
        git(case, "init", "-q")
        git(case, "add", "-A")
        git(case, "commit", "-q", "--allow-empty", "-m", "fixture")
        if prepare is not None:
            try:
                prepare(str(case), str(case.parent))
            except Exception as e:
                raise lab.LabError("copy", f"the copy could not be prepared: {type(e).__name__}: {e}") from None
        if fail_after:
            raise lab.LabError("container", fail_after)
        ran.append(sorted(rel for _s, rel in files))
        return {"status": "ok"}
    monkeypatch.setattr(ops_contained.lab, "run_skill", run_skill)
    return ops_contained


def execute(ops_contained, world, prepared, pairs, dest, inputs=(TRANSCRIPT, PROSODY)):
    return ops_contained.execute(ctx_of(world), "x", meta(inputs), [], {"model": "m"}, "p", dest=str(dest), prepared_dir=str(prepared), max_cost=None, recording=pairs)


def test_a_bound_run_is_marked_once_with_mode_0600_before_it_runs_and_an_unbound_one_is_not(world, prepared, tmp_path, monkeypatch):
    ran = []
    ops_contained = fake_lab(monkeypatch, ran)
    pairs = bound(world, prepared)
    dest = tmp_path / "runs" / "1"
    dest.mkdir(parents=True)
    execute(ops_contained, world, prepared, pairs, dest)
    marker = dest / path_rule.RECORDING_MARKER
    assert stat.S_IMODE(marker.stat().st_mode) == 0o600 and ran == [[PROSODY, TRANSCRIPT]]
    execute(ops_contained, world, prepared, pairs, dest)      # once: a second call neither fails nor changes it
    other = tmp_path / "runs" / "2"
    other.mkdir()
    execute(ops_contained, world, prepared, [], other)
    assert not (other / path_rule.RECORDING_MARKER).exists()
    # the marker's name is one the lab leaves where it is when it sets an attempt aside, and is no attempt folder
    assert path_rule.RECORDING_MARKER.startswith(("early-end-", "failed-", "paused-", "before-resume-")) and not upkeep.ATTEMPT_FOLDER.fullmatch(path_rule.RECORDING_MARKER)


def test_a_run_that_fails_after_the_copy_in_keeps_its_marker_because_its_case_and_git_objects_are_in_the_run_folder(world, prepared, tmp_path, monkeypatch):
    """R2-1: `return_run` has moved the case, `.git` included, to `<dest>/cwd` before the lab raises; unmarking then would hide the folder from the net for good."""
    pairs = bound(world, prepared)
    for label, kwargs in (("swap", {"swap": lambda: (prepared / TRANSCRIPT).write_bytes(dump({"words": ["swapped after the scan"]}))}), ("container", {"fail_after": "the container failed"})):
        ran = []
        ops_contained = fake_lab(monkeypatch, ran, **kwargs)
        ctx = fake_ctx(tmp_path / label)
        dest = Path(ctx["cfg"]["data_dir"]) / "contained-runs" / "1"
        dest.mkdir(parents=True)
        with pytest.raises(ops_core.OpsError) as refused:
            execute(ops_contained, world, prepared, pairs, dest)
        assert ran == [], label
        if label == "swap":
            assert "was scanned" in str(refused.value)
        assert (dest / "cwd" / ".git").exists() and (dest / path_rule.RECORDING_MARKER).exists(), label
        now = time.time()
        reage(dest, 2, now)      # the net finds it, because the marker is still there
        result = upkeep.sweep_runs(ctx, now=now, days=30)
        assert [Path(x).name for x in result["recording_copies"]] == ["1"] and not (dest / "cwd").exists() and (dest / path_rule.RECORDING_MARKER).exists(), label


def test_a_run_that_made_nothing_loses_its_marker_and_the_empty_folder_goes(world, prepared, tmp_path, monkeypatch):
    """The only case where the marker is taken away: the folder holds nothing but the marker, because the copy was refused before any run."""
    pairs = bound(world, prepared)
    ops_contained = st.load("ops_contained")
    (prepared / TRANSCRIPT).write_bytes(dump({"words": [{"w": "AKIA" + "Q" * 16}]}))      # fails the scan: no run is made
    dest = tmp_path / "runs" / "1"
    dest.mkdir(parents=True)
    with pytest.raises(ops_core.OpsError):
        execute(ops_contained, world, prepared, pairs, dest)
    assert not dest.exists() or os.listdir(dest) == []


# 5c. what a crash leaves outside the run folder, and the age a model cannot move


def test_a_prepared_folder_of_a_contained_run_older_than_a_day_is_removed_and_a_younger_one_is_not(tmp_path):
    now = time.time()
    ctx = fake_ctx(tmp_path)
    data = Path(ctx["cfg"]["data_dir"])
    old, young, other, plain = (data / "prepared" / n for n in ("contained-3", "contained-4", "17", "contained-9"))
    for folder, days in ((old, 2), (young, 0.2), (other, 5), (plain, 5)):
        (folder / RECORDING).mkdir(parents=True)
        (folder / TRANSCRIPT).write_text(PLANTED_WORD)
        reage(folder, days, now)
    plain_file = data / "prepared" / "contained-10"      # a stray file of that name goes by its own age too
    plain_file.write_text("x")
    os.utime(plain_file, (now - 3 * DAY, now - 3 * DAY))
    assert upkeep.PREPARED_DAYS == 1
    dry = upkeep.sweep_runs(ctx, now=now, days=30, dry_run=True)
    assert sorted(dry["prepared_removed"]) == ["prepared/contained-10", "prepared/contained-3", "prepared/contained-9"] and old.exists()
    result = upkeep.sweep_runs(ctx, now=now, days=30)
    assert sorted(result["prepared_removed"]) == ["prepared/contained-10", "prepared/contained-3", "prepared/contained-9"]
    assert not old.exists() and not plain.exists() and not plain_file.exists() and young.exists() and other.exists(), "`prepared/<run id>` is not this rule's"
    assert "prepared_removed" not in upkeep.sweep_runs(ctx, now=now, days=30)


def test_a_prepared_folder_that_could_not_be_removed_is_reported_as_a_problem(tmp_path, monkeypatch):
    now = time.time()
    ctx = fake_ctx(tmp_path)
    data = Path(ctx["cfg"]["data_dir"])
    stuck, fine = data / "prepared" / "contained-1", data / "prepared" / "contained-2"
    for folder in (stuck, fine):
        (folder / RECORDING).mkdir(parents=True)
        reage(folder, 3, now)
    real = upkeep.remove_in
    monkeypatch.setattr(upkeep, "remove_in", lambda fd, name: False if name == "contained-1" else real(fd, name))
    result = upkeep.sweep_runs(ctx, now=now, days=30)
    assert result["prepared_problems"] == ["prepared/contained-1"] and result["prepared_removed"] == ["prepared/contained-2"] and stuck.exists() and not fine.exists()
    monkeypatch.undo()
    assert "prepared_problems" not in upkeep.sweep_runs(ctx, now=now, days=30) and not stuck.exists()


def test_the_prepared_sweep_never_follows_a_link(tmp_path):
    now = time.time()
    ctx = fake_ctx(tmp_path)
    data = Path(ctx["cfg"]["data_dir"])
    outside = tmp_path / "outside"
    (outside / "inner").mkdir(parents=True)
    (outside / "inner" / "keep.txt").write_text("x")
    (data / "prepared").mkdir()
    (data / "prepared" / "contained-1").symlink_to(outside)
    os.utime(data / "prepared" / "contained-1", (now - 3 * DAY, now - 3 * DAY), follow_symlinks=False)
    upkeep.sweep_runs(ctx, now=now, days=30)
    assert (outside / "inner" / "keep.txt").exists() and not (data / "prepared" / "contained-1").is_symlink()
    linked = tmp_path / "data2"
    linked.mkdir()
    (linked / "prepared").symlink_to(outside)      # the folder `prepared` itself a link: not entered
    other = fake_ctx(tmp_path / "second")
    shutil.rmtree(other["cfg"]["data_dir"])
    os.symlink(linked, other["cfg"]["data_dir"])
    upkeep.sweep_runs(other, now=now, days=30)
    assert (outside / "inner" / "keep.txt").exists()


def test_a_marked_run_whose_cwd_a_model_set_ten_years_ahead_is_cleared_once_the_marker_is_a_day_old(tmp_path):
    now = time.time()
    ctx = fake_ctx(tmp_path)
    base = Path(ctx["cfg"]["data_dir"]) / "contained-runs"
    run = make_bound_run(base, "1", 2, now, attempts=("failed-1",))
    make_bound_run(base, "2", 2, now, attempts=())      # the highest number
    future = now + 10 * 365 * DAY
    for item in (run / "cwd", run / "failed-1" / "cwd", run / "failed-1", run / "cwd" / "docs"):      # what `touch -d 2036-01-01 .` does, and a rename keeps
        os.utime(item, (future, future), follow_symlinks=False)
    young = run / path_rule.RECORDING_MARKER
    os.utime(young, (now - 0.5 * DAY, now - 0.5 * DAY))
    os.utime(run / "cwd", (future, future), follow_symlinks=False)
    os.utime(run / path_rule.RECORDING_MARKER, (now - 0.5 * DAY, now - 0.5 * DAY))
    mid = upkeep.sweep_runs(ctx, now=now, days=30)
    assert [Path(p).name for p in mid.get("recording_copies", [])] == ["2"] and (run / "cwd" / ".git").exists(), "a marker younger than a day: not yet"
    os.utime(young, (now - 1.5 * DAY, now - 1.5 * DAY))
    result = upkeep.sweep_runs(ctx, now=now, days=30)
    assert [Path(p).name for p in result["recording_copies"]] == ["1"] and leaks(run) == []


def test_an_unmarked_run_whose_cwd_is_set_ahead_is_still_removed_by_the_thirty_day_retention(tmp_path):
    now = time.time()
    ctx = fake_ctx(tmp_path)
    base = Path(ctx["cfg"]["data_dir"]) / "contained-runs"
    runs = [make_bound_run(base, str(n), 40, now, marked=False, attempts=()) for n in (1, 2, 3)]
    future = now + 10 * 365 * DAY
    os.utime(runs[0] / "cwd", (future, future), follow_symlinks=False)
    result = upkeep.sweep_runs(ctx, now=now, days=30)
    assert not runs[0].exists() and not runs[1].exists() and runs[2].exists(), "the highest number stays; the others go although the first one's cwd says 2036"
    assert len(result["removed"]) == 2


def test_newest_mtime_ignores_a_time_years_ahead_and_reads_a_drift_as_now(tmp_path):
    now = time.time()
    folder = tmp_path / "f"
    (folder / "sub").mkdir(parents=True)
    old = now - 40 * DAY
    for p in (folder / "sub", folder):
        os.utime(p, (old, old), follow_symlinks=False)
    future = now + 5 * 365 * DAY
    os.utime(folder / "sub", (future, future), follow_symlinks=False)
    fd = os.open(tmp_path, os.O_RDONLY)
    try:
        assert upkeep.newest_mtime(fd, "f", os.stat(folder), now) == pytest.approx(old, abs=1), "a time years ahead counts for nothing"
        os.utime(folder / "sub", (old, old), follow_symlinks=False)
        assert upkeep.newest_mtime(fd, "f", os.stat(folder), now) == pytest.approx(old, abs=1)
    finally:
        os.close(fd)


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
