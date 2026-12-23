"""list, cancel, schedule and resolve on a job whose record they cannot use: offline tests, on both providers.

Run: uv run --with pytest pytest providers/scheduler/tests/test_scheduler_commands_bad_record.py

The verbs run in this process (module.main); only a live runner and the launch check are processes. The service managers
are fake executables, one of which a test rewrites to fail or to answer as a real manager would."""
from __future__ import annotations

import fcntl
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from launch_kit import PREFIX, as_launched, unit_file
from test_scheduler_approval_digest import Scheduler
from test_scheduler_unusable_record import Rig

SENTINEL = "zz-sentinel-from-the-record"
NOT_JSON = "the job record is not valid JSON"
BAD_STATUS = "the job record holds no status the scheduler knows"
UNWRITABLE = "the job record holds a value that cannot be written back"
OTHER_JOB = "the job record names another job"
GONE = "the job record is missing"
NOT_PLAIN = "the job record is not a plain file"
CERTAIN = "job 'bad' could not be stopped for certain, so nothing was saved. Run cancel again"
STOPPED = "job 'bad' was stopped, but this could not be saved: "
UNCONFIRMED = ("job 'bad' is recorded as {} and will not run, but its removal could not be confirmed: "
               "run cancel again, or --check if it stays so")


class Bench:
    def __init__(self, s: Scheduler, monkeypatch, capsys):
        self.s, self.monkeypatch, self.capsys = s, monkeypatch, capsys
        self.module = Rig(s, monkeypatch, capsys).module()
        self.every = {}

    def main(self, *args):
        self.capsys.readouterr()
        mask = os.umask(0o077)
        try:
            code = self.module.main(list(args))
        finally:
            os.umask(mask)
        out, err = self.capsys.readouterr()
        return SimpleNamespace(code=code, out=out, err=err)

    def schedule(self, job_id, every=None, confirmed=True):
        when = ["--every", str(every)] if every else ["--at", self.s.at]
        base = ["schedule", "--id", job_id, *when, "--command-file", str(self.s.command_file())]
        dry = self.main(*base, "--dry-run")
        if dry.code or not confirmed:
            return dry
        return self.main(*base, "--confirmed", "--approved", json.loads(dry.out)["approved"])

    def add(self, *job_ids, every=None) -> "Bench":
        for job_id in job_ids:
            done = self.schedule(job_id, every)
            assert done.code == 0, done.err
            self.every[job_id] = every
        return self

    def folder(self, job_id="bad") -> Path:
        return self.s.job_path(job_id).parent

    def unit(self, job_id="bad") -> Path:
        return unit_file(self.s.env, job_id)

    def listed(self) -> dict:
        done = self.main("list")
        assert done.code == 0, done.err
        return {job["id"]: job for job in json.loads(done.out)["jobs"]}

    def cancel(self, job_id="bad", *extra):
        return self.main("cancel", "--id", job_id, *(extra or ["--confirmed"]))

    def calls(self) -> str:
        return self.s.calls.read_text() if self.s.calls.exists() else ""

    def manager(self, body: str = "") -> None:
        (self.s.tmp / "manager").write_text(f'#!/bin/sh\necho "$@" >> "{self.s.calls}"\n{body}\nexit 0\n')

    def stateful(self) -> Path:
        """A manager that knows what it holds: the returned folder has one file for each loaded unit, and a file
        "broken" there makes every call that would stop one fail."""
        state = self.s.tmp / "state"
        state.mkdir(exist_ok=True)
        if self.s.name == "launchd":
            (state / f"{PREFIX}bad").touch()
            self.manager(f'''name="${{2##*/}}"
case "$1" in
  bootout) [ -f "{state}/broken" ] && exit 5; [ -f "{state}/$name" ] || exit 3; rm -f "{state}/$name";;
  print) case "$2" in */*/*) [ -f "{state}/$name" ] || exit 113;; esac;;
esac''')
        else:
            units = self.s.env["SCHEDULER_UNITS_DIR"]
            (state / f"{PREFIX}bad.timer").touch()
            self.manager(f'''shift
verb="$1"; shift
case "$verb" in
  disable) [ -f "{state}/broken" ] && exit 1; [ -f "{units}/$2" ] || exit 1; rm -f "{state}/$2";;
  stop) [ -f "{state}/broken" ] && exit 1; rc=0
        for unit; do [ -f "{units}/$unit" ] || [ -f "{state}/$unit" ] || rc=5; rm -f "{state}/$unit"; done; exit $rc;;
  show) shift 2; for unit; do if [ -f "{state}/$unit" ]; then echo active; else echo inactive; fi; echo; done;;
esac''')
        return state

    def loaded(self) -> bool:
        return any(path.name.startswith(f"{PREFIX}bad") for path in (self.s.tmp / "state").iterdir())

    def tree(self, top: Path = None) -> dict:
        """Everything under the test's folder (or `top`), without the fake manager and its log."""
        top = top or self.s.tmp
        found = {}
        for root, dirs, files in os.walk(top):
            for name in dirs + files:
                path = Path(root) / name
                if path.parent != self.s.tmp or name not in ("manager", "manager-calls.txt"):
                    found[str(path.relative_to(top))] = entry(path)
        return found


def entry(path: Path):
    """What is at path, without following a link or opening a FIFO."""
    if not os.path.lexists(path):
        return None
    mode = os.lstat(path).st_mode
    if stat.S_ISLNK(mode):
        return "link", os.readlink(path)
    if stat.S_ISREG(mode):
        return "file", path.read_bytes(), stat.S_IMODE(mode)
    return "dir" if stat.S_ISDIR(mode) else "other", stat.S_IMODE(mode)


@pytest.fixture(autouse=True)
def _no_uv_python(monkeypatch):
    monkeypatch.delenv("UV_PYTHON", raising=False)


@pytest.fixture(params=["launchd", "systemd"])
def b(request, tmp_path, monkeypatch, capsys):
    return Bench(Scheduler(request.param, tmp_path), monkeypatch, capsys)


# --- the kinds of bad record ------------------------------------------------------------------------


def write(data: bytes):
    return lambda b, path: path.write_bytes(data)


def edit(**changes):
    def change(b, path):
        record = {**json.loads(path.read_bytes()), "extra": SENTINEL, "cwd": SENTINEL, "label": SENTINEL, **changes}
        path.write_text(json.dumps({k: v for k, v in record.items() if v is not ...}))
    return change


def link(b, path):
    target = b.s.tmp / "outside.json"
    target.write_bytes(b.s.job_path("good").read_bytes())
    path.unlink()
    path.symlink_to(target)


def folder(b, path):
    path.unlink()
    path.mkdir()


def fifo(b, path):
    path.unlink()
    os.mkfifo(path)


def unreadable(b, path):
    inode, real = os.stat(path).st_ino, Path.read_text

    def read_text(self, *args, **kwargs):
        if str(self) == str(path) and os.stat(self).st_ino == inode:
            raise PermissionError(13, "Permission denied")
        return real(self, *args, **kwargs)

    b.monkeypatch.setattr(Path, "read_text", read_text)


def deep(b, path):
    path.write_text(path.read_text().rstrip()[:-1] + ', "extra": ' + "[" * 100 + "]" * 100 + "}")


KINDS = {
    "not JSON": (write(f"{{{SENTINEL}".encode()), NOT_JSON),
    "not UTF-8": (write(b'{"status": "\xff\xfe"}'), NOT_JSON),
    "a list": (write(b"[]"), "the job record is not a JSON object"),
    "no status": (edit(status=...), BAD_STATUS),
    "unknown status": (edit(status=SENTINEL), BAD_STATUS),
    "unknown kind": (edit(kind=SENTINEL), "the job record holds a kind the scheduler does not know"),
    "no id": (edit(id=...), OTHER_JOB),
    "numeric id": (edit(id=7), OTHER_JOB),
    "another job's id": (edit(id="good"), OTHER_JOB),
    "a link": (link, "the job record is a link"),
    "a folder": (folder, NOT_PLAIN),
    "a FIFO": (fifo, NOT_PLAIN),
    "too large": (write(b'{"a": "' + b"x" * (4 * 1024 * 1024) + b'"}'), "the job record is too large"),
    "gone": (lambda b, path: path.unlink(), GONE),
    "cannot be read": (unreadable, "the job record cannot be read"),
    "deep": (deep, UNWRITABLE),
    "a lone surrogate": (edit(extra="\ud800"), UNWRITABLE),
}


def spoil(b: Bench, kind: str, job_id="bad") -> str:
    change, problem = KINDS[kind]
    change(b, b.s.job_path(job_id))
    return problem


def present(b: Bench) -> str:
    return "plist_present" if b.s.name == "launchd" else "units_present"


def assert_entry(b: Bench, found: dict, problem: str, recurring=False, job_id="bad"):
    keys = {"id", "status", "record_problem", "reason", present(b)} | ({"kind"} if recurring else set())
    assert set(found) == keys, found
    assert found["id"] == job_id and found["status"] == "unreadable" and found["record_problem"] == problem
    assert f"cancel --id {job_id} --confirmed" in found["reason"] and found[present(b)] is True


def assert_cancelled(b: Bench, done, problem: str, recurring=False):
    assert done.code == 0, done.err
    record = json.loads(b.s.job_path("bad").read_text())
    name = "label" if b.s.name == "launchd" else "unit"
    keys = {"id", name, "status", "record_problem", "reason", "finished_at"} | ({"kind"} if recurring else set())
    assert set(record) == keys and record == json.loads(done.out), record
    assert record["id"] == "bad" and record[name] == f"{PREFIX}bad" and record["status"] == "cancelled"
    assert record["record_problem"] == problem and "not known whether it ran" in record["reason"]
    assert SENTINEL not in done.out + done.err
    assert not b.unit().exists()


def named_in(calls: str) -> set:
    return {re.sub(r"\.(timer|service|plist)$", "", n) for n in re.findall(re.escape(PREFIX) + r"([a-z0-9.-]+)", calls)}


@pytest.mark.parametrize("kind", KINDS)
def test_list_shows_every_job_and_nothing_of_a_bad_record(b, kind):
    b.add("good", "bad")
    before = b.listed()["good"]
    problem = spoil(b, kind)
    done = b.main("list")
    assert done.code == 0, done.err
    jobs = {job["id"]: job for job in json.loads(done.out)["jobs"]}
    assert set(jobs) == {"good", "bad"} and jobs["good"] == before
    assert_entry(b, jobs["bad"], problem)
    assert done.err.strip().splitlines() == [f"job bad is unreadable: {problem}"]
    assert SENTINEL not in done.out + done.err


@pytest.mark.parametrize("kind", KINDS)
def test_cancel_stops_only_that_job_and_keeps_the_bad_file(b, kind):
    b.add("good", "bad")
    spoil(b, kind)
    problem = KINDS[kind][1]
    kept = entry(b.s.job_path("bad"))
    good = b.tree(b.folder("good")), entry(b.unit("good"))
    target = entry(b.s.tmp / "outside.json")
    before = b.calls()
    assert_cancelled(b, b.cancel(), problem)
    assert b.s.unload_word in b.calls()[len(before):] and named_in(b.calls()[len(before):]) == {"bad"}
    assert entry(b.folder() / "job.unusable.json") == kept
    assert (b.tree(b.folder("good")), entry(b.unit("good"))) == good and entry(b.s.tmp / "outside.json") == target


@pytest.mark.parametrize("kind", KINDS)
def test_a_dry_run_or_no_confirmation_changes_nothing(b, kind):
    b.add("good", "bad")
    problem = spoil(b, kind)
    before, calls = b.tree(), b.calls()
    shown = b.cancel("bad", "--dry-run")
    assert shown.code == 0, shown.err
    assert_entry(b, json.loads(shown.out)["would_cancel"], problem)
    refused = b.main("cancel", "--id", "bad")
    assert refused.code == 2 and "--confirmed" in refused.err and SENTINEL not in shown.out + shown.err + refused.err
    assert b.tree() == before and b.calls() == calls


@pytest.mark.parametrize("kind", KINDS)
def test_schedule_and_resolve_refuse_and_touch_nothing(b, kind):
    b.add("good", "bad")
    spoil(b, kind)
    before, calls = b.tree(), b.calls()
    runs = [b.main("resolve", "--id", "bad", "--done", "--confirmed")]
    if kind != "gone":
        at = ["schedule", "--id", "bad", "--at", b.s.at, "--command-file", str(b.s.tmp / "job.json")]
        runs += [b.main(*at, "--dry-run"), b.main(*at, "--confirmed", "--approved", "0" * 64)]
    for done in runs:
        assert done.code == 2 and len(done.err.strip().splitlines()) == 1 and not done.out, done.err
        assert "job 'bad': The saved data of this job cannot be used" in done.err and SENTINEL not in done.err
    assert b.tree() == before and b.calls() == calls


@pytest.mark.parametrize("sign", ["its unit", "a kept record", "a log of firings"])
def test_schedule_over_a_record_that_is_gone_archives_the_folder(b, sign):
    b.add("bad")
    b.s.job_path("bad").unlink()
    if sign != "its unit":
        (b.folder() / ("job.unusable.json" if sign == "a kept record" else "runs.jsonl")).write_text("{}\n")
        b.unit().unlink()
        if b.s.name == "systemd":
            b.unit().with_suffix(".timer").unlink()
    assert b.schedule("bad", confirmed=False).code == 0
    b.add("bad")
    (old,) = (Path(b.s.env["SCHEDULER_HOME"]) / ".history").iterdir()
    assert (old / "files" / "post.txt").is_file() and b.s.job("bad")["status"] == "scheduled"


@pytest.mark.parametrize("kind", ["gone", "no status", "another job's id"])
def test_a_recurring_job_is_listed_and_cancelled(b, kind):
    b.add("good", "bad", every=15)
    problem = spoil(b, kind)
    recurring = kind != "gone"  # the kind reads from the record
    assert_entry(b, b.listed()["bad"], problem, recurring)
    assert_cancelled(b, b.cancel(), problem, recurring)


@pytest.mark.parametrize("kind", ["not JSON", "another job's id", "a folder", "gone"])
def test_after_a_cancel_nothing_runs_and_the_id_can_be_scheduled_again(b, kind):
    b.add("good", "bad")
    digest = b.s.job("bad")["approved"]
    spoil(b, kind)
    assert b.cancel().code == 0
    record = b.s.job_path("bad").read_bytes()
    fired = b.main("run", "--id", "bad", "--approved", digest)
    assert fired.code == 0 and not b.s.marker.exists() and b.s.job_path("bad").read_bytes() == record, fired.err
    b.add("bad")
    (old,) = (Path(b.s.env["SCHEDULER_HOME"]) / ".history").iterdir()
    assert os.path.lexists(old / "job.unusable.json") == (kind != "gone") and (old / "job.json").read_bytes() == record
    assert b.s.job("bad")["status"] == "scheduled" and b.unit().exists()


def test_two_bad_records_at_once(b):
    b.add("good", "bad", "worse")
    spoil(b, "not JSON")
    spoil(b, "a list", "worse")
    jobs = b.listed()
    assert [jobs[j]["status"] for j in ("good", "bad", "worse")] == ["scheduled", "unreadable", "unreadable"]
    assert b.cancel().code == 0 and b.cancel("worse").code == 0
    assert {k: v["status"] for k, v in b.listed().items()} == {"good": "scheduled", "bad": "cancelled",
                                                               "worse": "cancelled"}


@pytest.mark.parametrize("key,value", [("argv", ...), ("approved", 7), ("files", ...)])
def test_a_record_with_another_key_missing_is_listed_and_cancelled_as_it_reads(b, key, value):
    b.add("bad")
    edit(**{key: value})(b, b.s.job_path("bad"))
    assert b.listed()["bad"]["status"] == "scheduled" and b.cancel().code == 0
    assert b.s.job("bad")["status"] == "cancelled" and b.s.job("bad")["extra"] == SENTINEL


# --- a folder, a lock or a file that cannot be used -------------------------------------------------


def test_a_job_folder_that_is_a_link_is_stopped_and_not_written_into(b):
    b.add("good", "bad")
    moved = b.s.tmp / "moved"
    shutil.move(str(b.folder()), str(moved))
    b.folder().symlink_to(moved)
    before = b.tree(moved)
    assert_entry(b, b.listed()["bad"], "the job folder is a link")
    for verb in (["resolve", "--id", "bad", "--done", "--confirmed"],
                 ["schedule", "--id", "bad", "--at", b.s.at, "--command-file", str(b.s.tmp / "job.json"), "--dry-run"]):
        assert b.main(*verb).code == 2
    done = b.cancel()
    assert done.code == 1 and STOPPED in done.err, done.err
    assert f"Move {b.folder()} away before you schedule it again" in done.err and len(done.err.strip().splitlines()) == 1
    assert not b.unit().exists() and b.tree(moved) == before and b.unit("good").exists()
    b.folder().unlink()
    b.add("bad")


@pytest.mark.parametrize("record", ["not JSON", None])
def test_a_lock_that_is_a_link_is_not_followed_and_the_job_is_stopped(b, record):
    b.add("bad")
    if record:
        spoil(b, record)
    target = b.s.tmp / "outside.lock"
    target.write_bytes(b"keep")
    (b.folder() / "run.lock").unlink(missing_ok=True)
    (b.folder() / "run.lock").symlink_to(target)
    before = b.s.job_path("bad").read_bytes()
    done = b.cancel()
    assert done.code == 1 and STOPPED in done.err, done.err
    assert target.read_bytes() == b"keep" and not b.unit().exists() and b.s.job_path("bad").read_bytes() == before
    b.folder().rename(b.s.tmp / "away")
    b.add("bad")


def test_a_record_that_cannot_be_written_still_stops_the_job(b):
    b.add("bad")
    spoil(b, "a list")
    (b.folder() / "job.json.tmp").mkdir()
    done = b.cancel()
    assert done.code == 1 and STOPPED in done.err and "before you schedule it again" in done.err, done.err
    assert not b.unit().exists() and (b.folder() / "job.unusable.json").read_bytes() == b"[]"
    (b.folder() / "job.json.tmp").rmdir()
    assert_cancelled(b, b.cancel(), GONE)


def test_a_good_record_that_cannot_be_written_still_stops_the_job(b):
    b.add("bad")
    (b.folder() / "job.json.tmp").mkdir()
    done = b.cancel()
    assert done.code == 1 and STOPPED in done.err and not b.unit().exists(), done.err
    assert b.s.job("bad")["status"] == "scheduled"
    b.folder().rename(b.s.tmp / "away")
    b.add("bad")


@pytest.mark.parametrize("planted", ["a link", "a FIFO"])
@pytest.mark.parametrize("record", ["a list", None], ids=["a bad record", "a good record"])
def test_nothing_is_written_through_a_link_or_into_a_pipe(b, record, planted):
    b.add("bad")
    if record:
        spoil(b, record)
    target, tmp = b.s.tmp / "outside.tmp", b.folder() / "job.json.tmp"
    target.write_bytes(b"keep")
    tmp.symlink_to(target) if planted == "a link" else os.mkfifo(tmp)
    done = b.cancel()
    assert done.code == 0 and b.s.job("bad")["status"] == "cancelled", done.err
    assert target.read_bytes() == b"keep" and not os.path.lexists(tmp)


def test_when_every_name_is_taken_the_cancel_goes_on(b):
    b.add("bad")
    names = ["job.unusable.json"] + [f"job.unusable-{n}.json" for n in range(2, 11)]
    for name in names:
        (b.folder() / name).write_text(name)
    spoil(b, "a list")
    assert_cancelled(b, b.cancel(), KINDS["a list"][1])
    assert [(b.folder() / name).read_text() for name in names] == names


def test_a_record_that_lstat_cannot_reach_is_unreadable(b, monkeypatch):
    b.add("bad")
    real, path = os.lstat, str(b.s.job_path("bad"))

    def lstat(name, *args, **kwargs):
        if str(name) == path:
            raise PermissionError(13, "Permission denied")
        return real(name, *args, **kwargs)

    monkeypatch.setattr(os, "lstat", lstat)
    assert b.listed()["bad"]["record_problem"] == "the job record cannot be read"


@pytest.mark.parametrize("call", ["iterdir", "lstat"])
def test_a_jobs_folder_that_cannot_be_read_is_an_error(b, monkeypatch, call):
    b.add("bad")
    home = b.s.env["SCHEDULER_HOME"]
    holder, path = (Path, home) if call == "iterdir" else (os, str(b.folder()))
    real = getattr(holder, call)

    def refused(name, *args, **kwargs):
        if str(name) == path:
            raise PermissionError(13, "Permission denied")
        return real(name, *args, **kwargs)

    monkeypatch.setattr(holder, call, refused)
    at = ["schedule", "--id", "bad", "--at", b.s.at, "--command-file", str(b.s.tmp / "job.json"), "--dry-run"]
    for verb in (["list"], ["cancel", "--id", "bad", "--confirmed"], at):
        if verb[0] != "list" and call == "iterdir":
            continue
        done = b.main(*verb)
        assert done.code == 1 and f"the jobs folder {home} cannot be read: Permission denied" in done.err, done.err
        assert not done.out
    assert b.unit().exists()


@pytest.mark.parametrize("there", [None, b"a file"], ids=["no jobs folder", "a file"])
def test_a_jobs_folder_that_is_not_there_holds_no_job(b, there):
    home = Path(b.s.env["SCHEDULER_HOME"])
    if there:
        home.write_bytes(there)
    assert b.listed() == {}
    assert b.cancel().code == 2


# --- a runner that holds the job -------------------------------------------------------------------


def test_a_runner_that_never_lets_go_leaves_the_bad_record(b):
    b.add("bad")
    spoil(b, "a list")
    b.module.CANCEL_WAIT_SECONDS = 0.2
    lock = os.open(b.folder() / "run.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        done = b.cancel()
        assert done.code == 1 and "its runner still held it" in done.err, done.err
        assert b.s.job_path("bad").read_bytes() == b"[]" and not (b.folder() / "job.unusable.json").exists()
    finally:
        os.close(lock)


@pytest.mark.parametrize("bad", [b"[]", None], ids=["a list", "gone"])
def test_the_outcome_a_live_runner_records_wins(b, bad):
    go = b.s.tmp / "go"
    code = (f"import os, time; end = time.time() + 60\n"
            f"while not os.path.exists({str(go)!r}) and time.time() < end: time.sleep(0.02)")
    command = b.s.command_file(code)
    base = ["schedule", "--id", "bad", "--at", b.s.at, "--command-file", str(command)]
    assert b.main(*base, "--confirmed", "--approved", json.loads(b.main(*base, "--dry-run").out)["approved"]).code == 0
    runner = subprocess.Popen([sys.executable, str(b.s.script), *as_launched(["run", "--id", "bad"], b.s.env)],
                              env=b.s.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 30
        while b.s.job("bad")["status"] != "running" and time.monotonic() < deadline:
            time.sleep(0.02)
        if bad:
            b.s.job_path("bad").write_bytes(bad)
        else:
            b.s.job_path("bad").unlink()
        b.manager(f'touch "{go}"')  # stopping the job lets the command end, as a stop would
        done = b.cancel()
        assert done.code == 0, done.err
        assert json.loads(done.out)["status"] == "done" and b.s.job("bad")["status"] == "done"
        assert not (b.folder() / "job.unusable.json").exists()
    finally:
        go.touch()
        runner.wait(timeout=60)


# --- the manager: a job is stopped for certain before its unit goes and a record is written for it -------


def assert_not_stopped(b: Bench, done, record):
    assert done.code == 1 and CERTAIN in done.err and not done.out, done.err
    assert entry(b.s.job_path("bad")) == record and not (b.folder() / "job.unusable.json").exists()
    assert os.path.lexists(b.unit())  # the unit is what the next cancel finds and stops the job by


@pytest.mark.parametrize("kind", ["another job's id", "gone", "a linked folder", "a lock that is a folder"])
def test_the_next_cancel_stops_what_the_first_could_not(b, kind):
    b.add("bad")
    state = b.stateful()
    if kind == "a linked folder":
        moved = b.s.tmp / "moved"
        shutil.move(str(b.folder()), str(moved))
        b.folder().symlink_to(moved)
    elif kind == "a lock that is a folder":
        (b.folder() / "run.lock").unlink(missing_ok=True)
        (b.folder() / "run.lock").mkdir()
    else:
        spoil(b, kind)
    record = entry(b.s.job_path("bad"))
    (state / "broken").touch()
    assert_not_stopped(b, b.cancel(), record)
    assert b.loaded()
    (state / "broken").unlink()
    done = b.cancel()
    assert not b.loaded() and not b.unit().exists(), done.err
    if kind in ("a linked folder", "a lock that is a folder"):
        assert done.code == 1 and STOPPED in done.err, done.err
        b.folder().rename(b.s.tmp / "away")
        b.add("bad")
    else:
        assert_cancelled(b, done, KINDS[kind][1])


UNSURE = {  # what a manager says that is no confirmation
    "launchd": {"print of the job times out": 'case "$1" in bootout) exit 5;; print) case "$2" in */*/*) exec sleep 30;; '
                                              'esac;; esac',
                "print of the job is killed": 'case "$1" in bootout) exit 5;; print) case "$2" in */*/*) kill -9 $$;; '
                                              'esac;; esac',
                **{f"print of the job exits {code}": 'case "$1" in bootout) exit 5;; print) case "$2" in */*/*) exit '
                   f'{code};; esac;; esac' for code in (1, 3, 5, 64)},
                "does not answer for the session": 'case "$1 $2" in bootout*) exit 5;; "print "*/*/*) exit 113;; *) exit 1;; esac',
                "fails at everything": "exit 1",
                "times out": "exec sleep 30"},
    "systemd": {"stop fails": 'case "$*" in *" stop "*) exit 1;; *show*) printf "inactive\\n\\nactive\\n";; esac',
                "show fails": 'case "$*" in *disable*) exit 1;; *show*) printf "inactive\\n\\ninactive\\n"; exit 1;; esac',
                "show says nothing": 'case "$*" in *disable*) exit 1;; esac',
                **{f"the {unit} is {state}": 'case "$*" in *disable*) exit 1;; *show*) printf "%s\\n\\n%s\\n" '
                   + (f"{state} inactive" if unit == "timer" else f"inactive {state}") + ";; esac"
                   for unit in ("timer", "service") for state in ("activating", "deactivating")},
                "fails at everything": "exit 1",
                "times out": "exec sleep 30"}}


@pytest.mark.parametrize("name,manager", [(name, manager) for name, all_of in UNSURE.items() for manager in all_of])
def test_an_answer_that_is_no_confirmation_saves_nothing(tmp_path, monkeypatch, capsys, name, manager):
    b = Bench(Scheduler(name, tmp_path), monkeypatch, capsys).add("bad")
    spoil(b, "another job's id")
    record = entry(b.s.job_path("bad"))
    if "times out" in manager:
        b.module.LAUNCHCTL_TIMEOUT_SECONDS = b.module.SYSTEMCTL_TIMEOUT_SECONDS = 0.3
    b.manager(UNSURE[name][manager])
    assert_not_stopped(b, b.cancel(), record)
    b.manager()
    assert_cancelled(b, b.cancel(), OTHER_JOB)


NOT_LOADED = {  # it fails because the job is not loaded
    "launchd": 'case "$1" in bootout) exit 3;; print) case "$2" in */*/*) exit 113;; esac;; esac',
    "systemd": 'case "$*" in *disable*|*stop*) exit 1;; *show*) printf "inactive\\n\\nfailed\\n";; esac'}


def test_a_job_that_was_not_loaded_is_cancelled(b):
    b.add("bad")
    spoil(b, "a list")
    b.manager(NOT_LOADED[b.s.name])
    assert_cancelled(b, b.cancel(), KINDS["a list"][1])


def test_a_clean_that_fails_does_not_count_and_a_success_asks_nothing_more(b):
    b.add("bad")
    spoil(b, "a list")
    b.manager('case "$*" in *clean*) exit 1;; esac')
    before = b.calls()
    assert b.cancel().code == 0
    asked = b.calls()[len(before):]
    assert "print" not in asked and "show" not in asked, asked
    if b.s.name == "systemd":
        assert f"--user stop {PREFIX}bad.timer" in asked and f"--user stop {PREFIX}bad.service" in asked


@pytest.mark.parametrize("record", ["a list", "a lock that is a folder", None], ids=["bad", "bad lock", "good"])
def test_a_unit_file_that_cannot_be_removed_is_named(b, record):
    b.add("bad")
    if record == "a list":
        spoil(b, record)
    elif record:
        (b.folder() / "run.lock").unlink(missing_ok=True)
        (b.folder() / "run.lock").mkdir()
    before = b.s.job_path("bad").read_bytes()
    unit = b.unit()
    unit.unlink()
    unit.mkdir()
    done = b.cancel()
    if record:
        assert done.code == 1 and b.s.job_path("bad").read_bytes() == before, done.err
        assert (f"job 'bad' was stopped, but {unit} could not be removed, so nothing was saved. Remove it, then run "
                "cancel again") in done.err, done.err
    else:
        assert done.code == 0 and json.loads(done.out)["unloaded"] is False, done.err
        assert (f"job 'bad' is recorded as cancelled and will not run, but its removal could not be confirmed: {unit} "
                "could not be removed: remove it, then run cancel again") in done.err, done.err
        assert "nothing was saved" not in done.err and b.s.job("bad")["status"] == "cancelled"
    unit.rmdir()
    if record == "a lock that is a folder":
        (b.folder() / "run.lock").rmdir()
    assert b.cancel().code == 0


@pytest.mark.parametrize("record", ["a list", None], ids=["a bad record", "a good record"])
def test_an_error_after_the_record_is_saved_does_not_say_that_nothing_was(b, record):
    b.add("bad")
    if record:
        spoil(b, record)

    def release(fd):
        os.close(fd)
        raise OSError(28, "No space left on device")

    b.monkeypatch.setattr(b.module, "release_lock", release)
    done = b.cancel()
    assert done.code == 0 and json.loads(done.out)["status"] == "cancelled", done.err
    assert "saved" not in done.err and not b.unit().exists()


@pytest.mark.parametrize("record", ["a list", None], ids=["a bad record", "a good record"])
def test_bytes_of_the_manager_that_are_not_text_end_nothing(b, record):
    b.add("bad")
    if record:
        spoil(b, record)
    b.manager("""printf '\\377\\376'; printf '\\377\\376' >&2; case "$*" in *bootout*|*disable*) exit 5;; esac""")
    done = b.cancel()
    assert done.code in (0, 1) and "Traceback" not in done.err, done.err
    b.manager("printf '\\377'; printf '\\377' >&2")
    assert b.cancel().code == 0 and b.s.job("bad")["status"] == "cancelled"


def test_resolve_that_cannot_save_says_so_and_unloads_nothing(b):
    b.add("bad")
    b.s.edit("bad", lambda record: record.update(status="running"))
    (b.folder() / "job.json.tmp").mkdir()
    before = b.calls()
    done = b.main("resolve", "--id", "bad", "--done", "--confirmed")
    assert done.code == 1 and "job 'bad' is still recorded as running, because your answer could not be saved: " in done.err
    assert f"Put {b.folder()} right, then run resolve again" in done.err and not done.out
    assert b.calls() == before and b.unit().exists() and b.s.job("bad")["status"] == "running"
    (b.folder() / "job.json.tmp").rmdir()
    assert b.main("resolve", "--id", "bad", "--done", "--confirmed").code == 0


@pytest.mark.parametrize("answer", ['echo "Could not find service" >&2; exit 3', 'echo "COULD NOT FIND SERVICE x"; exit 64'])
def test_launchds_words_for_a_job_it_does_not_know_confirm(tmp_path, monkeypatch, capsys, answer):
    b = Bench(Scheduler("launchd", tmp_path), monkeypatch, capsys).add("bad")
    spoil(b, "a list")
    b.manager(f'case "$1" in bootout) exit 3;; print) case "$2" in */*/*) {answer};; esac;; esac')
    assert_cancelled(b, b.cancel(), KINDS["a list"][1])


def systemd_bench(tmp_path, monkeypatch, capsys) -> Bench:
    return Bench(Scheduler("systemd", tmp_path), monkeypatch, capsys).add("bad")


@pytest.mark.parametrize("linked", ["service", "timer"])
@pytest.mark.parametrize("record", ["a list", None], ids=["a bad record", "a good record"])
def test_a_unit_that_is_a_link_is_not_named_to_the_manager(tmp_path, monkeypatch, capsys, linked, record):
    b = systemd_bench(tmp_path, monkeypatch, capsys)
    state = b.stateful()
    if record:
        spoil(b, record)
    path = b.unit().with_suffix(f".{linked}")
    other = b.s.tmp / f"other.{linked}"
    other.write_text("another unit")
    path.unlink()
    path.symlink_to(other)
    before = b.calls()
    done = b.cancel()
    assert f"{PREFIX}bad.{linked}" not in b.calls()[len(before):]
    said = f"{path} is a link to another file"
    if record:
        assert done.code == 1 and (f"job 'bad' was not stopped: {said}, so nothing was saved. Remove it, then run "
                                   "cancel again") in done.err, done.err
    else:
        assert done.code == 0 and json.loads(done.out)["unloaded"] is False and f"{said}: remove it" in done.err, done.err
    assert path.is_symlink() and other.read_text() == "another unit"
    path.unlink()  # as cancel said: the manager still holds the alias until it reloads
    before = b.calls()
    assert b.cancel().code == 0 and not (state / f"{PREFIX}bad.timer").exists()
    asked = [line.split()[1] for line in b.calls()[len(before):].splitlines()]
    assert asked[0] == "daemon-reload" and "stop" in asked, asked


def test_with_no_unit_file_the_manager_reloads_before_it_stops(tmp_path, monkeypatch, capsys):
    b = systemd_bench(tmp_path, monkeypatch, capsys)
    b.unit().unlink()
    b.unit().with_suffix(".timer").unlink()
    before = b.calls()
    assert b.cancel().code == 0
    asked = [line.split()[1] for line in b.calls()[len(before):].splitlines()]
    assert asked.index("daemon-reload") < asked.index("stop"), asked


def test_a_call_that_times_out_is_followed_by_no_clean_and_no_show(tmp_path, monkeypatch, capsys):
    b = systemd_bench(tmp_path, monkeypatch, capsys)
    spoil(b, "a list")
    b.module.SYSTEMCTL_TIMEOUT_SECONDS = 0.3
    b.manager('case "$*" in *disable*) exec sleep 30;; esac')
    before = b.calls()
    assert_not_stopped(b, b.cancel(), entry(b.s.job_path("bad")))
    asked = b.calls()[len(before):]
    assert "clean" not in asked and "show" not in asked, asked


@pytest.mark.parametrize("name", ["launchd", "systemd"])
def test_a_job_json_that_cannot_be_looked_at_under_another_name_is_listed(tmp_path, monkeypatch, capsys, name):
    b = Bench(Scheduler(name, tmp_path), monkeypatch, capsys).add("good")
    old = Path(b.s.env["SCHEDULER_HOME"]) / "Old folder"
    old.mkdir()
    real = os.lstat

    def lstat(path, *args, **kwargs):
        if str(path) == str(old / "job.json"):
            raise PermissionError(13, "Permission denied")
        return real(path, *args, **kwargs)

    monkeypatch.setattr(os, "lstat", lstat)
    assert b.listed()["Old folder"]["status"] == "unreadable"


def test_a_record_that_went_while_a_runner_held_the_job_is_still_cancelled(b):
    b.add("bad")
    b.s.job_path("bad").unlink()  # its unit is the only sign of the job
    lock = os.open(b.folder() / "run.lock", os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    real = b.module.stop_for_certain

    def stop(*args):
        done = real(*args)
        fcntl.flock(lock, fcntl.LOCK_UN)  # the runner ends once it is stopped
        return done

    b.monkeypatch.setattr(b.module, "stop_for_certain", stop)
    try:
        assert_cancelled(b, b.cancel(), GONE)
    finally:
        os.close(lock)


@pytest.mark.parametrize("record", ["a list", None], ids=["a bad record", "a good record"])
def test_a_runner_that_holds_a_job_that_cannot_be_stopped_is_said_so(b, record):
    b.add("bad")
    if record:
        spoil(b, record)
    b.module.CANCEL_WAIT_SECONDS = 0.2
    b.manager("exit 1")
    lock = os.open(b.folder() / "run.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert_not_stopped(b, b.cancel(), entry(b.s.job_path("bad")))
    finally:
        os.close(lock)


@pytest.mark.parametrize("status", ["scheduled", "running", "done"])
def test_a_cancel_of_a_good_record_says_when_the_removal_could_not_be_confirmed(b, status):
    b.add("bad")
    state = b.stateful()
    b.s.edit("bad", lambda record: record.update(status=status))
    final = "done" if status == "done" else "cancelled"
    (state / "broken").touch()
    done = b.cancel()
    assert done.code == 0 and done.err.strip().splitlines()[-1] == UNCONFIRMED.format(final), done.err
    assert json.loads(done.out) == {**b.s.job("bad"), "unloaded": False}
    assert b.s.job("bad")["status"] == final and "unloaded" not in b.s.job("bad")
    assert b.unit().exists() and b.loaded()
    (state / "broken").unlink()
    again = b.cancel()
    assert again.code == 0 and "unloaded" not in json.loads(again.out) and "confirmed" not in again.err, again.err
    assert not b.unit().exists() and not b.loaded()


# --- what is around the record ----------------------------------------------------------------------


@pytest.mark.parametrize("odd", [["x"], 7, None, "x" * 500, "../../x"], ids=["list", "number", "null", "long", "path"])
def test_a_finished_record_with_odd_times_is_archived(b, odd):
    b.add("bad")
    edit(status="done", finished_at=odd, created_at=odd)(b, b.s.job_path("bad"))
    b.add("bad")
    (old,) = (Path(b.s.env["SCHEDULER_HOME"]) / ".history").iterdir()
    assert re.fullmatch(r"bad-[0-9A-Za-z]{1,40}", old.name), old.name


def test_an_interrupted_schedule_is_no_job_and_hidden_folders_are_ignored(b):
    b.add("good")
    home = Path(b.s.env["SCHEDULER_HOME"])
    (home / "half" / "files").mkdir(parents=True)
    (home / "Upper").mkdir()  # not named like a job, and no record in it
    for name in (".new-abc", ".history"):  # as the provider makes them: neither holds a record of its own
        (home / name).mkdir(exist_ok=True)
    assert set(b.listed()) == {"good"}
    done = b.cancel("half")
    assert done.code == 2 and "no job with id 'half'" in done.err


@pytest.mark.parametrize("name,shown,path", [("Upper", "Upper", "Upper"), ("post 1.old", "post 1.old", "post 1.old"),
                                             ("a\nb", "a?b", "a\\nb"), ("a\udcff", "a?", "a\\udcff"),
                                             (".new-abc", ".new-abc", ".new-abc")])
def test_a_folder_with_a_record_and_no_job_id_for_a_name_is_listed_as_unreadable(b, name, shown, path):
    b.add("good")
    home = Path(b.s.env["SCHEDULER_HOME"])
    try:
        (home / name).mkdir()
    except (OSError, UnicodeError):
        pytest.skip("this file system refuses the name")
    (home / name / "job.json").write_text(f'{{"id": "{SENTINEL}"}}')
    done = b.main("list")
    assert done.code == 0, done.err
    jobs = {job["id"]: job for job in json.loads(done.out)["jobs"]}
    assert jobs[shown] == {"id": shown, "status": "unreadable", "record_problem": "the folder's name is not a job id",
                           "reason": f"This folder is not named like a job. Move {home}/{path} out of the jobs folder."}
    assert done.err.strip().splitlines() == [f"job {shown} is unreadable: the folder's name is not a job id"]
    assert SENTINEL not in done.out + done.err and set(jobs) == {"good", shown}


@pytest.mark.parametrize("what", ["a file", "a link to a file", "a FIFO"])
def test_a_file_at_the_job_folders_name_stops_schedule(b, what):
    home = Path(b.s.env["SCHEDULER_HOME"])
    home.mkdir()
    if what == "a file":
        (home / "bad").write_text("x")
    elif what == "a FIFO":
        os.mkfifo(home / "bad")
    else:
        (b.s.tmp / "x").write_text("x")
        (home / "bad").symlink_to(b.s.tmp / "x")
    for confirmed in (False, True):
        done = b.schedule("bad", confirmed=confirmed)
        assert done.code == 2 and f"{home / 'bad'} is in the way: move it away, then schedule again" in done.err, done.err
    assert os.path.lexists(home / "bad") and not b.unit().exists()


@pytest.mark.parametrize("verb", ["resolve", "schedule"])
def test_a_lock_that_cannot_be_used_is_said_with_what_to_do(b, verb):
    b.add("bad")
    b.s.edit("bad", lambda record: record.update(status="running" if verb == "resolve" else "done"))
    (b.folder() / "run.lock").unlink(missing_ok=True)
    (b.folder() / "run.lock").mkdir()
    done = b.main("resolve", "--id", "bad", "--done", "--confirmed") if verb == "resolve" else b.schedule("bad")
    assert done.code == 1 and (f"job 'bad' cannot be changed: run.lock is not a plain file. Stop it with "
                               f"`cancel --id bad --confirmed`, then move {b.folder()} away") in done.err, done.err


def test_resolve_refuses_a_record_that_turns_unreadable_before_it_holds_the_lock(b):
    b.add("bad")
    b.s.edit("bad", lambda record: record.update(status="running"))
    real = b.module.command_lock

    def lock(*args):
        fd = real(*args)
        b.s.job_path("bad").write_bytes(b"[]")
        return fd

    b.monkeypatch.setattr(b.module, "command_lock", lock)
    done = b.main("resolve", "--id", "bad", "--done", "--confirmed")
    assert done.code == 2 and "cannot be used" in done.err and b.s.job_path("bad").read_bytes() == b"[]", done.err


def test_a_line_of_firings_that_cannot_be_printed_is_skipped(b):
    b.add("bad", every=15)
    (b.folder() / "runs.jsonl").write_text('{"status": "done"}\n{"status": "failed", "reason": "\\ud800"}\n')
    assert b.listed()["bad"]["last_run"]["status"] == "done"


@pytest.mark.parametrize("trouble", ["cannot be read", "a line too deep"])
def test_a_log_of_firings_does_not_break_list(b, monkeypatch, trouble):
    b.add("bad", every=15)
    runs = b.folder() / "runs.jsonl"
    runs.write_text('{"status": "done"}\n' + "[" * 100000 + "\n")
    if trouble == "cannot be read":
        real = Path.read_text

        def read_text(self, *args, **kwargs):
            if self.name == "runs.jsonl":
                raise PermissionError(13, "Permission denied")
            return real(self, *args, **kwargs)

        monkeypatch.setattr(Path, "read_text", read_text)
    last = b.listed()["bad"]["last_run"]
    assert last is None if trouble == "cannot be read" else last["status"] == "done"
