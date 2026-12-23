#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Scheduler provider for macOS: run a command through launchd, once at a set time or every N minutes.

Sources (Apple documentation and manual pages, accessed 2026-09-26 and 2026-09-29):
- launchd.plist(5): StartCalendarInterval (Month, Day, Hour, Minute in local time; a
  missed interval while the computer sleeps fires once on wake), ProgramArguments,
  WorkingDirectory, EnvironmentVariables, StandardOutPath, StandardErrorPath.
- launchd.plist(5), man page dated 30 July 2019, read on macOS 27.0.1 on 2026-09-29:
  StartInterval starts the job every N seconds; a firing due while the system is asleep
  is missed, and a firing due while the job is still running is missed too. RunAtLoad
  defaults to false, so the first firing comes one interval after loading.
- launchctl(1): `bootstrap gui/<uid> <plist>` loads a user agent, `bootout gui/<uid>/<label>`
  unloads it and stops its processes.
- Creating Launch Daemons and Agents (Daemons and Services Programming Guide):
  https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/CreatingLaunchdJobs.html

What a job guarantees:
- Every file the command reads through its arguments is in the command file's "snapshot":
  an argument that names an existing file, bare or as --flag=/path (absolute or relative to
  cwd), and is not listed there makes the job refused. The files are copied into the job
  folder with their SHA-256 and the arguments are swapped for the copies, so switching
  branches or editing the originals cannot change what runs.
- The scheduled program (argv[0]) and this runner script are hashed too; the runner itself is
  copied into the job folder. launchd starts a fixed check held in the plist (LAUNCH_CHECK), which runs the
  copy only when its hash is the one in the plist's arguments, and otherwise records the job as refused.
- The hashes are fixed at approval: the dry run prints a digest of everything that will run,
  and the confirmed call must pass it back with --approved. At run time the copies, the
  program and the runner are hashed again and the command is refused if any differs.
  Every firing also recomputes the approval digest from job.json, exactly as the dry run
  computed it, and refuses when it differs from the recorded approved, when approved is
  missing, or when a copy is not where it was scheduled: a job record edited without a new digest never
  runs as it now reads. The digest is a hash, not a signature: anyone who can write the record can compute
  a new one. So the approved digest is also in the plist's ProgramArguments (run --approved), which launchd keeps in
  memory while the job is loaded, and a firing whose argument differs from the record, or is missing, is refused.
  What this does not stop is in the README.
- list, cancel, schedule and resolve never act on what a record they cannot use says: list shows the job as
  unreadable, cancel stops it under its own id, schedule and resolve refuse it.
- When UV_PYTHON names an absolute interpreter, the job records its real path and hash (part of the
  digest, checked at every firing) and the command starts with UV_PYTHON set to it, so every
  uv run in the job uses the interpreter that was approved.
- The command runs at most once: the runner takes run.lock, records the job as running, and
  removes its launchd agent afterwards. launchd fires a missed time on wake; a run later than
  the grace period is recorded as missed and does not run. A firing up to 26 hours early (the
  system time zone changed after scheduling; the plist holds local wall time) waits for the
  time and then runs; an earlier one is logged and leaves the job scheduled.
- A one-shot job always ends: the command runs in its own process group for at most
  timeout_minutes (10 when the command file gives none); its output is kept as bytes, whatever
  it printed (the last MiB of each stream); an error in the runner records the job as failed. A job left "running" by a
  runner that died is settled with cancel or resolve.
- A record the runner cannot use (missing, not JSON, not an object, too deep, not writable back, of an unknown
  kind or status, or one that changed kind while it was read) ends in a recorded refusal: the file is set
  aside under a job.unusable*.json name, never over an earlier one, and nothing of it is shown.
- Job folders are 0700 and the files written in them 0600 (copies 0400).

What a recurring job (--every) adds:
- Every firing re-verifies the job record's digest, the copies, the program and the runner; a mismatch records the
  firing as refused, marks the job refused and unloads it, so it stops firing.
- A firing while the previous one still runs records skipped-overlap and exits: run.lock in
  the job folder holds an flock and the holder's PID; the kernel drops the flock when the
  holder dies, so a lock left by a dead runner is stale and taken over. The command's process
  group is kept in run.group while it runs: a command that outlived a killed runner is found
  there, and the firing records skipped-overlap instead of starting it again.
- Each firing appends one line to runs.jsonl (started_at, ended_at, status, exit code,
  stdout and stderr tails of at most 4 kB each).
- The command runs in its own process group; past timeout_minutes the group is killed and
  the firing recorded as failed with reason timeout.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import plistlib
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

LABEL_PREFIX = "dev.openhora.scheduler."
EARLY_TOLERANCE = timedelta(minutes=5)
# A one-shot plist holds local wall time, so a change of the system time zone between scheduling and the slot
# fires the job early, by at most the widest gap between two time zones (UTC-12 to UTC+14): the runner waits.
EARLY_WAIT_LIMIT = timedelta(hours=26)
WAIT_STEP_SECONDS = 60  # the wall clock is read again after each step: a sleep may not count system sleep
DEFAULT_GRACE_MINUTES = 120
MAX_GRACE_MINUTES = 10080  # a week: a one-shot run may start at most this late
LAUNCHCTL_TIMEOUT_SECONDS = 30
NOTIFY_TIMEOUT_SECONDS = 10
ID_PATTERN = re.compile(r"[a-z0-9][a-z0-9.-]{0,62}")  # with fullmatch: "$" lets a final newline in
DIGEST_PATTERN = re.compile(r"[0-9a-f]{64}")
RUN_PATH = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
HISTORY = ".history"
GROUP_FILE = "run.group"  # the running command's process-group id, beside run.lock
UNUSABLE_FILE = "job.unusable.json"  # a record the runner could not use, kept as it was found beside the refusal
MAX_RECORD_DEPTH = 32  # a record schedule writes nests 3 levels; a deep one could not be written back
RECORD_MISSING = "the job record is missing; schedule it again through the dry run and the gate"
RECORD_MAX_BYTES = 4 * 1024 * 1024  # what the launch check reads of it too
RECORD_GONE = "the job record is missing"
UNUSABLE_NOTICE = ("This scheduled task did not run, because its saved data could not be read or was changed. "
                   "Schedule it again and approve it.")  # what a person is told: plain words, nothing of the record
JOB_STATUSES = ("scheduled", "running", "done", "failed", "refused", "missed", "cancelled")
# list's word for a job whose record a command cannot use; never written in a record, so not in JOB_STATUSES
UNREADABLE = "unreadable"
# what stop_for_certain says is wrong when the manager did not confirm, and how a unit that is an alias ends
NOT_CONFIRMED, ALIAS = "could not be stopped for certain", " is a link to another file"
EVERY_MIN_MINUTES, EVERY_MAX_MINUTES = 5, 1440
DEFAULT_TIMEOUT_MINUTES, MAX_TIMEOUT_MINUTES = 30, 240
PIN_WARNING = ("the interpreter of uv run inside this job is chosen by uv at each firing; "
               "set UV_PYTHON to an absolute interpreter path to pin it")
DEFAULT_ONE_SHOT_TIMEOUT_MINUTES = 10  # a one-shot command without timeout_minutes in its command file
CANCEL_WAIT_SECONDS = 15  # how long cancel waits for a stopped runner to record its own outcome
TIMEOUT_UNIT_SECONDS = 60  # seconds per timeout minute; tests shorten it in-process
KILL_GRACE_SECONDS = 5  # between SIGTERM and SIGKILL to the command's process group
TAIL_BYTES = 4096
RUNS_MAX_BYTES = 4 * 1024 * 1024  # runs.jsonl is rotated to runs.1.jsonl past this size
OUTPUT_MAX_BYTES = 1024 * 1024  # run.stdout.log, run.stderr.log and the service logs keep their last MiB
HISTORY_KEEP = 100  # .history/ keeps the 100 folders archived last

EXIT_OK, EXIT_SERVICE, EXIT_USAGE, EXIT_NOT_CONFIGURED = 0, 1, 2, 3
# The one key of a command's output the scheduler reads, for the job record and the notification: the
# address of a published post, under the name providers/CONTRACT.md gives it ("Verbs per class", the
# "Prints" column of publisher:<platform>). The scheduler depends on the contract's name, never on what one
# implementation happens to print; a test compares this constant with that column.
ADDRESS_KEY = "post_url"

HELP_EPILOG = """\
verbs:
  schedule  Run the command in --command-file once at --at, or every --every
            minutes (5 to 1440). Run it first with --dry-run: it prints the job
            and its "approved" digest. After the calling skill's gate, run it
            again with --confirmed --approved <digest>; it refuses when anything
            changed since the dry run.
  list      Print every job with its status (scheduled, running, done, failed,
            refused, missed, cancelled). A recurring job also shows every_minutes
            and last_run (its last firing: done, failed, refused, skipped-overlap).
            A job whose saved data cannot be used is listed as "unreadable".
  cancel    Unload a scheduled job, one-shot or recurring; needs --confirmed.
            A one-shot job caught while running is stopped and recorded as
            cancelled with "interrupted": its command may have acted.
            An unreadable job is stopped too: its file is kept (up to 10) and a new record says
            it is not known whether it ran. When the unload cannot be confirmed it says
            so: run cancel again.
  resolve   Settle a one-shot job left "running" by a runner that is gone (a
            crash, a power loss), after checking what its command did: --done
            or --failed, and --confirmed (or --dry-run). Refused while the
            runner still holds the job's lock, and for an unreadable job: cancel it.
  run       Internal: what launchd calls at the set time or at each interval,
            after checking the runner copy's hash, with --approved: the digest
            it was scheduled with.

command file (JSON):
  {
    "argv": ["uv", "run", "/abs/providers/publisher/linkedin.py", "publish", ...],
    "cwd": "/absolute/working/directory",
    "snapshot": ["/abs/providers/publisher/linkedin.py", "/abs/post.txt"],
    "outputs": ["/abs/result.json"],
    "grace_minutes": 120
  }
  With --at, "grace_minutes" (default 120, 0 to 10080: a week) is how late the
  run may start; a later firing is recorded as missed and runs nothing.
  With --every, "grace_minutes" is refused and "timeout_minutes" (default 30,
  1 to 240) bounds each firing: past it the command's process group is killed
  and the firing is recorded as failed with reason timeout.
  With --at, "timeout_minutes" is optional (default 10, 1 to 240) and bounds the
  one run the same way: past it the command's whole process group is killed,
  the job is recorded as failed with reason timeout, and what the command had
  printed is kept in run.stdout.log and run.stderr.log. Give a command that
  needs longer its own timeout_minutes; it is part of the approved digest.
  "snapshot" is required. Every argv entry after argv[0] that names an existing
  file, bare or as --flag=<path>, absolute or relative to cwd, must be listed in
  it (as an absolute path) and is replaced by the job's copy of that file; a file
  argument left out makes the job refused, and so does a file named in another
  spelling (-f<path>, key=<path>, a list joined by ',', ':' or ';'), which the
  scheduler cannot swap for a copy. "outputs" (optional) lists absolute
  paths the command writes and does not read; they are exempt. argv[0] is resolved to an absolute
  path at schedule time and hashed. Directories are not snapshotted: files the
  command reads from cwd or from a directory argument are not verified.

environment variables:
  SCHEDULER_HOME        job folders. Default: ~/Library/Application Support/openhora/scheduler
  SCHEDULER_AGENTS_DIR  where plists go. Default: ~/Library/LaunchAgents
  SCHEDULER_TEST        1 enables test mode; required for SCHEDULER_LAUNCHCTL.
  SCHEDULER_LAUNCHCTL   tests only (with SCHEDULER_TEST=1): replaces /bin/launchctl.
  SCHEDULER_NOTIFY      0 disables the macOS notification after a run.

output: JSON on stdout; diagnostics on stderr.
exit codes: 0 success, 1 provider error, 2 usage error, 3 not configured.

The computer must be on, awake and logged in at the set time (a user agent runs in the
login session). A time missed while asleep runs on wake, within the grace period.
A recurring job's first firing comes one interval after loading; per launchd.plist(5), an
interval firing due while the Mac sleeps, or while the previous firing runs, is missed.

examples:
  python3 providers/scheduler/launchd.py --check
  python3 providers/scheduler/launchd.py schedule --id launch-post \\
      --at 2026-09-29T09:00:00-03:00 --command-file job.json --dry-run
  python3 providers/scheduler/launchd.py schedule --id launch-post \\
      --at 2026-09-29T09:00:00-03:00 --command-file job.json --confirmed --approved <digest>
  python3 providers/scheduler/launchd.py schedule --id social-tick --every 15 \
      --command-file tick.json --dry-run
  python3 providers/scheduler/launchd.py list
  python3 providers/scheduler/launchd.py cancel --id launch-post --confirmed
"""


class ProviderError(Exception):
    def __init__(self, message: str, code: int = EXIT_SERVICE):
        super().__init__(message)
        self.code = code


def log(message: str) -> None:
    try:
        print(message, file=sys.stderr)
    except OSError:  # a full disk must not stop a refusal or an unload
        pass


def now() -> datetime:
    return datetime.now(timezone.utc)


def parse_iso(value: str) -> datetime:
    raw = value.strip()
    if raw.endswith(("Z", "z")):
        raw = raw[:-1] + "+00:00"
    parsed = datetime.fromisoformat(raw)
    if parsed.tzinfo is None:
        raise ValueError(f"{value!r} has no offset: write it as 2026-09-29T09:00:00-03:00 or with Z")
    return parsed


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def home() -> Path:
    override = os.environ.get("SCHEDULER_HOME")
    if override:
        return Path(override).expanduser()
    return Path.home() / "Library" / "Application Support" / "openhora" / "scheduler"


def agents_dir() -> Path:
    override = os.environ.get("SCHEDULER_AGENTS_DIR")
    return Path(override).expanduser() if override else Path.home() / "Library" / "LaunchAgents"


def test_mode() -> bool:
    return os.environ.get("SCHEDULER_TEST") == "1"


def launchctl() -> str:
    override = os.environ.get("SCHEDULER_LAUNCHCTL")
    if override:
        if not test_mode():
            raise ProviderError("SCHEDULER_LAUNCHCTL is for tests only and needs SCHEDULER_TEST=1", EXIT_USAGE)
        return override
    return "/bin/launchctl"


def run_launchctl(*args: str) -> subprocess.CompletedProcess | None:
    """Run launchctl with a timeout; None when it timed out or could not be started."""
    try:
        return subprocess.run([launchctl(), *args], capture_output=True, text=True, errors="replace",
                              timeout=LAUNCHCTL_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        log(f"launchctl {args[0]} timed out after {LAUNCHCTL_TIMEOUT_SECONDS} s")
        return None
    except OSError as exc:
        log(f"launchctl {args[0]} could not be started: {type(exc).__name__}")
        return None


def domain() -> str:
    return f"gui/{os.getuid()}"


def label(job_id: str) -> str:
    return LABEL_PREFIX + job_id


def plist_path(job_id: str) -> Path:
    return agents_dir() / f"{label(job_id)}.plist"


def job_dir(job_id: str) -> Path:
    return home() / job_id


def private_dir(path: Path) -> None:
    """Create path (and missing parents) as 0700 and make sure path itself is 0700."""
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path, 0o700)


def write_private(path: Path, data: bytes) -> None:
    """Write data to path atomically, readable by the owner only."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.unlink(missing_ok=True)  # removes a link or a pipe that is there, never what it leads to
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def cut_note(cut: int) -> bytes:
    """The first line of an output file that was cut to its last OUTPUT_MAX_BYTES."""
    return f"[{cut} earlier bytes were cut: only the last {OUTPUT_MAX_BYTES} are kept]\n".encode("ascii")


def keep_tail(data: bytes) -> bytes:
    """data, or its last OUTPUT_MAX_BYTES after a line that says how much was cut."""
    if len(data) <= OUTPUT_MAX_BYTES:
        return data
    return cut_note(len(data) - OUTPUT_MAX_BYTES) + data[-OUTPUT_MAX_BYTES:]


def trim_in_place(path: Path) -> None:
    """Cut a log the service appends to down to its last OUTPUT_MAX_BYTES.

    The file is rewritten in place, not replaced: the service opened it in append mode for the running process,
    and that descriptor goes on writing at the new end."""
    try:
        with path.open("r+b") as fh:
            size = fh.seek(0, os.SEEK_END)
            if size <= OUTPUT_MAX_BYTES:
                return
            fh.seek(size - OUTPUT_MAX_BYTES)
            kept = fh.read(OUTPUT_MAX_BYTES)
            fh.seek(0)
            fh.write(cut_note(size - OUTPUT_MAX_BYTES) + kept)
            fh.truncate()
    except OSError as exc:
        log(f"could not cut {path}: {exc}")


def record_bytes(job: dict) -> bytes:
    return (json.dumps(job, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def write_job(job: dict) -> None:
    write_private(job_dir(job["id"]) / "job.json", record_bytes(job))


def record_problem(record) -> str | None:
    """Why the runner cannot use a parsed job record, or None. The text is fixed: no value of the record is in it."""
    again = "; schedule it again through the dry run and the gate"
    if not isinstance(record, dict):
        return "the job record is not a JSON object" + again
    unwritable = "the job record holds a value that cannot be written back" + again
    level, depth = [record], 0
    while level:  # level by level: a deep record must not exhaust the stack here
        depth += 1
        if depth > MAX_RECORD_DEPTH:
            return unwritable
        level = [child for item in level for child in (item.values() if isinstance(item, dict) else item)
                 if isinstance(child, (dict, list))]
    try:
        record_bytes(record)
    except ValueError:  # a lone surrogate reads and does not encode
        return unwritable
    if "kind" in record and record["kind"] != "recurring":  # a one-shot record has none, and it is not in its digest
        return "the job record holds a kind the scheduler does not know" + again
    if record.get("status") not in JOB_STATUSES:
        return "the job record holds no status the scheduler knows" + again
    return None


def kept_unusable(folder: Path) -> bool:
    """Whether the folder keeps a record an earlier firing could not use (set_aside)."""
    return any(folder.glob(UNUSABLE_FILE.replace(".json", "*.json")))


def load_record(job_id: str) -> tuple[object, str | None]:
    """job.json as it parses and why the runner cannot use it, or None; the record is None when it was not parsed."""
    again = "; schedule it again through the dry run and the gate"
    path = job_dir(job_id) / "job.json"
    record = None
    try:
        if not path.is_file():
            problem = RECORD_MISSING
        else:
            record = json.loads(path.read_text(encoding="utf-8"))
            problem = record_problem(record)
    except OSError:
        problem = "the job record cannot be read" + again
    except (ValueError, RecursionError):
        problem = "the job record is not valid JSON" + again
    return record, problem


def read_record(job_id: str) -> tuple[dict, str | None]:
    """The job record the runner acts on and None, or a blank record (its id, and its kind when that reads as
    recurring) and why the record cannot be used."""
    record, problem = load_record(job_id)
    if problem:
        blank = {"id": job_id}
        if isinstance(record, dict) and record.get("kind") == "recurring":
            blank["kind"] = "recurring"
        return blank, problem
    if record.get("id") != job_id:  # a record that names another job was edited or copied: it fails the digest check
        record["approved"] = "0" * 64
    record["id"] = job_id  # the id the unit names is the anchor: nothing reads, locks or writes another folder
    return record, None


def reread_record(job: dict, problem: str | None) -> tuple[dict, str | None]:
    """Read the record again, under run.lock; job and problem are the first read's. The record returned is the one
    to act on. A recorded outcome is returned as it is, whatever the first read was: it is never written over."""
    again, changed = read_record(job["id"])
    if changed is None and again["status"] != "scheduled":
        return again, None
    if changed is None and problem == RECORD_MISSING:  # schedule wrote it since: that job is not this firing's
        raise ProviderError(f"job {job['id']!r} was scheduled while this firing started; nothing to run", EXIT_USAGE)
    kinds = (job.get("kind"), again.get("kind"))
    found = changed or problem
    if not found and kinds[0] != kinds[1]:
        found = ("the job record changed while the runner was reading it"
                 "; schedule it again through the dry run and the gate")
    if found and "recurring" in kinds:
        again["kind"] = "recurring"
    return again, found


def python_for_launchd() -> str:
    # The system interpreter survives cache cleaning and version-manager changes.
    return "/usr/bin/python3" if Path("/usr/bin/python3").exists() else sys.executable


def validate_id(job_id: str) -> str:
    if not ID_PATTERN.fullmatch(job_id or ""):
        raise ProviderError("--id must be lowercase letters, digits, dots and hyphens (at most 63)", EXIT_USAGE)
    return job_id


def load_command_file(path_arg: str, recurring: bool = False) -> dict:
    path = Path(path_arg)
    if not path.is_file():
        raise ProviderError(f"--command-file not found: {path}", EXIT_USAGE)
    try:
        spec = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        raise ProviderError("--command-file is not valid JSON", EXIT_USAGE)
    argv = spec.get("argv")
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
        raise ProviderError("the command file needs argv: a non-empty list of strings", EXIT_USAGE)
    cwd = spec.get("cwd")
    if not cwd or not Path(cwd).is_absolute() or not Path(cwd).is_dir():
        raise ProviderError("the command file needs cwd: an existing absolute directory", EXIT_USAGE)
    if "snapshot" not in spec:
        raise ProviderError("the command file needs snapshot: the list of files the command reads "
                            "([] only when no argument names a file)", EXIT_USAGE)
    snapshot = spec["snapshot"]
    if not isinstance(snapshot, list) or not all(isinstance(s, str) for s in snapshot):
        raise ProviderError("snapshot must be a list of absolute file paths", EXIT_USAGE)
    for item in snapshot:
        if not Path(item).is_absolute() or not Path(item).is_file():
            raise ProviderError(f"snapshot entries must be existing absolute files: {item}", EXIT_USAGE)
    outputs = spec.get("outputs", [])
    if not isinstance(outputs, list) or not all(isinstance(o, str) and Path(o).is_absolute() for o in outputs):
        raise ProviderError("outputs must be a list of absolute paths", EXIT_USAGE)
    names = [Path(item).name for item in snapshot]
    if len(set(names)) != len(names):
        raise ProviderError("snapshot files must have distinct names", EXIT_USAGE)
    if recurring:
        if "grace_minutes" in spec:
            raise ProviderError("grace_minutes applies to --at only; a recurring job uses timeout_minutes", EXIT_USAGE)
        timeout = spec.get("timeout_minutes", DEFAULT_TIMEOUT_MINUTES)
        if isinstance(timeout, bool) or not isinstance(timeout, int) or not 1 <= timeout <= MAX_TIMEOUT_MINUTES:
            raise ProviderError(f"timeout_minutes must be an integer from 1 to {MAX_TIMEOUT_MINUTES}", EXIT_USAGE)
        return {"argv": argv, "cwd": cwd, "snapshot": snapshot, "outputs": outputs, "timeout_minutes": timeout}
    grace = spec.get("grace_minutes", DEFAULT_GRACE_MINUTES)
    if isinstance(grace, bool) or not isinstance(grace, int) or not 0 <= grace <= MAX_GRACE_MINUTES:
        raise ProviderError(f"grace_minutes must be an integer from 0 to {MAX_GRACE_MINUTES} (a week)", EXIT_USAGE)
    out = {"argv": argv, "cwd": cwd, "snapshot": snapshot, "outputs": outputs, "grace_minutes": grace}
    if "timeout_minutes" in spec:
        # Optional for --at: without it the command gets DEFAULT_ONE_SHOT_TIMEOUT_MINUTES, and the job and its
        # digest are what they always were.
        timeout = spec["timeout_minutes"]
        if isinstance(timeout, bool) or not isinstance(timeout, int) or not 1 <= timeout <= MAX_TIMEOUT_MINUTES:
            raise ProviderError(f"timeout_minutes must be an integer from 1 to {MAX_TIMEOUT_MINUTES}", EXIT_USAGE)
        out["timeout_minutes"] = timeout
    return out


def resolve_program(program: str, cwd: str) -> str:
    if os.path.isabs(program):
        found = program
    elif os.sep in program:
        found = str(Path(cwd) / program)
    else:
        found = shutil.which(program, path=os.environ.get("PATH", "") + os.pathsep + RUN_PATH)
        if not found:
            raise ProviderError(f"argv[0] {program!r} not found on PATH", EXIT_USAGE)
    resolved = Path(found).resolve()
    if not resolved.is_file():
        raise ProviderError(f"argv[0] {program!r} is not a file", EXIT_USAGE)
    return str(resolved)


def split_argument(arg: str) -> tuple[str, str]:
    """Split '--flag=value' into ('--flag=', 'value'); any other argument into ('', arg)."""
    if arg.startswith("-") and "=" in arg:
        flag, value = arg.split("=", 1)
        return flag + "=", value
    return "", arg


def argument_file(value: str, cwd: str) -> Path | None:
    """The resolved file an argument value names, or None when it names no existing file."""
    if not value:
        return None
    path = Path(value) if os.path.isabs(value) else Path(cwd) / value
    try:
        return path.resolve() if path.is_file() else None
    except OSError:
        return None


def unverified_file(arg: str, cwd: str) -> Path | None:
    """A file an argument names in a spelling this provider does not understand, or None.

    Two spellings are understood, and swapped for the verified copy: the argument is the path, or it is
    '--flag=<path>'. A path glued to a short flag ('-f/abs/file'), a 'key=<path>' pair, and a list of paths
    joined by ',', ':' or ';' would reach the command as written: the job would read the live file at its
    slot, which nobody approved. A piece counts when it is the absolute path of an existing file; relative
    pieces count only when every piece of the argument is an existing file (a list of files), so that a
    sentence which happens to hold a file's name is not taken for one."""
    prefix, value = split_argument(arg)
    if not prefix and arg.startswith("-") and not arg.startswith("--") and len(arg) > 2:
        glued = argument_file(arg[2:], cwd)
        if glued is not None:
            return glued
    if not any(sep in value for sep in "=,:;"):
        return None
    pieces = [piece for piece in value.replace("=", ",").replace(":", ",").replace(";", ",").split(",") if piece]
    found = [argument_file(piece, cwd) for piece in pieces]
    for piece, target in zip(pieces, found):
        if target is not None and os.path.isabs(piece):
            return target
    if len(pieces) > 1 and all(target is not None for target in found):
        return found[0]
    return None


def snapshot_argv(argv: list[str], cwd: str, copies: dict[Path, str], outputs: set[Path]) -> list[str]:
    """Swap every file argument for its copy; refuse a file argument that has no copy, and one in a
    spelling that cannot be swapped."""
    out = []
    for arg in argv:
        prefix, value = split_argument(arg)
        target = argument_file(value, cwd)
        if target is None:
            hidden = unverified_file(arg, cwd)
            if hidden is not None:
                raise ProviderError(
                    f"the argument {arg!r} names the file {hidden} in a spelling the scheduler cannot verify; "
                    "pass a file as an argument of its own or as --flag=<path>, and list it in the command "
                    "file's snapshot", EXIT_USAGE)
        if target is None or (target in outputs and target not in copies):
            out.append(arg)
            continue
        if target not in copies:
            raise ProviderError(
                f"the argument {arg!r} names the file {target}, which is not in the command file's "
                "snapshot; add it so the job runs on a verified copy", EXIT_USAGE)
        out.append(prefix + copies[target])
    return out


def pinned_python() -> dict | None:
    """The interpreter UV_PYTHON names, when it is an absolute path to an executable file: {path, sha256} of the real
    binary (a link that uv repoints on an upgrade is resolved now). Otherwise None: nothing is pinned."""
    value = os.environ.get("UV_PYTHON", "")
    if not os.path.isabs(value) or not os.path.isfile(value) or not os.access(value, os.R_OK | os.X_OK):
        return None
    real = os.path.realpath(value)
    try:
        return {"path": real, "sha256": sha256(Path(real))}
    except OSError:  # a link whose target cannot be read: nothing to hash, nothing pinned
        return None


def approval_digest(job: dict) -> str:
    """SHA-256 over everything that decides what runs; printed by the dry run, checked on --confirmed."""
    if job.get("kind") == "recurring":
        keys = ("id", "kind", "every_minutes", "timeout_minutes", "argv", "cwd", "outputs", "program")
    else:
        keys = ("id", "at", "grace_minutes", "argv", "cwd", "outputs", "program")
        if "timeout_minutes" in job:  # only when the command file sets it: other one-shot digests are unchanged
            keys += ("timeout_minutes",)
    if "python" in job:  # only a job scheduled with UV_PYTHON set: every other digest is unchanged
        keys += ("python",)
    fields = {key: job[key] for key in keys}
    fields["files"] = {source: entry["sha256"] for source, entry in job["files"].items()}
    fields["runner"] = job["runner"]["sha256"]
    blob = json.dumps(fields, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def plan_job(job_id: str, at: datetime | None, spec: dict, every: int | None = None) -> dict:
    """The job as it will run, hashed from the current files; nothing is written.

    A one-shot job (at) keeps the fields it always had; a recurring job (every) has kind,
    every_minutes and timeout_minutes instead of at, at_local and grace_minutes.
    """
    folder = job_dir(job_id)
    files, copies = {}, {}
    for source in spec["snapshot"]:
        copy = folder / "files" / Path(source).name
        files[source] = {"copy": str(copy), "sha256": sha256(Path(source)), "bytes": Path(source).stat().st_size}
        copies[Path(source).resolve()] = str(copy)
    program = resolve_program(spec["argv"][0], spec["cwd"])
    outputs = {Path(o).resolve() for o in spec["outputs"]}
    argv = [program] + snapshot_argv(spec["argv"][1:], spec["cwd"], copies, outputs)
    runner = Path(__file__).resolve()
    job = {"id": job_id, "label": label(job_id)}
    if every is None:
        job.update({"at": iso(at), "at_local": at.astimezone().isoformat(), "grace_minutes": spec["grace_minutes"]})
        if "timeout_minutes" in spec:
            job["timeout_minutes"] = spec["timeout_minutes"]
    else:
        job.update({"kind": "recurring", "every_minutes": every, "timeout_minutes": spec["timeout_minutes"]})
    job.update({
        "argv": argv,
        "cwd": spec["cwd"],
        "files": files,
        "outputs": spec["outputs"],
        "program": {"path": program, "sha256": sha256(Path(program))},
        "runner": {"source": str(runner), "copy": str(folder / "runner" / runner.name), "sha256": sha256(runner)},
        "status": "scheduled",
    })
    pin = pinned_python()
    if pin:
        job["python"] = pin
    job["approved"] = approval_digest(job)
    return job


# What the service starts, in front of the runner: a fixed program held by the unit itself, not by the job folder. It reads
# the runner copy once, compares its hash with the one in the unit's arguments and runs those very bytes; otherwise it
# records the refusal without running, importing or showing anything of the job folder. Python starts it with
# CHECK_FLAGS: -I (no PYTHON* variable, no user site, no module from the script's or the current folder) and -S (no
# site: no .pth file, no sitecustomize). Printable ASCII with no backslash, double quote, % or $: it is quoted into a unit.
CHECK_FLAGS = ("-I", "-S")
# Python 3.11 and later read these two even with -I, and take the standard library from the folder they lead to. That is
# before the check's first line, so the unit sets them empty: its environment wins over the user's service environment.
CHECK_ENVIRONMENT = {"PYTHONEXECUTABLE": "", "__PYVENV_LAUNCHER__": ""}
CHECK_START = '''\
# openhora: runs a scheduled job only when the copy of its runner is the approved one, and refuses the job otherwise.
import os
# hashlib loads OpenSSL, which loads the libraries its settings file names: the environment must not choose that file.
held = {name: os.environ.pop(name) for name in list(os.environ) if name.startswith('OPENSSL_')}
for name in ('PYTHONEXECUTABLE', '__PYVENV_LAUNCHER__'):  # the unit sets them empty: that is for this start only
    os.environ.pop(name, None)
import fcntl, hashlib, json, stat, subprocess, sys
from datetime import datetime, timezone

expected, manager, copy = sys.argv[1:4]
sys.argv = sys.argv[3:]
job_id = sys.argv[3]
folder = os.path.dirname(os.path.dirname(copy))
LIMIT = 4 * 1024 * 1024
NOTICE = ('This scheduled task did not run, because its saved files are not the ones that were approved. '
          'Schedule it again and approve it.')
REASON = 'the runner copy is not the one that was scheduled'


def say(text):
    try:
        print('job ' + job_id + ': ' + text, file=sys.stderr)
    except OSError:  # a full disk must not stop the refusal
        pass


def read(name):
    handle = os.open(name, os.O_RDONLY | os.O_NONBLOCK, dir_fd=opened)
    with os.fdopen(handle, 'rb') as file:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            raise OSError('not a regular file')
        data = file.read(LIMIT)
        if data is None:
            raise OSError('no data')
        return data


def put(name, data, how):
    handle = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK | how, 0o600, dir_fd=opened)
    try:
        if os.write(handle, data) != len(data):
            raise OSError('not all of it could be written')
    finally:
        os.close(handle)


def call(*command):
    try:
        subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as error:
        say(command[0] + ' failed: ' + type(error).__name__)


def remove(path):
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
    except OSError as error:
        say('could not remove ' + path + ': ' + str(error))


try:
    opened = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)  # a link would lead to another job
except OSError as error:
    say('its folder cannot be opened, so nothing was run: ' + str(error))
    sys.exit(2)
try:
    beside = os.open('runner', os.O_RDONLY | os.O_DIRECTORY, dir_fd=opened)
    added = [name for name in os.listdir(beside) if name != os.path.basename(copy) and not name.startswith('.')]
    os.close(beside)
    code = read(os.path.relpath(copy, folder))
except OSError:
    added, code = [], b''
approved = hashlib.sha256(code).hexdigest() == expected
if approved and added:  # it would not be imported (-I), but somebody put it there after the approval
    REASON = 'another file was put beside the runner copy'
REASON += '; schedule it again through the dry run and the gate'
if approved and not added:
    os.close(opened)
    os.environ.update(held)  # OpenSSL is loaded: the job's command gets the environment it always had
    # security-scan: allow dynamic-eval -- the bytes whose hash was just compared with the approved one, never read again
    exec(compile(code, copy, 'exec', dont_inherit=True), {'__name__': '__main__', '__file__': copy})
    sys.exit(0)

os.umask(0o077)
try:
    lock = os.open('run.lock', os.O_RDWR | os.O_CREAT | os.O_NONBLOCK | os.O_NOFOLLOW, 0o600, dir_fd=opened)
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    say('its runner files changed, and another process holds the job: nothing was run or recorded')
    sys.exit(1)
except OSError as error:
    say('its lock cannot be taken: ' + str(error))
try:
    same = os.path.samestat(os.fstat(opened), os.stat(folder))
except OSError:
    same = False
if not same:
    say('it was scheduled again while this firing started: nothing was run or recorded')
    sys.exit(1)
try:
    found = json.loads(read('job.json').decode('utf-8'), parse_int=str)
except (OSError, ValueError, RecursionError):
    found = None
if not isinstance(found, dict):
    found = {}
settled = found.get('status') in ('running', 'done', 'failed', 'refused', 'missed', 'cancelled')
if settled:
    say('its runner files changed, and its outcome is already recorded: nothing was run')
else:
    stamp = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    record = {'id': job_id, 'status': 'refused', 'reason': REASON, 'finished_at': stamp}
    if found.get('kind') == 'recurring':
        record['kind'] = 'recurring'
    firing = {'started_at': stamp, 'ended_at': stamp, 'status': 'refused', 'exit_code': None, 'reason': REASON}
    fresh = 'job.json.refused-' + os.urandom(8).hex()
    try:  # the new record is on the disk before the old one is moved: a full disk loses neither
        put(fresh, (json.dumps(record, indent=2) + os.linesep).encode('ascii'), os.O_EXCL)
        kept = os.listdir(opened)
        names = ['job.unusable.json'] + ['job.unusable-' + str(n) + '.json' for n in range(2, 11)]
        free = [name for name in names if name not in kept]
        if free and 'job.json' in kept:
            os.replace('job.json', free[0], src_dir_fd=opened, dst_dir_fd=opened)
        os.replace(fresh, 'job.json', src_dir_fd=opened, dst_dir_fd=opened)
    except OSError as error:
        say('could not write its record: ' + str(error))
        try:
            os.unlink(fresh, dir_fd=opened)
        except OSError:
            pass
    try:
        put('runs.jsonl', (json.dumps(firing) + os.linesep).encode('ascii'), os.O_APPEND)
    except OSError as error:
        say('could not record the refused firing: ' + str(error))
    say('refused (' + REASON + ')')
tell = not settled and os.environ.get('SCHEDULER_NOTIFY', '1') != '0'
title = 'openhora: ' + job_id + ' refused'
'''

CHECK_UNLOAD = '''\
if tell:
    call('/usr/bin/osascript', '-e',
         'display notification ' + json.dumps(NOTICE) + ' with title ' + json.dumps(title))
label = 'dev.openhora.scheduler.' + job_id
remove(os.path.join(os.environ['SCHEDULER_AGENTS_DIR'], label + '.plist'))
call(manager, 'bootout', 'gui/' + str(os.getuid()) + '/' + label)
sys.exit(1)
'''
LAUNCH_CHECK = CHECK_START + CHECK_UNLOAD


def check_command(python: str, manager: str, job: dict) -> list:
    """The argument list the service holds: LAUNCH_CHECK, what it compares the runner copy with, then the runner's own."""
    return [python, *CHECK_FLAGS, "-c", LAUNCH_CHECK, job["runner"]["sha256"], manager, job["runner"]["copy"],
            "run", "--id", job["id"], "--approved", job["approved"]]


def build_plist(job: dict) -> dict:
    folder = job_dir(job["id"])
    if job.get("kind") == "recurring":
        # launchd.plist(5): StartInterval starts the job every N seconds.
        start = {"StartInterval": job["every_minutes"] * 60}
    else:
        local = parse_iso(job["at"]).astimezone()
        start = {"StartCalendarInterval": {
            "Month": local.month, "Day": local.day, "Hour": local.hour, "Minute": local.minute,
        }}
    return {
        "Label": label(job["id"]),
        "ProgramArguments": check_command(python_for_launchd(), launchctl(), job),
        **start,
        "EnvironmentVariables": {
            "PATH": RUN_PATH,
            "SCHEDULER_HOME": str(home()),
            "SCHEDULER_AGENTS_DIR": str(agents_dir()),
            # The tests' seam stays shut: with it, an override in the user's own service environment would make the
            # approved runner start another program.
            "SCHEDULER_TEST": "0",
            **CHECK_ENVIRONMENT,
        },
        "StandardOutPath": str(folder / "launchd.out.log"),
        "StandardErrorPath": str(folder / "launchd.err.log"),
    }


def archive_finished(job_id: str, existing: dict) -> str:
    """Move a finished job's folder to <home>/.history/ so the id can be scheduled again; keep HISTORY_KEEP there."""
    times = (existing.get("finished_at"), existing.get("created_at"), iso(now()))  # a record may hold anything there
    stamp = next(filter(None, (re.sub(r"[^0-9A-Za-z]", "", t)[:40] for t in times if isinstance(t, str))))
    target = home() / HISTORY / f"{job_id}-{stamp}"
    n = 1
    while target.exists():
        n += 1
        target = home() / HISTORY / f"{job_id}-{stamp}-{n}"
    private_dir(target.parent)
    os.replace(job_dir(job_id), target)
    os.utime(target)  # the time it was archived: the newest HISTORY_KEEP folders are kept
    folders = sorted((p for p in target.parent.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime_ns)
    for old in folders[:-HISTORY_KEEP]:
        shutil.rmtree(old, ignore_errors=True)
    return str(target)


def copy_verified(source: str, copy: Path, expected: str, mode: int) -> None:
    shutil.copyfile(source, copy)
    os.chmod(copy, mode)
    if sha256(copy) != expected:
        raise ProviderError(f"{source} changed after the dry run: its copy does not match the approved hash")


# --- verbs ---------------------------------------------------------------------


def job_record(job_id: str) -> tuple[dict | None, str | None]:
    """What list, cancel, schedule and resolve see of a job: (record, None); (a blank record, why they cannot use
    it); or (None, None) when there is no job. The problem is fixed text: no value of the record is in it."""
    folder, blank = job_dir(job_id), {"id": job_id}
    try:
        mode = os.lstat(folder).st_mode
    except (FileNotFoundError, NotADirectoryError):
        return None, None
    except OSError as exc:  # looking up an entry fails for the jobs folder, never for the job
        raise ProviderError(f"the jobs folder {home()} cannot be read: {exc.strerror or type(exc).__name__}")
    if stat.S_ISLNK(mode):
        return (None, None) if os.path.isfile(folder) else (blank, "the job folder is a link")
    if not stat.S_ISDIR(mode):
        return None, None
    try:
        found = os.lstat(folder / "job.json")
        if stat.S_ISLNK(found.st_mode):
            return blank, "the job record is a link"
        if not stat.S_ISREG(found.st_mode):
            return blank, "the job record is not a plain file"
        if found.st_size > RECORD_MAX_BYTES:
            return blank, "the job record is too large"
    except FileNotFoundError:  # it held a job when something is left of one; else a schedule is making the folder
        held = unit_left(job_id) or kept_unusable(folder) or os.path.lexists(runs_path(folder))
        return (blank, RECORD_GONE) if held else (None, None)
    except OSError:
        return blank, "the job record cannot be read"
    record, problem = load_record(job_id)
    if problem:
        problem = problem.split(";")[0]
    elif record.get("id") != job_id:
        problem = "the job record names another job"
    if not problem:
        return record, None
    if isinstance(record, dict) and record.get("kind") == "recurring":
        blank["kind"] = "recurring"
    return blank, problem


def job_or_error(job_id: str) -> tuple[dict, str | None]:
    job, problem = job_record(job_id)
    if job is None:
        raise ProviderError(f"no job with id {job_id!r}", EXIT_USAGE)
    return job, problem


def unreadable_reason(job_id: str) -> str:
    return ("The saved data of this job cannot be used, so it is not known whether it ran. Stop it with "
            f"`cancel --id {job_id} --confirmed`, check what it did, then schedule it again.")


def unreadable_entry(blank: dict, problem: str) -> dict:
    return {**blank, "status": UNREADABLE, "record_problem": problem, "reason": unreadable_reason(blank["id"])}


def misnamed_entry(name: str) -> dict:
    """list's entry for a folder that holds a job.json under a name that is no job id: it may hold anything."""
    shown = "".join(c if c.isprintable() else "?" for c in name)
    # The path a person can match: what cannot be printed is written as its escape.
    there = "".join(c if c.isprintable() else repr(c)[1:-1] for c in str(home() / name))
    problem = "the folder's name is not a job id"
    log(f"job {shown} is unreadable: {problem}")
    return {"id": shown, "status": UNREADABLE, "record_problem": problem,
            "reason": f"This folder is not named like a job. Move {there} out of the jobs folder."}


class FolderProblem(ProviderError):
    """A job folder or its run.lock that a command cannot use."""


def cannot_change(job_id: str, why: FolderProblem) -> ProviderError:
    return ProviderError(f"job {job_id!r} cannot be changed: {why}. Stop it with `cancel --id {job_id} --confirmed`, "
                         f"then move {job_dir(job_id)} away")


def command_lock(folder: Path, seconds: float = 0.0) -> int | None:
    """wait_for_lock for a command: it follows no link, and a folder or run.lock it cannot use is a FolderProblem."""
    try:
        if stat.S_ISLNK(os.lstat(folder).st_mode):
            raise FolderProblem("the job folder is a link")
        lock = folder / "run.lock"
        if os.path.lexists(lock) and not stat.S_ISREG(os.lstat(lock).st_mode):
            raise FolderProblem("run.lock is not a plain file")
        return wait_for_lock(folder, seconds)
    except OSError as exc:
        raise FolderProblem(exc.strerror or type(exc).__name__)


def cancel_unusable(job: dict, named: dict, problem: str) -> dict:
    """Cancel a job whose record a command cannot use; call with run.lock held, once the job is unloaded.

    The bad file is set aside and a new record takes its place; of job only id and kind are used."""
    set_aside(job_dir(job["id"]))
    record = {"id": job["id"], **named}
    if job.get("kind") == "recurring":
        record["kind"] = "recurring"
    record.update(status="cancelled", record_problem=problem, finished_at=iso(now()),
                  reason="the saved data of this job could not be used, so it is not known whether it ran; check what "
                         "it did before you schedule it again")
    write_job(record)
    return record


def not_saved(job_id: str, wrong: str) -> ProviderError:
    """cancel's error when stop_for_certain did not finish and no record was written."""
    if wrong == NOT_CONFIRMED:
        return ProviderError(f"job {job_id!r} {wrong}, so nothing was saved. Run cancel again; "
                             "if it says the same, run --check, which says what is wrong with the service")
    how = "was not stopped:" if wrong.endswith(ALIAS) else "was stopped, but"
    return ProviderError(f"job {job_id!r} {how} {wrong}, so nothing was saved. Remove it, then run cancel again")


def finished_job(job_id: str) -> dict | None:
    """The record of the finished job that holds this id, or None; refuse an id whose job is scheduled, running or
    unreadable. A record that is gone does not stop schedule."""
    folder = job_dir(job_id)  # a file or a pipe there, or a link to a file, is no job folder and stops a new one
    if os.path.isfile(folder) or (os.path.lexists(folder) and not (os.path.isdir(folder) or os.path.islink(folder))):
        raise ProviderError(f"{folder} is in the way: move it away, then schedule again", EXIT_USAGE)
    existing, problem = job_record(job_id)
    if existing is None or problem == RECORD_GONE:
        return None
    if problem:
        raise ProviderError(f"job {job_id!r}: {unreadable_reason(job_id)}", EXIT_USAGE)
    if existing["status"] == "scheduled":
        raise ProviderError(f"job {job_id!r} is scheduled; cancel it or wait for it first", EXIT_USAGE)
    if existing["status"] == "running":
        raise ProviderError(f"job {job_id!r} is running; wait for it, or, when its runner is gone (a crash, a "
                            "power loss), check what the command did and settle it with resolve --id "
                            f"{job_id} (--done | --failed) --confirmed, or cancel it", EXIT_USAGE)
    return existing


def new_folder(job_id: str) -> tuple[int, str | None]:
    """An empty job folder in place of a finished one: its held run.lock, and where the finished one was moved.

    A firing of the finished job may still start (its unload failed). It is kept out by the lock: the old folder is
    moved only while this process holds its run.lock, and the new one appears, by a rename, with its own already
    held, so no firing sees a folder that is being filled."""
    folder, replaced = job_dir(job_id), None
    if folder.exists():
        try:
            old = command_lock(folder, CANCEL_WAIT_SECONDS)
        except FolderProblem as exc:
            raise cannot_change(job_id, exc)
        if old is None:
            raise ProviderError(f"a firing still holds job {job_id!r}; schedule it again when it ended")
        try:
            existing = finished_job(job_id)  # again, now that no runner can change it
            held = unit_left(job_id) or kept_unusable(folder) or os.path.lexists(runs_path(folder))
            unload(job_id)
            if existing:
                replaced = archive_finished(job_id, existing)
            elif held:  # it held a job: what it kept is not deleted
                replaced = archive_finished(job_id, {})
            else:
                shutil.rmtree(folder)  # left by an interrupted schedule; it never held a job record
        finally:
            release_lock(old)
    fresh = Path(tempfile.mkdtemp(prefix=".new-", dir=home()))
    lock, _ = acquire_lock(fresh)
    try:
        os.rename(fresh, folder)
    except OSError as exc:  # another schedule of this id came first
        release_lock(lock)
        shutil.rmtree(fresh, ignore_errors=True)
        raise ProviderError(f"could not create the folder of job {job_id!r}: {exc}")
    return lock, replaced


def fill_folder(job: dict) -> None:
    """Copy the job's files and its runner into its folder, checked against the approved hashes."""
    folder = job_dir(job["id"])
    private_dir(folder / "files")
    private_dir(folder / "runner")
    try:
        for source, entry in job["files"].items():
            copy_verified(source, Path(entry["copy"]), entry["sha256"], 0o400)
        copy_verified(job["runner"]["source"], Path(job["runner"]["copy"]), job["runner"]["sha256"], 0o500)
        if sha256(Path(job["program"]["path"])) != job["program"]["sha256"]:
            raise ProviderError(f"{job['program']['path']} changed after the dry run")
        if "python" in job and sha256(Path(job["python"]["path"])) != job["python"]["sha256"]:
            raise ProviderError(f"{job['python']['path']} changed after the dry run")
    except ProviderError:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    for name in ("launchd.out.log", "launchd.err.log"):
        write_private(folder / name, b"")


def cmd_schedule(args) -> int:
    job_id = validate_id(args.id)
    every = args.every
    if every is not None:
        at = None
        if not EVERY_MIN_MINUTES <= every <= EVERY_MAX_MINUTES:
            raise ProviderError(f"--every must be from {EVERY_MIN_MINUTES} to {EVERY_MAX_MINUTES} minutes", EXIT_USAGE)
        spec = load_command_file(args.command_file, recurring=True)
    else:
        try:
            at = parse_iso(args.at)
        except (TypeError, ValueError):
            raise ProviderError(f"--at must be an ISO-8601 time with an offset, e.g. 2026-09-29T09:00:00-03:00 "
                                f"or 2026-09-29T12:00:00Z: {args.at}", EXIT_USAGE)
        if at <= now():
            raise ProviderError("--at is in the past", EXIT_USAGE)
        if at - now() > timedelta(days=330):
            raise ProviderError("--at is more than 330 days away; launchd calendar times repeat yearly", EXIT_USAGE)
        spec = load_command_file(args.command_file)
    if not args.dry_run and not args.confirmed:
        raise ProviderError(
            "refusing to schedule without --confirmed; the calling skill must pass its confirmation "
            "gate first (use --dry-run to preview)",
            EXIT_USAGE,
        )
    if not args.dry_run and not DIGEST_PATTERN.fullmatch(args.approved or ""):
        raise ProviderError("--confirmed needs --approved <digest>: the digest the dry run printed", EXIT_USAGE)
    existing = finished_job(job_id)
    job = plan_job(job_id, at, spec, every)
    plist = build_plist(job)
    if args.dry_run:
        out = {"dry_run": True, "approved": job["approved"], "job": job,
               "plist_path": str(plist_path(job_id)), "plist": plist}
        if "python" not in job:
            out["warnings"] = [PIN_WARNING]
        if existing:
            out["replaces_finished_job"] = {"status": existing["status"], "moved_to": str(home() / HISTORY)}
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return EXIT_OK
    if args.approved != job["approved"]:
        raise ProviderError(
            "the job changed since the dry run (a file, the program, the interpreter (UV_PYTHON), the runner or the command file): "
            "run --dry-run again and show the new payload before confirming", EXIT_USAGE)
    launchctl()  # refuse an untrusted launchctl override before writing anything

    private_dir(home())
    lock, replaced = new_folder(job_id)
    if replaced:
        job["replaced"] = replaced
    try:
        fill_folder(job)
        job["created_at"] = iso(now())
        write_job(job)
        if not agents_dir().exists():
            private_dir(agents_dir())
        write_private(plist_path(job_id), plistlib.dumps(plist))
    finally:
        release_lock(lock)  # before the job is loaded: its own firing must not find it held
    run_launchctl("bootout", f"{domain()}/{label(job_id)}")
    loaded = run_launchctl("bootstrap", domain(), str(plist_path(job_id)))
    if loaded is None or loaded.returncode != 0:
        job["status"] = "failed"
        job["error"] = ("launchctl bootstrap timed out" if loaded is None
                        else f"launchctl bootstrap exited {loaded.returncode}: {loaded.stderr.strip()}")
        write_job(job)
        plist_path(job_id).unlink(missing_ok=True)
        raise ProviderError(job["error"])
    print(json.dumps(job, indent=2, ensure_ascii=False))
    return EXIT_OK


def cmd_list(_args) -> int:
    jobs = []
    try:
        folders = sorted(home().iterdir())
    except (FileNotFoundError, NotADirectoryError):
        folders = []
    except OSError as exc:
        raise ProviderError(f"the jobs folder {home()} cannot be read: {exc.strerror or type(exc).__name__}")
    for folder in folders:
        if not ID_PATTERN.fullmatch(folder.name):
            try:
                os.lstat(folder / "job.json")
            except (FileNotFoundError, NotADirectoryError):
                continue
            except OSError:  # it cannot be looked at, which does not say there is no record
                pass
            jobs.append(misnamed_entry(folder.name))
            continue
        job, problem = job_record(folder.name)
        if job is None:
            continue
        if problem:
            log(f"job {folder.name} is unreadable: {problem}")
            job = unreadable_entry(job, problem)
        job["plist_present"] = os.path.exists(plist_path(folder.name))
        if job.get("kind") == "recurring" and not problem:
            last = last_firing(folder)
            job["last_run"] = ({k: last.get(k) for k in ("started_at", "ended_at", "status", "exit_code", "reason")}
                               if last else None)
        jobs.append(job)
    print(json.dumps({"jobs": jobs}, indent=2, ensure_ascii=False))
    return EXIT_OK


def unit_left(job_id: str) -> bool:
    return os.path.lexists(plist_path(job_id))


def unload(job_id: str) -> None:
    try:
        plist_path(job_id).unlink(missing_ok=True)
    except OSError as exc:  # the job is still unloaded, and its record keeps it from running
        log(f"could not remove {plist_path(job_id)}: {exc}")
    run_launchctl("bootout", f"{domain()}/{label(job_id)}")


def stop_for_certain(job_id: str, recurring: bool) -> str | None:
    """Boot the job out, then remove its plist: None when the manager confirmed that it is unloaded and the plist is
    gone, else what is wrong. Until it is confirmed the plist stays: it is what the next cancel finds the job by."""
    done = run_launchctl("bootout", f"{domain()}/{label(job_id)}")
    if done is None or done.returncode != 0:
        # bootout also fails for a job that is not loaded: the manager must answer, and not know the job.
        manager = run_launchctl("print", domain())
        if manager is None or manager.returncode != 0:
            return NOT_CONFIRMED
        known = run_launchctl("print", f"{domain()}/{label(job_id)}")
        if known is None or known.returncode <= 0:  # no answer: a timeout, a signal, or it knows the job
            return NOT_CONFIRMED
        # Only these mean "not loaded": any other code may be an error that says nothing of the job.
        if known.returncode != 113 and "could not find service" not in (known.stdout + known.stderr).lower():
            return NOT_CONFIRMED
    try:
        plist_path(job_id).unlink(missing_ok=True)
    except OSError as exc:
        log(f"could not remove {plist_path(job_id)}: {exc}")
        return f"{plist_path(job_id)} could not be removed"
    return None


def cmd_cancel(args) -> int:
    job_id = validate_id(args.id)  # everything below is this id's, never an id the record holds
    job, problem = job_or_error(job_id)
    if not args.confirmed and not args.dry_run:
        raise ProviderError("refusing to cancel without --confirmed (use --dry-run to preview)", EXIT_USAGE)
    if args.dry_run:
        if problem:
            there = os.path.exists(plist_path(job_id))
            job = {**unreadable_entry(job, problem), "plist_present": there}
        print(json.dumps({"dry_run": True, "would_cancel": job}, indent=2, ensure_ascii=False))
        return EXIT_OK
    launchctl()
    folder = job_dir(job_id)
    recurring, saved, wrong = job.get("kind") == "recurring", False, None
    try:
        fd = command_lock(folder)
        if fd is None:
            # A runner holds the job: it waits for its time, or runs the command. Unloading stops it: one that runs the
            # command kills it and records "failed" before it lets go of the lock; one that waits records nothing.
            first = stop_for_certain(job_id, recurring)
            fd = command_lock(folder, CANCEL_WAIT_SECONDS)
            if fd is None:
                if first:
                    raise not_saved(job_id, first)
                raise ProviderError(f"job {job_id!r} was unloaded, but its runner still held it {CANCEL_WAIT_SECONDS} s "
                                    "later; nothing was recorded: run cancel again")
        try:
            job, problem = job_record(job_id)  # again, now that no runner can change it
            if job is None:  # the record went, and the unload above took the unit: it still held a job
                job, problem = {"id": job_id}, RECORD_GONE
            if problem:
                # "cancelled" is written only for a job that is really unloaded: else nothing is touched.
                wrong = stop_for_certain(job_id, recurring)
                if wrong:
                    raise not_saved(job_id, wrong)
                job = cancel_unusable(job, {"label": label(job_id)}, problem)
            elif job["status"] == "scheduled":
                job.update(status="cancelled", finished_at=iso(now()))
                write_job(job)
            elif job["status"] == "running":
                # A one-shot job whose runner is gone (a crash, a power loss): it recorded nothing, and the job would
                # stay "running" for ever with its id blocked.
                job.update(status="cancelled", finished_at=iso(now()), interrupted=True,
                           reason=f"cancelled while running (started at {job.get('started_at', 'an unknown time')}): "
                                  "the command may have acted and its outcome is unknown; check what it did before "
                                  "scheduling it again")
                write_job(job)
            saved = True
            if not problem:  # its record is written first: a job recorded as cancelled never runs
                wrong = stop_for_certain(job_id, recurring)
        finally:
            release_lock(fd)
    except (FolderProblem, OSError) as exc:
        why = str(exc) if isinstance(exc, FolderProblem) else exc.strerror or type(exc).__name__
        wrong = stop_for_certain(job_id, recurring)
        if not saved:  # else the record is on the disk, and the answer below says the rest
            if wrong:
                raise not_saved(job_id, wrong)
            raise ProviderError(f"job {job_id!r} was stopped, but this could not be saved: {why}. Move {folder} away "
                                "before you schedule it again")
    if wrong:  # said in the answer, never stored
        job = {**job, "unloaded": False}
        then = "run cancel again, or --check if it stays so" if wrong == NOT_CONFIRMED else f"{wrong}: remove it, then run cancel again"
        log(f"job {job_id!r} is recorded as {job['status']} and will not run, but its removal could not be confirmed: "
            f"{then}")
    print(json.dumps(job, indent=2, ensure_ascii=False))
    return EXIT_OK


def cmd_resolve(args) -> int:
    """Settle a one-shot job left "running" by a runner that is gone: the user says what the command did."""
    job_id = validate_id(args.id)
    job, problem = job_or_error(job_id)
    if problem:
        raise ProviderError(f"job {job_id!r}: {unreadable_reason(job_id)}", EXIT_USAGE)
    if bool(args.done) == bool(args.failed):
        raise ProviderError("resolve needs exactly one of --done (the command did its work) or --failed", EXIT_USAGE)
    if job["status"] != "running":
        raise ProviderError(f"job {job_id!r} is {job['status']}, not running; nothing to resolve", EXIT_USAGE)
    if not args.confirmed and not args.dry_run:
        raise ProviderError("refusing to resolve without --confirmed; the user decides what happened "
                            "(use --dry-run to preview)", EXIT_USAGE)
    status = "done" if args.done else "failed"
    if args.dry_run:
        print(json.dumps({"dry_run": True, "would_resolve": job, "as": status}, indent=2, ensure_ascii=False))
        return EXIT_OK
    launchctl()
    # The kernel drops the lock when its holder dies, so a lock that can be taken means no runner of this version
    # runs the job (a runner copied into a job folder before one-shot jobs took the lock holds none).
    try:
        fd = command_lock(job_dir(job_id))
    except FolderProblem as exc:
        raise cannot_change(job_id, exc)
    if fd is None:
        raise ProviderError(f"job {job_id!r} still runs (its runner holds the lock); wait for it, or cancel it")
    try:
        job, problem = job_or_error(job_id)  # again, now that no runner can change it
        if problem:
            raise ProviderError(f"job {job_id!r}: {unreadable_reason(job_id)}", EXIT_USAGE)
        if job["status"] != "running":
            raise ProviderError(f"job {job_id!r} is {job['status']}, not running; nothing to resolve", EXIT_USAGE)
        job.update(status=status, finished_at=iso(now()), resolved=True)
        try:
            write_job(job)
        except OSError as exc:
            raise ProviderError(f"job {job_id!r} is still recorded as running, because your answer could not be saved: "
                                f"{exc.strerror or type(exc).__name__}. Put {job_dir(job_id)} right, then run resolve again")
        unload(job_id)
    finally:
        release_lock(fd)
    print(json.dumps(job, indent=2, ensure_ascii=False))
    return EXIT_OK


def notify(title: str, message: str) -> None:
    if os.environ.get("SCHEDULER_NOTIFY", "1") == "0":
        return
    script = f"display notification {json.dumps(message)} with title {json.dumps(title)}"
    try:
        subprocess.run(["/usr/bin/osascript", "-e", script], capture_output=True, timeout=NOTIFY_TIMEOUT_SECONDS)
    except (OSError, subprocess.TimeoutExpired):
        pass


def finish(job: dict, status: str, **fields) -> int:
    job.update(fields)
    job["status"] = status
    job["finished_at"] = iso(now())
    write_job(job)
    summary = fields.get(ADDRESS_KEY) or fields.get("reason") or f"exit {fields.get('exit_code')}"
    notify(f"openhora: {job['id']} {status}", summary)
    log(f"job {job['id']}: {status} ({summary})")
    # Unloading stops this process's launchd job, so it is the last thing done.
    unload(job["id"])
    return EXIT_OK if status == "done" else EXIT_SERVICE


def set_aside(folder: Path) -> None:
    """Rename an unusable job.json to the first free of job.unusable.json and job.unusable-2.json to -10.json.

    A rename only: no link is followed, nothing is copied and no earlier file is overwritten. It never raises
    OSError: the refusal goes on whether or not the file could be kept."""
    names = [UNUSABLE_FILE] + [UNUSABLE_FILE.replace(".json", f"-{n}.json") for n in range(2, 11)]
    try:
        free = next((name for name in names if not os.path.lexists(folder / name)), None)
        if free is None:
            log(f"{len(names)} unusable records are already kept in {folder}: this one is not kept")
        else:
            os.replace(folder / "job.json", folder / free)
    except FileNotFoundError:
        pass
    except OSError as exc:
        log(f"could not set the unusable job record aside: {exc}")


def refuse_record(job: dict, problem: str) -> int:
    """Record the refusal of a record the runner cannot use; call with run.lock held. Of job only id and kind are used.

    The unusable file is set aside (set_aside) and a new record with status "refused" and the reason takes its
    place in job.json; runs.jsonl gets the firing, a notification in plain words is sent and the job is unloaded.
    Nothing of the unusable record is copied into those or shown: it is not the approved record, so anyone may have
    written its text, and a notification must not carry it."""
    job_id = job["id"]
    folder = job_dir(job_id)
    set_aside(folder)
    stamp = iso(now())
    record = {"id": job_id, "label": label(job_id)}
    if job.get("kind") == "recurring":
        record["kind"] = "recurring"
    record.update(status="refused", reason=problem, finished_at=stamp)
    try:
        write_job(record)
    except OSError as exc:
        log(f"could not write the refused job record: {exc}")
    try:
        record_firing(folder, {"started_at": stamp, "ended_at": stamp, "status": "refused", "exit_code": None,
                               "reason": problem})
    except OSError as exc:
        log(f"could not record the refused firing: {exc}")
    notify(f"openhora: {job_id} refused", UNUSABLE_NOTICE)
    log(f"job {job_id}: refused ({problem})")
    # Unloading may stop this process, so it is the last thing done.
    unload(job_id)
    return EXIT_SERVICE


def differs(path: Path, expected: str) -> bool:
    """True when the file is gone, cannot be read or no longer has the hash: all of them are a change."""
    try:
        return not path.is_file() or sha256(path) != expected
    except OSError:
        return True


def record_changed_since_approval(job: dict, launched: str | None) -> str | None:
    """Name how the job record differs from what was approved, or None when it is the approved record.

    The digest is recomputed from the record exactly as the dry run computed it (approval_digest) and compared with
    the recorded "approved": argv, cwd, outputs, the times, the program, the interpreter and every file hash are in
    it. A copy's path is not, so each copy must be where plan_job put it. A record without a digest, or one that no
    longer holds the fields it was approved with, is refused. The digest is a hash, not a signature: an author
    who also rewrites "approved" passes it, so the digest the unit was started with ("launched", from run --approved)
    must be the recorded one. None means the unit gave none: this runner is only ever started by a unit that carries
    it, since a job scheduled before that keeps its own older runner copy."""
    again = "; schedule it again through the dry run and the gate"
    approved = job.get("approved")
    if not isinstance(approved, str) or not DIGEST_PATTERN.fullmatch(approved):
        return "the job record holds no approved digest" + again
    broken = "the job record no longer holds the fields it was approved with" + again
    try:
        if approval_digest(job) != approved:
            return "the job record changed after approval: its digest no longer matches the approved one" + again
    except (KeyError, TypeError, AttributeError, ValueError):
        return broken
    if launched is None:
        return "the job's launch arguments hold no approved digest" + again
    if launched != approved:
        return "the approved digest in the job's launch arguments is not the one in the job record" + again
    try:  # a file name of the record is shown only after the launch digest vouched for the record
        folder = job_dir(job["id"]) / "files"
        for source, entry in job["files"].items():
            if entry.get("copy") != str(folder / Path(source).name):
                return f"the copy of {Path(source).name} is not where it was approved" + again
    except (KeyError, TypeError, AttributeError, ValueError):
        return broken
    return None


def changed_since_approval(job: dict, launched: str | None) -> str | None:
    """Name what no longer matches its approval (the job record first, then the hashes of the copies, the program,
    the interpreter and the runner), or None when everything matches."""
    reason = record_changed_since_approval(job, launched)
    if reason:
        return reason
    for source, entry in job["files"].items():
        copy = Path(entry["copy"])
        if differs(copy, entry["sha256"]):
            return f"the copy of {Path(source).name} changed after scheduling"
    program = Path(job["program"]["path"])
    if differs(program, job["program"]["sha256"]):
        return f"the program {program} changed after scheduling"
    pin = job.get("python")
    if pin and differs(Path(pin["path"]), pin["sha256"]):
        return f"the interpreter {pin['path']} changed after scheduling"
    if differs(Path(__file__).resolve(), job["runner"]["sha256"]):  # gone since the start: a recorded refusal too
        return "the runner script changed after scheduling"
    return None


# --- recurring jobs --------------------------------------------------------------


class Stopped(Exception):
    """The runner received SIGTERM, as launchd sends when the job is unloaded."""


def runs_path(folder: Path) -> Path:
    return folder / "runs.jsonl"


def last_firing(folder: Path) -> dict | None:
    """The last record in runs.jsonl, or None when the job has not fired yet."""
    path = runs_path(folder)
    try:
        if not path.is_file():
            return None
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        try:
            record = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if isinstance(record, dict):
            try:
                record_bytes(record)  # one that cannot be written back cannot be printed either
            except (ValueError, RecursionError):
                continue
            return record
    return None


def record_firing(folder: Path, record: dict) -> None:
    """Append one firing to runs.jsonl (0600); past RUNS_MAX_BYTES the file moves to runs.1.jsonl first."""
    path = runs_path(folder)
    if path.is_file() and path.stat().st_size > RUNS_MAX_BYTES:
        os.replace(path, folder / "runs.1.jsonl")
    line = (json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NONBLOCK, 0o600)  # a FIFO there is an error, not a wait
    try:
        os.fchmod(fd, 0o600)
        os.write(fd, line)
    finally:
        os.close(fd)


def acquire_lock(folder: Path) -> tuple[int | None, str]:
    """Take run.lock: (fd, stale PID or "") when taken, (None, holder PID) when a firing still runs.

    The flock is what excludes; the PID written in the file names the holder. The kernel
    releases the flock when its holder dies, so a PID left in a lock that can be taken
    belongs to a runner that died mid-firing: the lock was stale. schedule moves a finished job's
    folder away while it holds the lock, so the file that was opened may no longer be the job's:
    then the one that is there now is taken instead.
    """
    path = folder / "run.lock"
    while True:
        try:
            fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        except FileNotFoundError:
            raise ProviderError(f"job {folder.name!r} is being scheduled by another process; nothing was changed")
        os.fchmod(fd, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            holder = os.read(fd, 64).decode("ascii", errors="replace").strip()
            os.close(fd)
            return None, holder
        try:
            if os.path.samestat(os.fstat(fd), os.stat(path)):
                break
        except FileNotFoundError:
            pass
        os.close(fd)
    stale = os.read(fd, 64).decode("ascii", errors="replace").strip()
    os.ftruncate(fd, 0)
    os.lseek(fd, 0, os.SEEK_SET)
    os.write(fd, f"{os.getpid()}\n".encode("ascii"))
    return fd, stale


def lock_job(folder: Path, opened: int) -> tuple[int | None, str]:
    """acquire_lock for a firing, whose folder is still the one it opened at its start (`opened`). schedule moves a
    finished job's folder away and puts a new one in its place: a firing of the old job must not touch that one."""
    gone = ProviderError(f"job {folder.name!r} was scheduled again while this firing started; nothing to run", EXIT_USAGE)
    fd, other = acquire_lock(folder)
    try:
        same = os.path.samestat(os.fstat(opened), os.stat(folder))
    except FileNotFoundError:
        same = False
    if not same:
        if fd is not None:
            release_lock(fd)
        raise gone
    return fd, other


def release_lock(fd: int) -> None:
    os.ftruncate(fd, 0)
    fcntl.flock(fd, fcntl.LOCK_UN)
    os.close(fd)


def wait_for_lock(folder: Path, seconds: float) -> int | None:
    """Take run.lock, waiting up to `seconds` for its holder to let go: the fd, or None when it still holds it."""
    deadline = time.monotonic() + seconds
    while True:
        fd, _ = acquire_lock(folder)
        if fd is not None or time.monotonic() >= deadline:
            return fd
        time.sleep(0.1)


def record_group(folder: Path, pgid: int | None) -> None:
    """Write the running command's process-group id beside run.lock (GROUP_FILE), or remove it (None) at its end."""
    path = folder / GROUP_FILE
    try:
        if pgid is None:
            path.unlink(missing_ok=True)
        else:
            write_private(path, f"{pgid}\n".encode("ascii"))
    except OSError as exc:
        log(f"could not record the command's process group in {path}: {exc}")


def orphan_group(folder: Path) -> str | None:
    """The process group of a command whose runner died while it ran, when that group still lives; else None.

    The kernel drops run.lock when its holder dies, but the command runs in a session of its own and outlives a
    runner that was killed or crashed: a firing that took the free lock and started the command again would run
    beside it. A group that is gone has its record removed."""
    path = folder / GROUP_FILE
    try:
        pgid = int(path.read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return None
    if pgid <= 1:
        return None
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        record_group(folder, None)
        return None
    except PermissionError:
        pass  # the group exists, under another user
    return str(pgid)


def tail(data: bytes | None) -> str:
    return (data or b"")[-TAIL_BYTES:].decode("utf-8", errors="replace")


def kill_group(proc: subprocess.Popen) -> tuple[bytes, bytes]:
    """SIGTERM the command's process group, SIGKILL it after KILL_GRACE_SECONDS; return its output."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            return proc.communicate(timeout=KILL_GRACE_SECONDS)
        except subprocess.TimeoutExpired:
            continue
    # A process that left the group still holds the pipes; give up on its output.
    for pipe in (proc.stdout, proc.stderr):
        if pipe:
            pipe.close()
    try:
        proc.wait(timeout=KILL_GRACE_SECONDS)
    except subprocess.TimeoutExpired:
        pass
    return b"", b""


def execute(job: dict) -> dict:
    """One firing of a recurring job, bounded by timeout_minutes: its outcome with the output's tails."""
    outcome, out, err = run_command(job, job["timeout_minutes"] * TIMEOUT_UNIT_SECONDS,
                                    f"timeout_minutes ({job['timeout_minutes']})")
    if out is None:  # the command could not be started
        return outcome
    return {"exit_code": outcome.pop("exit_code"), "stdout_tail": tail(out), "stderr_tail": tail(err), **outcome}


def run_command(job: dict, timeout: float, limit: str) -> tuple[dict, bytes | None, bytes | None]:
    """Run the command in its own process group, for at most `timeout` seconds.

    Returns ({status, exit_code[, reason]}, stdout, stderr). The output is bytes, never decoded here: a command
    may print anything. Past the limit, or when the runner is told to stop, the whole process group is killed
    and what the command had printed is still returned. The output is (None, None) only when the command could
    not be started. `limit` names the bound in the reason."""
    env = {**os.environ, "PATH": RUN_PATH}
    if job.get("python"):
        env["UV_PYTHON"] = job["python"]["path"]  # every uv run in the command's process tree uses the approved interpreter
    try:
        proc = subprocess.Popen(job["argv"], cwd=job["cwd"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                start_new_session=True, env=env)
    except OSError as exc:
        return {"status": "failed", "exit_code": None, "reason": f"{type(exc).__name__}: {exc}"}, None, None
    folder = job_dir(job["id"])
    record_group(folder, proc.pid)  # start_new_session: the command leads a process group of its own
    stopping = []

    def on_term(_signum, _frame):
        if not stopping:
            stopping.append(True)
            raise Stopped()

    try:
        previous = signal.signal(signal.SIGTERM, on_term)
    except ValueError:  # not the main thread; launchd always runs the runner as the main thread
        previous = None
    reason = None
    try:
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            reason = f"timeout: ran longer than {limit}; its process group was killed"
            out, err = kill_group(proc)
        except Stopped:
            reason = "the runner received SIGTERM (the job was cancelled or unloaded); the command's process group was killed"
            out, err = kill_group(proc)
    finally:
        if previous is not None:
            signal.signal(signal.SIGTERM, previous)
        record_group(folder, None)
    result = {"exit_code": proc.returncode}
    if reason:
        result.update(status="failed", reason=reason)
    else:
        result["status"] = "done" if proc.returncode == 0 else "failed"
    return result, out, err


def run_recurring(job: dict, problem: str | None, launched: str | None, opened: int) -> int:
    """One firing of a recurring job: lock, verify, run, record. Never runs two firings at once."""
    folder = job_dir(job["id"])
    started = iso(now())
    fd, other = lock_job(folder, opened)
    if fd is None and problem is None and job["status"] != "scheduled":  # whoever holds the job unloads it
        log(f"job {job['id']} is {job['status']}; nothing to run")
        return EXIT_OK
    if fd is None:
        record_firing(folder, {"started_at": started, "ended_at": iso(now()), "status": "skipped-overlap",
                               "exit_code": None, "reason": f"the previous firing (pid {other or 'unknown'}) still runs"})
        return EXIT_OK
    try:
        job, problem = reread_record(job, problem)  # from here on, only this record: the digest check covers it
        if problem:  # before the orphan check: a refusal starts nothing
            return refuse_record(job, problem)
        if job["status"] != "scheduled":
            log(f"job {job['id']} is {job['status']}; nothing to run")
            unload(job["id"])
            return EXIT_OK
        orphan = orphan_group(folder)
        if orphan:
            record_firing(folder, {"started_at": started, "ended_at": iso(now()), "status": "skipped-overlap",
                                   "exit_code": None,
                                   "reason": f"the command of an earlier firing (process group {orphan}) still runs; "
                                             "its runner is gone"})
            return EXIT_OK
        previous = last_firing(folder)
        record = {"started_at": started}
        if other:
            record["stale_lock_pid"] = other
        reason = changed_since_approval(job, launched)
        if reason:
            record.update(ended_at=iso(now()), status="refused", exit_code=None, reason=reason)
            record_firing(folder, record)
            job.update(status="refused", reason=reason, finished_at=record["ended_at"])
            write_job(job)
        else:
            outcome = execute(job)
            record.update(ended_at=iso(now()), **outcome)
            record_firing(folder, record)
        # Still under the lock: once it is free the id can be scheduled again, and unloading would hit the new job.
        status = record["status"]
        summary = record.get("reason") or f"exit {record.get('exit_code')}"
        if status == "refused" or (status == "failed" and (previous or {}).get("status") != "failed"):
            notify(f"openhora: {job['id']} {status}", summary)
        if status != "done":
            log(f"job {job['id']} firing: {status} ({summary})")
        if status == "refused":
            # A recurring job that no longer matches its approval must stop firing. Unloading
            # stops this process's launchd job, so it is the last thing done.
            unload(job["id"])
        return EXIT_OK if status == "done" else EXIT_SERVICE
    finally:
        release_lock(fd)


def cmd_run(args) -> int:
    job_id = validate_id(args.id)
    try:
        opened = os.open(job_dir(job_id), os.O_RDONLY | os.O_DIRECTORY)
    except (FileNotFoundError, NotADirectoryError):  # there is no folder to record a refusal in
        raise ProviderError(f"no job with id {job_id!r}", EXIT_USAGE)
    except OSError as exc:
        raise ProviderError(f"the folder of job {job_id!r} cannot be opened: {exc}")
    try:
        return fire(job_id, args.approved, opened)
    finally:
        os.close(opened)


def fire(job_id: str, launched: str | None, opened: int) -> int:
    """One firing of the job whose folder is open as `opened`."""
    job, problem = read_record(job_id)
    for name in ("launchd.out.log", "launchd.err.log"):
        trim_in_place(job_dir(job["id"]) / name)
    if job.get("kind") == "recurring":
        return run_recurring(job, problem, launched, opened)
    folder = job_dir(job["id"])
    fd, other = lock_job(folder, opened)
    if fd is None:
        log(f"job {job['id']}: another runner (pid {other or 'unknown'}) holds it; nothing to run")
        return EXIT_OK
    # From here to the recorded outcome the runner holds the lock, as cancel and resolve do: none of them writes
    # over another. Unloading at the end may stop this process; the kernel then drops the lock.
    try:
        job, problem = reread_record(job, problem)  # again, now that no other runner can change it
        if problem:
            return refuse_record(job, problem)
        if job["status"] != "scheduled":
            log(f"job {job['id']} is {job['status']}; nothing to run")
            unload(job["id"])
            return EXIT_OK
        reason = record_changed_since_approval(job, launched)
        if reason:  # before the record's time is read: an edited at or grace_minutes is refused, never acted on
            return finish(job, "refused", reason=reason)
        at = parse_iso(job["at"])
        current = now()
        if current < at - EARLY_TOLERANCE:
            if at - current > EARLY_WAIT_LIMIT:
                log(f"job {job['id']} fired at {iso(current)}, before its time {job['at']}; waiting")
                return EXIT_OK
            # launchd would fire it next a year later. Wait for the time here, still holding the job: cancel unloads
            # the job, and launchd's SIGTERM ends this wait.
            log(f"job {job['id']} fired at {iso(current)}, before its time {job['at']} (the time zone changed?); "
                "waiting for it")
            while now() < at:
                time.sleep(min(WAIT_STEP_SECONDS, max((at - now()).total_seconds(), 0.0)))
            current = now()
        if current > at + timedelta(minutes=job["grace_minutes"]):
            return finish(job, "missed", reason=f"fired at {iso(current)}, after the {job['grace_minutes']}-minute grace")
        reason = changed_since_approval(job, launched)
        if reason:
            return finish(job, "refused", reason=reason)
        job["status"] = "running"
        job["started_at"] = iso(current)
        write_job(job)
        try:
            status, fields = run_one_shot(job, folder)
        except Exception as exc:  # whatever breaks from here on, the job ends: it never stays "running"
            status, fields = "failed", {"reason": f"{type(exc).__name__}: {exc}"}
        return finish(job, status, **fields)
    finally:
        release_lock(fd)


def run_one_shot(job: dict, folder: Path) -> tuple[str, dict]:
    """Run a one-shot job's command within its limit; (status, the fields to record). The output is kept as
    the command wrote it, also when the limit killed it."""
    if "timeout_minutes" in job:
        limit = f"timeout_minutes ({job['timeout_minutes']})"
    else:
        limit = (f"the one-shot limit of {DEFAULT_ONE_SHOT_TIMEOUT_MINUTES} minutes (set timeout_minutes in the "
                 "command file for a longer one)")
    seconds = job.get("timeout_minutes", DEFAULT_ONE_SHOT_TIMEOUT_MINUTES) * TIMEOUT_UNIT_SECONDS
    outcome, out, err = run_command(job, seconds, limit)
    write_private(folder / "run.stdout.log", keep_tail(out or b""))
    write_private(folder / "run.stderr.log", keep_tail(err or b""))
    fields = {"exit_code": outcome["exit_code"]}
    if outcome.get("reason"):
        fields["reason"] = outcome["reason"]
    try:
        output = json.loads((out or b"").decode("utf-8", errors="replace"))
        if isinstance(output, dict) and output.get(ADDRESS_KEY):
            fields[ADDRESS_KEY] = output[ADDRESS_KEY]
    except ValueError:
        pass
    return outcome["status"], fields


def cmd_check() -> int:
    if sys.platform != "darwin" and not test_mode():
        raise ProviderError("launchd exists only on macOS")
    if not Path(launchctl()).exists():
        raise ProviderError(f"launchctl not found at {launchctl()}")
    # Jobs are loaded into the user's own launchd domain, which exists only while the user has a graphical
    # session: without it every schedule would fail at bootstrap. That is "not configured" (exit 3): the
    # person has something to do, the same reading systemd.py gives an unreachable user manager.
    probe = run_launchctl("print", domain())
    if probe is None or probe.returncode != 0:
        detail = "timed out or could not run" if probe is None else probe.stderr.strip()
        raise ProviderError(f"the user's launchd domain is not reachable (launchctl print {domain()}: {detail}); "
                            "log in to the Mac's desktop as this user, then try again", EXIT_NOT_CONFIGURED)
    print(json.dumps({
        "ready": True,
        "jobs_dir": str(home()),
        "agents_dir": str(agents_dir()),
        "launchd_python": python_for_launchd(),
        "timezone": datetime.now().astimezone().tzname(),
    }, indent=2))
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="launchd.py",
        description="Scheduler provider for macOS: runs a command through launchd once at a set time or every N minutes.",
        epilog=HELP_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("verb", nargs="?", choices=["schedule", "list", "cancel", "resolve", "run"])
    parser.add_argument("--check", action="store_true", help="verify launchd is usable; no side effects")
    parser.add_argument("--id", help="job id: lowercase letters, digits, dots and hyphens")
    parser.add_argument("--at", help="ISO-8601 time with an offset (required), e.g. 2026-09-29T09:00:00-03:00")
    parser.add_argument("--every", type=int, metavar="MINUTES",
                        help=f"run every MINUTES ({EVERY_MIN_MINUTES} to {EVERY_MAX_MINUTES}) instead of once at --at")
    parser.add_argument("--command-file", help="JSON file with argv, cwd, snapshot and grace_minutes (--at) "
                        "or timeout_minutes (--every)")
    parser.add_argument("--dry-run", action="store_true", help="print the job, its approved digest and the plist; do nothing")
    parser.add_argument("--confirmed", action="store_true", help="required to schedule, cancel or resolve")
    parser.add_argument("--done", action="store_true", help="with resolve: the command did its work")
    parser.add_argument("--failed", action="store_true", help="with resolve: the command did not do its work")
    parser.add_argument("--approved", nargs="?", help="with schedule --confirmed: the digest the dry run printed; "
                        "with run: the digest in the job's launch arguments")
    return parser


def main(argv: list[str] | None = None) -> int:
    os.umask(0o077)  # every file and folder this provider creates is private to the user
    args = build_parser().parse_args(argv)
    try:
        if args.check:
            return cmd_check()
        if args.verb == "schedule":
            if args.at and args.every is not None:
                raise ProviderError("--at and --every are mutually exclusive", EXIT_USAGE)
            if not args.id or not (args.at or args.every is not None) or not args.command_file:
                raise ProviderError("schedule needs --id, --command-file and one of --at or --every", EXIT_USAGE)
            return cmd_schedule(args)
        if args.verb == "list":
            return cmd_list(args)
        if args.verb in ("cancel", "resolve", "run"):
            if not args.id:
                raise ProviderError(f"{args.verb} needs --id", EXIT_USAGE)
            return {"cancel": cmd_cancel, "resolve": cmd_resolve, "run": cmd_run}[args.verb](args)
        raise ProviderError("give a verb (schedule, list, cancel, resolve) or --check; see --help", EXIT_USAGE)
    except ProviderError as exc:
        log(f"error: {exc}")
        return exc.code


if __name__ == "__main__":
    sys.exit(main())
