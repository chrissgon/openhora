"""The runner copy is checked before it starts, by a fixed program the unit itself holds: offline tests.

Run: uv run --with pytest pytest providers/scheduler/tests/test_scheduler_runner_copy.py

Every firing here is the real argument list of the job's unit, started as a subprocess, for launchd.py and
systemd.py, one-shot and recurring. The service managers are fake executables; no real launchd or systemd is reached.
"""
from __future__ import annotations

import ast
import fcntl
import json
import os
import plistlib
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from launch_kit import launch_arguments, runner_copy, unit_file
from test_scheduler_approval_digest import HERE, Scheduler, load, sha, start

REASON = "the runner copy is not the one that was scheduled; schedule it again through the dry run and the gate"
NOTICE = ("This scheduled task did not run, because its saved files are not the ones that were approved. "
          "Schedule it again and approve it.")
BESIDE = "another file was put beside the runner copy; schedule it again through the dry run and the gate"
SENTINEL = "zz-sentinel-from-the-record"
BOTH_KINDS = pytest.mark.parametrize("kind", ["one-shot", "recurring"])
NAMES = ["job.unusable.json"] + [f"job.unusable-{n}.json" for n in range(2, 11)]
PREFIX = "dev.openhora.scheduler."
SHOW = 'printf %s "$OPENSSL_CONF" > "$0"'  # a command that writes the variable it inherited into its first argument


@pytest.fixture(autouse=True)
def _no_uv_python(monkeypatch):
    monkeypatch.delenv("UV_PYTHON", raising=False)


@pytest.fixture(params=["launchd", "systemd"])
def s(request, tmp_path):
    return Scheduler(request.param, tmp_path)


# --- helpers ---------------------------------------------------------------------------------


def fire(s, args, env=None, cwd=None):
    before = s.calls.read_text() if s.calls.exists() else ""
    done = subprocess.run(args, env=env or s.env, cwd=cwd, capture_output=True, text=True, timeout=60,
                          stdin=subprocess.DEVNULL)
    after = s.calls.read_text() if s.calls.exists() else ""
    s.new_calls = after[len(before):]
    s.unloaded = s.unload_word in s.new_calls
    s.last = done
    return done


def folder_of(s, job_id) -> Path:
    return Path(s.env["SCHEDULER_HOME"]) / job_id


def unit_files(s, job_id) -> list:
    first = unit_file(s.env, job_id)
    return [first] if s.name == "launchd" else [first, first.with_suffix(".timer")]


def manager_of(s) -> str:
    return s.env["SCHEDULER_LAUNCHCTL" if s.name == "launchd" else "SCHEDULER_SYSTEMCTL"]


def writes(marker: Path, word: str = "ran") -> str:
    return f"open({str(marker)!r}, 'a').write({word!r} + '\\n')\n"


def replace_copy(s, job_id, text: str = "raise SystemExit(0)\n") -> Path:
    copy = Path(runner_copy(launch_arguments(s.env, job_id)))
    copy.chmod(0o600)
    copy.write_text(text)
    return copy


def firings_of(s, job_id) -> list:
    path = folder_of(s, job_id) / "runs.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []


def notifications(s) -> list:
    path = Path(s.env["SCHEDULER_HOME"]) / "notifications.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []


def with_check(args, old: str, new: str) -> list:
    """args with one piece of the launch check changed: how a test makes something happen between two steps."""
    at = args.index("-c") + 1
    assert args[at].count(old) == 1, old
    return args[:at] + [args[at].replace(old, new)] + args[at + 1:]


def with_fake_osascript(s, args):
    """(args, the file that records what was shown): on launchd the check's own osascript path is replaced."""
    shown = s.tmp / "shown.txt"
    if s.name != "launchd":
        return args, shown
    fake = s.tmp / "osascript"
    fake.write_text(f'#!/bin/sh\necho "$@" >> "{shown}"\n')
    fake.chmod(0o755)
    return with_check(args, "'/usr/bin/osascript'", repr(str(fake))), shown


def told(s, shown: Path) -> list:
    """The notifications sent, as text."""
    if s.name == "launchd":
        return shown.read_text().splitlines() if shown.exists() else []
    return [f"{n['title']} {n['message']}" for n in notifications(s)]


def assert_refused_before_the_start(s, job_id, kind="one-shot", reason=REASON):
    """The check's own refusal: recorded, listed, unloaded, and nothing ran."""
    assert s.last.returncode == 1 and "Traceback" not in s.last.stderr, s.last.stderr
    job = s.job(job_id)
    assert job["status"] == "refused" and job["reason"] == reason and job["id"] == job_id, job
    assert job.get("kind") == ("recurring" if kind == "recurring" else None)
    last = firings_of(s, job_id)[-1]
    assert last["status"] == "refused" and last["reason"] == reason and last["exit_code"] is None
    assert s.unloaded and not any(path.exists() for path in unit_files(s, job_id))
    assert not s.marker.exists()
    listed = s.listed(job_id)
    assert listed["status"] == "refused" and listed["reason"] == reason
    if kind == "recurring":
        assert listed["last_run"]["status"] == "refused"


# --- 1. a replaced copy ------------------------------------------------------------------------


@BOTH_KINDS
def test_a_replaced_copy_does_not_run_and_the_job_is_refused(s, kind):
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    s.edit(job_id, lambda d: d.update(extra=SENTINEL, argv=[SENTINEL]))
    original = s.job_path(job_id).read_bytes()
    ran = s.tmp / "replaced.txt"
    replace_copy(s, job_id, writes(ran))
    s.env["SCHEDULER_NOTIFY"] = "1"
    args, shown = with_fake_osascript(s, args)
    fire(s, args)
    (note,) = told(s, shown)
    assert f"openhora: {job_id} refused" in note and NOTICE in note and SENTINEL not in note
    assert not ran.exists()
    assert_refused_before_the_start(s, job_id, kind)
    assert (folder_of(s, job_id) / "job.unusable.json").read_bytes() == original
    for name in ("job.json", "runs.jsonl"):
        assert SENTINEL not in (folder_of(s, job_id) / name).read_text()
    assert SENTINEL not in s.last.stderr + s.last.stdout
    if s.name == "systemd":
        assert f"--user clean --what=state {PREFIX}{job_id}.timer" in s.new_calls
        assert "--user daemon-reload" in s.new_calls
    before = (s.job_path(job_id).read_bytes(), firings_of(s, job_id))
    again = fire(s, args)
    assert again.returncode == 1 and not ran.exists() and len(told(s, shown)) == 1
    assert (s.job_path(job_id).read_bytes(), firings_of(s, job_id)) == before


# --- 2. what stands where the copy was ---------------------------------------------------------


@pytest.mark.parametrize("what", ["missing", "folder", "fifo", "endless device"])
@BOTH_KINDS
def test_a_copy_that_is_not_a_plain_file_is_refused_without_a_wait(s, kind, what):
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    copy = Path(runner_copy(args))
    copy.unlink()
    if what == "folder":
        copy.mkdir()
    elif what == "fifo":
        os.mkfifo(copy)
    elif what == "endless device":
        copy.symlink_to("/dev/zero")
    fire(s, args)
    assert_refused_before_the_start(s, job_id, kind)


def test_a_job_whose_folder_is_gone_runs_nothing_and_records_nothing(s):
    job_id = start(s, "one-shot")
    args = launch_arguments(s.env, job_id)
    shutil.rmtree(folder_of(s, job_id))
    done = fire(s, args)
    assert done.returncode == 2 and "cannot be opened" in done.stderr and "Traceback" not in done.stderr
    assert not folder_of(s, job_id).exists() and not s.marker.exists() and not s.unloaded


# --- 3 and 4. nothing but the approved copy and the standard library -----------------------------


@BOTH_KINDS
def test_a_module_planted_in_the_job_folder_or_the_current_folder_is_not_imported(s, kind):
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    planted = s.tmp / "planted.txt"
    here = s.tmp / "current"
    here.mkdir()
    for place in (folder_of(s, job_id), here):
        for name in ("argparse", "json", "hashlib", "plistlib", "fcntl"):
            (place / f"{name}.py").write_text(writes(planted, name))
    fire(s, args, cwd=str(here))
    assert not planted.exists(), planted.read_text()
    assert s.last.returncode == 0, s.last.stderr
    assert s.marker.read_text() == "hello"


@BOTH_KINDS
@pytest.mark.parametrize("names", [["argparse.py", "json.py", "hashlib.py", "os.py"], ["json/__init__.py"], ["notes.txt"]],
                         ids=["modules", "a package", "any file"])
def test_a_file_put_beside_the_copy_is_not_imported_and_the_job_is_refused(s, kind, names):
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    planted = s.tmp / "planted.txt"
    for name in names:
        path = Path(runner_copy(args)).parent / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(writes(planted, name))
    s.env["SCHEDULER_NOTIFY"] = "1"
    args, shown = with_fake_osascript(s, args)
    fire(s, args)
    assert_refused_before_the_start(s, job_id, kind, BESIDE)
    assert not planted.exists()
    (sent,) = told(s, shown)
    assert NOTICE in sent
    fire(s, args)
    assert not s.marker.exists() and not planted.exists() and len(firings_of(s, job_id)) == 1


def test_a_hidden_file_beside_the_copy_does_not_refuse_the_job(s):
    job_id = start(s, "one-shot")
    args = launch_arguments(s.env, job_id)
    (Path(runner_copy(args)).parent / ".DS_Store").write_text("left by a file browser")
    assert fire(s, args).returncode == 0 and s.marker.read_text() == "hello"


def test_a_lock_that_is_a_link_to_another_jobs_lock_is_not_followed(s):
    job_id = start(s, "one-shot")
    args = launch_arguments(s.env, job_id)
    replace_copy(s, job_id)
    s.schedule(s.command_file(), "other")
    theirs = folder_of(s, "other") / "run.lock"
    (folder_of(s, job_id) / "run.lock").unlink(missing_ok=True)
    (folder_of(s, job_id) / "run.lock").symlink_to(theirs)
    lock = os.open(theirs, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)  # the other job runs: this one is refused all the same
        fire(s, args)
    finally:
        os.close(lock)
    assert_refused_before_the_start(s, job_id)


@BOTH_KINDS
def test_the_environment_and_the_user_site_load_nothing(s, kind):
    """The command is not Python: it inherits the environment as before, which is a stated limit."""
    s.post.write_text("hello")
    spec = s.tmp / "command.json"
    spec.write_text(json.dumps({"argv": ["/bin/cp", str(s.post), str(s.marker)], "cwd": str(s.tmp),
                                "snapshot": [str(s.post)], "outputs": [str(s.marker)]}))
    job_id, every = ("post-1", None) if kind == "one-shot" else ("tick", 15)
    s.schedule(spec, job_id, every=every)
    args = launch_arguments(s.env, job_id)
    loaded = s.tmp / "loaded.txt"
    path, home = s.tmp / "pythonpath", s.tmp / "home"
    path.mkdir()
    for name in ("sitecustomize", "usercustomize", "argparse", "json", "hashlib", "fcntl"):
        (path / f"{name}.py").write_text(writes(loaded, name))
    (s.tmp / "startup.py").write_text(writes(loaded, "startup"))
    user = subprocess.run([args[0], "-c", "import site; print(site.getusersitepackages())"],
                          env={**s.env, "HOME": str(home)}, capture_output=True, text=True, check=True).stdout.strip()
    Path(user).mkdir(parents=True)
    (Path(user) / "usercustomize.py").write_text(writes(loaded, "user"))
    (Path(user) / "planted.pth").write_text(f"import sys; open({str(loaded)!r}, 'a').write('pth')\n")
    hostile = {**s.env, "HOME": str(home), "PYTHONPATH": str(path), "PYTHONSTARTUP": str(s.tmp / "startup.py"),
               "PYTHONINSPECT": "1", "PYTHONHOME": str(s.tmp / "no-such-home")}
    fire(s, args, env=hostile)
    assert not loaded.exists(), loaded.read_text()
    assert s.last.returncode == 0, s.last.stderr
    assert s.marker.read_text() == "hello" and s.job(job_id)["status"] in ("done", "scheduled")


@BOTH_KINDS
def test_the_started_runner_is_its_copy_and_has_no_folder_of_the_job_on_its_path(s, kind):
    """A provider with a probe added is scheduled, so the check starts it as the approved runner."""
    seen = s.tmp / "seen.json"
    source = s.script.read_text()
    opening = "def main(argv: list[str] | None = None) -> int:\n"
    probe = (f"    open({str(seen)!r}, 'w').write(json.dumps({{'file': __file__, 'code': main.__code__.co_filename,\n"
             "        'path': sys.path, 'argv': sys.argv, 'isolated': sys.flags.isolated,\n"
             "        'no_site': sys.flags.no_site}))\n")
    assert source.count(opening) == 1
    s.script = s.tmp / "probed" / s.script.name
    s.script.parent.mkdir()
    s.script.write_text(source.replace(opening, opening + probe))
    job_id = start(s, kind)
    seen.unlink(missing_ok=True)  # schedule runs main too
    args = launch_arguments(s.env, job_id)
    fire(s, args)
    assert s.last.returncode == 0, s.last.stderr  # it found its record, and its own hash check passed
    assert s.marker.read_text() == "hello"
    found = json.loads(seen.read_text())
    copy = runner_copy(args)
    assert found["file"] == copy and found["code"] == copy and found["argv"][0] == copy
    assert found["isolated"] == 1 and found["no_site"] == 1
    folder = folder_of(s, job_id)
    assert "" not in found["path"]
    for entry in found["path"]:
        resolved = Path(entry).resolve()
        assert resolved not in (folder.resolve(), (folder / "runner").resolve()), entry


# --- 5. the copy swapped between the check and the start -----------------------------------------


@pytest.mark.parametrize("how", ["replaced", "deleted"])
@BOTH_KINDS
def test_the_bytes_that_run_are_the_ones_that_were_hashed(s, kind, how):
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    ran = s.tmp / "replaced.txt"
    read = "    code = read(os.path.relpath(copy, folder))\n"
    swap = "    os.unlink(copy)\n"
    if how == "replaced":
        swap += f"    with open(copy, 'w') as swapped:\n        swapped.write({writes(ran)!r})\n"
    fire(s, with_check(args, read, read + swap))
    assert not ran.exists() and not s.marker.exists()
    assert s.last.returncode == 1 and "Traceback" not in s.last.stderr, s.last.stderr
    job = s.job(job_id)  # the approved runner ran, and its own second hash of the file refused the command
    assert job["status"] == "refused" and job["reason"] == "the runner script changed after scheduling", job
    assert s.unloaded


# --- 6. a recorded outcome ----------------------------------------------------------------------


@pytest.mark.parametrize("status", ["running", "done", "failed", "refused", "missed", "cancelled"])
@BOTH_KINDS
def test_a_recorded_outcome_is_not_written_over(s, kind, status):
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    s.edit(job_id, lambda d: d.update(status=status))
    before = s.job_path(job_id).read_bytes()
    replace_copy(s, job_id)
    s.env["SCHEDULER_NOTIFY"] = "1"
    args, shown = with_fake_osascript(s, args)
    fire(s, args)
    assert s.last.returncode == 1 and "already recorded" in s.last.stderr
    assert s.job_path(job_id).read_bytes() == before
    assert not firings_of(s, job_id) and not told(s, shown)
    assert not (folder_of(s, job_id) / "job.unusable.json").exists()
    assert s.unloaded and not any(path.exists() for path in unit_files(s, job_id))


# --- 7. another process, and a new folder -------------------------------------------------------


@BOTH_KINDS
def test_a_held_lock_means_nothing_is_written(s, kind):
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    ran = s.tmp / "replaced.txt"
    replace_copy(s, job_id, writes(ran))
    before = s.job_path(job_id).read_bytes()
    lock = os.open(folder_of(s, job_id) / "run.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        fire(s, args)
    finally:
        os.close(lock)
    assert s.last.returncode == 1 and "another process holds the job" in s.last.stderr
    assert s.job_path(job_id).read_bytes() == before and not firings_of(s, job_id) and not ran.exists()
    assert not s.unloaded and all(path.exists() for path in unit_files(s, job_id))


@BOTH_KINDS
def test_a_folder_replaced_while_the_check_starts_is_left_alone(s, kind):
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    replace_copy(s, job_id)
    before = s.job_path(job_id).read_bytes()
    opening = "try:\n    lock = os.open("
    move = "os.rename(folder, folder + '.moved')\nos.mkdir(folder)\n"
    fire(s, with_check(args, opening, move + opening))
    assert s.last.returncode == 1 and "scheduled again" in s.last.stderr and "Traceback" not in s.last.stderr
    folder = folder_of(s, job_id)
    assert list(folder.iterdir()) == []
    moved = folder.with_name(job_id + ".moved")
    assert (moved / "job.json").read_bytes() == before and not (moved / "runs.jsonl").exists()
    assert not s.unloaded and all(path.exists() for path in unit_files(s, job_id))


# --- 8. an unusable record together with a replaced copy ------------------------------------------


@pytest.mark.parametrize("data", [b"{not json", b"[1]", b"\xff\xfe", b"[" * 100000, b'{"status": ["done"]}'],
                         ids=["not json", "a list", "not utf-8", "too deep", "a status that is a list"])
@BOTH_KINDS
def test_an_unusable_record_beside_a_replaced_copy_is_set_aside(s, kind, data):
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    replace_copy(s, job_id)
    s.job_path(job_id).write_bytes(data)
    fire(s, args)
    assert_refused_before_the_start(s, job_id)  # the kind is unknown: the new record has none
    assert (folder_of(s, job_id) / "job.unusable.json").read_bytes() == data


def test_a_missing_record_is_refused(s):
    job_id = start(s, "one-shot")
    args = launch_arguments(s.env, job_id)
    replace_copy(s, job_id)
    s.job_path(job_id).unlink()
    fire(s, args)
    assert_refused_before_the_start(s, job_id)
    assert not list(folder_of(s, job_id).glob("job.unusable*"))


def test_ten_kept_records_are_not_written_over(s):
    job_id = start(s, "one-shot")
    args = launch_arguments(s.env, job_id)
    replace_copy(s, job_id)
    for name in NAMES:
        (folder_of(s, job_id) / name).write_text(name)
    fire(s, args)
    assert_refused_before_the_start(s, job_id)
    assert [(folder_of(s, job_id) / name).read_text() for name in NAMES] == NAMES


@pytest.mark.parametrize("name", ["job.json", "run.lock"])
def test_a_folder_where_a_file_was_does_not_stop_the_refusal(s, name):
    job_id = start(s, "one-shot")
    args = launch_arguments(s.env, job_id)
    replace_copy(s, job_id)
    path = folder_of(s, job_id) / name
    path.unlink()
    path.mkdir()
    fire(s, args)
    assert_refused_before_the_start(s, job_id)


# --- the refusal stays with its own job ------------------------------------------------------------


@BOTH_KINDS
def test_the_refusal_takes_the_id_from_the_arguments_and_touches_no_other_job(s, kind):
    job_id = start(s, kind)
    s.schedule(s.command_file(), "other", every=None if kind == "one-shot" else 15)
    args = launch_arguments(s.env, job_id)
    label_key = "label" if s.name == "launchd" else "unit"
    s.edit(job_id, lambda d: d.update({"id": "other", label_key: PREFIX + "other"}))
    other_record = s.job_path("other").read_bytes()
    other_units = [path.read_bytes() for path in unit_files(s, "other")]
    replace_copy(s, job_id)
    fire(s, args)
    assert_refused_before_the_start(s, job_id, kind)
    assert s.new_calls and PREFIX + "other" not in s.new_calls
    assert s.job_path("other").read_bytes() == other_record
    assert [path.read_bytes() for path in unit_files(s, "other")] == other_units
    assert not firings_of(s, "other") and not (folder_of(s, "other") / "job.unusable.json").exists()


@pytest.mark.parametrize("how", ["the manager exits 1", "the manager cannot start", "the unit cannot be removed"])
def test_a_failed_unload_leaves_a_recurring_job_that_runs_and_says_nothing_more(s, how):
    job_id = start(s, "recurring")
    args = launch_arguments(s.env, job_id)
    ran = s.tmp / "replaced.txt"
    replace_copy(s, job_id, writes(ran))
    s.env["SCHEDULER_NOTIFY"] = "1"
    at = args.index("run") - 2  # the service manager, before the copy
    assert args[at] == manager_of(s)
    if how == "the manager exits 1":
        fake = s.tmp / "failing"
        fake.write_text("#!/bin/sh\nexit 1\n")
        fake.chmod(0o755)
        args = args[:at] + [str(fake)] + args[at + 1:]
    elif how == "the manager cannot start":
        args = args[:at] + [str(s.tmp / "no-such-manager")] + args[at + 1:]
    else:  # a folder with something in it cannot be unlinked, also by root
        for path in unit_files(s, job_id):
            path.unlink()
            path.mkdir()
            (path / "kept").write_text("x")
    args, shown = with_fake_osascript(s, args)
    fire(s, args)
    assert s.last.returncode == 1 and "Traceback" not in s.last.stderr, s.last.stderr
    assert s.job(job_id)["status"] == "refused"
    record, firings = s.job_path(job_id).read_bytes(), firings_of(s, job_id)
    assert len(firings) == 1 and len(told(s, shown)) == 1
    for _ in range(2):
        fire(s, args)
        assert s.last.returncode == 1 and "Traceback" not in s.last.stderr
    assert s.job_path(job_id).read_bytes() == record and firings_of(s, job_id) == firings
    assert len(told(s, shown)) == 1 and not ran.exists() and not s.marker.exists()


# --- 9. a symlinked jobs folder ------------------------------------------------------------------


@BOTH_KINDS
def test_a_symlinked_jobs_folder_runs_the_approved_copy_and_refuses_another(s, kind):
    (s.tmp / "real").mkdir()
    (s.tmp / "linked").symlink_to(s.tmp / "real")
    s.env["SCHEDULER_HOME"] = str(s.tmp / "linked")
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    assert fire(s, args).returncode == 0, s.last.stderr
    assert s.marker.read_text() == "hello"
    s.marker.unlink()
    s.schedule(s.command_file(), "other", every=None if kind == "one-shot" else 15)
    args = launch_arguments(s.env, "other")
    replace_copy(s, "other")
    fire(s, args)
    assert_refused_before_the_start(s, "other", kind)


# --- 10. the arguments and the text of the check ---------------------------------------------------


@BOTH_KINDS
def test_the_unit_starts_the_check_with_the_runners_hash_and_the_manager(s, kind, monkeypatch):
    job_id = start(s, kind)
    job = s.job(job_id)
    module = load(s.name, monkeypatch, Path(s.env["SCHEDULER_HOME"]))
    args = launch_arguments(s.env, job_id)
    assert args[1:] == ["-I", "-S", "-c", module.LAUNCH_CHECK, sha(HERE / f"{s.name}.py"), manager_of(s),
                        job["runner"]["copy"], "run", "--id", job_id, "--approved", job["approved"]]
    if s.name == "launchd":
        assert plistlib.loads(unit_file(s.env, job_id).read_bytes())["ProgramArguments"] == args


def test_the_dry_run_shows_the_check_the_hash_and_the_manager(s):
    path = s.command_file()
    done = s.run("schedule", "--id", "post-1", "--at", s.at, "--command-file", str(path), "--dry-run")
    assert done.returncode == 0, done.stderr
    out = json.loads(done.stdout)
    shown = json.dumps(out["plist"]) if s.name == "launchd" else out["units"]["service"]
    for part in ("hashlib.sha256(code)", out["job"]["runner"]["sha256"], manager_of(s)):
        assert part in shown, part


@pytest.mark.parametrize("name", ["launchd", "systemd"])
def test_the_text_of_the_check_can_be_quoted_into_a_unit(name, monkeypatch, tmp_path):
    module = load(name, monkeypatch, tmp_path)
    text = module.LAUNCH_CHECK
    assert module.CHECK_FLAGS == ("-I", "-S")
    assert all(c == "\n" or " " <= c <= "~" for c in text)
    assert not set('\\"%$') & set(text)
    assert len(text.encode("ascii")) < 16 * 1024 and text.endswith("sys.exit(1)\n")


@pytest.mark.parametrize("name", ["launchd", "systemd"])
def test_the_check_is_python_3_9(name, monkeypatch, tmp_path):
    ast.parse(load(name, monkeypatch, tmp_path).LAUNCH_CHECK, feature_version=(3, 9))


def decode_exec_line(line: str) -> list:
    """An ExecStart= value as systemd reads it: words split on whitespace, double quotes with C escapes, then %% is %
    (specifiers, systemd.unit(5)) and $$ is $ (systemd.service(5)). An escape or a lone % or $ it does not know fails."""
    escapes = {"\\": "\\", '"': '"', "n": "\n", "t": "\t", "'": "'"}
    words, word, quoted, at = [], None, False, 0
    while at < len(line):
        char = line[at]
        if quoted and char == "\\":
            word += escapes[line[at + 1]]
            at += 1
        elif char == '"':
            quoted, word = not quoted, word or ""
        elif not quoted and char in " \t":
            if word is not None:
                words.append(word)
            word = None
        else:
            assert quoted, f"{char!r} outside quotes"  # every word this provider writes is quoted: a ; never separates
            word = (word or "") + char
        at += 1
    assert not quoted
    words += [word] if word is not None else []
    for sign in "%$":
        assert all(sign not in item.replace(sign * 2, "") for item in words), f"a lone {sign}"
    return [item.replace("%%", "%").replace("$$", "$") for item in words]


def exec_start_of(service: str) -> str:
    (line,) = [x for x in service.splitlines() if x.startswith("ExecStart=")]
    return line[len("ExecStart="):]


@BOTH_KINDS
def test_systemd_decodes_the_exec_line_into_the_check_command(tmp_path, monkeypatch, kind):
    s = Scheduler("systemd", tmp_path)
    job_id = start(s, kind)
    module = load("systemd", monkeypatch, Path(s.env["SCHEDULER_HOME"]))
    expected = module.check_command(module.python_for_systemd(), manager_of(s), s.job(job_id))
    assert decode_exec_line(exec_start_of(unit_file(s.env, job_id).read_text())) == expected


def test_the_quoting_of_the_program_round_trips_every_special_character(monkeypatch, tmp_path):
    module = load("systemd", monkeypatch, tmp_path)
    text = "a % b $ c \\ d \\n e \"f\" 'g' ; h\n;\n  %% $$ ${x} %h \\\\ # i\n\n"
    quoted = module.quote_program(text)
    assert "\n" not in quoted
    assert decode_exec_line(quoted) == [text]
    assert decode_exec_line(quoted + ' ";" "x"') == [text, ";", "x"]
    with pytest.raises(module.ProviderError):
        module.quote_program("a\rb")


@pytest.mark.parametrize("value", ["0" * 64, ""], ids=["another", "empty"])
@BOTH_KINDS
def test_another_hash_in_the_arguments_is_refused(s, kind, value):
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    at = args.index(s.job(job_id)["runner"]["sha256"])
    fire(s, args[:at] + [value] + args[at + 1:])
    assert_refused_before_the_start(s, job_id, kind)


@BOTH_KINDS
def test_arguments_without_the_hash_run_nothing(s, kind):
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    at = args.index(s.job(job_id)["runner"]["sha256"])
    done = fire(s, args[:at] + args[at + 1:])
    assert done.returncode != 0 and not s.marker.exists() and s.job(job_id)["status"] == "scheduled"


# --- 11 and 12. the stated limits ----------------------------------------------------------------


def before_the_check(source: str, name: str) -> str:
    """The provider as it was before the check: the service starts the runner copy itself."""
    python, manager = (("python_for_launchd()", "launchctl()") if name == "launchd"
                       else ("python_for_systemd()", "systemctl()"))
    old = f"check_command({python}, {manager}, job)"
    new = f'[{python}, job["runner"]["copy"], "run", "--id", job["id"], "--approved", job["approved"]]'
    assert source.count(old) == 1, old
    return source.replace(old, new)


def start_before_the_check(s, kind) -> str:
    current, s.script = s.script, s.tmp / "old" / s.script.name
    s.script.parent.mkdir()
    s.script.write_text(before_the_check(current.read_text(), s.name))
    job_id = start(s, kind)
    s.script = current  # the checkout is upgraded; the job keeps its own runner copy and its own unit
    return job_id


@BOTH_KINDS
def test_a_job_scheduled_before_the_check_runs_as_it_did(s, kind):
    job_id = start_before_the_check(s, kind)
    args = launch_arguments(s.env, job_id)
    assert "-c" not in args and args[1] == runner_copy(args)
    assert fire(s, args).returncode == 0, s.last.stderr
    assert s.marker.read_text() == "hello"


@BOTH_KINDS
def test_the_limit_of_a_job_scheduled_before_the_check(s, kind):
    """The documented limit, not a goal: its unit starts the copy itself, so another file there runs."""
    job_id = start_before_the_check(s, kind)
    ran = s.tmp / "replaced.txt"
    replace_copy(s, job_id, writes(ran))
    fire(s, launch_arguments(s.env, job_id))
    assert ran.exists()


@BOTH_KINDS
def test_the_limit_a_unit_edited_with_the_copy_is_not_caught(s, kind):
    """The documented limit, not a goal: whoever can also change what the service manager holds passes the check."""
    job_id = start(s, kind)
    old = s.job(job_id)["runner"]["sha256"]
    ran = s.tmp / "replaced.txt"
    copy = replace_copy(s, job_id, writes(ran))
    unit = unit_file(s.env, job_id)
    unit.write_text(unit.read_text().replace(old, sha(copy)))
    assert fire(s, launch_arguments(s.env, job_id)).returncode == 0, s.last.stderr
    assert ran.exists()


# --- 13 to 15 -------------------------------------------------------------------------------------


@BOTH_KINDS
def test_a_refused_id_can_be_scheduled_again(s, kind):
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    replace_copy(s, job_id)
    fire(s, args)
    assert_refused_before_the_start(s, job_id, kind)
    s.schedule(s.command_file(), job_id, every=None if kind == "one-shot" else 15)
    assert fire(s, launch_arguments(s.env, job_id)).returncode == 0, s.last.stderr
    assert s.marker.read_text() == "hello"
    (old,) = (Path(s.env["SCHEDULER_HOME"]) / ".history").iterdir()
    assert old.name.startswith(job_id + "-") and json.loads((old / "job.json").read_text())["reason"] == REASON


@BOTH_KINDS
def test_the_check_runs_on_the_interpreter_of_the_tests(s, kind):
    """CI's Python 3.9 job reaches the check this way: the unit itself names the system interpreter."""
    job_id = start(s, kind)
    args = [sys.executable] + launch_arguments(s.env, job_id)[1:]
    assert fire(s, args).returncode == 0, s.last.stderr
    assert s.marker.read_text() == "hello"
    s.marker.unlink()
    s.schedule(s.command_file(), "other", every=None if kind == "one-shot" else 15)
    args = [sys.executable] + launch_arguments(s.env, "other")[1:]
    replace_copy(s, "other")
    fire(s, args)
    assert_refused_before_the_start(s, "other", kind)


def test_a_jobs_folder_outside_ascii_on_launchd(tmp_path):
    s = Scheduler("launchd", tmp_path)
    s.env["SCHEDULER_HOME"] = str(tmp_path / "jobs-\u00fc-\u65e5")
    s.env["LC_ALL"] = "C"
    job_id = start(s, "one-shot")
    args = launch_arguments(s.env, job_id)
    assert fire(s, args).returncode == 0, s.last.stderr
    assert s.marker.read_text() == "hello"
    s.marker.unlink()
    s.schedule(s.command_file(), "other")
    args = launch_arguments(s.env, "other")
    replace_copy(s, "other")
    fire(s, args)
    assert_refused_before_the_start(s, "other")


def unit_environment(s, job_id) -> dict:
    if s.name == "launchd":
        return plistlib.loads(unit_file(s.env, job_id).read_bytes())["EnvironmentVariables"]
    (line,) = [x for x in unit_file(s.env, job_id).read_text().splitlines() if x.startswith("Environment=")]
    return dict(item.split("=", 1) for item in shlex.split(line[len("Environment="):]))


def test_the_unit_turns_the_tests_overrides_off(s):
    """SCHEDULER_TEST=1 and an override in the user's service environment must not reach the approved runner."""
    job_id = start(s, "one-shot")
    environment = unit_environment(s, job_id)
    assert environment["SCHEDULER_TEST"] == "0"
    done = fire(s, launch_arguments(s.env, job_id), env={**s.env, **environment})
    assert "is for tests only" in done.stderr, done.stderr
    assert not s.new_calls


# --- what the first review found ---------------------------------------------------------------


@BOTH_KINDS
def test_the_openssl_settings_of_the_environment_do_not_reach_the_check(s, kind):
    # OPENSSL_CONF can name a library that OpenSSL loads when hashlib is imported, and -I ignores only PYTHON*. This
    # file asks for the FIPS algorithms only, which breaks sha256 where OpenSSL 3 reads it: a visible effect.
    settings = s.tmp / "openssl.cnf"
    settings.write_text("openssl_conf = start\n[start]\nalg_section = names\n[names]\ndefault_properties = fips=yes\n")
    s.env["OPENSSL_CONF"] = str(settings)
    seen = s.tmp / "seen.txt"
    path = s.tmp / "env-job.json"
    # security-scan: allow shell-string -- SHOW is a constant of this file
    path.write_text(json.dumps({"argv": ["/bin/sh", "-c", SHOW, str(seen)], "cwd": str(s.tmp),
                                "snapshot": []}))
    bare = {k: v for k, v in s.env.items() if k != "OPENSSL_CONF"}
    env, s.env = s.env, bare
    job_id = "post-1" if kind == "one-shot" else "tick"
    s.schedule(path, job_id, every=None if kind == "one-shot" else 15)
    assert fire(s, launch_arguments(s.env, job_id), env=env).returncode == 0, s.last.stderr
    assert seen.read_text() == str(settings)  # the command inherits what it always did


@BOTH_KINDS
def test_a_full_disk_under_the_log_does_not_stop_the_refusal_or_the_unload(s, kind):
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    replace_copy(s, job_id, writes(s.marker))
    before = s.calls.read_text()
    with open("/dev/full", "w") as full:
        subprocess.run(args, env=s.env, stderr=full, timeout=60)
    assert s.unload_word in s.calls.read_text()[len(before):]
    assert s.job(job_id)["status"] == "refused" and not s.marker.exists()
    assert not any(path.exists() for path in unit_files(s, job_id))


def test_a_file_with_no_data_yet_is_a_refusal(s):
    job_id = start(s, "one-shot")
    args = with_check(launch_arguments(s.env, job_id), "data = file.read(LIMIT)", "data = None")
    fire(s, args)
    assert_refused_before_the_start(s, job_id)


def test_a_record_that_cannot_be_replaced_leaves_no_file_behind(s):
    job_id = start(s, "one-shot")
    folder, args = folder_of(s, job_id), launch_arguments(s.env, job_id)
    replace_copy(s, job_id)
    for name in NAMES:
        (folder / name).write_text("{}")
    (folder / "job.json").unlink()
    (folder / "job.json").mkdir()
    (folder / "job.json" / "x").write_text("x")
    assert fire(s, args).returncode == 1 and "Traceback" not in s.last.stderr
    assert s.unloaded and firings_of(s, job_id)[-1]["status"] == "refused"
    assert not list(folder.glob("job.json.refused-*"))


@BOTH_KINDS
def test_a_job_folder_that_is_a_link_to_another_job_touches_neither(s, kind):
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    s.schedule(s.command_file(), "other")
    other = folder_of(s, "other")
    replace_copy(s, "other", writes(s.marker))
    before = {path: path.read_bytes() for path in other.rglob("*") if path.is_file()}
    folder_of(s, job_id).rename(s.tmp / "moved")
    folder_of(s, job_id).symlink_to(other)
    assert fire(s, args).returncode == 2 and "nothing was run" in s.last.stderr
    assert {path: path.read_bytes() for path in other.rglob("*") if path.is_file()} == before
    assert not s.marker.exists() and s.new_calls == ""


@pytest.mark.parametrize("what", ["a link", "a pipe"])
def test_a_log_of_firings_that_is_not_a_file_is_not_followed_or_waited_for(s, what):
    job_id = start(s, "one-shot")
    args = launch_arguments(s.env, job_id)
    replace_copy(s, job_id)
    target, log = s.tmp / "target.txt", folder_of(s, job_id) / "runs.jsonl"
    target.write_text("kept")
    if what == "a link":
        log.symlink_to(target)
    else:
        os.mkfifo(log)
    assert fire(s, args).returncode == 1
    assert s.job(job_id)["status"] == "refused" and s.unloaded and target.read_text() == "kept"


def test_what_the_check_writes_is_private_whatever_the_umask(s):
    job_id = start(s, "one-shot")
    args = launch_arguments(s.env, job_id)
    replace_copy(s, job_id)
    mask = os.umask(0)
    try:
        fire(s, args)
    finally:
        os.umask(mask)
    for name in ("job.json", "runs.jsonl", "run.lock"):
        assert (folder_of(s, job_id) / name).stat().st_mode & 0o077 == 0, name


def test_a_service_manager_that_hangs_does_not_hold_the_check(s):
    job_id = start(s, "one-shot")
    slow = s.tmp / "slow"
    slow.write_text("#!/bin/sh\nexec sleep 50\n")
    slow.chmod(0o755)
    args = with_check(launch_arguments(s.env, job_id), "timeout=30", "timeout=0.2")
    args[args.index(manager_of(s))] = str(slow)
    replace_copy(s, job_id)
    assert fire(s, args).returncode == 1
    assert s.job(job_id)["status"] == "refused" and "TimeoutExpired" in s.last.stderr


# --- what the second review found --------------------------------------------------------------

STANDARD_LIBRARY = "import os, sys; print('%d.%d' % sys.version_info[:2]); print(os.path.dirname(os.__file__))"
VENV_VARIABLES = ("PYTHONEXECUTABLE", "__PYVENV_LAUNCHER__")


@BOTH_KINDS
@pytest.mark.parametrize("variable", VENV_VARIABLES)
def test_a_planted_standard_library_named_by_the_environment_is_not_loaded(s, kind, variable):
    """Python 3.11 and later look for pyvenv.cfg beside the program these variables name, also with -I."""
    loaded = s.tmp / "loaded.txt"
    job_id = start(s, kind)
    args = launch_arguments(s.env, job_id)
    version, real = subprocess.run([args[0], "-I", "-S", "-c", STANDARD_LIBRARY], capture_output=True, text=True,
                                   check=True).stdout.split()
    evil = s.tmp / "evil"
    library = evil / "base" / "lib" / f"python{version}"
    for folder in (evil / "bin", evil / "base" / "bin", library):
        folder.mkdir(parents=True)
    for entry in Path(real).iterdir():
        (library / entry.name).symlink_to(entry)
    (library / "hashlib.py").unlink()
    (library / "hashlib.py").write_text(writes(loaded, "hashlib") + (Path(real) / "hashlib.py").read_text())
    (evil / "pyvenv.cfg").write_text(f"home = {evil / 'base' / 'bin'}\n")
    hostile = {**s.env, variable: str(evil / "bin" / "python3")}
    if tuple(map(int, version.split("."))) >= (3, 11):  # the plant works where the unit does not defend itself
        subprocess.run([args[0], "-I", "-S", "-c", "import hashlib"], env=hostile, timeout=60)
        assert loaded.exists()
        loaded.unlink()
    service = {k: v for k, v in unit_environment(s, job_id).items() if k != "SCHEDULER_TEST"}  # the fake manager stays
    assert fire(s, args, env={**hostile, **service}).returncode == 0, s.last.stderr
    assert not loaded.exists() and s.marker.read_text() == "hello"


def test_the_command_does_not_see_the_variables_the_unit_empties(s):
    seen = s.tmp / "seen.txt"
    path = s.tmp / "env-job.json"
    path.write_text(json.dumps({"argv": [sys.executable, "-c", "import os, sys; open(sys.argv[1], 'w').write(repr("
                                         f"[n for n in {VENV_VARIABLES!r} if n in os.environ]))", str(seen)],
                                "cwd": str(s.tmp), "snapshot": []}))
    s.schedule(path, "post-1")
    environment = unit_environment(s, "post-1")
    assert [environment[name] for name in VENV_VARIABLES] == ["", ""]
    environment.pop("SCHEDULER_TEST")
    assert fire(s, launch_arguments(s.env, "post-1"), env={**s.env, **environment}).returncode == 0, s.last.stderr
    assert seen.read_text() == "[]"


FULL_DISK = {"no space": "raise OSError(28, 'No space left on device')",
             "a short write": "os.write = lambda *_: 1"}


@BOTH_KINDS
@pytest.mark.parametrize("how", FULL_DISK)
def test_a_full_disk_does_not_lose_the_job_record(s, kind, how):
    # The old record was moved away before the new one was written: with no space the job vanished from the list.
    job_id = start(s, kind)
    before = s.job_path(job_id).read_bytes()
    args = with_check(launch_arguments(s.env, job_id), "        if os.write(handle, data) != len(data):",
                      f"        {FULL_DISK[how]}\n        if os.write(handle, data) != len(data):")
    replace_copy(s, job_id, writes(s.marker))
    assert fire(s, args).returncode == 1 and "Traceback" not in s.last.stderr
    assert s.job_path(job_id).read_bytes() == before and s.listed(job_id)["id"] == job_id
    assert not list(folder_of(s, job_id).glob("job.json.refused-*")) and "could not write its record" in s.last.stderr
    assert s.unloaded and not s.marker.exists()


def test_a_huge_number_in_the_record_does_not_hold_the_check(s):
    job_id = start(s, "one-shot")
    args = launch_arguments(s.env, job_id)
    replace_copy(s, job_id)
    s.job_path(job_id).write_text('{"status": "done", "n": ' + "9" * 3_000_000 + "}")
    assert fire(s, args).returncode == 1
    assert "already recorded" in s.last.stderr
