#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The job that publishes an approved post at its slot (package PB18). The scheduler (class `scheduler:job`) starts a copy of this file, kept in its
job folder, at the slot of a post the person approved; runtime/effect_publish.py `execute` scheduled it, and it is the only thing that publishes a
post. Nothing of the runtime has to be running: the job reads no database and calls no service.

  python3 publish_job.py --key <key> --platform <platform> --slot <ISO-8601 with offset> --platform-file <data file>
      --publisher <publisher script> [--launcher=uv --launcher=run ...]
      --text-file <post.txt> --text-sha256 <hex> [--comment-file <f> --comment-sha256 <hex>]
      [--image <copy> --image-sha256 <hex> --image-source <path of the image in the project> --project <folder>]
      [--ledger <the publisher's ledger>] --notices <folder> --approved-sha256 <hex> [--path <folder>]...

What it guarantees, each in code and each before the publisher is called with `--confirmed`:

  1. Time. It publishes only from one minute before the slot (the scheduler waits for the time) to GRACE_MINUTES (15) after it. Later, it publishes
     nothing and records `missed` (providers/scheduler/README.md, "Late means missed": the scheduler's own `grace_minutes` says the same, and this
     check does not depend on it).
  2. The snapshot. The text, the first comment and the image it is given are copies the scheduler verified; their sha256 are checked again here
     against the hashes the approved document states (passed as arguments, so the digest of the job covers them). A different byte: `snapshot_changed`.
  3. The image in the project. When the post has an image, the file the project holds at `--image-source` is read again, with no link anywhere on the
     way, and its sha256 must be `--image-sha256` (the document's `image.sha256`). A replaced, linked or missing file: `snapshot_changed`, nothing published.
  4. The publisher. Its `--check` must say ready with a token not past its expiry (else `not_configured`); its dry run must not name the key as
     already published (`already_published`) or pending (`outcome_unknown`). Only then `publish --confirmed` runs, with the key the publishing skill
     uses and the ledger the document names, so the publish step and the skill's own job read and write one ledger.

Every outcome is one record in `<notices>/pending/` (a file of mode 0600 written through a temporary one): the key, the platform, the slot, the
status (`published`, `failed` or `missed`), a closed code, the post's address as the publisher printed it when it is in the platform's form, and how
the first comment went. The messaging bridge sends each as a notice to the listed chats and moves it to `<notices>/sent/` (runtime/publish_notice.py,
runtime/messaging_publish.py). The record holds no text of the post.

Nothing more is published for a key after a failure: the job is one-shot, the scheduler never repeats it, and a key left pending blocks every path
until the person settles it. Exit codes: 0 published (the first comment included), 1 nothing published or the first comment failed, 2 usage.
Standard library only; the providers run through their own interpreter. Runs on Python 3.9.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time

GRACE_MINUTES = 15
EARLY_SECONDS = 60       # a firing earlier than this before the slot publishes nothing
CALL_TIMEOUT = 420       # seconds: an image upload, the post and the first comment's retries
CHECK_TIMEOUT = 90
MAX_BYTES = 20 * 1024 * 1024
KEY = re.compile(r"[a-z0-9][a-z0-9.-]{0,79}")
PLATFORM = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
SHA256 = re.compile(r"[0-9a-f]{64}")
LAUNCHER_WORDS = ("uv", "run", "--locked", "python3")
CODES = ("not_configured", "already_published", "outcome_unknown", "snapshot_changed", "provider_failed", "missed", "too_early", "account_changed")
VERSION = 1
NOTICE_KEYS = ("version", "key", "platform", "slot", "status", "code", "post_url", "first_comment", "approved_sha256", "at")


def log(message: str) -> None:
    print(message, file=sys.stderr)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_time(value: str):
    """An ISO-8601 time with an offset as an aware datetime, or None."""
    try:
        when = datetime.datetime.fromisoformat(value.strip().replace("Z", "+00:00").replace("z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    return when if when.tzinfo is not None else None


def read_copy(path: str):
    """The bytes of a regular file the scheduler copied, or None."""
    try:
        if os.path.islink(path) or not os.path.isfile(path):
            return None
        with open(path, "rb") as f:
            data = f.read(MAX_BYTES + 1)
        return data if len(data) <= MAX_BYTES else None
    except OSError:
        return None


def read_project_image(project: str, source: str):
    """The bytes of the image where the project holds it NOW, or None: a relative path of plain names, no link on any component, a regular file."""
    parts = source.split("/")
    if os.path.isabs(source) or not parts or any(p in ("", ".", "..") for p in parts) or not os.path.isdir(project):
        return None
    path = os.path.realpath(project)
    for part in parts:
        path = os.path.join(path, part)
        try:
            if os.path.islink(path):
                return None
        except OSError:
            return None
    return read_copy(path)


def address_in_form(url, platform_file: str) -> bool:
    """Whether `url` is an address of a post in the platform's own form (its data file's `post.url`): the scheme, a listed host, the path pattern, no query."""
    try:
        with open(platform_file, encoding="utf-8") as f:
            form = json.load(f)["post"]["url"]
        from urllib.parse import urlsplit
        found = urlsplit(url)
        return (found.scheme == form["scheme"] and found.hostname in form["hosts"] and re.search(form["path_pattern"], found.path) is not None
                and (form.get("allows_query") or not found.query) and (form.get("allows_fragment") or not found.fragment))
    except (OSError, ValueError, KeyError, TypeError, re.error):
        return False


def write_notice(folder: str, record: dict) -> str:
    """The record, written as one file in <folder>/pending/ (0600, through a temporary file in the same folder). Returns its path."""
    pending = os.path.join(folder, "pending")
    os.makedirs(pending, mode=0o700, exist_ok=True)
    name = f"{record['key']}.{int(time.time() * 1000)}.json"
    fd, temporary = tempfile.mkstemp(prefix=".tmp-", dir=pending)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(record, f, sort_keys=True)
        os.chmod(temporary, 0o600)
        os.replace(temporary, os.path.join(pending, name))
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise
    return os.path.join(pending, name)


def run(cmd: list, timeout: int):
    """(exit code, parsed JSON object or {}, last of stderr). A command that times out is 124."""
    try:
        done = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, {}, f"timeout after {timeout} s"
    except OSError as e:
        return 127, {}, str(e)
    try:
        out = json.loads(done.stdout) if done.stdout.strip() else {}
    except ValueError:
        out = {}
    return done.returncode, out if isinstance(out, dict) else {}, done.stderr.strip()[-300:]


def token_problem(ready, now) -> bool:
    """True when the provider's check is no ground to publish now: not ready, or its expiry (when it states one that can be read) is past."""
    if not isinstance(ready, dict) or ready.get("ready") is not True:
        return True
    expires = ready.get("token_expires_at")
    if isinstance(expires, str) and expires:
        when = parse_time(expires) or parse_time(expires + "+00:00")
        if when is not None and when <= now:
            return True
    return False


def decide(a, now=None, runner=run, clock=None) -> dict:
    """The job's decision and, when every check holds, the publication. Returns the notice record (without `at`). `now`, `runner` and `clock` (the
    clock read again right before the publishing call) are the seams of a test; the command line passes none."""
    if clock is None:
        clock = (lambda: now) if now is not None else (lambda: datetime.datetime.now(datetime.timezone.utc))
    now = now or datetime.datetime.now(datetime.timezone.utc)
    record = {"version": VERSION, "key": a.key, "platform": a.platform, "slot": a.slot, "status": "failed", "code": None, "post_url": None,
              "first_comment": None, "approved_sha256": a.approved_sha256}

    def fail(code: str, status: str = "failed") -> dict:
        record.update(status=status, code=code)
        return record

    slot = parse_time(a.slot)
    if slot is None:
        return fail("snapshot_changed")
    if now > slot + datetime.timedelta(minutes=GRACE_MINUTES):
        return fail("missed", "missed")
    if now < slot - datetime.timedelta(seconds=EARLY_SECONDS):
        return fail("too_early")
    text = read_copy(a.text_file)
    comment = read_copy(a.comment_file) if a.comment_file else None
    if text is None or sha(text) != a.text_sha256 or (a.comment_file and (comment is None or sha(comment) != a.comment_sha256)):
        return fail("snapshot_changed")
    if a.image:
        copy = read_copy(a.image)
        current = read_project_image(a.project, a.image_source)
        if copy is None or sha(copy) != a.image_sha256 or current is None or sha(current) != a.image_sha256:
            return fail("snapshot_changed")
    launcher = [("python3" == w and sys.executable) or w for w in (a.launcher or ["python3"])]
    base = launcher + [a.publisher]
    code, ready, _ = runner(base + ["--check", "--platform", a.platform], CHECK_TIMEOUT)
    if code != 0 or token_problem(ready, now):
        return fail("not_configured")
    if a.person_urn and ready.get("person_urn") != a.person_urn:      # the account the person approved for is not the one the token names now
        return fail("account_changed")
    args = ["publish", "--platform", a.platform, "--text-file", a.text_file, "--idempotency-key", a.key]
    if a.comment_file:
        args += ["--first-comment-file", a.comment_file]
    if a.image:
        args += ["--media", a.image]
    if a.ledger:
        args += ["--ledger", a.ledger]
    code, shown, _ = runner(base + args + ["--dry-run"], CALL_TIMEOUT)
    if code != 0:
        return fail("not_configured" if code == 3 else "provider_failed")
    held = shown.get("existing_status")
    if held == "published":
        return fail("already_published")
    if held not in (None, ""):
        return fail("outcome_unknown")      # pending, or anything the ledger says that is not nothing
    if clock() > slot + datetime.timedelta(minutes=GRACE_MINUTES):      # the checks above took time: the bound is read once more, right before the one call that publishes
        return fail("missed", "missed")
    code, done, _ = runner(base + args + ["--confirmed"], CALL_TIMEOUT)
    url = done.get("post_url")
    if isinstance(url, str) and url:
        first = done.get("first_comment")
        record.update(status="published", code=None, post_url=url if address_in_form(url, a.platform_file) else None,
                      first_comment="none" if not a.comment_file else ("posted" if isinstance(first, dict) and code == 0 else "failed"))
        return record
    if code == 124:
        return fail("outcome_unknown")
    again, shown, _ = runner(base + args + ["--dry-run"], CHECK_TIMEOUT)      # what the ledger holds now decides what the failure was
    if again != 0 or shown.get("existing_status") not in (None, ""):
        return fail("outcome_unknown")
    return fail("not_configured" if code == 3 else "provider_failed")


def main(argv=None, now=None, runner=run, clock=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--key", "--platform", "--slot", "--platform-file", "--publisher", "--text-file", "--text-sha256", "--notices",
                 "--approved-sha256"):
        p.add_argument(name, required=True)
    for name in ("--comment-file", "--comment-sha256", "--image", "--image-sha256", "--image-source", "--project", "--ledger", "--person-urn"):
        p.add_argument(name)
    p.add_argument("--launcher", action="append", default=[])
    p.add_argument("--path", action="append", default=[], metavar="FOLDER")
    a = p.parse_args(argv)
    problems = []
    if not KEY.fullmatch(a.key) or not PLATFORM.fullmatch(a.platform):
        problems.append("the key or the platform is not a name")
    if not all(SHA256.fullmatch(h or "0" * 64) for h in (a.text_sha256, a.comment_sha256, a.image_sha256, a.approved_sha256)):
        problems.append("a hash is not a sha256")
    if bool(a.comment_file) != bool(a.comment_sha256) or bool(a.image) != bool(a.image_sha256 and a.image_source and a.project):
        problems.append("a file and its hash go together")
    if any(w not in LAUNCHER_WORDS for w in a.launcher) or not all(os.path.isabs(f) for f in a.path):
        problems.append("the launcher or the path is not one the job accepts")
    if problems:
        log("error: " + "; ".join(problems))
        return 2
    if a.path:
        os.environ["PATH"] = os.pathsep.join(a.path + [os.environ.get("PATH", "/usr/bin:/bin")])
    record = decide(a, now, runner, clock)
    record["at"] = (now or datetime.datetime.now(datetime.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    write_notice(a.notices, record)
    print(json.dumps({k: record[k] for k in ("key", "status", "code", "post_url", "first_comment")}, sort_keys=True))
    return 0 if record["status"] == "published" and record["first_comment"] != "failed" else 1


if __name__ == "__main__":
    sys.exit(main())
