"""A job record the runner cannot use ends in a recorded refusal, never in a traceback or a silent end: offline tests.

Run: uv run --with pytest pytest providers/scheduler/tests/test_scheduler_unusable_record.py

The runner is started with the arguments of the job's unit, for launchd.py and systemd.py, one-shot and recurring.
The systemd runner is a subprocess and records its notifications in SCHEDULER_HOME; the launchd runner runs in this
process with `notify` replaced, so that osascript is never called. The service managers are fake executables.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from launch_kit import launch_arguments, runner_arguments, unit_file, with_runner_copy
from test_scheduler_approval_digest import (BROKEN, CHANGED, MOVED, NOT_THE_ANCHOR, UNSIGNED, Scheduler, load,
                                            only_file)

AGAIN = "; schedule it again through the dry run and the gate"
NOT_OBJECT = "the job record is not a JSON object"
UNWRITABLE = "the job record holds a value that cannot be written back"
BAD_KIND = "the job record holds a kind the scheduler does not know"
BAD_STATUS = "the job record holds no status the scheduler knows"
MISSING = "the job record is missing"
NOT_JSON = "the job record is not valid JSON"
NOTICE = ("This scheduled task did not run, because its saved data could not be read or was changed. "
          "Schedule it again and approve it.")
REREAD = "the job record changed while the runner was reading it"
SENTINEL = "zz-sentinel-from-the-record"
KINDS = ("one-shot", "recurring")
BOTH_KINDS = pytest.mark.parametrize("kind", KINDS)


class Rig:
    """A scheduled job and the runner of its unit."""

    def __init__(self, s: Scheduler, monkeypatch, capsys):
        self.s, self.monkeypatch, self.capsys = s, monkeypatch, capsys
        self.sent = []  # the launchd notifications, as (title, message)
        self._module = None
        monkeypatch.delenv("UV_PYTHON", raising=False)
        for key, value in s.env.items():
            if key.startswith("SCHEDULER_"):
                monkeypatch.setenv(key, value)
        if s.name == "systemd":
            s.env["SCHEDULER_NOTIFY"] = "1"
            monkeypatch.setenv("SCHEDULER_NOTIFY", "1")

    def module(self):
        if self._module is None:
            self._module = load(self.s.name, self.monkeypatch, Path(self.s.env["SCHEDULER_HOME"]))
            if self.s.name == "launchd":
                self.monkeypatch.setattr(self._module, "notify", lambda title, message: self.sent.append((title, message)))
        return self._module

    def start(self, kind: str) -> "Rig":
        self.kind = kind
        self.job_id, every = ("post-1", None) if kind == "one-shot" else ("tick", 15)
        self.s.schedule(self.s.command_file(), self.job_id, every=every)
        self.args = launch_arguments(self.s.env, self.job_id)
        self.path = self.s.job_path(self.job_id)
        self.folder = self.path.parent
        self.original = self.s.job(self.job_id)
        return self

    def copy_elsewhere(self) -> Path:
        """An approved runner copy in a folder of its own, for a firing whose job folder is not there: only then does
        the runner itself get to say what is missing. Never the script of the checkout: the check would write there."""
        folder = self.s.tmp / "elsewhere" / "runner"
        folder.mkdir(parents=True)
        return Path(shutil.copy(self.s.script, folder))

    def put(self, data: bytes) -> bytes:
        self.path.write_bytes(data)
        return data

    def put_record(self, record) -> bytes:
        return self.put(json.dumps(record).encode("ascii"))

    def edit(self, change) -> bytes:
        record = json.loads(json.dumps(self.original))
        change(record)
        return self.put_record(record)

    def calls(self) -> str:
        return self.s.calls.read_text() if self.s.calls.exists() else ""

    def fire(self, in_process: bool = False):
        before = self.calls()
        if in_process or self.s.name == "launchd":
            module = self.module()
            self.capsys.readouterr()
            mask = os.umask(0o077)
            try:
                code = module.main(runner_arguments(self.args))
            finally:
                os.umask(mask)
            self.last = SimpleNamespace(returncode=code, stderr=self.capsys.readouterr().err)
        else:
            self.last = subprocess.run(self.args, env=self.s.env, capture_output=True, text=True, timeout=120)
        self.unloaded = self.s.unload_word in self.calls()[len(before):]
        return self.last

    def notifications(self) -> list:
        if self.s.name == "launchd":
            return self.sent
        path = Path(self.s.env["SCHEDULER_HOME"]) / "notifications.jsonl"
        if not path.is_file():
            return []
        return [(n["title"], n["message"]) for n in map(json.loads, path.read_text().splitlines())]

    def firings(self) -> list:
        path = self.folder / "runs.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []

    def assert_refused(self, *reasons, firing: bool = True) -> str:
        """A recorded refusal with one of these reasons; `firing` when runs.jsonl must hold it."""
        assert "Traceback" not in self.last.stderr and "nothing recorded" not in self.last.stderr, self.last.stderr
        assert self.last.returncode == 1, self.last.stderr
        job = self.s.job(self.job_id)
        assert job["status"] == "refused" and any(r in job["reason"] for r in reasons), job
        assert job["id"] == self.job_id
        if firing:
            last = self.firings()[-1]
            assert last["status"] == "refused" and last["exit_code"] is None and last["reason"] == job["reason"], last
            assert last["started_at"] and last["ended_at"]
        assert not unit_file(self.s.env, self.job_id).exists()
        assert self.unloaded
        assert not self.s.marker.exists()
        assert self.s.listed(self.job_id)["status"] == "refused"
        unusable = any(self.folder.glob("job.unusable*")) or MISSING in job["reason"] or "could not set" in self.last.stderr
        told = NOTICE if unusable else job["reason"]  # a refusal of the approval check says what it said before
        assert (f"openhora: {self.job_id} refused", told) in self.notifications()
        return job["reason"]


@pytest.fixture(autouse=True)
def _no_uv_python(monkeypatch):
    monkeypatch.delenv("UV_PYTHON", raising=False)


@pytest.fixture(params=["launchd", "systemd"])
def rig(request, tmp_path, monkeypatch, capsys):
    return Rig(Scheduler(request.param, tmp_path), monkeypatch, capsys)


# --- 1 and 2: a key removed or of another type -------------------------------------------------

COMMON = ("id", "argv", "cwd", "outputs", "program", "files", "runner", "status", "approved")
REQUIRED = {"one-shot": COMMON + ("at", "grace_minutes"),
            "recurring": COMMON + ("kind", "every_minutes", "timeout_minutes")}
KEYS = [(kind, key) for kind in KINDS for key in REQUIRED[kind]]


def reasons_for(key: str) -> tuple:
    return {"status": (BAD_STATUS,), "kind": (BAD_KIND,), "approved": (UNSIGNED,), "id": (CHANGED,)}.get(
        key, (CHANGED, BROKEN))


@pytest.mark.parametrize("kind,key", KEYS)
def test_a_missing_key_is_a_recorded_refusal(rig, kind, key):
    rig.start(kind)
    rig.edit(lambda d: d.pop(key))
    # A one-shot record refused by the approval check has no runs.jsonl line, as before. A recurring record
    # without its kind is read as a one-shot one, so it is refused that way too.
    firing = key == "status" or (kind == "recurring" and key != "kind")
    rig.fire()
    rig.assert_refused(*((CHANGED, BROKEN) if key == "kind" else reasons_for(key)), firing=firing)


WRONG = [None, 7, ["x"], {"x": "y"}]


@pytest.mark.parametrize("value", WRONG, ids=["null", "number", "list", "object"])
@pytest.mark.parametrize("kind,key", KEYS)
def test_a_key_of_another_type_is_a_recorded_refusal(rig, kind, key, value):
    rig.start(kind)
    if type(value) is type(rig.original[key]):
        pytest.skip("this is the key's own type")
    rig.edit(lambda d: d.update({key: value}))
    firing = key in ("status", "kind") or kind == "recurring"
    rig.fire()
    rig.assert_refused(*reasons_for(key), firing=firing)


INNER = {
    "program.path": lambda d, v: d["program"].update(path=v),
    "program.sha256": lambda d, v: d["program"].update(sha256=v),
    "runner.sha256": lambda d, v: d["runner"].update(sha256=v),
    "files entry": lambda d, v: d["files"].update({next(iter(d["files"])): v}),
    "files sha256": lambda d, v: only_file(d).update(sha256=v),
    "files copy": lambda d, v: only_file(d).update(copy=v),
}


@pytest.mark.parametrize("value", [None, 7], ids=["null", "number"])
@pytest.mark.parametrize("where", INNER)
@BOTH_KINDS
def test_a_value_inside_a_key_of_another_type_is_a_recorded_refusal(rig, kind, where, value):
    rig.start(kind)
    rig.edit(lambda d: INNER[where](d, value))
    rig.fire()
    rig.assert_refused(CHANGED, BROKEN, MOVED, firing=kind == "recurring")


# --- 3: no record at all -----------------------------------------------------------------------

CONTENTS = {
    "a list": (b"[]", NOT_OBJECT), "a string": (b'"text"', NOT_OBJECT), "a number": (b"5", NOT_OBJECT),
    "null": (b"null", NOT_OBJECT), "true": (b"true", NOT_OBJECT), "an empty object": (b"{}", BAD_STATUS),
    "an empty file": (b"", NOT_JSON), "not JSON": (b"{status: scheduled", NOT_JSON),
    "not UTF-8": (b'{"status": "\xff\xfe"}', NOT_JSON), "NUL bytes": (b"\0" * 64, NOT_JSON),
    "100000 brackets": (b"[" * 100000, NOT_JSON), "a huge number": (b'{"a": ' + b"9" * 100000 + b"}", None),
}


@pytest.mark.parametrize("name", CONTENTS)
@BOTH_KINDS
def test_a_record_replaced_by_something_else_is_refused_and_kept(rig, kind, name):
    rig.start(kind)
    data, reason = CONTENTS[name]
    rig.put(data)
    rig.fire()
    # an interpreter without the integer limit reads the huge number: the object then holds no status
    rig.assert_refused(*([reason + AGAIN] if reason else [NOT_JSON + AGAIN, BAD_STATUS + AGAIN]))
    assert (rig.folder / "job.unusable.json").read_bytes() == data


@BOTH_KINDS
def test_a_missing_record_is_refused(rig, kind):
    rig.start(kind)
    rig.path.unlink()
    rig.fire()
    rig.assert_refused(MISSING + AGAIN)
    assert not (rig.folder / "job.unusable.json").exists()


@BOTH_KINDS
def test_a_directory_in_the_place_of_the_record_is_refused(rig, kind):
    rig.start(kind)
    rig.path.unlink()
    rig.path.mkdir()
    rig.fire()
    rig.assert_refused(MISSING + AGAIN)
    assert (rig.folder / "job.unusable.json").is_dir()


@BOTH_KINDS
def test_an_id_without_a_folder_is_a_usage_error(rig, kind):
    rig.start(kind)
    shutil.rmtree(rig.folder)
    rig.args = with_runner_copy(rig.args, rig.copy_elsewhere())  # the unit's runner copy went with the folder
    rig.fire()
    assert rig.last.returncode == 2 and "no job with id" in rig.last.stderr and "Traceback" not in rig.last.stderr
    assert not rig.folder.exists() and not rig.notifications()


# --- 4: a record that reads and cannot be written back ------------------------------------------

SURROGATES = {
    "an extra value": lambda d: d.update(extra="\ud800"), "an extra key": lambda d: d.update({"\ud800": 1}),
    "cwd": lambda d: d.update(cwd="\ud800"), "a file name": lambda d: d["files"].update({"/x/\ud800": only_file(d)}),
}


@pytest.mark.parametrize("name", SURROGATES)
@BOTH_KINDS
def test_a_lone_surrogate_is_a_recorded_refusal(rig, kind, name):
    rig.start(kind)
    data = rig.edit(SURROGATES[name])
    rig.fire()
    rig.assert_refused(UNWRITABLE + AGAIN)
    assert (rig.folder / "job.unusable.json").read_bytes() == data


@BOTH_KINDS
def test_deep_nesting_is_a_recorded_refusal(rig, kind):
    rig.start(kind)
    text = json.dumps(rig.original)[:-1] + ', "extra": ' + "[" * 2000 + "]" * 2000 + "}"
    rig.put(text.encode("utf-8"))
    rig.fire()
    rig.assert_refused(UNWRITABLE + AGAIN, NOT_JSON + AGAIN)  # an older json module gives up while reading


# --- 5: an unknown kind or status ---------------------------------------------------------------


@pytest.mark.parametrize("value", ["weekly", None, 1, ["recurring"]], ids=["word", "null", "number", "list"])
def test_an_unknown_kind_on_a_one_shot_is_refused(rig, value):
    rig.start("one-shot")
    rig.edit(lambda d: d.update(kind=value))
    rig.fire()
    rig.assert_refused(BAD_KIND + AGAIN)


@pytest.mark.parametrize("value", ["paused", "Scheduled", "", ["scheduled"], {"scheduled": 1}, False],
                         ids=["word", "case", "empty", "list", "object", "false"])
@BOTH_KINDS
def test_an_unknown_status_is_refused(rig, kind, value):
    rig.start(kind)
    rig.edit(lambda d: d.update(status=value))
    rig.fire()
    rig.assert_refused(BAD_STATUS + AGAIN)
    assert rig.s.job(rig.job_id).get("kind") == ("recurring" if kind == "recurring" else None)


def test_a_refusal_keeps_nothing_of_the_unusable_record(rig):
    rig.start("recurring")
    rig.edit(lambda d: d.update(status="paused"))
    rig.fire()
    name = "label" if rig.s.name == "launchd" else "unit"
    job = rig.s.job(rig.job_id)
    assert set(job) == {"id", name, "kind", "status", "reason", "finished_at"}
    assert job[name] == f"dev.openhora.scheduler.{rig.job_id}"
    assert (rig.path.stat().st_mode & 0o777) == 0o600


# --- 6: the record changes between the two reads ------------------------------------------------


def swap_before_the_lock(rig: Rig, content: bytes):
    module = rig.module()
    real = module.acquire_lock

    def acquire(folder):
        rig.put(content)
        return real(folder)

    rig.monkeypatch.setattr(module, "acquire_lock", acquire)


def encoded(record) -> bytes:
    return json.dumps(record).encode("ascii")


def without_kind(record: dict) -> dict:
    return {k: v for k, v in record.items() if k != "kind"}


def test_a_one_shot_that_turns_recurring_between_the_reads_is_refused(rig):
    rig.start("one-shot")
    swap_before_the_lock(rig, encoded({**rig.original, "kind": "recurring"}))
    rig.fire(in_process=True)
    rig.assert_refused(REREAD + AGAIN)
    assert rig.s.job(rig.job_id)["kind"] == "recurring"


def test_a_recurring_one_that_turns_one_shot_between_the_reads_is_refused(rig):
    rig.start("recurring")
    swap_before_the_lock(rig, encoded(without_kind(rig.original)))
    rig.fire(in_process=True)
    rig.assert_refused(REREAD + AGAIN)
    assert rig.s.job(rig.job_id)["kind"] == "recurring"


@BOTH_KINDS
def test_a_record_that_turns_unusable_between_the_reads_is_refused(rig, kind):
    rig.start(kind)
    swap_before_the_lock(rig, b"[]")
    rig.fire(in_process=True)
    rig.assert_refused(NOT_OBJECT + AGAIN)


@pytest.mark.parametrize("first", [{"status": "paused"}, None], ids=["kind kept", "kind lost"])
@BOTH_KINDS
def test_a_record_that_turns_usable_between_the_reads_is_refused(rig, kind, first):
    rig.start(kind)
    if first:
        rig.edit(lambda d: d.update(first))
    else:
        rig.put(b"[]")
    swap_before_the_lock(rig, encoded(rig.original))
    rig.fire(in_process=True)
    rig.assert_refused((BAD_STATUS if first else NOT_OBJECT) + AGAIN)


@BOTH_KINDS
def test_a_job_cancelled_between_the_reads_runs_nothing_and_stays_cancelled(rig, kind):
    rig.start(kind)
    content = encoded({**rig.original, "status": "cancelled"})
    swap_before_the_lock(rig, content)
    rig.fire(in_process=True)
    assert rig.last.returncode == 0 and rig.unloaded and not rig.s.marker.exists()
    assert rig.path.read_bytes() == content and not rig.firings() and not rig.notifications()


@pytest.mark.parametrize("content", [b"[]", b'{"status": "paused"}'], ids=["a list", "unknown status"])
def test_a_recorded_outcome_at_the_second_read_is_never_written_over(rig, content):
    rig.start("recurring")
    done = encoded({**rig.original, "status": "done"})
    rig.put(content)
    swap_before_the_lock(rig, done)
    rig.fire(in_process=True)
    assert rig.last.returncode == 0 and rig.path.read_bytes() == done and not rig.firings()


def test_an_unusable_recurring_record_is_refused_before_the_orphan_check(rig):
    rig.start("recurring")
    rig.edit(lambda d: d.update(status="paused"))
    (rig.folder / "run.group").write_text(f"{os.getpgrp()}\n")  # a group that lives; it is only probed
    rig.fire()
    rig.assert_refused(BAD_STATUS + AGAIN)


# --- 7: nothing of the record is shown -----------------------------------------------------------

HOSTILE = {
    "values": lambda d: d.update(status="paused", cwd=SENTINEL, id=SENTINEL, label=SENTINEL, unit=SENTINEL),
    "keys": lambda d: d.update({SENTINEL: SENTINEL, "status": "paused"}),
    "status": lambda d: d.update(status=SENTINEL),
    "kind": lambda d: d.update(kind=SENTINEL),
}


def assert_not_shown(rig: Rig):
    reason = rig.s.job(rig.job_id)["reason"]
    runs = rig.folder / "runs.jsonl"
    for text in (reason, rig.last.stderr, json.dumps(rig.notifications()), runs.read_text() if runs.exists() else ""):
        assert SENTINEL not in text


@pytest.mark.parametrize("name", [*HOSTILE, "not JSON"])
@BOTH_KINDS
def test_an_unusable_record_shows_nothing_of_itself(rig, kind, name):
    rig.start(kind)
    data = rig.edit(HOSTILE[name]) if name in HOSTILE else rig.put(f"{{{SENTINEL}".encode("ascii"))
    rig.fire()
    rig.assert_refused(BAD_STATUS, BAD_KIND, NOT_JSON)
    assert_not_shown(rig)
    assert SENTINEL not in rig.path.read_text()
    assert (rig.folder / "job.unusable.json").read_bytes() == data


@pytest.mark.parametrize("launched", ["the unit's", "none"])
@BOTH_KINDS
def test_a_forged_file_name_is_not_shown(rig, kind, launched):
    rig.start(kind)
    module = rig.module()

    def forge(record):
        record["files"] = {f"/work/{SENTINEL}": only_file(record)}
        record["approved"] = module.approval_digest(record)

    rig.edit(forge)
    if launched == "none":
        rig.args = rig.args[:-2]
    rig.fire()
    rig.assert_refused(NOT_THE_ANCHOR if launched != "none" else "launch arguments hold no approved digest",
                       firing=kind == "recurring")
    assert_not_shown(rig)


# --- 8 and 9: after the refusal, and a refusal that cannot be written ----------------------------


@pytest.mark.parametrize("content", [b"[]", b"not json", None], ids=["a list", "not JSON", "missing"])
@BOTH_KINDS
def test_the_job_can_be_listed_cancelled_and_scheduled_again(rig, kind, content):
    rig.start(kind)
    if content is None:
        rig.path.unlink()
    else:
        rig.put(content)
    rig.fire()
    rig.assert_refused(NOT_OBJECT, NOT_JSON, MISSING)
    refused = rig.path.read_bytes()
    rig.fire()
    assert rig.last.returncode == 0 and rig.path.read_bytes() == refused and not rig.s.marker.exists()
    assert len(rig.firings()) == 1
    cancelled = rig.s.run("cancel", "--id", rig.job_id, "--confirmed")
    assert cancelled.returncode == 0 and "Traceback" not in cancelled.stderr, cancelled.stderr
    rig.s.schedule(rig.s.command_file(), rig.job_id, every=None if kind == "one-shot" else 15)
    assert rig.s.job(rig.job_id)["status"] == "scheduled" and unit_file(rig.s.env, rig.job_id).exists()


@BOTH_KINDS
def test_a_refusal_that_cannot_be_written_still_notifies_and_unloads(rig, kind):
    rig.start(kind)
    rig.put(b"[]")
    module = rig.module()

    def fail(_job):
        raise OSError("no space left")

    rig.monkeypatch.setattr(module, "write_job", fail)
    rig.fire(in_process=True)
    assert rig.last.returncode == 1 and rig.unloaded and not unit_file(rig.s.env, rig.job_id).exists()
    assert (f"openhora: {rig.job_id} refused", NOTICE) in rig.notifications()
    assert rig.firings()[-1]["status"] == "refused" and not rig.s.marker.exists()


# --- 10: a recorded outcome stays -----------------------------------------------------------------


@pytest.mark.parametrize("status", ["done", "failed", "refused", "missed", "cancelled", "running"])
@BOTH_KINDS
def test_a_known_status_that_is_not_scheduled_leaves_a_broken_record_alone(rig, kind, status):
    rig.start(kind)

    def change(record):
        record.update(status=status, id="another", approved=7, files=[], argv=None)
        record.pop("cwd")

    data = rig.edit(change)
    rig.fire()
    assert rig.last.returncode == 0 and "Traceback" not in rig.last.stderr, rig.last.stderr
    assert rig.path.read_bytes() == data and rig.unloaded and not rig.s.marker.exists()
    assert not rig.firings() and not rig.notifications()


# --- 11: both providers say the same -------------------------------------------------------------


def nested(levels: int) -> dict:
    """A scheduled record whose containers nest `levels` deep, the record itself counted."""
    value: list = []
    for _ in range(levels - 2):
        value = [value]
    return {"status": "scheduled", "extra": value}


def test_both_providers_name_the_same_problem(monkeypatch, tmp_path):
    launchd, systemd = load("launchd", monkeypatch, tmp_path), load("systemd", monkeypatch, tmp_path)
    cases = [
        ([], NOT_OBJECT), (None, NOT_OBJECT), ("text", NOT_OBJECT), ({}, BAD_STATUS),
        ({"status": "scheduled"}, None), ({"status": "done", "kind": "recurring"}, None),
        (nested(32), None), (nested(33), UNWRITABLE), (nested(5000), UNWRITABLE),
        ({"status": "scheduled", "a": "\ud800"}, UNWRITABLE), ({"kind": "weekly", "a": "\ud800"}, UNWRITABLE),
        ({"kind": "weekly"}, BAD_KIND), ({"kind": None, "status": "scheduled"}, BAD_KIND),
        ({"status": ["done"]}, BAD_STATUS), ({"status": {}}, BAD_STATUS),
    ]
    for record, expected in cases:
        first = launchd.record_problem(record)
        assert first == (expected + AGAIN if expected else None), expected
        assert first == systemd.record_problem(record)


# --- 12: what was found is never overwritten or followed -----------------------------------------


@BOTH_KINDS
def test_a_record_that_is_a_link_leaves_its_target_alone(rig, kind, tmp_path):
    rig.start(kind)
    target = tmp_path / "outside.json"
    target.write_bytes(b"[]")
    rig.path.unlink()
    rig.path.symlink_to(target)
    rig.fire()
    rig.assert_refused(NOT_OBJECT + AGAIN)
    assert target.read_bytes() == b"[]" and not rig.path.is_symlink()
    kept = rig.folder / "job.unusable.json"
    assert kept.is_symlink() and os.readlink(kept) == str(target)


@pytest.mark.parametrize("taken", ["a file", "a directory", "a dangling link"])
@BOTH_KINDS
def test_a_taken_name_is_not_touched(rig, kind, taken, tmp_path):
    rig.start(kind)
    first = rig.folder / "job.unusable.json"
    if taken == "a file":
        first.write_bytes(b"earlier")
    elif taken == "a directory":
        first.mkdir()
    else:
        first.symlink_to(tmp_path / "nowhere")
    rig.put(b"[]")
    rig.fire()
    rig.assert_refused(NOT_OBJECT + AGAIN)
    assert (rig.folder / "job.unusable-2.json").read_bytes() == b"[]"
    if taken == "a file":
        assert first.read_bytes() == b"earlier"
    elif taken == "a directory":
        assert first.is_dir() and not list(first.iterdir())
    else:
        assert first.is_symlink() and os.readlink(first) == str(tmp_path / "nowhere")
        assert not (tmp_path / "nowhere").exists()


@BOTH_KINDS
def test_two_refusals_keep_both_records(rig, kind):
    rig.start(kind)
    rig.put(b"[]")
    rig.fire()
    rig.put(b"5")
    rig.fire()
    rig.assert_refused(NOT_OBJECT + AGAIN)
    assert (rig.folder / "job.unusable.json").read_bytes() == b"[]"
    assert (rig.folder / "job.unusable-2.json").read_bytes() == b"5"


def test_when_every_name_is_taken_the_refusal_goes_on(rig):
    rig.start("recurring")
    names = ["job.unusable.json"] + [f"job.unusable-{n}.json" for n in range(2, 11)]
    for name in names:
        (rig.folder / name).write_text(name)
    rig.put(b"[]")
    rig.fire()
    rig.assert_refused(NOT_OBJECT + AGAIN)
    assert "not kept" in rig.last.stderr
    assert [(rig.folder / name).read_text() for name in names] == names
    assert len(list(rig.folder.glob("job.unusable*"))) == len(names)


def test_the_tenth_name_is_used(rig):
    rig.start("recurring")
    for name in ["job.unusable.json"] + [f"job.unusable-{n}.json" for n in range(2, 10)]:
        (rig.folder / name).write_text(name)
    rig.put(b"[]")
    rig.fire()
    rig.assert_refused(NOT_OBJECT + AGAIN)
    assert (rig.folder / "job.unusable-10.json").read_bytes() == b"[]"


def test_the_notice_is_in_plain_words(rig):
    notice = rig.module().UNUSABLE_NOTICE
    assert notice == NOTICE
    for word in ("record", "JSON", "unit", "hash", "traceback", "computer", "Mac"):
        assert word.lower() not in notice.lower().split()


def failing_manager(rig: Rig):
    (rig.s.tmp / "manager").write_text(f'#!/bin/sh\necho "$@" >> "{rig.s.calls}"\nexit 1\n')


@BOTH_KINDS
def test_a_failed_unload_is_tried_again_and_nothing_runs(rig, kind):
    rig.start(kind)
    failing_manager(rig)
    rig.put(b"[]")
    rig.fire()
    assert rig.last.returncode == 1 and rig.unloaded and "Traceback" not in rig.last.stderr
    refused = rig.path.read_bytes()
    rig.fire()
    assert rig.last.returncode == 0 and rig.unloaded and "Traceback" not in rig.last.stderr
    assert rig.path.read_bytes() == refused and not rig.s.marker.exists() and len(rig.firings()) == 1


@BOTH_KINDS
def test_a_failed_unload_and_a_failed_write_refuse_again(rig, kind):
    rig.start(kind)
    failing_manager(rig)
    rig.put(b"[]")
    module = rig.module()
    real = module.write_job

    def fail(_job):
        raise OSError("no space left")

    rig.monkeypatch.setattr(module, "write_job", fail)
    rig.fire(in_process=True)
    assert rig.last.returncode == 1 and rig.unloaded and not rig.path.exists()
    rig.monkeypatch.setattr(module, "write_job", real)
    rig.fire(in_process=True)
    assert rig.last.returncode == 1 and rig.unloaded and not rig.s.marker.exists()
    assert rig.s.job(rig.job_id)["reason"] == MISSING + AGAIN
    assert rig.firings()[-1]["reason"] == MISSING + AGAIN
    assert (rig.folder / "job.unusable.json").read_bytes() == b"[]"


@pytest.mark.parametrize("job_id", ["../x", "a/b", "A", "x\n"])
def test_an_id_that_breaks_the_rule_touches_nothing(rig, job_id):
    rig.start("one-shot")
    home = Path(rig.s.env["SCHEDULER_HOME"])

    def tree():
        return sorted((str(p), p.stat().st_mtime_ns) for p in [home, *home.rglob("*")])

    before, calls = tree(), rig.calls()
    rig.args = rig.args[:-len(runner_arguments(rig.args))] + ["run", "--id", job_id]
    rig.fire()
    assert rig.last.returncode == 2 and "--id must be" in rig.last.stderr and "Traceback" not in rig.last.stderr
    assert tree() == before and rig.calls() == calls and not (home.parent / "x").exists()
    assert not rig.s.marker.exists()


# --- 13: a schedule in progress, and what stands in the way of a refusal --------------------------


def lose(rig: Rig, how: str):
    """Leave the id free to be scheduled again while its unit is still there: the record is lost, or the job is over."""
    if how == "record lost":
        rig.path.unlink()
    else:
        rig.edit(lambda d: d.update(status="failed"))


def reschedule(rig: Rig):
    rig.s.schedule(rig.s.command_file(snapshot_text="second"), rig.job_id, every=None if rig.kind == "one-shot" else 15)


def assert_new_job_is_whole(rig: Rig):
    job = rig.s.job(rig.job_id)
    assert job["status"] == "scheduled" and unit_file(rig.s.env, rig.job_id).exists()
    assert launch_arguments(rig.s.env, rig.job_id)[-1] == job["approved"]
    assert not any(rig.folder.glob("job.unusable*")) and not rig.firings()
    assert not rig.s.marker.exists() and not rig.notifications()


@pytest.mark.parametrize("how", ["record lost", "job over"])
@pytest.mark.parametrize("moment", ["before the lock", "between the reads"])
@BOTH_KINDS
def test_a_firing_of_the_old_job_leaves_the_one_scheduled_meanwhile_alone(rig, kind, moment, how):
    rig.start(kind)
    lose(rig, how)
    module = rig.module()
    name = "acquire_lock" if moment == "before the lock" else "trim_in_place"
    real, done = getattr(module, name), []

    def first_schedule(*args):
        if not done:
            done.append(True)
            reschedule(rig)
        return real(*args)

    rig.monkeypatch.setattr(module, name, first_schedule)
    rig.fire(in_process=True)
    assert done and rig.last.returncode == 2 and "nothing to run" in rig.last.stderr, rig.last.stderr
    assert "Traceback" not in rig.last.stderr
    assert_new_job_is_whole(rig)


@BOTH_KINDS
def test_a_firing_while_schedule_fills_the_folder_touches_nothing(rig, kind):
    rig.start(kind)
    lose(rig, "record lost")
    module = rig.module()
    lock, _ = module.new_folder(rig.job_id)  # what schedule holds while it copies the files
    calls, before = rig.calls(), sorted(p.name for p in rig.folder.iterdir())
    assert before == ["run.lock"]
    rig.args = with_runner_copy(rig.args, rig.copy_elsewhere())
    rig.fire()
    assert rig.last.returncode == 0 and "holds it; nothing to run" in rig.last.stderr
    assert sorted(p.name for p in rig.folder.iterdir()) == before and rig.calls() == calls and not rig.notifications()
    module.release_lock(lock)


@BOTH_KINDS
def test_a_record_that_appears_after_the_first_read_is_not_this_firings_job(rig, kind):
    rig.start(kind)
    data = rig.path.read_bytes()
    rig.path.unlink()
    calls = rig.calls()
    swap_before_the_lock(rig, data)
    rig.fire(in_process=True)
    assert rig.last.returncode == 2 and "nothing to run" in rig.last.stderr
    assert rig.path.read_bytes() == data and rig.calls() == calls and not rig.firings() and not rig.s.marker.exists()


@BOTH_KINDS
def test_a_record_that_disappears_between_the_reads_is_refused(rig, kind):
    rig.start(kind)
    module = rig.module()
    real = module.acquire_lock

    def acquire(folder):
        rig.path.unlink()
        return real(folder)

    rig.monkeypatch.setattr(module, "acquire_lock", acquire)
    rig.fire(in_process=True)
    rig.assert_refused(MISSING + AGAIN)


@BOTH_KINDS
def test_schedule_waits_for_the_firing_that_holds_the_job(rig, kind, capsys):
    rig.start(kind)
    lose(rig, "job over")
    module = rig.module()
    rig.monkeypatch.setattr(module, "CANCEL_WAIT_SECONDS", 0.3)
    fd, _ = module.acquire_lock(rig.folder)
    before = rig.path.read_bytes()
    with pytest.raises(module.ProviderError, match="still holds"):
        module.new_folder(rig.job_id)
    assert rig.path.read_bytes() == before
    module.release_lock(fd)


@pytest.mark.parametrize("step", ["load", "write"])
@BOTH_KINDS
def test_schedule_lets_go_of_the_lock_before_the_job_is_loaded(rig, kind, step):
    """The new job's first firing may come at once: it must find the lock free, and a finished record."""
    module = rig.module()
    seen = []
    name = {"write": "write_job", "load": "run_launchctl" if rig.s.name == "launchd" else "run_systemctl"}[step]
    real = getattr(module, name)

    def spy(*args):
        folder = rig.s.job_path("post-1" if kind == "one-shot" else "tick").parent
        fd, _ = module.acquire_lock(folder)
        seen.append(fd is not None)
        if fd is not None:
            module.release_lock(fd)
        return real(*args)

    rig.monkeypatch.setattr(module, name, spy)
    when = ["--at", rig.s.at] if kind == "one-shot" else ["--every", "15"]
    base = ["schedule", "--id", "post-1" if kind == "one-shot" else "tick", *when, "--command-file", str(rig.s.command_file())]
    rig.capsys.readouterr()
    assert module.main([*base, "--dry-run"]) == 0
    approved = json.loads(rig.capsys.readouterr().out)["approved"]
    assert module.main([*base, "--confirmed", "--approved", approved]) == 0
    assert seen and set(seen) == {step == "load"}


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads every folder")
@BOTH_KINDS
def test_a_units_folder_that_cannot_be_read_does_not_stop_a_good_job(rig, kind):
    rig.start("recurring" if kind == "recurring" else "one-shot")
    units = unit_file(rig.s.env, rig.job_id).parent
    units.chmod(0)
    try:
        rig.fire()
    finally:
        units.chmod(0o700)
    assert rig.last.returncode == 0 and rig.s.marker.exists()


@BOTH_KINDS
def test_schedule_keeps_what_an_unwritten_refusal_left(rig, kind):
    rig.start(kind)
    rig.put(b"[]")
    (rig.folder / "job.json.tmp").mkdir()  # the refused record cannot be written
    rig.fire()
    assert rig.last.returncode == 1 and "could not write" in rig.last.stderr and not rig.path.exists()
    rig.s.schedule(rig.s.command_file(), rig.job_id, every=None if kind == "one-shot" else 15)
    job = rig.s.job(rig.job_id)
    assert job["status"] == "scheduled" and (Path(job["replaced"]) / "job.unusable.json").read_bytes() == b"[]"


@BOTH_KINDS
def test_a_unit_file_that_cannot_be_removed_does_not_stop_the_unload(rig, kind):
    rig.start(kind)
    path = unit_file(rig.s.env, rig.job_id)
    path.unlink()
    path.mkdir()
    rig.put(b"[]")
    rig.fire()
    assert rig.last.returncode == 1 and "Traceback" not in rig.last.stderr and rig.unloaded
    assert "could not remove" in rig.last.stderr and rig.s.job(rig.job_id)["status"] == "refused"


@pytest.mark.parametrize("what", ["a directory", "a FIFO"])
@BOTH_KINDS
def test_a_run_log_that_cannot_be_written_does_not_stop_the_refusal(rig, kind, what):
    rig.start(kind)
    path = rig.folder / "runs.jsonl"
    path.mkdir() if what == "a directory" else os.mkfifo(path)
    rig.put(b"[]")
    rig.fire()
    rig.assert_refused(NOT_OBJECT + AGAIN, firing=False)
    assert "could not record the refused firing" in rig.last.stderr


@BOTH_KINDS
def test_a_record_that_cannot_be_opened_is_refused(rig, kind):
    rig.start(kind)
    module, real = rig.module(), Path.read_text

    def read_text(self, *args, **kwargs):
        if self == rig.path:
            raise PermissionError(13, "Permission denied")
        return real(self, *args, **kwargs)

    with rig.monkeypatch.context() as patch:
        patch.setattr(Path, "read_text", read_text)
        rig.fire(in_process=True)
    assert module is rig.module()
    rig.assert_refused("the job record cannot be read" + AGAIN)


def test_a_record_that_cannot_be_set_aside_is_still_refused(rig):
    rig.start("recurring")
    rig.put(b"[]")
    module, real = rig.module(), os.replace

    def replace(src, dst):
        if "unusable" in str(dst):
            raise PermissionError(13, "Permission denied")
        return real(src, dst)

    with rig.monkeypatch.context() as patch:
        patch.setattr(module.os, "replace", replace)
        rig.fire(in_process=True)
    rig.assert_refused(NOT_OBJECT + AGAIN)
    assert "could not set the unusable job record aside" in rig.last.stderr


def test_a_one_shot_refused_twice_is_not_called_recurring(rig):
    rig.start("one-shot")
    for content in (b"[]", b"5"):
        rig.put(content)
        rig.fire()
    rig.assert_refused(NOT_OBJECT + AGAIN)
    assert "kind" not in rig.s.job(rig.job_id)


# --- 14: the lock is the one of the folder that is there ------------------------------------------


@BOTH_KINDS
def test_a_lock_taken_on_a_folder_moved_away_is_tried_again_on_the_new_one(rig, kind):
    rig.start(kind)
    lose(rig, "job over")
    module, held = rig.module(), []
    real = module.fcntl.flock

    def flock(fd, how):
        if not held:  # the file is open and not locked yet: schedule puts a new folder in its place
            held.append(None)
            held[0] = module.new_folder(rig.job_id)[0]
        return real(fd, how)

    rig.monkeypatch.setattr(module.fcntl, "flock", flock)
    fd, _ = module.acquire_lock(rig.folder)
    assert fd is None  # the new folder's lock is held; the archived file's own is no lock of this job
    module.release_lock(held[0])
    fd, _ = module.acquire_lock(rig.folder)
    assert fd is not None
    module.release_lock(fd)


@pytest.mark.parametrize("verb", ["cancel", "schedule"])
def test_a_folder_that_vanishes_under_the_lock_is_a_plain_error(rig, verb):
    rig.start("one-shot")
    lose(rig, "job over")
    module = rig.module()
    real = module.acquire_lock

    def acquire(folder):
        shutil.rmtree(folder, ignore_errors=True)
        return real(folder)

    rig.monkeypatch.setattr(module, "acquire_lock", acquire)
    with pytest.raises(module.ProviderError, match="being scheduled"):
        if verb == "schedule":
            module.new_folder(rig.job_id)
        else:
            module.cmd_cancel(SimpleNamespace(id=rig.job_id, confirmed=True, dry_run=False))


def test_an_edited_recurring_job_is_unloaded_under_the_lock(rig):
    rig.start("recurring")
    rig.edit(lambda d: d.update(cwd="/"))
    module = rig.module()
    real, free = module.unload, []

    def unload(*args, **kwargs):
        fd, _ = module.acquire_lock(rig.folder)
        free.append(fd is not None)
        return real(*args, **kwargs)

    rig.monkeypatch.setattr(module, "unload", unload)
    rig.fire(in_process=True)
    rig.assert_refused(CHANGED)
    assert free == [False]


@BOTH_KINDS
def test_schedule_unloads_what_is_left_and_checks_the_old_job_again(rig, kind):
    rig.start(kind)
    module = rig.module()
    before = rig.path.read_bytes()
    with pytest.raises(module.ProviderError, match="is scheduled; cancel it"):
        module.new_folder(rig.job_id)
    assert rig.path.read_bytes() == before and unit_file(rig.s.env, rig.job_id).exists()
    lose(rig, "job over")
    calls = rig.calls()
    fd, moved = module.new_folder(rig.job_id)
    module.release_lock(fd)
    assert rig.s.unload_word in rig.calls()[len(calls):] and not unit_file(rig.s.env, rig.job_id).exists()
    assert json.loads((Path(moved) / "job.json").read_text())["status"] == "failed"


def test_schedule_keeps_the_history_of_a_job_whose_record_was_lost(rig):
    rig.start("recurring")
    (rig.folder / "runs.jsonl").write_text("{}\n")
    lose(rig, "record lost")
    module = rig.module()
    fd, moved = module.new_folder(rig.job_id)
    module.release_lock(fd)
    assert (Path(moved) / "runs.jsonl").read_text() == "{}\n"


def test_a_new_folder_that_cannot_take_its_place_leaves_nothing(rig):
    rig.start("one-shot")
    lose(rig, "job over")
    module = rig.module()

    def rename(_src, _dst):
        raise OSError("Directory not empty")

    rig.monkeypatch.setattr(module.os, "rename", rename)
    with pytest.raises(module.ProviderError, match="could not create the folder"):
        module.new_folder(rig.job_id)
    assert not list(Path(rig.s.env["SCHEDULER_HOME"]).glob(".new-*"))


def test_a_job_folder_that_cannot_be_opened_is_a_plain_error(rig):
    rig.start("one-shot")
    shutil.rmtree(rig.folder)
    rig.folder.symlink_to(rig.folder)
    rig.args = with_runner_copy(rig.args, rig.copy_elsewhere())
    rig.fire()
    assert rig.last.returncode == 1 and "cannot be opened" in rig.last.stderr and "Traceback" not in rig.last.stderr


def test_a_finished_recurring_job_whose_lock_is_held_gets_no_firing_line(rig):
    rig.start("recurring")
    lose(rig, "job over")
    module = rig.module()
    fd, _ = module.acquire_lock(rig.folder)
    rig.fire()
    module.release_lock(fd)
    assert rig.last.returncode == 0 and not rig.firings() and not rig.s.marker.exists()
